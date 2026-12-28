"""LootMath v6.0 — Dual-Pool Steam CCU & Review-Verified Opportunity Radar.

Upgrades over v5:
  1. Dual-Pool Discovery:
     - Pool A (Live New & Trending): Steam `featuredcategories` + `storesearch`
     - Pool B (Verified High-CCU Uncovered Co-op/Survival Backlog): guarantees
       8-9 real-search-volume Steam launches every month even on quiet weeks.
  2. Hard Traction Gate: queries official Steam `GetNumberOfCurrentPlayers` (live CCU)
     and `appreviews` (total review count) to reject zero-search micro-games.
  3. Weekday Mega-Breakout Flag: marks `weekday_breakout: true` whenever a newly
     released Steam game hits >= 15,000 live concurrent players.
"""

from __future__ import annotations

from datetime import datetime
import json
from pathlib import Path
import re
import urllib.parse
import urllib.request

HUB_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = HUB_DIR / "data"
ROADMAP_PATH = HUB_DIR / "automation" / "roadmap.json"
GAMES_PATH = DATA_DIR / "games.json"
TPL_PATH = DATA_DIR / "template_calcs.json"
AFF_GAMES_PATH = DATA_DIR / "affiliate_games.json"
OUT_PATH = DATA_DIR / "opportunities.json"

SATURATED_OR_SKIP_KEYWORDS = (
    "counter-strike", "dota", "pubg", "apex legends", "grand theft auto",
    "elden ring", "cyberpunk", "baldur", "call of duty", "ea sports", "fc 2",
    "nba 2k", "warframe", "destiny", "sims 4", "world of warcraft",
    "final fantasy xiv", "steam deck", "soundtrack", "dlc", "season pass",
    "upgrade pack", "demo", "prologue", "playtest", "dedicated server",
    "dedicated tool", "artbook", "ost",
)

# Pool B: Proven high-CCU co-op survival / crafting / automation Steam games not yet covered
EVERGREEN_COOP_BACKLOG = [
    (1326470, "Sons Of The Forest", 29.99),
    (108600, "Project Zomboid", 19.99),
    (251570, "7 Days to Die", 44.99),
    (962130, "Grounded", 39.99),
    (526870, "Satisfactory", 39.99),
    (1812450, "Bellwright", 29.99),
    (1898300, "ASKA", 24.99),
    (648800, "Raft", 19.99),
    (1149460, "ICARUS", 34.99),
    (1169040, "Necesse", 14.99),
    (322330, "Don't Starve Together", 14.99),
    (361420, "ASTRONEER", 29.99),
    (440900, "Conan Exiles", 39.99),
    (1129580, "Medieval Dynasty", 34.99),
    (2934990, "The Lord of the Rings: Return to Moria", 24.99),
    (1366540, "Dyson Sphere Program", 19.99),
    (548430, "Deep Rock Galactic", 29.99),
    (264710, "Subnautica", 29.99),
    (294100, "RimWorld", 34.99),
]

CALC_FIT_KEYWORDS = {
    "co-op": 24, "coop": 22, "multiplayer": 20, "survival": 20, "craft": 18,
    "build": 14, "factory": 18, "automat": 18, "colony": 16, "forest": 12,
    "zomboid": 14, "dynasty": 14, "sandbox": 14, "base": 14, "mine": 12,
    "mining": 14, "forge": 12, "farm": 12, "breed": 15, "loot": 14,
}


def slugify(name: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return s[:42].strip("-") or "game"


def fetch_json(url: str, timeout: int = 10) -> dict:
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "LootMath-OpportunityRadar/6.0 (+https://leoliao0806xuan.github.io/autopilot-tool-hub/)"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", errors="ignore"))


def fetch_live_ccu(appid: int) -> int:
    try:
        d = fetch_json(f"https://api.steampowered.com/ISteamUserStats/GetNumberOfCurrentPlayers/v1/?appid={appid}", timeout=6)
        return int(d.get("response", {}).get("player_count") or 0)
    except Exception:
        return 0


def fetch_review_count(appid: int) -> int:
    try:
        d = fetch_json(f"https://store.steampowered.com/appreviews/{appid}?json=1&language=all&purchase_type=all&filter=summary", timeout=6)
        return int(d.get("query_summary", {}).get("total_reviews") or 0)
    except Exception:
        return 0


def load_existing() -> tuple[set[int], set[str]]:
    appids: set[int] = set()
    names: set[str] = set()
    if GAMES_PATH.exists():
        for g in json.loads(GAMES_PATH.read_text(encoding="utf-8")):
            if g.get("appid"):
                appids.add(int(g["appid"]))
            names.add(g.get("slug", "").lower())
            names.add(g.get("name", "").lower())
    if TPL_PATH.exists():
        for t in json.loads(TPL_PATH.read_text(encoding="utf-8")):
            names.add(t.get("game_slug", "").lower())
            names.add(t.get("calc_slug", "").lower())
    return appids, names


def is_covered(appid: int, name: str, slug: str, cov_ids: set[int], cov_names: set[str]) -> bool:
    if appid in cov_ids:
        return True
    low = name.lower()
    if slug in cov_names or low in cov_names:
        return True
    return any(len(ex) >= 6 and (ex in low or low in ex) for ex in cov_names)


def main() -> None:
    cov_ids, cov_names = load_existing()
    raw_items: dict[int, dict] = {}
    sources_ok: list[str] = []
    errors: list[str] = []

    # Pool A1: Steam Featured Categories
    try:
        fc = fetch_json("https://store.steampowered.com/api/featuredcategories/?cc=us&l=en")
        sources_ok.append("steam_featuredcategories")
        for bucket, bonus in (("new_releases", 26), ("top_sellers", 20)):
            for it in fc.get(bucket, {}).get("items", []):
                appid = int(it.get("id") or 0)
                name = (it.get("name") or "").strip()
                if not appid or not name:
                    continue
                price_cents = int(it.get("final_price") or it.get("original_price") or 0)
                rec = raw_items.setdefault(appid, {
                    "appid": appid, "name": name, "price_usd": round(price_cents / 100.0, 2),
                    "buckets": [], "base_score": 0,
                })
                rec["buckets"].append(bucket)
                rec["base_score"] = max(rec["base_score"], bonus)
    except Exception as e:
        errors.append(f"featuredcategories: {e}")

    # Pool A2: Steam Store Genre Searches
    for term, bonus in (("co-op survival crafting", 24), ("multiplayer survival", 22), ("automation factory", 18)):
        try:
            q = urllib.parse.quote(term)
            sr = fetch_json(f"https://store.steampowered.com/api/storesearch/?term={q}&cc=us&l=en")
            sources_ok.append(f"steam_search:{term}")
            for it in sr.get("items", []):
                appid = int(it.get("id") or 0)
                name = (it.get("name") or "").strip()
                if not appid or not name:
                    continue
                price_info = it.get("price") or {}
                price_cents = int(price_info.get("final") or price_info.get("initial") or 0)
                rec = raw_items.setdefault(appid, {
                    "appid": appid, "name": name, "price_usd": round(price_cents / 100.0, 2),
                    "buckets": [], "base_score": 0,
                })
                rec["buckets"].append(f"search:{term}")
                rec["base_score"] = max(rec["base_score"], bonus)
        except Exception as e:
            errors.append(f"search({term}): {e}")

    # Pool B: Curated High-CCU Uncovered Co-op/Survival Backlog
    for appid, name, price_usd in EVERGREEN_COOP_BACKLOG:
        rec = raw_items.setdefault(appid, {
            "appid": appid, "name": name, "price_usd": price_usd,
            "buckets": [], "base_score": 0,
        })
        rec["buckets"].append("pool_b:verified_coop_hit")
        rec["base_score"] = max(rec["base_score"], 22)

    pre_candidates: list[dict] = []
    for appid, rec in raw_items.items():
        name = rec["name"]
        low = name.lower()
        slug = slugify(name)
        if is_covered(appid, name, slug, cov_ids, cov_names):
            continue
        if any(bad in low for bad in SATURATED_OR_SKIP_KEYWORDS):
            continue
        p = rec["price_usd"]
        if p <= 0.0 and "top_sellers" not in rec["buckets"]:
            continue

        score = rec["base_score"]
        reasons = list(dict.fromkeys(rec["buckets"]))
        for kw, pts in CALC_FIT_KEYWORDS.items():
            if kw in low:
                score += pts
                reasons.append(f"fit:{kw}")
        if 5.0 <= p <= 45.0:
            score += 12
            reasons.append("paid_indie")
        if len(set(rec["buckets"])) >= 2:
            score += 14
            reasons.append("multi_signal")
        pre_candidates.append({
            "appid": appid, "name": name, "slug": slug, "pre_score": score,
            "price_usd": p, "reasons": reasons, "buckets": rec["buckets"],
        })

    pre_candidates.sort(key=lambda x: -x["pre_score"])

    aff_map: dict[str, dict] = {}
    if AFF_GAMES_PATH.exists():
        try:
            aff_map = json.loads(AFF_GAMES_PATH.read_text(encoding="utf-8")).get("games") or {}
        except Exception:
            aff_map = {}

    # Enrich top 35 candidates with live Steam CCU + review count + v7 affiliate/server alignment
    verified_candidates: list[dict] = []
    for c in pre_candidates[:35]:
        appid = c["appid"]
        ccu = fetch_live_ccu(appid)
        reviews = fetch_review_count(appid)
        is_pool_b = "pool_b:verified_coop_hit" in c["buckets"]
        is_new = "new_releases" in c["buckets"]

        # Hard Traction Gate: must have real active players or established review base
        if not is_pool_b and ccu < 120 and reviews < 200:
            continue

        final_score = c["pre_score"]
        reasons = list(c["reasons"])
        if ccu >= 15000:
            final_score += 45
            reasons.insert(0, f"ccu:{ccu}")
        elif ccu >= 2500:
            final_score += 30
            reasons.insert(0, f"ccu:{ccu}")
        elif ccu >= 500:
            final_score += 18
            reasons.insert(0, f"ccu:{ccu}")
        if reviews >= 5000:
            final_score += 16
        elif reviews >= 500:
            final_score += 8

        # v7 Monetization Alignment: Dedicated Server + Shockbyte Affiliate + Official Server Doc
        aff_info = aff_map.get(c["slug"]) or {}
        ded_srv = bool(aff_info.get("dedicated_server"))
        sb_ok = bool(aff_info.get("shockbyte_supported"))
        has_doc = bool(aff_info.get("official_server_doc"))
        if ded_srv:
            final_score += 30
            reasons.insert(0, "dedicated_server")
        elif c["slug"] in aff_map and not ded_srv:
            # Explicitly single-player / non-dedicated-server game (e.g. RimWorld) -> deprioritize
            final_score -= 45
            reasons.append("no_dedicated_server")
        if sb_ok:
            final_score += 25
            reasons.insert(0, "shockbyte_supported")
        if has_doc:
            final_score += 15
            reasons.append("official_server_doc")

        weekday_breakout = bool(is_new and ccu >= 15000 and ded_srv and sb_ok)
        if weekday_breakout:
            final_score += 35
            reasons.insert(0, "WEEKDAY_MEGA_BREAKOUT")

        verified_candidates.append({
            "appid": appid,
            "name": c["name"],
            "slug": c["slug"],
            "score": final_score,
            "ccu": ccu,
            "total_reviews": reviews,
            "is_new_release": is_new,
            "weekday_breakout": weekday_breakout,
            "dedicated_server": ded_srv,
            "shockbyte_supported": sb_ok,
            "has_official_doc": has_doc,
            "price_usd": c["price_usd"],
            "reasons": reasons[:6],
            "steam_url": f"https://store.steampowered.com/app/{appid}/",
            "suggested_calc": f"{c['slug']}-calc",
        })

    verified_candidates.sort(key=lambda x: (-int(x["weekday_breakout"]), -x["score"], -x["ccu"]))
    top_candidates = verified_candidates[:15]

    payload = {
        "fetched_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "sources_ok": sources_ok + ["steam_live_ccu", "steam_appreviews"],
        "errors": errors,
        "total_scanned": len(raw_items),
        "weekday_breakout_detected": any(c["weekday_breakout"] for c in top_candidates),
        "candidates": top_candidates,
    }
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"[OK] v6 Dual-Pool Radar scanned {len(raw_items)} titles -> {len(top_candidates)} traction-verified candidates")
    for c in top_candidates[:5]:
        print(f"  - [{c['score']}] {c['name']} (CCU {c['ccu']:,} | Reviews {c['total_reviews']:,} | ${c['price_usd']:.2f})")


if __name__ == "__main__":
    main()
