"""LootMath Growth Loop — 无人值守的数据复盘 + 智能选题引擎。

  pull    拉取 Google Search Console（服务账号）与 Cloudflare Web Analytics（GraphQL）数据 → data/metrics/
  plan    基于数据自动生成高 ROI 任务 → automation/planner_queue.json（每日 AI 任务优先消费）
            · deepen  ：排名 8–20 的“临门一脚”词 → 给对应页面补内容
            · retitle ：高曝光低点击 → 重写标题/描述
            · frozen  ：上线 60 天仍 0 曝光的游戏 → 停止刷码投入
  report  生成中文周报 reports/weekly-YYYY-MM-DD.md（含变现就绪度与“你下一步唯一要做的事”）
  all     依次执行 pull → plan → report

无凭据时自动降级：跳过拉取、照常出报告（标注“未接入”），绝不报错中断流水线。
"""

from __future__ import annotations

import argparse
import base64
from datetime import datetime, timedelta
import json
import time
import urllib.parse

from lm_common import (AUTO_DIR, CFG_DIR, DATA_DIR, METRICS_DIR, REPORTS_DIR, http_json, load_json, now_cn,
                       save_json, secret, site_base, today_cn)

GSC_PATH = METRICS_DIR / "gsc_latest.json"
CF_PATH = METRICS_DIR / "cf_latest.json"
HISTORY_PATH = METRICS_DIR / "history.json"
QUEUE_PATH = AUTO_DIR / "planner_queue.json"

# 规则阈值（可按数据成熟度调整）
STRIKE_POS = (8.0, 20.0)
STRIKE_MIN_IMPR = 15
RETITLE_MIN_IMPR = 80
RETITLE_MAX_CTR = 0.015
RETITLE_MAX_POS = 10.0
COOLDOWN_DAYS = 21
FREEZE_AFTER_DAYS = 60


# ----------------------------- pull -----------------------------
def _gsc_token(sa: dict) -> str:
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import padding

    def b64(b: bytes) -> str:
        return base64.urlsafe_b64encode(b).rstrip(b"=").decode()

    now = int(time.time())
    header = b64(json.dumps({"alg": "RS256", "typ": "JWT"}).encode())
    claims = b64(json.dumps({
        "iss": sa["client_email"], "scope": "https://www.googleapis.com/auth/webmasters.readonly",
        "aud": sa.get("token_uri", "https://oauth2.googleapis.com/token"), "iat": now, "exp": now + 3000,
    }).encode())
    key = serialization.load_pem_private_key(sa["private_key"].encode(), password=None)
    sig = b64(key.sign(f"{header}.{claims}".encode(), padding.PKCS1v15(), hashes.SHA256()))
    form = urllib.parse.urlencode({"grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer", "assertion": f"{header}.{claims}.{sig}"}).encode()
    return http_json(sa.get("token_uri", "https://oauth2.googleapis.com/token"), form=form)["access_token"]


def pull_gsc() -> dict:
    raw = secret("gsc_sa_json")
    if not raw:
        print("[SKIP] GSC 未配置服务账号（LOOTMATH_GSC_SA_JSON），跳过")
        return {"status": "not_configured"}
    try:
        sa = json.loads(raw) if raw.lstrip().startswith("{") else json.loads(open(raw, encoding="utf-8").read())
        tok = _gsc_token(sa)
        site = load_json(CFG_DIR / "site.json", {})
        prop = (site.get("gsc_property") or (site_base() + "/")).strip()
        api = f"https://www.googleapis.com/webmasters/v3/sites/{urllib.parse.quote(prop, safe='')}/searchAnalytics/query"
        end = (now_cn() - timedelta(days=2)).date()
        start = end - timedelta(days=27)
        hdr = {"Authorization": f"Bearer {tok}"}
        base = {"startDate": str(start), "endDate": str(end)}
        rows = http_json(api, {**base, "dimensions": ["page", "query"], "rowLimit": 5000}, hdr).get("rows", [])
        daily = http_json(api, {**base, "dimensions": ["date"], "rowLimit": 100}, hdr).get("rows", [])
        out = {
            "status": "ok", "pulled_at": now_cn().isoformat(timespec="seconds"), "range": [str(start), str(end)],
            "rows": [{"page": r["keys"][0], "query": r["keys"][1], "clicks": r["clicks"], "impressions": r["impressions"], "ctr": r["ctr"], "position": r["position"]} for r in rows],
            "daily": [{"date": r["keys"][0], "clicks": r["clicks"], "impressions": r["impressions"]} for r in daily],
        }
        print(f"[OK] GSC：{len(out['rows'])} 条 page×query，{sum(d['clicks'] for d in out['daily']):.0f} 次点击 / 28 天")
        return out
    except Exception as e:  # noqa: BLE001
        print(f"[WARN] GSC 拉取失败：{e}")
        return {"status": f"error: {e}"}


CF_QUERY = """query($a:string!,$s:string!,$d0:Date!,$d1:Date!){viewer{accounts(filter:{accountTag:$a}){
 daily: rumPageloadEventsAdaptiveGroups(limit:100,filter:{siteTag:$s,date_geq:$d0,date_leq:$d1},orderBy:[date_ASC]){count sum{visits} dimensions{date}}
 pages: rumPageloadEventsAdaptiveGroups(limit:30,filter:{siteTag:$s,date_geq:$d0,date_leq:$d1},orderBy:[count_DESC]){count sum{visits} dimensions{requestPath}}
 refs: rumPageloadEventsAdaptiveGroups(limit:15,filter:{siteTag:$s,date_geq:$d0,date_leq:$d1},orderBy:[count_DESC]){count dimensions{refererHost}}
 countries: rumPageloadEventsAdaptiveGroups(limit:10,filter:{siteTag:$s,date_geq:$d0,date_leq:$d1},orderBy:[count_DESC]){count dimensions{countryName}}
}}}"""


def pull_cf() -> dict:
    tok, acct = secret("cf_api_token"), secret("cf_account_tag")
    site_tag = secret("cf_site_tag") or (load_json(CFG_DIR / "site.json", {}).get("cloudflare_beacon_token") or "")
    if not (tok and acct and site_tag):
        print("[SKIP] Cloudflare 统计 API 未配置（LOOTMATH_CF_API_TOKEN / LOOTMATH_CF_ACCOUNT_TAG），跳过")
        return {"status": "not_configured"}
    try:
        d1 = now_cn().date()
        d0 = d1 - timedelta(days=27)
        res = http_json("https://api.cloudflare.com/client/v4/graphql",
                        {"query": CF_QUERY, "variables": {"a": acct, "s": site_tag, "d0": str(d0), "d1": str(d1)}},
                        {"Authorization": f"Bearer {tok}"})
        if res.get("errors"):
            raise RuntimeError(res["errors"][0].get("message"))
        a = res["data"]["viewer"]["accounts"][0]
        out = {
            "status": "ok", "pulled_at": now_cn().isoformat(timespec="seconds"), "range": [str(d0), str(d1)],
            "daily": [{"date": r["dimensions"]["date"], "pageviews": r["count"], "visits": r["sum"]["visits"]} for r in a["daily"]],
            "pages": [{"path": r["dimensions"]["requestPath"], "pageviews": r["count"], "visits": r["sum"]["visits"]} for r in a["pages"]],
            "referrers": [{"host": r["dimensions"]["refererHost"] or "(direct)", "pageviews": r["count"]} for r in a["refs"]],
            "countries": [{"country": r["dimensions"]["countryName"], "pageviews": r["count"]} for r in a["countries"]],
        }
        print(f"[OK] Cloudflare：28 天 {sum(d['pageviews'] for d in out['daily'])} PV")
        return out
    except Exception as e:  # noqa: BLE001
        print(f"[WARN] Cloudflare 拉取失败：{e}")
        return {"status": f"error: {e}"}


def cmd_pull() -> None:
    gsc, cf = pull_gsc(), pull_cf()
    if gsc.get("status") == "ok" or not GSC_PATH.exists():
        save_json(GSC_PATH, gsc)
    if cf.get("status") == "ok" or not CF_PATH.exists():
        save_json(CF_PATH, cf)
    hist = load_json(HISTORY_PATH, {"weeks": []})
    snap = {
        "date": today_cn(),
        "gsc_clicks_28d": sum(d["clicks"] for d in gsc.get("daily", [])) if gsc.get("status") == "ok" else None,
        "gsc_impr_28d": sum(d["impressions"] for d in gsc.get("daily", [])) if gsc.get("status") == "ok" else None,
        "cf_pv_28d": sum(d["pageviews"] for d in cf.get("daily", [])) if cf.get("status") == "ok" else None,
        "cf_pv_7d": sum(d["pageviews"] for d in cf.get("daily", [])[-7:]) if cf.get("status") == "ok" else None,
    }
    hist["weeks"] = [w for w in hist["weeks"] if w["date"] != snap["date"]] + [snap]
    hist["weeks"] = hist["weeks"][-104:]
    save_json(HISTORY_PATH, hist)


# ----------------------------- plan -----------------------------
def _page_target(url: str) -> tuple[str, str]:
    path = urllib.parse.urlparse(url).path.rstrip("/").split("/")
    kind, slug = (path[-2], path[-1]) if len(path) >= 2 else ("", "")
    hint = {
        "calc": f"site_src/calculators/{slug}.html + CALC_META['{slug}'] in scripts/build_site.py",
        "guides": f"data/guides.json (slug={slug})",
        "games": f"data/games.json (slug={slug})",
        "codes": f"data/codes.json (slug={slug})",
    }.get(kind, "docs homepage (scripts/build_site.py home section)")
    return f"{kind}/{slug}" if kind else "home", hint


def cmd_plan() -> None:
    gsc = load_json(GSC_PATH, {}) or {}
    q = load_json(QUEUE_PATH, {"items": [], "frozen_games": []})
    today = datetime.strptime(today_cn(), "%Y-%m-%d")
    recent = {it["page"] for it in q.get("items", [])
              if it.get("status") == "queued" or (today - datetime.strptime(it.get("created", "2000-01-01"), "%Y-%m-%d")).days < COOLDOWN_DAYS}
    new_items: list[dict] = []

    if gsc.get("status") == "ok":
        by_page: dict[str, dict] = {}
        for r in gsc["rows"]:
            p = by_page.setdefault(r["page"], {"impr": 0, "clicks": 0, "pos_w": 0.0, "queries": []})
            p["impr"] += r["impressions"]; p["clicks"] += r["clicks"]; p["pos_w"] += r["position"] * r["impressions"]
            p["queries"].append(r)
        # deepen: striking-distance queries
        strikes = sorted((r for r in gsc["rows"] if STRIKE_POS[0] <= r["position"] <= STRIKE_POS[1] and r["impressions"] >= STRIKE_MIN_IMPR),
                         key=lambda r: r["impressions"], reverse=True)
        for r in strikes:
            page, hint = _page_target(r["page"])
            if page in recent:
                continue
            qs = [x["query"] for x in sorted(by_page[r["page"]]["queries"], key=lambda x: x["impressions"], reverse=True)
                  if STRIKE_POS[0] <= x["position"] <= 30][:5]
            new_items.append({"id": f"pl-{today_cn()}-{len(new_items)+1}", "kind": "deepen", "page": page, "url": r["page"], "edit_target": hint,
                              "queries": qs, "impressions": r["impressions"], "position": round(r["position"], 1),
                              "title": f"Deepen {page} to fully answer: {', '.join(qs[:3])}", "status": "queued", "created": today_cn()})
            recent.add(page)
        # retitle: high impressions, low CTR, already on page 1
        for url, p in sorted(by_page.items(), key=lambda kv: kv[1]["impr"], reverse=True):
            page, hint = _page_target(url)
            pos = p["pos_w"] / max(p["impr"], 1)
            ctr = p["clicks"] / max(p["impr"], 1)
            if page in recent or p["impr"] < RETITLE_MIN_IMPR or ctr > RETITLE_MAX_CTR or pos > RETITLE_MAX_POS:
                continue
            top_q = [x["query"] for x in sorted(p["queries"], key=lambda x: x["impressions"], reverse=True)][:5]
            new_items.append({"id": f"pl-{today_cn()}-{len(new_items)+1}", "kind": "retitle", "page": page, "url": url, "edit_target": hint,
                              "queries": top_q, "impressions": p["impr"], "position": round(pos, 1), "ctr": round(ctr, 4),
                              "title": f"Rewrite <title>/meta description of {page} to match intent: {', '.join(top_q[:3])}", "status": "queued", "created": today_cn()})
            recent.add(page)
        # freeze: games with zero impressions after FREEZE_AFTER_DAYS
        start = load_json(DATA_DIR / "ledger.json", {}).get("start_date", today_cn())
        if (today - datetime.strptime(start, "%Y-%m-%d")).days >= FREEZE_AFTER_DAYS:
            seen = " ".join(by_page.keys())
            games = load_json(DATA_DIR / "games.json", [])
            q["frozen_games"] = sorted(g["slug"] for g in games if f"/{g['slug']}" not in seen and f"/{g['calc_slug']}/" not in seen)

    # 优先级：deepen（按曝光）> retitle；单次最多新增 5 项，避免队列膨胀
    q["items"] = [it for it in q.get("items", []) if it.get("status") == "queued" or
                  (today - datetime.strptime(it.get("created", "2000-01-01"), "%Y-%m-%d")).days < 90] + new_items[:5]
    q["generated_at"] = now_cn().isoformat(timespec="seconds")
    q["rules"] = "Daily agent consumes the first queued item here BEFORE automation/roadmap.json. Mark status 'shipped' when done."
    save_json(QUEUE_PATH, q)
    print(f"[OK] 智能选题：新增 {len(new_items[:5])} 项（队列待办 {sum(1 for i in q['items'] if i['status']=='queued')}），冻结游戏 {len(q.get('frozen_games', []))} 款")


# ----------------------------- report -----------------------------
def _readiness(cf: dict, gsc: dict) -> list[tuple[str, str]]:
    site = load_json(CFG_DIR / "site.json", {})
    mon = load_json(CFG_DIR / "monetization.json", {})
    manifest = load_json(DATA_DIR / "build_manifest.json", {})
    start = load_json(DATA_DIR / "ledger.json", {}).get("start_date", today_cn())
    days = (datetime.strptime(today_cn(), "%Y-%m-%d") - datetime.strptime(start, "%Y-%m-%d")).days
    pv7 = sum(d["pageviews"] for d in cf.get("daily", [])[-7:]) if cf.get("status") == "ok" else 0
    clicks = sum(d["clicks"] for d in gsc.get("daily", [])) if gsc.get("status") == "ok" else 0
    has_domain = bool((site.get("custom_domain") or "").strip())
    has_ads = bool((mon.get("adsense_client") or "").strip())
    has_aff = any((v or {}).get("url") for v in (mon.get("affiliates") or {}).values()) or bool((mon.get("affiliate_url") or "").strip())
    rows = [
        ("流量统计 Cloudflare", "✅ 已接入" if site.get("cloudflare_beacon_token") else "❌ 未接入"),
        ("数据自动拉取 API", "✅ 已接入" if cf.get("status") == "ok" and gsc.get("status") == "ok" else "⚠️ 未全部接入（见下方一次性操作）"),
        ("独立 .com 域名", "✅ " + site["custom_domain"] if has_domain else ("🔔 建议现在购买（已上线 ≥21 天或已有点击）" if days >= 21 or clicks >= 30 else f"⏳ 第 {days} 天，第 21 天提醒")),
        ("可索引页面 ≥ 30", f"✅ {manifest.get('indexable_urls', 0)} 页" if manifest.get("indexable_urls", 0) >= 30 else f"⏳ {manifest.get('indexable_urls', 0)} 页"),
        ("Google AdSense", "✅ 已挂载" if has_ads else ("🔔 可以申请了" if has_domain and manifest.get("indexable_urls", 0) >= 30 else "⏳ 需先绑定独立域名")),
        ("游戏联盟链接（Steam 页）", "✅ 已挂载" if has_aff else ("🔔 建议申请 Fanatical / Green Man Gaming 联盟" if pv7 >= 200 or days >= 14 else "⏳ 第 14 天提醒")),
    ]
    return rows


def cmd_report() -> None:
    gsc = load_json(GSC_PATH, {}) or {}
    cf = load_json(CF_PATH, {}) or {}
    q = load_json(QUEUE_PATH, {"items": []})
    runs = load_json(DATA_DIR / "run_log.json", {}).get("runs", [])
    health = load_json(DATA_DIR / "health_log.json", [])
    ledger = load_json(DATA_DIR / "ledger.json", {})
    hist = load_json(HISTORY_PATH, {"weeks": []})["weeks"]
    week_ago = (datetime.strptime(today_cn(), "%Y-%m-%d") - timedelta(days=7)).strftime("%Y-%m-%d")
    L: list[str] = [f"# LootMath 周报 · {today_cn()}", "", "> 由 `growth_loop.py report` 自动生成。你只需要看这一页。", ""]

    # 1. KPI
    L += ["## 1. 核心数据", "", "| 指标 | 本期 | 上期 | 变化 |", "| :--- | ---: | ---: | ---: |"]
    cur, prev = (hist[-1] if hist else {}), (hist[-2] if len(hist) >= 2 else {})
    for k, label in (("cf_pv_7d", "近 7 天浏览量 PV"), ("cf_pv_28d", "近 28 天浏览量 PV"), ("gsc_impr_28d", "Google 曝光（28 天）"), ("gsc_clicks_28d", "Google 点击（28 天）")):
        a, b = cur.get(k), prev.get(k)
        delta = f"{(a - b) / b * 100:+.0f}%" if isinstance(a, (int, float)) and isinstance(b, (int, float)) and b else "—"
        L.append(f"| {label} | {a if a is not None else '未接入'} | {b if b is not None else '—'} | {delta} |")
    income = sum(float(o.get("net_amount", 0)) for o in ledger.get("orders", []))
    L += [f"| 累计收入 | ¥{income:.2f} | — | — |", ""]

    # 2. 页面/查询
    if cf.get("status") == "ok":
        L += ["## 2. 访问最多的页面（Cloudflare，28 天）", "", "| 页面 | PV |", "| :--- | ---: |"]
        L += [f"| `{p['path']}` | {p['pageviews']} |" for p in cf["pages"][:10]]
        L += ["", "**来源**：" + "，".join(f"{r['host']} {r['pageviews']}" for r in cf["referrers"][:6]), ""]
    if gsc.get("status") == "ok":
        top = sorted(gsc["rows"], key=lambda r: r["impressions"], reverse=True)[:12]
        L += ["## 3. Google 搜索词 Top 12", "", "| 搜索词 | 曝光 | 点击 | 排名 |", "| :--- | ---: | ---: | ---: |"]
        L += [f"| {r['query']} | {r['impressions']} | {r['clicks']} | {r['position']:.1f} |" for r in top]
        L.append("")

    # 3. 自动化执行
    wk_runs = [r for r in runs if r.get("date", "") > week_ago]
    alerts = [h for h in health if h.get("time", "")[:10] > week_ago and h.get("alerts")]
    queued = [i for i in q.get("items", []) if i.get("status") == "queued"]
    L += ["## 4. 本周自动化执行", "",
          f"- AI 每日任务：{sum(1 for r in wk_runs if r.get('status') == 'ok')}/7 天成功" + ("" if wk_runs else "（本周无记录：请确认电脑在 09:00 开机且定时任务已开启）"),
          *[f"  - {r['date']} `{r['kind']}` {r['item']}" for r in wk_runs],
          f"- 健康巡检告警：{len(alerts)} 次" + "".join(f"\n  - {h['time']}：{'；'.join(h['alerts'])}" for h in alerts[-5:]),
          f"- 数据驱动待办：{len(queued)} 项" + "".join(f"\n  - `{i['kind']}` {i['page']}（曝光 {i.get('impressions')}，排名 {i.get('position')}）" for i in queued[:5]),
          f"- 冻结游戏：{', '.join(q.get('frozen_games', [])) or '无'}", ""]

    # 4. 变现就绪
    L += ["## 5. 变现就绪度", "", "| 项目 | 状态 |", "| :--- | :--- |"] + [f"| {a} | {b} |" for a, b in _readiness(cf, gsc)] + [""]
    todo = [a for a, b in _readiness(cf, gsc) if b.startswith("🔔") or b.startswith("⚠️")]
    L += ["## 6. 你本周唯一需要做的事", ""]
    L += ([f"- {t}（操作说明见 `AUTOMATION.md`）" for t in todo] or ["- 无。系统正常自动运转，下周一再看这份报告即可。"]) + [""]

    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    out = REPORTS_DIR / f"weekly-{today_cn()}.md"
    out.write_text("\n".join(L), encoding="utf-8")
    (REPORTS_DIR / "LATEST.md").write_text("\n".join(L), encoding="utf-8")
    print(f"[OK] 周报已生成：{out.relative_to(REPORTS_DIR.parent)}")


def main() -> None:
    ap = argparse.ArgumentParser(description="LootMath 数据复盘与智能选题")
    ap.add_argument("cmd", choices=["pull", "plan", "report", "all"])
    a = ap.parse_args()
    if a.cmd in ("pull", "all"):
        cmd_pull()
    if a.cmd in ("plan", "all"):
        cmd_plan()
    if a.cmd in ("report", "all"):
        cmd_report()


if __name__ == "__main__":
    main()
