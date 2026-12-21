"""LootMath — Zero-Cost Cloud AI Structured Content Worker (Gemini Free Tier).

Design rules:
  1. Never writes raw HTML or JavaScript — outputs strictly schema-validated
     JSON entries into data/guides.json so fixed templates in build_site.py
     render every page safely.
  2. Respects the 1-item-per-day (Asia/Shanghai) quota guard in data/run_log.json.
  3. Gracefully skips (exit 0) when GEMINI_API_KEY is not yet set in GitHub
     Secrets, so S1 stability pipelines run green immediately at ¥0 cost.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import re
import sys
import urllib.request

HUB_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = HUB_DIR / "data"
ROADMAP_PATH = HUB_DIR / "automation" / "roadmap.json"
GUIDES_PATH = DATA_DIR / "guides.json"
GAMES_PATH = DATA_DIR / "games.json"
RUN_LOG_PATH = DATA_DIR / "run_log.json"
CST = timezone(timedelta(hours=8))

MODEL_ID = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash").strip() or "gemini-2.5-flash"


def today_cst() -> str:
    return datetime.now(CST).strftime("%Y-%m-%d")


def already_ran_ai_today() -> bool:
    if not RUN_LOG_PATH.exists():
        return False
    try:
        runs = json.loads(RUN_LOG_PATH.read_text(encoding="utf-8")).get("runs", [])
        today = today_cst()
        return any(r.get("date") == today and r.get("kind") == "cloud_ai" and r.get("status") == "ok" for r in runs)
    except Exception:
        return False


def infer_game_slug(item: dict, valid_slugs: set[str]) -> str:
    slug = (item.get("slug") or "").lower()
    title = (item.get("title") or "").lower()
    for gs in sorted(valid_slugs, key=len, reverse=True):
        if gs in slug or gs.replace("-", " ") in title:
            return gs
    return ""


def call_gemini_json(api_key: str, prompt: str) -> dict:
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL_ID}:generateContent?key={api_key}"
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.35,
            "responseMimeType": "application/json",
        },
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=45) as resp:
        raw = json.loads(resp.read().decode("utf-8"))
    text = raw["candidates"][0]["content"]["parts"][0]["text"]
    text = re.sub(r"^```json\s*|\s*```$", "", text.strip(), flags=re.IGNORECASE)
    return json.loads(text)


def validate_guide(obj: dict, expected_slug: str, expected_game: str) -> dict:
    assert isinstance(obj, dict), "Model response is not a JSON object"
    title = str(obj.get("title") or "").strip()
    desc = str(obj.get("description") or "").strip()
    sections = obj.get("sections")
    faqs = obj.get("faqs")
    assert 20 <= len(title) <= 110, f"Invalid title length: {len(title)}"
    assert 50 <= len(desc) <= 260, f"Invalid description length: {len(desc)}"
    assert isinstance(sections, list) and len(sections) >= 3, "Need at least 3 guide sections"
    clean_secs = []
    for s in sections[:6]:
        h = str(s.get("heading") or "").strip()
        b = str(s.get("body") or "").strip()
        assert len(h) >= 5 and len(b) >= 100, f"Section too thin: {h}"
        clean_secs.append({"heading": h, "body": b})
    assert isinstance(faqs, list) and len(faqs) >= 2, "Need at least 2 FAQs"
    clean_faqs = []
    for f in faqs[:5]:
        q = str(f.get("q") or "").strip()
        a = str(f.get("a") or "").strip()
        assert len(q) >= 10 and len(a) >= 40, f"FAQ too thin: {q}"
        clean_faqs.append({"q": q, "a": a})
    return {
        "slug": expected_slug,
        "title": title,
        "description": desc,
        "game_slug": expected_game,
        "published_at": today_cst(),
        "sections": clean_secs,
        "faqs": clean_faqs,
    }


def main() -> None:
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        print("[SKIP] GEMINI_API_KEY secret not set yet — skipping cloud AI guide generation.")
        return

    if already_ran_ai_today():
        print("[SKIP] Daily cloud_ai quota (1 item/day) already used today.")
        return

    games = json.loads(GAMES_PATH.read_text(encoding="utf-8"))
    valid_game_slugs = {g["slug"] for g in games}
    guides = json.loads(GUIDES_PATH.read_text(encoding="utf-8"))
    existing_guide_slugs = {g["slug"] for g in guides}
    rm_data = json.loads(ROADMAP_PATH.read_text(encoding="utf-8"))
    roadmap = rm_data.get("roadmap", [])

    target = None
    target_game = ""
    for item in roadmap:
        if item.get("status") != "queued" or item.get("kind") != "guide":
            continue
        if item.get("slug") in existing_guide_slugs:
            continue
        gs = infer_game_slug(item, valid_game_slugs)
        if gs:
            target = item
            target_game = gs
            break

    if not target:
        print("[SKIP] No queued structured guide items ready for cloud AI worker.")
        return

    game_name = next((g["name"] for g in games if g["slug"] == target_game), target_game)
    prompt = (
        f"Write a concise, formula-transparent English strategy guide for the Steam game '{game_name}' "
        f"matching this topic: '{target['title']}'.\n"
        "Rules:\n"
        "- Never invent fake patch numbers or fake promo codes.\n"
        "- Focus on concrete in-game math, ratios, thresholds, and practical player decisions.\n"
        "- Return ONLY valid JSON with keys: title (string, 30-95 chars), description (string, 90-200 chars), "
        "sections (array of 4 objects with heading and body >= 140 chars each), "
        "faqs (array of 3 objects with q and a >= 60 chars each)."
    )

    try:
        raw_obj = call_gemini_json(api_key, prompt)
        guide_entry = validate_guide(raw_obj, target["slug"], target_game)
    except Exception as e:
        print(f"[WARN] Cloud AI worker failed validation/API call (zero files modified): {e}")
        sys.exit(1)

    guides.append(guide_entry)
    GUIDES_PATH.write_text(json.dumps(guides, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    target["status"] = "shipped"
    ROADMAP_PATH.write_text(json.dumps(rm_data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"[OK] Cloud AI worker generated structured guide '{guide_entry['slug']}' for {game_name} (roadmap {target['id']} -> shipped)")


if __name__ == "__main__":
    main()
