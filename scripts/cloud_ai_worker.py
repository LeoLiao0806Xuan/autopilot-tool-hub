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
import urllib.error
import urllib.request

HUB_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = HUB_DIR / "data"
ROADMAP_PATH = HUB_DIR / "automation" / "roadmap.json"
GUIDES_PATH = DATA_DIR / "guides.json"
GAMES_PATH = DATA_DIR / "games.json"
RUN_LOG_PATH = DATA_DIR / "run_log.json"
CST = timezone(timedelta(hours=8))

MODEL_CANDIDATES = [
    m.strip()
    for m in os.environ.get(
        "GEMINI_MODELS",
        "gemini-4-hydrogen,gemini-3.8-flash,gemini-3.5-flash-lite",
    ).split(",")
    if m.strip()
]


def discover_text_models(api_key: str) -> list[str]:
    blocked = ("embedding", "imagen", "veo", "tts", "audio", "aqa", "vision", "1.5", "2.0", "2.5")
    try:
        url = f"https://generativelanguage.googleapis.com/v1beta/models?key={api_key}"
        with urllib.request.urlopen(url, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        preferred, others = [], []
        for m in data.get("models", []):
            name = (m.get("name") or "").replace("models/", "")
            low = name.lower()
            methods = m.get("supportedGenerationMethods") or []
            if "generateContent" not in methods or any(b in low for b in blocked):
                continue
            if any(k in low for k in ("hydrogen", "flash", "pro")):
                preferred.append(name)
            else:
                others.append(name)
        return (preferred + others)[:6]
    except Exception as e:
        print(f"[WARN] Model auto-discovery failed: {e}")
        return []


def call_github_models_json(gh_token: str, prompt: str) -> tuple[dict, str]:
    """Zero-cost secondary failover using GitHub Models free tier via GITHUB_TOKEN."""
    gh_models = ("openai/gpt-4o-mini", "meta/Llama-3.3-70B-Instruct")
    last_err = ""
    for model_id in gh_models:
        payload = {
            "model": model_id,
            "temperature": 0.3,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": "Return strictly valid JSON only."},
                {"role": "user", "content": prompt},
            ],
        }
        req = urllib.request.Request(
            "https://models.github.ai/inference/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {gh_token}",
                "Accept": "application/vnd.github+json",
                "Content-Type": "application/json",
                "X-GitHub-Api-Version": "2022-11-28",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=45) as resp:
                raw = json.loads(resp.read().decode("utf-8"))
            text = raw["choices"][0]["message"]["content"].strip()
            text = re.sub(r"^```json\s*|\s*```$", "", text, flags=re.IGNORECASE).strip()
            parsed = json.loads(text)
            print(f"[INFO] GitHub Models failover '{model_id}' returned valid JSON.")
            return parsed, f"gh:{model_id}"
        except Exception as e:
            last_err = f"gh:{model_id} error: {e}"
            print(f"[WARN] {last_err}")
    raise RuntimeError(f"GitHub Models failover exhausted: {last_err}")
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


def call_gemini_json(api_key: str, prompt: str) -> tuple[dict, str]:
    last_err = ""
    candidates = list(MODEL_CANDIDATES)
    tried: set[str] = set()
    discovered = False

    while candidates:
        model_id = candidates.pop(0)
        if model_id in tried:
            continue
        tried.add(model_id)
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_id}:generateContent?key={api_key}"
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
        try:
            with urllib.request.urlopen(req, timeout=45) as resp:
                raw = json.loads(resp.read().decode("utf-8"))
            parts = raw["candidates"][0]["content"]["parts"]
            text_parts = [p["text"] for p in parts if isinstance(p, dict) and "text" in p and not p.get("thought")]
            text = (text_parts[-1] if text_parts else parts[-1]["text"]).strip()
            text = re.sub(r"^```json\s*|\s*```$", "", text, flags=re.IGNORECASE).strip()
            parsed = json.loads(text)
            print(f"[INFO] Gemini model '{model_id}' returned valid JSON.")
            return parsed, model_id
        except urllib.error.HTTPError as e:
            err_body = ""
            try:
                err_body = e.read().decode("utf-8", errors="ignore")[:300]
            except Exception:
                pass
            last_err = f"{model_id} HTTP {e.code}: {err_body}"
            print(f"[WARN] {last_err}")
        except Exception as e:
            last_err = f"{model_id} error: {e}"
            print(f"[WARN] {last_err}")
        if not candidates and not discovered:
            discovered = True
            extra = [m for m in discover_text_models(api_key) if m not in tried]
            if extra:
                print(f"[INFO] Auto-discovered fallback Gemini models: {extra}")
                candidates.extend(extra)
    raise RuntimeError(f"All Gemini models failed. Last error: {last_err}")


BANNED_PHRASES = (
    "free robux",
    "promo code:",
    "handheld multitester",
    "1000 units of power",
    "in today's fast-paced",
    "delve into",
)


def load_verified_formula_anchor(game_slug: str) -> str:
    try:
        import importlib.util
        spec = importlib.util.spec_from_file_location("lm_build_site", HUB_DIR / "scripts" / "build_site.py")
        if spec and spec.loader:
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            lines = []
            for c_slug, meta in getattr(mod, "CALC_META", {}).items():
                if meta.get("game_slug") == game_slug:
                    lines.append(f"Calculator ({c_slug}): {meta.get('formula', '')}")
                    for q, a in meta.get("faqs", []):
                        lines.append(f"Verified FAQ: {q} -> {a}")
            hints = getattr(mod, "GAME_SERVER_RAM_HINTS", {})
            for gname, hint in hints.items():
                if gname.lower().replace(" ", "-") == game_slug:
                    lines.append(f"Verified Server Sizing Hint: {hint}")
            return "\n".join(lines)
    except Exception:
        pass
    return ""


def validate_guide(obj: dict, expected_slug: str, expected_game: str) -> dict:
    assert isinstance(obj, dict), "Model response is not a JSON object"
    title = str(obj.get("title") or "").strip()
    desc = str(obj.get("description") or "").strip()
    sections = obj.get("sections")
    faqs = obj.get("faqs")
    assert 15 <= len(title) <= 140, f"Invalid title length: {len(title)}"
    assert 40 <= len(desc) <= 340, f"Invalid description length: {len(desc)}"
    assert isinstance(sections, list) and len(sections) >= 3, "Need at least 3 guide sections"
    full_blob = (title + " " + desc).lower()
    clean_secs = []
    for s in sections[:6]:
        h = str(s.get("heading") or "").strip()
        b = str(s.get("body") or "").strip()
        assert len(h) >= 4 and len(b) >= 60, f"Section too thin: {h} ({len(b)} chars)"
        full_blob += " " + h.lower() + " " + b.lower()
        clean_secs.append({"heading": h, "body": b})
    assert isinstance(faqs, list) and len(faqs) >= 2, "Need at least 2 FAQs"
    clean_faqs = []
    for f in faqs[:5]:
        q = str(f.get("q") or "").strip()
        a = str(f.get("a") or "").strip()
        assert len(q) >= 8 and len(a) >= 25, f"FAQ too thin: {q} ({len(a)} chars)"
        full_blob += " " + q.lower() + " " + a.lower()
        clean_faqs.append({"q": q, "a": a})
    for bad in BANNED_PHRASES:
        assert bad not in full_blob, f"Rejected banned/hallucinated phrase '{bad}'"
    return {
        "slug": expected_slug,
        "title": title,
        "description": desc,
        "game_slug": expected_game,
        "published_at": today_cst(),
        "sections": clean_secs,
        "faqs": clean_faqs,
    }


def append_ai_log(item: str, status: str, note: str = "") -> None:
    data = {"daily_quota_rule": "max 1 AI automation run per calendar day (Asia/Shanghai)", "runs": []}
    if RUN_LOG_PATH.exists():
        try:
            loaded = json.loads(RUN_LOG_PATH.read_text(encoding="utf-8"))
            if isinstance(loaded, dict) and isinstance(loaded.get("runs"), list):
                data = loaded
        except Exception:
            pass
    now = datetime.now(CST)
    entry = {
        "date": now.strftime("%Y-%m-%d"),
        "timestamp": now.strftime("%Y-%m-%d %H:%M:%S+08:00"),
        "kind": "cloud_ai",
        "item": item,
        "status": status,
    }
    if note:
        entry["note"] = note[:240]
    data["runs"].append(entry)
    data["runs"] = data["runs"][-90:]
    RUN_LOG_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


STOPWORDS = {
    "the", "and", "for", "with", "how", "why", "best", "guide", "math", "steam",
    "your", "from", "into", "that", "this", "what", "when", "does", "need", "exact",
    "formula", "calculator", "server", "player", "players", "game", "tips", "vs",
}


def topic_tokens(text: str) -> set[str]:
    words = re.findall(r"[a-z0-9]+", (text or "").lower())
    return {w for w in words if len(w) >= 3 and w not in STOPWORDS}


def find_overlapping_guide(title: str, game_slug: str, guides: list[dict]) -> tuple[dict | None, float]:
    """v7 Topic Deduplication Gate: detect keyword cannibalization within the same game."""
    cand_toks = topic_tokens(title)
    if not cand_toks:
        return None, 0.0
    best_g = None
    best_sim = 0.0
    for g in guides:
        if g.get("game_slug") != game_slug:
            continue
        g_toks = topic_tokens(f"{g.get('title','')} {g.get('slug','').replace('-', ' ')}")
        if not g_toks:
            continue
        inter = len(cand_toks & g_toks)
        union = len(cand_toks | g_toks)
        sim = inter / union if union else 0.0
        if sim > best_sim:
            best_sim = sim
            best_g = g
    return best_g, round(best_sim, 2)


def weak_model_ratio_7d() -> tuple[float, int, int]:
    """Return (weak_ratio, weak_count, total_ok_7d) for gemini-3.5-flash-lite over last 7 days."""
    if not RUN_LOG_PATH.exists():
        return 0.0, 0, 0
    try:
        runs = json.loads(RUN_LOG_PATH.read_text(encoding="utf-8")).get("runs", [])
        cutoff = (datetime.now(CST) - timedelta(days=7)).strftime("%Y-%m-%d")
        recent = [r for r in runs if r.get("kind") == "cloud_ai" and r.get("status") == "ok" and (r.get("date") or "") >= cutoff]
        if not recent:
            return 0.0, 0, 0
        weak = sum(1 for r in recent if "flash-lite" in str(r.get("item", "")).lower())
        return round(weak / len(recent), 2), weak, len(recent)
    except Exception:
        return 0.0, 0, 0


def indexation_forces_update_only() -> bool:
    hp = DATA_DIR / "site_health.json"
    if not hp.exists():
        return False
    try:
        h = json.loads(hp.read_text(encoding="utf-8"))
        ratio = h.get("unindexed_ratio")
        return ratio is not None and float(ratio) > 0.50
    except Exception:
        return False


def main() -> None:
    site_cfg_path = HUB_DIR / "config" / "site.json"
    if site_cfg_path.exists():
        try:
            if json.loads(site_cfg_path.read_text(encoding="utf-8")).get("maintenance_mode"):
                print("[SKIP] Site is in 90-day maintenance_mode — skipping new page generation.")
                append_ai_log("none", "skipped_maintenance", "maintenance_mode=true in config/site.json")
                return
        except Exception:
            pass

    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    gh_token = os.environ.get("GITHUB_TOKEN", "").strip()
    if not api_key and not gh_token:
        print("[WARN] Neither GEMINI_API_KEY nor GITHUB_TOKEN set — recording skipped_no_key in run_log.json.")
        append_ai_log("none", "skipped_no_key", "No free LLM credentials available")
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
        print("[WARN] No queued Steam guide items ready — recording skipped_empty_queue in run_log.json.")
        append_ai_log("none", "skipped_empty_queue", "Add more Steam scenario guides to automation/roadmap.json")
        return

    game_obj = next((g for g in games if g["slug"] == target_game), {})
    game_name = game_obj.get("name", target_game)
    game_summary = game_obj.get("summary", "")
    formula_anchor = load_verified_formula_anchor(target_game)

    # v7 Update-First & Anti-Cannibalization Gate:
    # Merge into an existing guide when (a) topic overlaps >= 0.30 with an existing same-game guide,
    # (b) weak model ratio > 50% over last 7d, or (c) unindexed ratio > 50%.
    overlap_guide, overlap_sim = find_overlapping_guide(target["title"], target_game, guides)
    weak_ratio, weak_cnt, ok_cnt = weak_model_ratio_7d()
    force_update = (overlap_guide is not None and overlap_sim >= 0.30) or (ok_cnt >= 3 and weak_ratio > 0.50) or indexation_forces_update_only()

    merge_target = None
    merge_reason = ""
    if force_update:
        if overlap_guide is not None and overlap_sim >= 0.30:
            merge_target = overlap_guide
            merge_reason = f"dedup_overlap={overlap_sim}"
        else:
            same_game = [g for g in guides if g.get("game_slug") == target_game and len(g.get("sections") or []) < 6]
            if same_game:
                same_game.sort(key=lambda x: (len(x.get("sections") or []), x.get("published_at") or ""))
                merge_target = same_game[0]
                merge_reason = f"update_first(weak_ratio={weak_ratio})"

    if merge_target is not None:
        prompt = (
            f"You are a hardcore, accuracy-obsessed game mechanics editor for LootMath.\n"
            f"We are DEEPENING an existing Steam guide '{merge_target['title']}' for '{game_name}' instead of creating a duplicate page ({merge_reason}).\n"
            f"New scenario angle to add: '{target['title']}'.\n"
            f"Existing section headings (do NOT repeat these): {[s['heading'] for s in merge_target.get('sections', [])]}\n"
            f"Verified LootMath formulas & facts (MUST stay 100% consistent):\n{formula_anchor}\n"
            "Strict accuracy rules:\n"
            "- NEVER invent fake item names, fake tools, fake patch numbers, or fake promo codes.\n"
            "- Return ONLY valid JSON with keys: section ({heading: string, body: string >= 160 chars}) and faq ({q: string, a: string >= 60 chars})."
        )
    else:
        prompt = (
            f"You are a hardcore, accuracy-obsessed game mechanics writer for LootMath.\n"
            f"Write a concrete, scenario-driven English numerical answer page for the Steam game '{game_name}' "
            f"answering this exact question/topic: '{target['title']}'.\n"
            f"Verified summary for {game_name}: {game_summary}\n"
            f"Verified LootMath formulas & facts (MUST stay 100% consistent with these numbers):\n{formula_anchor}\n"
            "Strict accuracy & quality rules:\n"
            "- NEVER invent fake item names, fake tools, fake patch numbers, or fake promo codes.\n"
            "- Anchor your math examples directly to the verified formulas above; show worked step-by-step calculations players can immediately apply.\n"
            "- Avoid generic AI filler ('vital', 'master', 'seamless', 'ensure optimal', 'delve into'). Write tight, practical player advice.\n"
            "- Return ONLY valid JSON with keys: title (string, 30-95 chars), description (string, 90-200 chars), "
            "sections (array of 4 objects with heading and body >= 140 chars each), "
            "faqs (array of 3 objects with q and a >= 60 chars each)."
        )

    raw_obj = None
    used_model = ""
    errors: list[str] = []
    if api_key:
        try:
            raw_obj, used_model = call_gemini_json(api_key, prompt)
        except Exception as e:
            errors.append(f"Gemini: {e}")
            print(f"[WARN] Primary Gemini free tier failed, attempting GitHub Models free failover: {e}")

    if raw_obj is None and gh_token:
        try:
            raw_obj, used_model = call_github_models_json(gh_token, prompt)
        except Exception as e:
            errors.append(f"GitHubModels: {e}")

    if raw_obj is None:
        msg = "; ".join(errors) or "All free LLM providers unavailable"
        print(f"[WARN] Free LLM chain temporarily unavailable — degrading gracefully so deterministic pipeline continues: {msg}")
        append_ai_log(target["slug"], "degraded_ai_unavailable", msg)
        return

    if merge_target is not None:
        try:
            sec = raw_obj.get("section") or {}
            faq = raw_obj.get("faq") or {}
            h = str(sec.get("heading") or "").strip()
            b = str(sec.get("body") or "").strip()
            q = str(faq.get("q") or "").strip()
            a = str(faq.get("a") or "").strip()
            assert len(h) >= 5 and len(b) >= 100 and len(q) >= 8 and len(a) >= 30, "Deepening payload too thin"
            blob = f"{h} {b} {q} {a}".lower()
            for bad in BANNED_PHRASES:
                assert bad not in blob, f"Rejected banned phrase '{bad}'"
            merge_target.setdefault("sections", []).append({"heading": h, "body": b})
            merge_target.setdefault("faqs", []).append({"q": q, "a": a})
            merge_target["published_at"] = today_cst()
            GUIDES_PATH.write_text(json.dumps(guides, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            target["status"] = "shipped"
            ROADMAP_PATH.write_text(json.dumps(rm_data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            append_ai_log(f"update:{merge_target['slug']}@{used_model}", "ok", f"Deepened existing guide ({merge_reason}) instead of duplicate URL")
            print(f"[OK] Cloud AI ({used_model}) deepened existing guide '{merge_target['slug']}' ({merge_reason}; roadmap {target['id']} -> shipped)")
            return
        except Exception as e:
            print(f"[WARN] Deepening validation rejected: {e}")
            append_ai_log(target["slug"], "rejected_gate", f"Deepen validation failed: {e}")
            return

    try:
        guide_entry = validate_guide(raw_obj, target["slug"], target_game)
    except Exception as e:
        print(f"[WARN] Cloud AI worker failed schema/anti-hallucination validation (zero files modified): {e}")
        append_ai_log(target["slug"], "rejected_gate", str(e))
        return

    guides.append(guide_entry)
    GUIDES_PATH.write_text(json.dumps(guides, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    target["status"] = "shipped"
    ROADMAP_PATH.write_text(json.dumps(rm_data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    append_ai_log(f"{guide_entry['slug']}@{used_model}", "ok", f"Generated Steam guide for {game_name}")
    print(f"[OK] Cloud AI worker ({used_model}) generated structured guide '{guide_entry['slug']}' for {game_name} (roadmap {target['id']} -> shipped)")


if __name__ == "__main__":
    main()
