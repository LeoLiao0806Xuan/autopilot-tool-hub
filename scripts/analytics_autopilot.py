"""LootMath v6.0 — GSC + GA4 Closed-Loop Autopilot & 45d/90d Page Lifecycle Engine.

Capabilities:
  1. When `GSC_SERVICE_ACCOUNT_JSON` secret is configured in GitHub Actions:
     - Queries Google Search Console API (last 28 days) for page impressions,
       clicks, CTR, and striking-distance queries (average position 8.0 - 20.5).
     - Automatically fast-tracks striking-distance topics to automation/roadmap.json.
     - Automatically updates data/traffic_rank.json (`mode: "ctr"`) combining GSC
       clicks + optional GA4 `affiliate_click` events (`GA4_PROPERTY_ID`) so top
       earners move to the front of the homepage.
     - Runs the 2-stage zero-404 SEO quality lifecycle:
         * >= 45 days old + impressions >= 15 + 0 clicks -> 1x SEO Title/Meta Rescue
         * >= 90 days old + 0 impressions + 0 clicks (non-flagship) -> Soft `noindex`
           (stays live at HTTP 200, removed from sitemap.xml, auto-revived on patch).
  2. When `GSC_SERVICE_ACCOUNT_JSON` is not yet configured:
     - Safely maintains `data/page_lifecycle.json` and exits 0 without failing CI.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import re
import urllib.request

HUB_DIR = Path(__file__).resolve().parent.parent
CFG_DIR = HUB_DIR / "config"
DATA_DIR = HUB_DIR / "data"
ROADMAP_PATH = HUB_DIR / "automation" / "roadmap.json"
LIFECYCLE_PATH = DATA_DIR / "page_lifecycle.json"
RANK_PATH = DATA_DIR / "traffic_rank.json"
MANIFEST_PATH = DATA_DIR / "build_manifest.json"
CST = timezone(timedelta(hours=8))

# Core high-ticket clusters are protected from 90-day auto-noindex
PROTECTED_SLUGS = ("server-ram-calc", "palworld", "abiotic-factor", "v-rising", "valheim", "enshrouded", "core-keeper")


def get_google_access_token(sa_json_str: str, scopes: list[str]) -> str | None:
    try:
        from google.oauth2 import service_account
        import google.auth.transport.requests

        info = json.loads(sa_json_str)
        creds = service_account.Credentials.from_service_account_info(info, scopes=scopes)
        creds.refresh(google.auth.transport.requests.Request())
        return creds.token
    except Exception as e:
        print(f"[WARN] Google service account auth unavailable ({e})")
        return None


def query_gsc_pages_and_queries(token: str, site_url: str) -> tuple[list[dict], list[dict]]:
    end_d = (datetime.now(CST) - timedelta(days=2)).strftime("%Y-%m-%d")
    start_d = (datetime.now(CST) - timedelta(days=30)).strftime("%Y-%m-%d")
    enc_site = urllib.parse.quote(site_url.rstrip("/") + "/", safe="")
    endpoint = f"https://www.googleapis.com/webmasters/v3/sites/{enc_site}/searchAnalytics/query"

    def post(dims: list[str], limit: int = 250) -> list[dict]:
        req = urllib.request.Request(
            endpoint,
            data=json.dumps({"startDate": start_d, "endDate": end_d, "dimensions": dims, "rowLimit": limit}).encode("utf-8"),
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=20) as resp:
            return json.loads(resp.read().decode("utf-8")).get("rows") or []

    return post(["page"], 400), post(["query", "page"], 250)


def query_ga4_affiliate_clicks(token: str, prop_id: str) -> dict[str, float]:
    endpoint = f"https://analyticsdata.googleapis.com/v1beta/properties/{prop_id}:runReport"
    payload = {
        "dateRanges": [{"startDate": "28daysAgo", "endDate": "today"}],
        "dimensions": [{"name": "pagePath"}, {"name": "eventName"}],
        "metrics": [{"name": "eventCount"}],
    }
    req = urllib.request.Request(
        endpoint,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
        method="POST",
    )
    scores: dict[str, float] = {}
    with urllib.request.urlopen(req, timeout=20) as resp:
        rows = json.loads(resp.read().decode("utf-8")).get("rows") or []
    for r in rows:
        path = r["dimensionValues"][0]["value"]
        ev = r["dimensionValues"][1]["value"]
        cnt = float(r["metricValues"][0]["value"] or 0)
        m = re.search(r"/calc/([^/]+)/", path)
        if not m:
            continue
        slug = m.group(1)
        weight = 15.0 if ev == "affiliate_click" else (4.0 if ev in ("copy_discord_summary", "copy_embed_widget") else 0.5)
        scores[slug] = scores.get(slug, 0.0) + cnt * weight
    return scores


def main() -> None:
    import urllib.parse  # ensure available inside module namespace

    sa_raw = os.environ.get("GSC_SERVICE_ACCOUNT_JSON", "").strip()
    ga4_prop = os.environ.get("GA4_PROPERTY_ID", "").strip()
    site = json.loads((CFG_DIR / "site.json").read_text(encoding="utf-8"))
    base_url = (f"https://{site['custom_domain'].strip()}" if (site.get("custom_domain") or "").strip() else site["base_url"]).rstrip("/")

    if not sa_raw:
        print("[INFO] GSC_SERVICE_ACCOUNT_JSON secret not set yet — analytics autopilot running in passive standby.")
        return

    token = get_google_access_token(
        sa_raw,
        ["https://www.googleapis.com/auth/webmasters.readonly", "https://www.googleapis.com/auth/analytics.readonly"],
    )
    if not token:
        return

    try:
        page_rows, query_rows = query_gsc_pages_and_queries(token, base_url)
    except Exception as e:
        print(f"[WARN] GSC query skipped ({e})")
        return

    ga4_scores: dict[str, float] = {}
    if ga4_prop:
        try:
            ga4_scores = query_ga4_affiliate_clicks(token, ga4_prop)
        except Exception as e:
            print(f"[WARN] GA4 report optional skip ({e})")

    # 1. Update traffic_rank.json when real clicks/events accumulate
    ctr_scores: dict[str, float] = dict(ga4_scores)
    page_metrics: dict[str, dict] = {}
    for r in page_rows:
        u = r["keys"][0]
        clicks = float(r.get("clicks") or 0)
        imps = float(r.get("impressions") or 0)
        pos = float(r.get("position") or 99)
        page_metrics[u] = {"clicks": clicks, "impressions": imps, "position": pos}
        m = re.search(r"/calc/([^/]+)/", u)
        if m:
            s = m.group(1)
            ctr_scores[s] = round(ctr_scores.get(s, 0.0) + clicks * 5.0 + imps * 0.05, 2)

    if any(v > 0 for v in ctr_scores.values()):
        RANK_PATH.write_text(
            json.dumps({"mode": "ctr", "updated_at": datetime.now(CST).strftime("%Y-%m-%d"), "ctr_scores": ctr_scores}, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        print(f"[OK] Updated data/traffic_rank.json to mode='ctr' across {len(ctr_scores)} calculators.")

    # 2. Fast-track GSC striking-distance queries (rank 8 - 20) into roadmap.json
    rm_data = json.loads(ROADMAP_PATH.read_text(encoding="utf-8"))
    roadmap = rm_data.get("roadmap") or []
    existing_slugs = {x.get("slug", "") for x in roadmap}
    games = json.loads((DATA_DIR / "games.json").read_text(encoding="utf-8"))
    steam_slugs = [g["slug"] for g in games if g.get("platform") == "Steam"]

    fast_tracked = 0
    for r in query_rows:
        q_txt, p_url = r["keys"][0], r["keys"][1]
        imps = float(r.get("impressions") or 0)
        pos = float(r.get("position") or 99)
        if not (8.0 <= pos <= 20.5 and imps >= 12):
            continue
        matched_game = next((gs for gs in steam_slugs if gs in p_url or gs.replace("-", " ") in q_txt.lower()), "")
        if not matched_game:
            continue
        q_slug = re.sub(r"[^a-z0-9]+", "-", f"{matched_game}-{q_txt.lower()}").strip("-")[:52].strip("-")
        if q_slug in existing_slugs:
            continue
        roadmap.insert(0, {
            "id": f"gsc-{datetime.now(CST).strftime('%m%d')}-{fast_tracked+1}",
            "kind": "guide",
            "slug": q_slug,
            "title": f"{q_txt.strip().title()} — Exact Formula & Scenario Breakdown (Steam)",
            "status": "queued",
        })
        existing_slugs.add(q_slug)
        fast_tracked += 1
        if fast_tracked >= 2:
            break
    if fast_tracked:
        rm_data["roadmap"] = roadmap
        ROADMAP_PATH.write_text(json.dumps(rm_data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"[OK] Fast-tracked {fast_tracked} GSC striking-distance topic(s) into roadmap.json.")

    # 3. 45-Day Title Rescue & 90-Day Soft-Noindex Lifecycle
    lc = json.loads(LIFECYCLE_PATH.read_text(encoding="utf-8")) if LIFECYCLE_PATH.exists() else {}
    rescued = lc.get("rescued_urls") or {}
    soft_noidx = set(lc.get("soft_noindex_urls") or [])
    overrides = lc.get("title_overrides") or {}
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8")) if MANIFEST_PATH.exists() else {}
    now_dt = datetime.now(CST).replace(tzinfo=None)

    rescued_cnt, archived_cnt = 0, 0
    for u_entry in manifest.get("urls") or []:
        u = u_entry.get("url") or ""
        if not u or u.endswith("/autopilot-tool-hub/") or any(k in u for k in ("/about/", "/privacy/", "/steam/", "/roblox/", "/formulas/")):
            continue
        try:
            age_days = (now_dt - datetime.strptime(u_entry.get("lastmod") or "2026-12-20", "%Y-%m-%d")).days
        except Exception:
            age_days = 0
        pm = page_metrics.get(u, {"clicks": 0.0, "impressions": 0.0})

        if age_days >= 45 and pm["impressions"] >= 15 and pm["clicks"] == 0 and u not in rescued:
            base_t = u_entry.get("title") or "Calculator"
            overrides[u] = {
                "title": f"{base_t} (Exact Math & Quick Table) | LootMath"[:68],
                "desc": f"Instant client-side formula, worked thresholds, and verified reference table for {base_t}. Zero pop-ups.",
            }
            rescued[u] = now_dt.strftime("%Y-%m-%d")
            rescued_cnt += 1
        elif age_days >= 90 and pm["impressions"] == 0 and pm["clicks"] == 0 and not any(p in u for p in PROTECTED_SLUGS):
            if u not in soft_noidx:
                soft_noidx.add(u)
                archived_cnt += 1

    lc["rescued_urls"] = rescued
    lc["soft_noindex_urls"] = sorted(soft_noidx)
    lc["title_overrides"] = overrides
    LIFECYCLE_PATH.write_text(json.dumps(lc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # 4. v7 Live Indexation Rate Sync -> data/site_health.json
    health_path = DATA_DIR / "site_health.json"
    try:
        sh = json.loads(health_path.read_text(encoding="utf-8")) if health_path.exists() else {}
        indexable_cnt = int(manifest.get("indexable_urls") or len(manifest.get("urls") or []) or 1)
        indexed_cnt = sum(1 for pm in page_metrics.values() if (pm.get("impressions") or 0) > 0)
        unindexed_ratio = round(max(0.0, 1.0 - indexed_cnt / indexable_cnt), 3)
        if unindexed_ratio > 0.50:
            t_mode = "paused_unindexed_over_50pct"
        elif unindexed_ratio >= 0.25:
            t_mode = "conservative_1_per_week"
        else:
            t_mode = "normal_weekend_2_per_week"
        sh.update({
            "updated_at": datetime.now(CST).strftime("%Y-%m-%d"),
            "source": "gsc_api",
            "indexed_pages": indexed_cnt,
            "indexable_pages": indexable_cnt,
            "unindexed_ratio": unindexed_ratio,
            "throttle_mode": t_mode,
        })
        health_path.write_text(json.dumps(sh, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"[OK] Synced site_health.json from GSC: {indexed_cnt}/{indexable_cnt} active ({unindexed_ratio*100:.1f}% unindexed -> {t_mode})")
    except Exception as e:
        print(f"[WARN] Could not sync site_health.json: {e}")

    print(f"[OK] Lifecycle pass complete (45d rescued: {rescued_cnt}, 90d soft-noindex: {archived_cnt})")


if __name__ == "__main__":
    main()
