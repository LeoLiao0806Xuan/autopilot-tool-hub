"""LootMath v6.0 — Official Steam Patch Notes Listener & Auto-Unarchiver.

Polls official Steam Community Announcements (`ISteamNews/GetNewsForApp/v2`)
for every covered Steam game in data/games.json:
  - First sighting of an AppID seeds baseline GIDs into data/patch_state.json
    (preventing historical spam).
  - Subsequent runs detect brand-new major patch/update/balance posts:
      1. Automatically removes any URLs for that game from `soft_noindex_urls`
         in data/page_lifecycle.json ("revive on major patch").
      2. Prepends a top-priority same-day patch breakdown guide task to the
         front of automation/roadmap.json so cloud_ai_worker.py publishes
         within the 48-hour post-patch search spike.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import re
import urllib.request

HUB_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = HUB_DIR / "data"
GAMES_PATH = DATA_DIR / "games.json"
STATE_PATH = DATA_DIR / "patch_state.json"
ROADMAP_PATH = HUB_DIR / "automation" / "roadmap.json"
LIFECYCLE_PATH = DATA_DIR / "page_lifecycle.json"
CST = timezone(timedelta(hours=8))

PATCH_KEYWORDS = ("patch", "update", "hotfix", "balance", "changelog", "release notes", "version", "v0.", "v1.", "v2.")


def fetch_news(appid: int) -> list[dict]:
    url = (
        f"https://api.steampowered.com/ISteamNews/GetNewsForApp/v2/"
        f"?appid={appid}&count=3&maxlength=500&feeds=steam_community_announcements&format=json"
    )
    req = urllib.request.Request(url, headers={"User-Agent": "LootMath-PatchListener/6.0"})
    with urllib.request.urlopen(req, timeout=10) as resp:
        data = json.loads(resp.read().decode("utf-8", errors="ignore"))
    return data.get("appnews", {}).get("newsitems") or []


def is_major_patch(title: str) -> bool:
    low = title.lower()
    return any(k in low for k in PATCH_KEYWORDS)


def revive_game_pages(game_slug: str) -> int:
    if not LIFECYCLE_PATH.exists():
        return 0
    lc = json.loads(LIFECYCLE_PATH.read_text(encoding="utf-8"))
    before = lc.get("soft_noindex_urls") or []
    after = [u for u in before if f"/{game_slug}" not in u]
    revived = len(before) - len(after)
    if revived > 0:
        lc["soft_noindex_urls"] = after
        LIFECYCLE_PATH.write_text(json.dumps(lc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return revived


def main() -> None:
    games = [g for g in json.loads(GAMES_PATH.read_text(encoding="utf-8")) if g.get("platform") == "Steam" and g.get("appid")]
    state: dict[str, list[str]] = {}
    if STATE_PATH.exists():
        try:
            state = json.loads(STATE_PATH.read_text(encoding="utf-8")).get("seen_gids") or {}
        except Exception:
            state = {}

    rm_data = json.loads(ROADMAP_PATH.read_text(encoding="utf-8"))
    roadmap = rm_data.get("roadmap") or []
    existing_slugs = {x.get("slug", "") for x in roadmap}

    today_tag = datetime.now(CST).strftime("%Y%m%d")
    seeded_count = 0
    queued_patches = 0

    for g in games:
        appid_str = str(g["appid"])
        try:
            items = fetch_news(int(g["appid"]))
        except Exception:
            continue
        gids = [str(it.get("gid") or "") for it in items if it.get("gid")]
        if not gids:
            continue

        # First time tracking this AppID -> seed baseline without backfilling old patches
        if appid_str not in state:
            state[appid_str] = gids[:10]
            seeded_count += 1
            continue

        seen = set(state[appid_str])
        for it in items:
            gid = str(it.get("gid") or "")
            title = re.sub(r"\s+", " ", str(it.get("title") or "")).strip()
            if not gid or gid in seen:
                continue
            state[appid_str].insert(0, gid)
            state[appid_str] = state[appid_str][:15]
            if not is_major_patch(title):
                continue

            revived = revive_game_pages(g["slug"])
            if revived:
                print(f"[REVIVE] Restored {revived} soft-noindex URL(s) for {g['name']} after new patch '{title}'")

            if queued_patches < 2:
                p_slug = f"{g['slug']}-patch-{today_tag}-math-changes"
                if p_slug not in existing_slugs:
                    roadmap.insert(0, {
                        "id": f"patch-{g['slug']}-{today_tag}",
                        "kind": "guide",
                        "slug": p_slug,
                        "title": f"{g['name']} Update ({title[:65]}): Key Math, Crafting & Server Sizing Impact (Steam)",
                        "status": "queued",
                    })
                    existing_slugs.add(p_slug)
                    queued_patches += 1
                    print(f"[PATCH] Fast-tracked patch guide for {g['name']}: '{title}'")

    STATE_PATH.write_text(
        json.dumps({"checked_at": datetime.now(CST).strftime("%Y-%m-%d %H:%M:%S"), "seen_gids": state}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    if queued_patches > 0:
        rm_data["roadmap"] = roadmap
        ROADMAP_PATH.write_text(json.dumps(rm_data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"[OK] Steam Patch Listener checked {len(games)} Steam games (newly seeded: {seeded_count}, new patch guides fast-tracked: {queued_patches})")


if __name__ == "__main__":
    main()
