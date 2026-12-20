"""LootMath — Automated Steam Trend & Blue-Ocean Calculator Opportunity Radar.

Queries official public Steam Store APIs (no API key required), filters out
already-covered games and saturated legacy megahits, scores calculator-friendly
Steam indie/survival/strategy games, and writes ranked candidates to
data/opportunities.json for the daily autopilot.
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
OUT_PATH = DATA_DIR / "opportunities.json"

SATURATED_KEYWORDS = (
    "stardew", "terraria", "minecraft", "satisfactory", "balatro", "factorio",
    "counter-strike", "dota", "pubg", "apex legends", "grand theft auto",
    "elden ring", "cyberpunk", "baldur", "call of duty", "ea sports", "fc 2",
    "nba 2k", "warframe", "destiny", "sims 4", "rust", "ark:", "dayz",
    "world of warcraft", "final fantasy xiv", "path of exile", "diablo",
    "steam deck", "soundtrack", "dlc", "season pass", "upgrade pack",
    "demo", "prologue", "playtest", "dedicated server", "dedicated tool",
)

CALC_FIT_KEYWORDS = {
    "co-op": 24,
    "coop": 22,
    "multiplayer": 20,
    "survival": 20,
    "craft": 18,
    "build": 14,
    "factory": 18,
    "automat": 18,
    "colony": 16,
    "sim": 12,
    "tycoon": 15,
    "farm": 12,
    "breed": 15,
    "sandbox": 14,
    "base": 14,
    "server": 14,
    "dungeon": 12,
    "rpg": 10,
    "tactics": 12,
    "defense": 14,
    "tower": 12,
    "loot": 14,
    "mine": 12,
    "mining": 14,
    "forge": 12,
    "alchemy": 12,
    "management": 14,
}


def slugify(name: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return s[:48] or "game"


def fetch_json(url: str, timeout: int = 12) -> dict:
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "LootMath-OpportunityRadar/1.0 (+https://leoliao0806xuan.github.io/autopilot-tool-hub/)"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", errors="ignore"))


def load_existing_names() -> set[str]:
    names: set[str] = set()
    if GAMES_PATH.exists():
        for g in json.loads(GAMES_PATH.read_text(encoding="utf-8")):
            names.add(g.get("slug", "").lower())
            names.add(g.get("name", "").lower())
    if ROADMAP_PATH.exists():
        rm = json.loads(ROADMAP_PATH.read_text(encoding="utf-8"))
        for item in rm.get("roadmap", []):
            names.add(item.get("slug", "").lower())
            names.add(item.get("title", "").lower())
    return names


def is_already_covered(name: str, slug: str, existing: set[str]) -> bool:
    low = name.lower()
    if slug in existing or low in existing:
        return True
    for ex in existing:
        if len(ex) >= 5 and (ex in low or low in ex):
            return True
    return False


def main() -> None:
    existing = load_existing_names()
    raw_items: dict[int, dict] = {}
    sources_ok: list[str] = []
    errors: list[str] = []

    # 1. Steam Featured Categories (Top Sellers & New Releases)
    try:
        fc = fetch_json("https://store.steampowered.com/api/featuredcategories/?cc=us&l=en")
        sources_ok.append("steam_featuredcategories")
        for bucket, bonus in (("new_releases", 24), ("top_sellers", 16), ("coming_soon", 10)):
            for it in fc.get(bucket, {}).get("items", []):
                appid = int(it.get("id") or 0)
                name = (it.get("name") or "").strip()
                if not appid or not name:
                    continue
                price_cents = int(it.get("final_price") or it.get("original_price") or 0)
                rec = raw_items.setdefault(appid, {
                    "appid": appid,
                    "name": name,
                    "price_usd": round(price_cents / 100.0, 2),
                    "buckets": [],
                    "base_score": 0,
                })
                rec["buckets"].append(bucket)
                rec["base_score"] = max(rec["base_score"], bonus)
    except Exception as e:
        errors.append(f"featuredcategories: {e}")

    # 2. Steam Store Search for high-calculator-fit & co-op server-hosting genres
    search_terms = [
        ("co-op survival crafting", 24),
        ("multiplayer survival", 22),
        ("automation factory", 18),
    ]
    for term, bonus in search_terms:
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
                    "appid": appid,
                    "name": name,
                    "price_usd": round(price_cents / 100.0, 2),
                    "buckets": [],
                    "base_score": 0,
                })
                rec["buckets"].append(f"search:{term}")
                rec["base_score"] = max(rec["base_score"], bonus)
        except Exception as e:
            errors.append(f"search({term}): {e}")

    candidates: list[dict] = []
    for appid, rec in raw_items.items():
        name = rec["name"]
        low = name.lower()
        slug = slugify(name)
        if is_already_covered(name, slug, existing):
            continue
        if any(bad in low for bad in SATURATED_KEYWORDS):
            continue

        score = rec["base_score"]
        reasons: list[str] = list(dict.fromkeys(rec["buckets"]))

        # Keyword calculator-fit bonus
        for kw, pts in CALC_FIT_KEYWORDS.items():
            if kw in low:
                score += pts
                reasons.append(f"fit:{kw}")

        # Sweet-spot Steam paid indie price band ($5 - $45) — filter out $0 unreleased demos / unmonetizable freeware
        p = rec["price_usd"]
        if p <= 0.0 and "top_sellers" not in rec["buckets"]:
            continue
        if 5.0 <= p <= 45.0:
            score += 14
            reasons.append("indie_paid_band")
        elif p > 45.0:
            score += 6
            reasons.append("premium_title")

        # Multi-source appearances boost confidence
        if len(set(rec["buckets"])) >= 2:
            score += 12
            reasons.append("multi_signal")

        candidates.append({
            "appid": appid,
            "name": name,
            "slug": slug,
            "score": score,
            "price_usd": p,
            "reasons": reasons[:6],
            "steam_url": f"https://store.steampowered.com/app/{appid}/",
            "suggested_calc": f"{slug}-calc",
        })

    candidates.sort(key=lambda x: (-x["score"], x["name"]))
    top_candidates = candidates[:15]

    payload = {
        "fetched_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "sources_ok": sources_ok,
        "errors": errors,
        "total_scanned": len(raw_items),
        "candidates": top_candidates,
    }
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"[OK] Steam Opportunity Radar scanned {len(raw_items)} titles -> {len(top_candidates)} blue-ocean candidates saved to data/opportunities.json")
    for c in top_candidates[:5]:
        print(f"  - [{c['score']}] {c['name']} (${c['price_usd']:.2f}) -> {', '.join(c['reasons'][:3])}")
    if errors:
        print(f"[WARN] Partial fetch warnings: {errors}")


if __name__ == "__main__":
    main()
