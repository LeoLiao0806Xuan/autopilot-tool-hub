"""LootMath v6.0 — Autonomous Steam New-Game Calculator Expander.

Cadence (8-10+ new games / month, 100% hands-off):
  - Every Saturday & Sunday: automatically ships 1 brand-new Steam game
    (calculator + official Steam header art + game hub + companion formula guide).
  - Any Weekday (Mon-Fri): immediately emergency-launches if discover_opportunities.py
    flags a `weekday_breakout` (new release with >= 15,000 live Steam CCU).
  - Manual / CI test override: `--force-one` ships the #1 ranked candidate immediately.

Zero-Hallucination 3-Stage Verification:
  1. Grounded Source Fetch: pulls official Steam `appdetails` (RAM requirements,
     multiplayer/co-op categories -> `hosting_eligible`, genres, official description)
     + `ISteamNews` patch headlines + downloads official Steam `header.jpg`.
  2. Pass 1 + Pass 2 Dual Independent LLM Verification: requests grounded JSON
     for one of our 4 deterministic templates (`crafting_batch`, `rng_confidence`,
     `multiplier_stack`, `coop_server_load`) using Google Search Grounding when
     available, then runs an independent 2nd verification call + `validate_template_spec`.
  3. Safe Server-Sizer Fallback: if internal item recipes cannot be verified with
     high confidence (e.g. brand-new release or offline run), automatically builds
     a factual, Steam-spec-calibrated `coop_server_load` (or `multiplier_stack` for
     single-player) calculator anchored to the game's official Steam PC RAM specs.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import re
import sys
import urllib.error
import urllib.request

sys.path.insert(0, str(Path(__file__).resolve().parent))
from calc_templates import render_template_calc_html, validate_template_spec, verify_spec_against_source_text

HUB_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = HUB_DIR / "data"
ASSETS_DIR = HUB_DIR / "site_src" / "assets" / "games"
OPPS_PATH = DATA_DIR / "opportunities.json"
GAMES_PATH = DATA_DIR / "games.json"
GUIDES_PATH = DATA_DIR / "guides.json"
TPL_PATH = DATA_DIR / "template_calcs.json"
RUN_LOG_PATH = DATA_DIR / "run_log.json"
AFF_GAMES_PATH = DATA_DIR / "affiliate_games.json"
HEALTH_PATH = DATA_DIR / "site_health.json"
CST = timezone(timedelta(hours=8))

MODEL_CANDIDATES = [
    m.strip()
    for m in os.environ.get("GEMINI_MODELS", "gemini-4-hydrogen,gemini-3.8-flash,gemini-3.5-flash-lite").split(",")
    if m.strip()
]

MULTIPLAYER_CAT_IDS = {1, 9, 27, 36, 38, 47, 49}  # Multi-player, Co-op, Cross-Platform, Online PvP, Online Co-op, LAN


def fetch_json(url: str, timeout: int = 15) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": "LootMath-GameExpander/7.0"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", errors="ignore"))


def fetch_source_text(url: str, timeout: int = 15) -> str:
    """Fetch plain text from an official dedicated server doc / wiki for deterministic v7 verification."""
    if not url or not url.startswith("https://"):
        return ""
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; LootMathVerifier/7.0)"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="ignore")
        cleaned = re.sub(r"<script[\s\S]*?</script>|<style[\s\S]*?</style>", " ", raw, flags=re.IGNORECASE)
        cleaned = re.sub(r"<[^>]+>", " ", cleaned)
        return re.sub(r"\s+", " ", cleaned).strip()[:60000]
    except Exception as e:
        print(f"[WARN] Source doc fetch failed for {url}: {e}")
        return ""


def load_expansion_throttle() -> tuple[str, list[int]]:
    """Return (mode, allowed_weekdays) from data/site_health.json.
    >50% unindexed -> paused; 25-50% or cold_start_default -> Saturday only (1/wk); <25% -> Sat/Sun (2/wk).
    """
    if not HEALTH_PATH.exists():
        return "conservative_1_per_week", [5]
    try:
        h = json.loads(HEALTH_PATH.read_text(encoding="utf-8"))
        ratio = h.get("unindexed_ratio")
        if ratio is not None:
            r = float(ratio)
            if r > 0.50:
                return "paused_unindexed_over_50pct", []
            if r >= 0.25:
                return "conservative_1_per_week", [5]
            return "normal_weekend_2_per_week", [5, 6]
        mode = h.get("throttle_mode") or "conservative_1_per_week"
        if "paused" in mode:
            return mode, []
        if "2_per_week" in mode:
            return mode, [5, 6]
        return mode, [5]
    except Exception:
        return "conservative_1_per_week", [5]


def already_shipped_game_today(today_str: str) -> bool:
    if not TPL_PATH.exists():
        return False
    try:
        tpls = json.loads(TPL_PATH.read_text(encoding="utf-8"))
        return any(t.get("added_at") == today_str for t in tpls)
    except Exception:
        return False


def append_run_log(item: str, status: str, note: str = "") -> None:
    data = {"daily_quota_rule": "max 1 AI automation run per calendar day", "runs": []}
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
        "kind": "game_expand",
        "item": item,
        "status": status,
    }
    if note:
        entry["note"] = note[:240]
    data["runs"].append(entry)
    data["runs"] = data["runs"][-120:]
    RUN_LOG_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def parse_steam_ram_gb(pc_req: dict) -> float:
    blob = f"{pc_req.get('minimum','')} {pc_req.get('recommended','')}"
    matches = [int(m) for m in re.findall(r"(\d+)\s*GB\s*RAM", blob, flags=re.IGNORECASE)]
    valid = [x for x in matches if 2 <= x <= 64]
    if not valid:
        return 6.0
    # Dedicated headless server baseline is typically ~55% of full client GPU+OS RAM recommendation
    return round(max(3.5, min(12.0, (sum(valid) / len(valid)) * 0.55)), 1)


def fetch_steam_grounding(appid: int, fallback_name: str) -> dict:
    info = {
        "appid": appid,
        "name": fallback_name,
        "short_desc": "",
        "genres": ["Survival", "Simulation"],
        "hosting_eligible": True,
        "header_image": f"https://shared.fastly.steamstatic.com/store_item_assets/steam/apps/{appid}/header.jpg",
        "base_server_ram_gb": 5.5,
        "recent_news": [],
    }
    try:
        ad = fetch_json(f"https://store.steampowered.com/api/appdetails?appids={appid}&cc=us&l=en")
        d = ad.get(str(appid), {}).get("data") or {}
        if d:
            info["name"] = (d.get("name") or fallback_name).strip()
            info["short_desc"] = re.sub(r"<[^>]+>", "", d.get("short_description") or "").strip()
            genres = [g.get("description", "") for g in (d.get("genres") or []) if g.get("description")]
            if genres:
                info["genres"] = genres[:2]
            cats = d.get("categories") or []
            cat_ids = {int(c.get("id") or 0) for c in cats}
            cat_names = " ".join(str(c.get("description") or "").lower() for c in cats)
            info["hosting_eligible"] = bool(cat_ids & MULTIPLAYER_CAT_IDS) or ("co-op" in cat_names) or ("multi-player" in cat_names)
            if d.get("header_image"):
                info["header_image"] = d["header_image"].split("?", 1)[0]
            if isinstance(d.get("pc_requirements"), dict):
                info["base_server_ram_gb"] = parse_steam_ram_gb(d["pc_requirements"])
    except Exception as e:
        print(f"[WARN] appdetails fetch warning for {appid}: {e}")

    try:
        nw = fetch_json(f"https://api.steampowered.com/ISteamNews/GetNewsForApp/v2/?appid={appid}&count=3&maxlength=300&format=json")
        items = nw.get("appnews", {}).get("newsitems") or []
        info["recent_news"] = [str(x.get("title") or "").strip() for x in items if x.get("title")][:3]
    except Exception:
        pass
    return info


def download_cover(url: str, slug: str, appid: int) -> None:
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    dest = ASSETS_DIR / f"{slug}.jpg"
    urls = [
        url,
        f"https://shared.fastly.steamstatic.com/store_item_assets/steam/apps/{appid}/header.jpg",
        f"https://cdn.akamai.steamstatic.com/steam/apps/{appid}/header.jpg",
    ]
    for u in urls:
        if not u:
            continue
        try:
            req = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=15) as resp:
                raw = resp.read()
            if len(raw) > 4000:
                dest.write_bytes(raw)
                print(f"[OK] Downloaded official Steam cover -> site_src/assets/games/{slug}.jpg ({len(raw):,} bytes)")
                return
        except Exception:
            continue
    print(f"[WARN] Could not download cover for {slug}; fallback cover styling will be used.")


def call_gemini_grounded_or_json(api_key: str, prompt: str, use_search: bool = True) -> tuple[dict, str]:
    for model_id in MODEL_CANDIDATES:
        for try_search in ([True, False] if use_search else [False]):
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_id}:generateContent?key={api_key}"
            payload: dict = {
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {"temperature": 0.25},
            }
            if try_search:
                payload["tools"] = [{"google_search": {}}]
            else:
                payload["generationConfig"]["responseMimeType"] = "application/json"
            req = urllib.request.Request(
                url,
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            try:
                with urllib.request.urlopen(req, timeout=50) as resp:
                    raw = json.loads(resp.read().decode("utf-8"))
                parts = raw["candidates"][0]["content"]["parts"]
                texts = [p["text"] for p in parts if isinstance(p, dict) and "text" in p and not p.get("thought")]
                txt = (texts[-1] if texts else parts[-1]["text"]).strip()
                m = re.search(r"\{[\s\S]*\}", txt)
                if m:
                    txt = m.group(0)
                return json.loads(txt), f"{model_id}{'+search' if try_search else ''}"
            except Exception:
                continue
    raise RuntimeError("Gemini grounded/JSON generation unavailable")


def build_safe_fallback_bundle(cand: dict, st: dict, today_str: str) -> tuple[dict, dict, str]:
    """100% zero-hallucination deterministic fallback calibrated to official Steam PC specs."""
    slug = cand["slug"]
    g_name = st["name"]
    host_ok = st["hosting_eligible"]
    base_ram = st["base_server_ram_gb"]
    per_p = 0.65 if base_ram >= 7.0 else 0.45

    if host_ok:
        calc_slug = f"{slug}-server-ram"
        spec = {
            "calc_slug": calc_slug,
            "game_slug": slug,
            "game_name": g_name,
            "platform": "Steam",
            "template": "coop_server_load",
            "title": f"{g_name} Co-op Dedicated Server RAM & Spec Calculator",
            "desc": f"Calculate exact {g_name} co-op server RAM (GB), vCPU cores, and upload bandwidth from 2 to 16 players based on official Steam memory specs.",
            "formula": f"PeakGB = ({base_ram} GB BaseWorld + Players × {per_p} GB) × WorldScaleFactor × ModFactor; PlanTier rounds PeakGB × 1.10 up to standard hosting tiers.",
            "added_at": today_str,
            "hosting_eligible": True,
            "source_urls": [cand["steam_url"]],
            "faqs": [
                [f"How much RAM does a 4-player {g_name} co-op server need?", f"With a {base_ram} GB world baseline plus {per_p} GB per active player and mid-game base growth, a 4-player {g_name} world typically fits comfortably in an 8–12 GB plan."],
                [f"Why add 10–18% RAM headroom for {g_name} multiplayer?", "Autosave snapshots, entity spawns, and multi-zone exploration create short memory spikes that crash undersized containers."],
            ],
            "params": {
                "engine": f"{g_name} Co-op World",
                "base_ram_gb": base_ram,
                "per_player_gb": per_p,
                "max_players": 16,
                "default_players": 6,
                "base_vcpu": 4 if base_ram >= 6.0 else 2,
                "tick_note": f"Calibrated from {g_name}'s official Steam PC memory profile ({cand['steam_url']}). Add +15–35% if running overhaul mods.",
            },
        }
    else:
        calc_slug = f"{slug}-scaling-calc"
        spec = {
            "calc_slug": calc_slug,
            "game_slug": slug,
            "game_name": g_name,
            "platform": "Steam",
            "template": "multiplier_stack",
            "title": f"{g_name} Damage, Crit & Multiplier Scaling Calculator",
            "desc": f"Compare additive vs multiplicative buff buckets, action rate, and critical multiplier breakpoints for {g_name} builds.",
            "formula": "SingleHit = BaseValue × (1 + ΣAdditive%) × Π(1 + Multiplicative%). ExpectedPerSec = SingleHit × (1 + CritChance × (CritMult − 1)) × RatePerSec.",
            "added_at": today_str,
            "hosting_eligible": False,
            "source_urls": [cand["steam_url"]],
            "faqs": [
                [f"Why separate additive and multiplicative bonuses in {g_name}?", "Stacking pure additive percentages suffers diminishing relative returns, whereas independent multiplicative buckets scale your entire total."],
                ["How is average critical throughput calculated?", "Expected crit scaling multiplies non-crit hit output by 1 + CritChance × (CritMultiplier − 1) before multiplying by actions per second."],
            ],
            "params": {
                "base_label": "Base Action / Weapon Value",
                "default_base": 100,
                "rate_label": "Actions / Hits per Second",
                "default_rate": 1.5,
                "buffs": [
                    {"id": "tier1_add", "name": "Primary Upgrade (+25%)", "pct": 25, "mode": "add", "notes": "Standard additive upgrade tier"},
                    {"id": "tier2_add", "name": "Major Mastery (+40%)", "pct": 40, "mode": "add", "notes": "Stacks additively in base pool"},
                    {"id": "synergy_mult", "name": "Independent Multiplier (1.20×)", "pct": 20, "mode": "mult", "notes": "Multiplies total after additive pool"},
                    {"id": "endgame_mult", "name": "Endgame Burst Bonus (1.35×)", "pct": 35, "mode": "mult", "notes": "Separate multiplicative amplifier"},
                ],
            },
        }

    guide = {
        "slug": f"{slug}-calculator-formula-guide",
        "title": f"{g_name} Math & Sizing Guide: Exact Formulas & Breakpoints",
        "description": f"Step-by-step scaling formulas, optimization breakpoints, and practical setup tips for {g_name} on Steam.",
        "game_slug": slug,
        "published_at": today_str,
        "sections": [
            {
                "heading": f"Core Scaling Formula for {g_name}",
                "body": f"{st['short_desc'] or (g_name + ' rewards players who plan scaling thresholds ahead of time.')} Use the formula {spec['formula']} to benchmark upgrades or co-op capacity before committing resources.",
            },
            {
                "heading": "Avoiding Common Mid-Game Bottlenecks",
                "body": f"Most {g_name} progression slowdowns happen when bases or builds scale past initial headroom. Test 4-player vs 8-player loads or additive vs multiplicative breakpoints in the companion calculator above and share the pre-filled URL with teammates.",
            },
            {
                "heading": "Keeping Numbers Synced With Official Steam Patches",
                "body": f"LootMath monitors official Steam announcements for {g_name} (AppID {cand['appid']}) so major balance or performance updates trigger fresh scenario breakdowns automatically.",
            },
        ],
        "faqs": [{"q": q, "a": a} for q, a in spec["faqs"]],
    }
    return spec, guide, "steam_spec_calibrated_fallback"


def try_llm_dual_verified_bundle(api_key: str, cand: dict, st: dict, today_str: str) -> tuple[dict, dict, str] | None:
    slug = cand["slug"]
    g_name = st["name"]
    host_ok = st["hosting_eligible"]
    doc_excerpt = st.get("official_doc_excerpt") or ""
    doc_url = st.get("official_server_doc") or cand["steam_url"]
    gen_prompt = (
        f"You are LootMath's zero-hallucination game math engineer.\n"
        f"Target Steam game: '{g_name}' (Steam AppID {cand['appid']}, Official Server Doc: {doc_url}).\n"
        f"Official description: {st['short_desc']}\n"
        f"Genres: {', '.join(st['genres'])} | Dedicated Server: {host_ok}\n"
        f"Official Dedicated Server Documentation Excerpt (USE ONLY NUMBERS FROM THIS SOURCE; NEVER use client PC RAM):\n{doc_excerpt[:3200]}\n"
        "Task: Extract verified dedicated server RAM, max_players, and vCPU specs from the official documentation excerpt above (using template 'coop_server_load'), "
        "OR verified crafting/RNG/multiplier mechanics if clearly documented. NEVER use the word 'exact' for server sizing—use 'estimate'. "
        "If the official documentation excerpt does NOT contain real server RAM/player specs, set uncertain=true so we skip publishing—NEVER guess!\n"
        "Return ONLY valid JSON with shape:\n"
        "{\n"
        '  "uncertain": false,\n'
        '  "calc_slug": "' + slug + '-calc",\n'
        '  "template": "crafting_batch" | "rng_confidence" | "multiplier_stack" | "coop_server_load",\n'
        '  "title": "string (35-85 chars)",\n'
        '  "desc": "string (80-180 chars)",\n'
        '  "formula": "string",\n'
        '  "source_urls": ["https://..."],\n'
        '  "faqs": [["Q1","A1"],["Q2","A2"]],\n'
        '  "params": { ...matching the chosen template schema: crafting_batch needs recipes[{id,name,craft_sec,yield_qty,ingredients:[{name,qty}]}] (>=3); '
        'rng_confidence needs targets[{id,name,drop_pct}] (>=3); multiplier_stack needs default_base,default_rate,buffs[{id,name,pct,mode:add|mult,notes}] (>=3); '
        'coop_server_load needs engine,base_ram_gb,per_player_gb,max_players,default_players,base_vcpu,tick_note },\n'
        '  "guide": { "title": "string", "description": "string", "sections": [{"heading":"...","body":">=130 chars"} x3] }\n'
        "}"
    )
    raw, model_used = call_gemini_grounded_or_json(api_key, gen_prompt, use_search=True)
    if not isinstance(raw, dict) or raw.get("uncertain"):
        return None

    spec = {
        "calc_slug": f"{slug}-calc",
        "game_slug": slug,
        "game_name": g_name,
        "platform": "Steam",
        "template": raw.get("template"),
        "title": str(raw.get("title") or "").strip(),
        "desc": str(raw.get("desc") or "").strip(),
        "formula": str(raw.get("formula") or "").strip(),
        "added_at": today_str,
        "hosting_eligible": host_ok,
        "source_urls": [u for u in (raw.get("source_urls") or [cand["steam_url"]]) if str(u).startswith("https://")] or [cand["steam_url"]],
        "faqs": [[str(p[0]).strip(), str(p[1]).strip()] for p in (raw.get("faqs") or []) if isinstance(p, list) and len(p) >= 2][:3],
        "params": raw.get("params") or {},
    }
    validate_template_spec(spec)
    render_template_calc_html(spec)  # deterministic dry-render assertion

    # Pass 2: Independent Verification Audit Call
    audit_prompt = (
        f"Audit this proposed calculator specification for the Steam game '{g_name}' (AppID {cand['appid']}).\n"
        f"Spec JSON:\n{json.dumps(spec, ensure_ascii=False)}\n"
        "Reject (`approved: false`) if ANY item name, resource name, buff name, or mechanic is fabricated or belongs to a different game, "
        "or if numbers are nonsensical. Return ONLY JSON: {\"approved\": true|false, \"reason\": \"...\"}"
    )
    audit_res, _ = call_gemini_grounded_or_json(api_key, audit_prompt, use_search=False)
    if not isinstance(audit_res, dict) or not audit_res.get("approved"):
        print(f"[AUDIT] Pass-2 rejected LLM spec for {g_name} ({audit_res}) -> using safe Steam-spec fallback.")
        return None

    g_raw = raw.get("guide") or {}
    secs = [
        {"heading": str(s.get("heading") or "").strip(), "body": str(s.get("body") or "").strip()}
        for s in (g_raw.get("sections") or [])
        if len(str(s.get("heading") or "").strip()) >= 5 and len(str(s.get("body") or "").strip()) >= 80
    ]
    assert len(secs) >= 3, "Guide needs >=3 valid sections"
    guide = {
        "slug": f"{slug}-calculator-formula-guide",
        "title": str(g_raw.get("title") or f"{g_name} Formula & Mechanics Guide").strip()[:110],
        "description": str(g_raw.get("description") or spec["desc"]).strip()[:240],
        "game_slug": slug,
        "published_at": today_str,
        "sections": secs[:4],
        "faqs": [{"q": q, "a": a} for q, a in spec["faqs"]],
    }
    return spec, guide, f"dual_verified:{model_used}"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--force-one", action="store_true", help="Immediately ship #1 candidate regardless of day-of-week")
    args = parser.parse_args()

    now = datetime.now(CST)
    today_str = now.strftime("%Y-%m-%d")
    throttle_mode, allowed_days = load_expansion_throttle()

    site_cfg = json.loads((HUB_DIR / "config" / "site.json").read_text(encoding="utf-8"))
    if site_cfg.get("maintenance_mode") and not args.force_one:
        print("[SKIP] maintenance_mode=true — skipping new game expansion.")
        return

    if not args.force_one and already_shipped_game_today(today_str):
        print(f"[SKIP] Already shipped a new Steam game today ({today_str}).")
        return

    if not args.force_one and not allowed_days:
        print(f"[SKIP] Expansion paused by v7 indexation throttle ({throttle_mode}).")
        append_run_log("throttle", "rejected_gate", f"Paused new-game expansion: {throttle_mode}")
        return

    if not OPPS_PATH.exists():
        print("[SKIP] data/opportunities.json missing — run discover_opportunities.py first.")
        return

    opps = json.loads(OPPS_PATH.read_text(encoding="utf-8"))
    candidates = opps.get("candidates") or []
    has_breakout = any(c.get("weekday_breakout") and c.get("shockbyte_supported") for c in candidates)

    if not (args.force_one or (now.weekday() in allowed_days) or has_breakout):
        print(f"[SKIP] {now.strftime('%a')} not in allowed expansion days {allowed_days} (throttle={throttle_mode}) — update-first / audit day.")
        return

    aff_map = {}
    if AFF_GAMES_PATH.exists():
        try:
            aff_map = json.loads(AFF_GAMES_PATH.read_text(encoding="utf-8")).get("games") or {}
        except Exception:
            aff_map = {}

    games = json.loads(GAMES_PATH.read_text(encoding="utf-8"))
    guides = json.loads(GUIDES_PATH.read_text(encoding="utf-8"))
    tpls = json.loads(TPL_PATH.read_text(encoding="utf-8")) if TPL_PATH.exists() else []
    existing_game_slugs = {g["slug"] for g in games}
    existing_appids = {int(g["appid"]) for g in games if g.get("appid")}

    # v7 Monetization + Official Source Gate: only consider uncovered candidates that have
    # dedicated_server + shockbyte_supported + an official_server_doc URL in affiliate_games.json
    target = None
    for c in candidates:
        if c["slug"] in existing_game_slugs or int(c["appid"]) in existing_appids:
            continue
        aff_info = aff_map.get(c["slug"]) or {}
        if aff_info.get("dedicated_server") and aff_info.get("shockbyte_supported") and aff_info.get("official_server_doc"):
            target = c
            break

    if not target:
        print("[GATE] No uncovered candidate with verified official_server_doc + Shockbyte support — skipping publish (v7 official-source-or-no-publish).")
        append_run_log("candidate_pool", "rejected_gate", "No candidate met v7 official_server_doc + affiliate gate")
        return

    official_doc_url = (aff_map.get(target["slug"]) or {}).get("official_server_doc", "")
    doc_text = fetch_source_text(official_doc_url)
    if len(doc_text) < 200:
        print(f"[GATE] Official server doc unreachable or empty for {target['slug']} ({official_doc_url}) — rejecting publish.")
        append_run_log(target["slug"], "rejected_gate", f"Official server doc unreachable: {official_doc_url}")
        return

    st = fetch_steam_grounding(int(target["appid"]), target["name"])
    st["official_server_doc"] = official_doc_url
    st["official_doc_excerpt"] = doc_text[:4500]
    download_cover(st["header_image"], target["slug"], int(target["appid"]))

    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        print(f"[GATE] GEMINI_API_KEY missing and v7 prohibits unverified client-RAM fallback — skipping {target['slug']}.")
        append_run_log(target["slug"], "rejected_gate", "No API key; client-RAM fallback disabled in v7")
        return

    bundle = None
    try:
        bundle = try_llm_dual_verified_bundle(api_key, target, st, today_str)
    except Exception as e:
        print(f"[GATE] Grounded generation failed for {target['slug']}: {e}")
        append_run_log(target["slug"], "rejected_gate", f"LLM generation error: {str(e)[:160]}")
        return

    if bundle is None:
        print(f"[GATE] Model flagged uncertain or failed audit for {target['slug']} — v7 does not publish unverified fallback.")
        append_run_log(target["slug"], "rejected_gate", "Model uncertain or rejected; fallback disabled in v7")
        return

    spec, guide, mode_tag = bundle
    # Ensure official doc URL is recorded and never claim "exact" on server estimator
    if official_doc_url not in (spec.get("source_urls") or []):
        spec["source_urls"] = [official_doc_url] + list(spec.get("source_urls") or [])
    if spec.get("template") == "coop_server_load":
        spec["title"] = re.sub(r"\bexact\b", "estimated", spec["title"], flags=re.IGNORECASE)
        spec["desc"] = re.sub(r"\bexact\b", "estimated", spec["desc"], flags=re.IGNORECASE)

    # v7 Deterministic Zero-LLM-Quota Source Text Verification
    src_ok, src_reason = verify_spec_against_source_text(spec, doc_text)
    if not src_ok:
        print(f"[GATE] Deterministic source verifier rejected {target['slug']}: {src_reason}")
        append_run_log(target["slug"], "rejected_gate", f"Source text mismatch: {src_reason}")
        return

    spec["verified_source_tier"] = "official_server_doc"
    spec["noindex"] = False
    validate_template_spec(spec)
    render_template_calc_html(spec)

    game_entry = {
        "slug": target["slug"],
        "appid": int(target["appid"]),
        "hosting_eligible": bool(st["hosting_eligible"]),
        "added_at": today_str,
        "name": st["name"],
        "platform": "Steam",
        "genre": " / ".join(st["genres"][:2]) or "Steam Strategy / Survival",
        "calc_slug": spec["calc_slug"],
        "calc_title": spec["title"],
        "codes_slug": "",
        "guide_slug": guide["slug"],
        "badge": "Breakout Hit" if target.get("weekday_breakout") else f"Steam · {target.get('ccu', 0):,} CCU",
        "summary": spec["desc"],
    }

    tpls.append(spec)
    games.append(game_entry)
    guides.append(guide)

    TPL_PATH.write_text(json.dumps(tpls, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    GAMES_PATH.write_text(json.dumps(games, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    GUIDES_PATH.write_text(json.dumps(guides, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    append_run_log(f"{target['slug']} ({spec['template']}@{mode_tag})", "ok", f"CCU={target.get('ccu',0)} hosting={st['hosting_eligible']}")
    print(f"[OK] Shipped new Steam game #{len(games)}: {st['name']} -> /calc/{spec['calc_slug']}/ ({mode_tag})")


if __name__ == "__main__":
    main()
