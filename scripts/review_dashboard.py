"""LootMath — Automated Owner Weekly Review & Revenue Readiness Dashboard.

Generates reports/weekly_review.md for a hands-off owner who only reviews metrics,
approves strategic pivots, and upgrades code/monetization.
"""

from __future__ import annotations

from datetime import datetime
import json
from pathlib import Path

HUB_DIR = Path(__file__).resolve().parent.parent
CFG_DIR = HUB_DIR / "config"
DATA_DIR = HUB_DIR / "data"
CALC_DIR = HUB_DIR / "site_src" / "calculators"
ROADMAP_PATH = HUB_DIR / "automation" / "roadmap.json"
REPORT_PATH = HUB_DIR / "reports" / "weekly_review.md"


def load_json(path: Path, default):
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def main() -> None:
    site = load_json(CFG_DIR / "site.json", {})
    mon = load_json(CFG_DIR / "monetization.json", {})
    manifest = load_json(DATA_DIR / "build_manifest.json", {})
    games = load_json(DATA_DIR / "games.json", [])
    codes = load_json(DATA_DIR / "codes.json", [])
    run_log = load_json(DATA_DIR / "run_log.json", {"runs": []})
    promote_log = load_json(DATA_DIR / "promote_log.json", [])
    ledger = load_json(DATA_DIR / "ledger.json", {"orders": [], "withdrawals": []})
    roadmap = load_json(ROADMAP_PATH, {"roadmap": []}).get("roadmap", [])
    opps = load_json(DATA_DIR / "opportunities.json", {"candidates": []})
    site_health = load_json(DATA_DIR / "site_health.json", {})
    guides = load_json(DATA_DIR / "guides.json", [])

    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    total_html = manifest.get("total_urls", 0)
    indexable = manifest.get("indexable_urls", total_html)
    steam_games = [g for g in games if g.get("platform") == "Steam"]
    roblox_games = [g for g in games if g.get("platform") == "Roblox"]
    active_code_pages = sum(1 for c in codes if c.get("active"))
    noindex_code_pages = len(codes) - active_code_pages

    calc_depths = []
    for f in sorted(CALC_DIR.glob("*.html")):
        kb = round(f.stat().st_size / 1024.0, 1)
        calc_depths.append((f.stem, kb))
    shallow_calcs = [f"`{s}` ({kb} KB)" for s, kb in calc_depths if kb < 6.0]

    runs = run_log.get("runs", [])
    last_run = runs[-1] if runs else None
    ai_ok_7d = [r for r in runs[-14:] if r.get("kind") == "cloud_ai" and r.get("status") == "ok"]
    ai_skips = [r for r in runs[-7:] if r.get("kind") == "cloud_ai" and str(r.get("status", "")).startswith("skipped")]
    weak_ok_7d = [r for r in ai_ok_7d if "flash-lite" in str(r.get("item", "")).lower()]
    weak_pct = round(100.0 * len(weak_ok_7d) / len(ai_ok_7d), 1) if ai_ok_7d else 0.0
    rejected_runs = [r for r in runs[-30:] if r.get("status") == "rejected_gate"]
    rej_reasons: dict[str, int] = {}
    for r in rejected_runs:
        reason = str(r.get("note") or r.get("item") or "unknown").split(":")[0].strip()
        rej_reasons[reason] = rej_reasons.get(reason, 0) + 1
    top_rej = sorted(rej_reasons.items(), key=lambda x: -x[1])[:3]
    top_rej_str = ", ".join(f"{k} ({v})" for k, v in top_rej) if top_rej else "暂无拦截"

    # Topic overlap warning (v7)
    by_game_cnt: dict[str, int] = {}
    for gu in guides:
        gs = gu.get("game_slug") or ""
        if gs:
            by_game_cnt[gs] = by_game_cnt.get(gs, 0) + 1
    dense_games = [f"`{k}` ({v} 篇)" for k, v in sorted(by_game_cnt.items(), key=lambda x: -x[1]) if v >= 4]

    # Indexation throttle & GH_PAT expiry reminder (v7)
    throttle_mode = site_health.get("throttle_mode", "conservative_1_per_week")
    unidx_ratio = site_health.get("unindexed_ratio")
    unidx_str = f"{unidx_ratio*100:.1f}% 未收录" if unidx_ratio is not None else "冷启动默认（待配 GSC API）"
    pat_created = site_health.get("gh_pat_created_at", "2026-12-22")
    pat_warn_days = int(site_health.get("gh_pat_expiry_warn_days", 80))
    try:
        pat_age = (datetime.now() - datetime.strptime(pat_created, "%Y-%m-%d")).days
    except Exception:
        pat_age = 0
    pat_status = f"⚠️ 已使用 {pat_age} 天，请尽快轮换 Cloudflare Worker `GH_PAT`！" if pat_age >= pat_warn_days else f"正常（已用 {pat_age} 天 / {pat_warn_days} 天提醒线）"

    queued_items = [x for x in roadmap if x.get("status") == "queued"]
    shipped_items = [x for x in roadmap if x.get("status") == "shipped"]

    last_ping = promote_log[-1] if promote_log else None
    total_net = sum(float(o.get("net_amount", 0)) for o in ledger.get("orders", []))
    withdrawn = sum(float(w.get("amount", 0)) for w in ledger.get("withdrawals", []))
    pending = max(0.0, total_net - withdrawn)

    cf_ok = bool((site.get("cloudflare_beacon_token") or "").strip())
    ga4_id = (site.get("ga4_measurement_id") or "").strip()
    gsc_ok = bool((site.get("gsc_verification") or "").strip())
    domain_ok = bool((site.get("custom_domain") or "").strip())
    cf_backup_url = (site.get("cloudflare_pages_backup_url") or "").strip()
    adsense_ok = bool((mon.get("adsense_client") or "").strip())
    server_aff_ok = bool((mon.get("server_host_affiliate_url") or "").strip())
    launch_str = (site.get("launch_date") or "2026-12-20").strip()
    try:
        days_elapsed = max(1, (datetime.now() - datetime.strptime(launch_str, "%Y-%m-%d")).days + 1)
    except Exception:
        days_elapsed = 1
    maint_mode = bool(site.get("maintenance_mode", False))

    last_run_str = (
        f"`{last_run['date']} {last_run['kind']}/{last_run['item']} ({last_run['status']})`"
        if last_run
        else "尚未触发（等待明早 09:00 首次运行）"
    )
    last_ping_str = (
        f"`{last_ping['time']} · {last_ping['mode']} · {last_ping['indexnow']} ({last_ping['url_count']} URLs)`"
        if last_ping
        else "暂无记录"
    )
    lines = [
        f"# LootMath 自动化副业复盘看板",
        f"",
        f"> 生成时间：`{now}` · 线上站点：`{manifest.get('base_url', site.get('base_url', ''))}/`",
        f"",
        f"## 1. 站点资产与计算器深度",
        f"| 指标 | 数值 | 说明 |",
        f"| :--- | :---: | :--- |",
        f"| 总页面数 / 可索引数 | `{total_html}` / `{indexable}` | 空兑换码页（{noindex_code_pages} 页）已自动 `noindex` |",
        f"| Steam 高单价工具 | `{len(steam_games)}` | 欧美成年玩家，主力变现层 |",
        f"| Roblox 流量工具 | `{len(roblox_games)}` | 搜索引流层（COPPA 友好） |",
        f"| 有效兑换码页 | `{active_code_pages}` / `{len(codes)}` | 全部强制带 `https://` 来源链接 |",
        f"| 待加深计算器（< 6 KB） | `{len(shallow_calcs)}` | {', '.join(shallow_calcs) if shallow_calcs else '全部已达标'} |",
        f"",
        f"## 2. 无人化运行与 v7 质量闸门健康度",
        f"- **每日 09:17 云端自动任务**：已记录 `{len(runs)}` 次（路线图已完成 `{len(shipped_items)}` 项 / 队列剩余 `{len(queued_items)}` 项；近 7 天 AI 实际产出 `{len(ai_ok_7d)}` 篇，跳过 `{len(ai_skips)}` 次）",
        f"- **收录率与扩张节流**：`{unidx_str}` → 当前模式 `{throttle_mode}`（周一至周五更新优先，周六最多 1 款达标新游，周日复核）",
        f"- **弱模型占比（近 7 天）**：`{weak_pct}%`（`{len(weak_ok_7d)}/{len(ai_ok_7d)}` 次落到 `flash-lite`；>50% 自动锁定为仅加深旧页）",
        f"- **闸门拦截统计（近 30 条）**：共拒绝 `{len(rejected_runs)}` 次 · Top 原因：{top_rej_str}",
        f"- **主题密度提醒**：{', '.join(dense_games) if dense_games else '各游戏分布均衡'}（重叠主题将自动合并进旧页）",
        f"- **Cloudflare `GH_PAT` 凭据寿命**：{pat_status}",
        f"- **最近一次自动产出**：{last_run_str}",
        f"- **最近一次 IndexNow 推送**：{last_ping_str}",
        f"",
        f"## 3. 变现与招行收款就绪清单",
        f"| 模块 | 状态 | 下一步触发条件 |",
        f"| :--- | :---: | :--- |",
        f"| Cloudflare Web Analytics | {'✅ 已生效' if cf_ok else '❌ 未配置'} | 全站无 Cookie 隐私流量统计 |",
        f"| Google Analytics 4 (`lootTrack` 归因) | {'✅ 已生效 (' + ga4_id + ', Roblox 已隔离)' if ga4_id else '⏳ 未配置'} | 仅在 Steam 页统计 `affiliate_click` / `copy_discord_summary` |",
        f"| Google Search Console & Bing | {'✅ 已验证' if gsc_ok else '❌ 未配置'} | 观察收录页数与排名 8–20 位的长尾词 |",
        f"| Cloudflare Pages 实时热备镜像 | {'✅ 已就绪 (' + cf_backup_url + ')' if cf_backup_url else '⏳ 待绑定'} | 默认带 `X-Robots-Tag: noindex` 防重，随时可一键切主站 |",
        f"| 独立 `.com` 域名 | {'✅ 已绑定 (' + site.get('custom_domain', '') + ')' if domain_ok else '⏳ 待佣金解锁'} | Shockbyte 首笔提现到 PayPal 后 0 垫资购买绑定 |",
        f"| Google AdSense（电汇招行 `CMBCCNBS`） | {'✅ 已接入' if adsense_ok else '⏳ 待绑定 .com 后申请'} | 绑定 `.com` 后申请，Steam 页自动开启 3 广告位 |",
        f"| 游戏服务器高佣联盟（Shockbyte） | {'✅ 已接入 (aff=11834)' if server_aff_ok else '⏳ 可选接入'} | 首月 70% 佣金（35 天成熟期，满 \$25 提现 PayPal） |",
        f"| 90 天止损观察线（Day `{days_elapsed}` / `90`） | {'🛑 维护模式' if maint_mode else '🟢 深度集群增长中'} | 主攻 Palworld / Abiotic / V Rising 三大集群；第 90 天日均点击 <20 则转零耗能维护 |",
        f"",
        f"- **本地账本**：累计净进账 `¥{total_net:.2f}` · 已提现招行 `¥{withdrawn:.2f}` · 待提现 `¥{pending:.2f}`",
        f"",
        f"## 4. Steam 蓝海自动选题雷达（Top 5）",
    ]

    cands = opps.get("candidates", [])[:5]
    breakouts = [
        c for c in opps.get("candidates", [])
        if c.get("score", 0) >= 65 and "new_releases" in c.get("reasons", [])
    ]
    if breakouts:
        lines.append(f"> 🔥 **新游爆款抢发预警**：检测到 `{breakouts[0]['name']}`（评分 `{breakouts[0]['score']}`，新品榜命中）非常适合抢发专属计算器！")
        lines.append("")
    if cands:
        lines.append(f"上次扫描：`{opps.get('fetched_at', 'unknown')}`（共扫描 {opps.get('total_scanned', 0)} 款 Steam 游戏，自动剔除红海与已覆盖游戏）：")
        lines.append("")
        lines.append("| 评分 | 游戏名 | 价格 | 命中信号 | Steam 链接 |")
        lines.append("| :---: | :--- | :---: | :--- | :--- |")
        for c in cands:
            lines.append(f"| `{c['score']}` | {c['name']} | \${c['price_usd']:.2f} | {', '.join(c.get('reasons', [])[:3])} | [Store]({c['steam_url']}) |")
    else:
        lines.append("- 尚未运行雷达，执行 `python scripts/discover_opportunities.py` 即可拉取最新 Steam 蓝海选题。")

    lines.extend([
        "",
        "## 5. 老板每周 5 分钟复盘动作",
        "1. 打开 **Cloudflare Web Analytics & Bing Webmaster**，先看 Bing 收录页数与展示量（对新站更快且影响 ChatGPT Search）。",
        "2. 打开 **Google Search Console → Performance**，找曝光上升但排名在 8–20 位的关键词。",
        "3. 检查上方弱模型占比与闸门拦截原因；若某 Steam 游戏起量，只需把它调到 `automation/roadmap.json` 第一位。",
    ])

    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"[OK] Generated {REPORT_PATH.relative_to(HUB_DIR)}")
    print(f"  资产: {total_html} 页 ({indexable} 可索引) | Steam {len(steam_games)} / Roblox {len(roblox_games)} | 待加深 {len(shallow_calcs)} 个")
    print(f"  自动化: 已跑 {len(runs)} 次 | 队列剩余 {len(queued_items)} 项 | 蓝海雷达候选 {len(opps.get('candidates', []))} 款")
    print(f"  变现: CF={'ON' if cf_ok else 'OFF'} GSC={'ON' if gsc_ok else 'OFF'} Domain={'ON' if domain_ok else 'OFF'} AdSense={'ON' if adsense_ok else 'OFF'} ServerAff={'ON' if server_aff_ok else 'OFF'}")


if __name__ == "__main__":
    main()
