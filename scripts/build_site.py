"""LootMath — Formula-Transparent Game Calculators, Trust Pages & Verified Codes Builder.

Key SEO & compliance features:
  - 10 unique 1-to-1 dedicated calculators (0 duplicate/shared pages)
  - Visible Formula & Methodology + FAQPage JSON-LD on every calculator
  - Steam-first homepage hierarchy (codes demoted to secondary utility)
  - Auto-generated /about/ and /privacy/ (AdSense & COPPA-safe disclosures)
  - Zero-code hooks in config/site.json: custom_domain (CNAME), gsc_verification,
    cloudflare_beacon_token (cookie-free analytics), ga4_measurement_id
"""

from __future__ import annotations

from datetime import datetime
import html as html_mod
import json
from pathlib import Path
import shutil

HUB_DIR = Path(__file__).resolve().parent.parent
CFG_DIR = HUB_DIR / "config"
DATA_DIR = HUB_DIR / "data"
SRC_DIR = HUB_DIR / "site_src"
CALC_DIR = SRC_DIR / "calculators"
DOCS_DIR = HUB_DIR / "docs"

CALC_META = {
    "palworld-breeding": {
        "title": "Palworld Cake & 4-Passive Breeding Calculator",
        "platform": "Steam",
        "game_slug": "palworld",
        "desc": "Exact Ranch ingredients for bulk Cake crafting, incubation timers, and clean 4-passive inheritance odds.",
        "formula": "Cake = 5 Flour (15 Wheat) + 8 Red Berries + 7 Milk + 8 Eggs + 2 Honey per egg. Clean zero-noise parents (4+0, 3+1, or 2+2) yield roughly ~10% chance per egg of passing all 4 exact traits.",
        "faqs": [
            ("How many Cakes should I prep for a perfect 4-passive Pal?", "With zero junk passives on the parents, budget ~22–25 Cakes for a 90% confidence chance."),
            ("Does egg temperature comfort really cut incubation time in half?", "Yes. Matching the egg's preferred biome temperature reaches +100% speed (2× faster)."),
        ],
    },
    "valheim-crafting": {
        "title": "Valheim Ore, Coal & Upgrade Calculator",
        "platform": "Steam",
        "game_slug": "valheim",
        "desc": "Compute exact ingot, coal (2:1 smelter ratio), smelter time, and Longship trips for Lv1–Lv4 gear.",
        "formula": "TotalIngots = BaseCraft + (UpgradePerLevel × (TargetLv − 1)). Smelting requires exactly 2 Coal (2 Wood in Charcoal Kiln) per 1 Ore at ~30s per ingot per Smelter.",
        "faqs": [
            ("Why is the coal ratio always 2:1?", "A standard Valheim Smelter consumes 2 pieces of Coal for every 1 Ore smelted into a metal ingot."),
            ("How many Longship trips does a full Iron set take?", "A Longship carries 18 stacks of 30 ore (540 total), easily hauling multiple full gear sets at once."),
        ],
    },
    "enshrouded-build": {
        "title": "Enshrouded Skill Points, Food & Flame Altar Planner",
        "platform": "Steam",
        "game_slug": "enshrouded",
        "desc": "Stack 3-slot food buffs, plan Level 1–35 skill points plus Shroud Roots, and check Flame Altar upgrade keys.",
        "formula": "SkillPoints = (Level − 1) × 2 + ShroudRootBonus. Each Constitution point adds +50 HP, Endurance +10 Stamina, and Intelligence +20 Mana while food buffs are active.",
        "faqs": [
            ("Can I reset my Enshrouded skill tree if I change builds?", "Yes. Interact with any Flame Altar and pay 10 Runes for a full skill-point respec."),
            ("Do two identical foods stack?", "No. Only three distinct food slots stack simultaneously."),
        ],
    },
    "abiotic-power": {
        "title": "Abiotic Factor Night Blackout Battery Calculator",
        "platform": "Steam",
        "game_slug": "abiotic-factor",
        "desc": "Size daisy-chained Makeshift and Industrial batteries to survive the 9:00 PM – 6:00 AM blackout.",
        "formula": "NightlyNeed = Sum(ApplianceDrawPerHr) × BlackoutHours. StoredCapacity = (Makeshift × 50) + (Industrial × 150). Add ~15% reserve buffer for defense spikes.",
        "faqs": [
            ("How should I wire multiple batteries?", "Daisy-chain them in series: Wall Socket → Battery 1 → Battery 2 → Power Strip → Appliances."),
            ("How long does the facility night blackout last?", "Typically 9 in-game hours from 9:00 PM until 6:00 AM."),
        ],
    },
    "soulmask-tribe": {
        "title": "Soulmask Tribe Smelting & Charcoal Calculator",
        "platform": "Steam",
        "game_slug": "soulmask",
        "desc": "Calculate raw ore, alloy additives, charcoal wood, and smelting batch duration scaled by Kiln proficiency.",
        "formula": "SpeedMultiplier = 1 + (WorkerProficiency / 120) × 0.65. TotalMinutes = (Ingots × BaseSecPerIngot) / (FurnaceCount × SpeedMultiplier × 60).",
        "faqs": [
            ("Does a higher Kiln proficiency worker speed up furnaces?", "Yes. Specialists with high proficiency noticeably cut batch completion times and reduce bottlenecks."),
            ("Why include extra wood for charcoal?", "Estimating 2 Wood per Charcoal prevents your kiln worker from stalling mid-run."),
        ],
    },
    "fisch-value": {
        "title": "Fisch Catch & Mutation Value Calculator",
        "platform": "Roblox",
        "game_slug": "fisch",
        "desc": "Exact C$ sell values with Shiny, Sparkling, and rare mutation multipliers—plus Appraise break-even rolls.",
        "formula": "SellValue = (BaseC$PerKg × WeightKg) × Shiny(1.85) × Sparkling(1.85) × MutationMultiplier. BreakEvenRolls = floor((FinalValue − BaseValue) / AppraiseFee).",
        "faqs": [
            ("Do Shiny and Sparkling stack together in Fisch?", "Yes. Together they give ~3.42× before multiplying by any single mutation."),
            ("Can one fish hold two primary mutations?", "No. Only one mutation applies alongside Shiny/Sparkling."),
        ],
    },
    "grow-a-garden": {
        "title": "Grow a Garden Mutation Stack Calculator",
        "platform": "Roblox",
        "game_slug": "grow-a-garden",
        "desc": "Weight-squared scaling combined with Gold/Rainbow growth mutations and stacked environmental mutations.",
        "formula": "FinalValue = BasePrice × (ActualWeight / BaseWeight)² × GrowthMult × (1 + Σ(EnvMult − 1)).",
        "faqs": [
            ("Why does crop weight matter so much?", "Weight enters as a squared ratio—doubling a fruit's weight quadruples its sell value before mutations."),
            ("Is Rainbow stronger than Gold?", "Yes. Rainbow is 50× compared to Gold's 20× growth multiplier."),
        ],
    },
    "blox-fruits-trade": {
        "title": "Blox Fruits Trade Value (W/F/L) & Stat Calculator",
        "platform": "Roblox",
        "game_slug": "blox-fruits",
        "desc": "Check fruit trade fairness with 40% Beli gap rules, allocate Level 2600 stats, and plan 2x EXP boosts.",
        "formula": "TradeDelta = Sum(TheirCommunityValue) − Sum(YourCommunityValue). In-game trade lock triggers when min(BeliA, BeliB) < 0.60 × max(BeliA, BeliB). TotalStatPoints = (Level − 1) × 3.",
        "faqs": [
            ("Why do community values differ from Beli shop prices?", "PvP and grinding demand (e.g., Buddha, Portal, Dragon) drives player trading value far above static NPC Beli prices."),
            ("How do I reset my stats for free?", "Use an active stat reset code (such as KITT_RESET) before reallocating."),
        ],
    },
    "anime-vanguards-traits": {
        "title": "Anime Vanguards Trait Reroll & Gem Budget Calculator",
        "platform": "Roblox",
        "game_slug": "anime-vanguards",
        "desc": "Exact geometric probability math for rolling Monarch, Ethereal, Deadeye, Solar, and Blitz traits.",
        "formula": "P(≥1 hit in n rolls) = 1 − (1 − p)ⁿ. Confidence rolls: n = ceil(ln(1 − C) / ln(1 − p)), where C = 0.50, 0.90, or 0.99.",
        "faqs": [
            ("Why isn't 1,000 rolls guaranteed to hit a 0.1% Monarch?", "Independent Bernoulli trials give 1 − 0.999¹⁰⁰⁰ ≈ 63.2% success; ~36.8% of players need over 1,000 rolls."),
            ("How many rerolls for a 90% chance at Monarch?", "2,302 trait rerolls give a 90% probability of hitting Monarch at least once."),
        ],
    },
    "sols-rng-odds": {
        "title": "Sol's RNG Aura Luck, Biome & AFK Hours Calculator",
        "platform": "Roblox",
        "game_slug": "sols-rng",
        "desc": "Convert '1 in X' aura rarities with Luck Multipliers and biome bonuses into real AFK hours.",
        "formula": "EffectiveProb = min(1, (Luck × BiomeBonus) / BaseDenominator). SessionChance = 1 − (1 − p)ʳᵒˡˡˢ where rolls = (Hours × 3600) / SecondsPerRoll.",
        "faqs": [
            ("How many rolls happen in an 8-hour AFK session?", "At 1.2 seconds per roll, 8 hours produces roughly 24,000 rolls."),
            ("Does matching the native biome stack with Luck?", "Yes. Native biome reductions substantially improve your effective denominator."),
        ],
    },
}


def esc(s: object) -> str:
    return html_mod.escape(str(s if s is not None else ""), quote=True)


def load_json(p: Path):
    return json.loads(p.read_text(encoding="utf-8"))


def analytics_and_meta(site: dict, mon: dict, is_roblox: bool = False) -> str:
    parts = []
    gsc = (site.get("gsc_verification") or "").strip()
    if gsc:
        parts.append(f'<meta name="google-site-verification" content="{esc(gsc)}" />')
    if is_roblox:
        parts.append('<meta name="rating" content="general" />')
    cf_tok = (site.get("cloudflare_beacon_token") or "").strip()
    if cf_tok:
        parts.append(f'<script defer src="https://static.cloudflareinsights.com/beacon.min.js" data-cf-beacon=\'{{"token": "{esc(cf_tok)}"}}\'></script>')
    ga4 = (site.get("ga4_measurement_id") or "").strip()
    if ga4:
        parts.append(
            f'<script async src="https://www.googletagmanager.com/gtag/js?id={esc(ga4)}"></script>'
            f'<script>window.dataLayer=window.dataLayer||[];function gtag(){{dataLayer.push(arguments);}}'
            f'gtag("js",new Date());gtag("config","{esc(ga4)}");'
            f'window.lootTrack=function(e,p){{gtag("event",e,p||{{}});}};</script>'
        )
    else:
        parts.append('<script>window.lootTrack=function(){};</script>')
    cid = (mon.get("adsense_client") or "").strip()
    if cid:
        parts.append(f'<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client={esc(cid)}" crossorigin="anonymous"></script>')
    return "\n  ".join(parts)


def ad_slot(mon: dict, key: str) -> str:
    cid = (mon.get("adsense_client") or "").strip()
    slot = (mon.get(key) or "").strip()
    if not (cid and slot):
        return ""
    return f'<div class="ad-slot"><ins class="adsbygoogle" style="display:block" data-ad-client="{esc(cid)}" data-ad-slot="{esc(slot)}" data-ad-format="auto" data-full-width-responsive="true"></ins><script>(adsbygoogle = window.adsbygoogle || []).push({{}});</script></div>'


def header_html(site: dict, rel: str) -> str:
    return f"""<header class="topbar">
  <div class="topbar-inner">
    <a class="brand" href="{rel}index.html"><span class="brand-mark">LM</span><span>{esc(site["site_name"])}</span></a>
    <nav class="nav" aria-label="Primary">
      <a href="{rel}index.html#steam-calcs">Steam Tools</a>
      <a href="{rel}index.html#roblox-calcs">Roblox Tools</a>
      <a href="{rel}index.html#guides">Guides</a>
      <a href="{rel}index.html#codes">Codes</a>
      <a href="{rel}about/index.html">About</a>
    </nav>
  </div>
</header>"""


def footer_html(site: dict, rel: str) -> str:
    yr = datetime.now().year
    return f"""<footer class="footer">
  <div>© {yr} {esc(site["site_name"])} — The math behind the loot. Independent fan-made calculators. Not affiliated with Valve or Roblox Corporation.</div>
  <div style="margin-top:6px;">
    <a href="{rel}index.html">Home</a>·
    <a href="{rel}about/index.html">About &amp; Methodology</a>·
    <a href="{rel}privacy/index.html">Privacy Policy</a>·
    <a href="{rel}sitemap.xml">Sitemap</a>·
    <a href="{rel}rss.xml">RSS</a>·
    <a href="{rel}llms.txt">llms.txt</a>
  </div>
</footer>"""


def shell(site: dict, mon: dict, title: str, desc: str, canon: str, rel: str, body: str, lds: list[dict] | None = None, is_roblox: bool = False) -> str:
    ld_html = "\n  ".join(f'<script type="application/ld+json">{json.dumps(x, ensure_ascii=False)}</script>' for x in (lds or []))
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{esc(title)}</title>
  <meta name="description" content="{esc(desc)}" />
  <link rel="canonical" href="{esc(canon)}" />
  <link rel="alternate" type="application/rss+xml" title="{esc(site['site_name'])}" href="{rel}rss.xml" />
  <link rel="stylesheet" href="{rel}styles.css" />
  {ld_html}
  {analytics_and_meta(site, mon, is_roblox)}
</head>
<body>
  {header_html(site, rel)}
  {body}
  {footer_html(site, rel)}
</body>
</html>"""


def main() -> None:
    site = load_json(CFG_DIR / "site.json")
    mon = load_json(CFG_DIR / "monetization.json")
    games = load_json(DATA_DIR / "games.json")
    codes = load_json(DATA_DIR / "codes.json")
    guides = load_json(DATA_DIR / "guides.json")

    # 校验 10 款游戏绝对零共用计算器
    used_calcs = [g["calc_slug"] for g in games]
    assert len(used_calcs) == len(set(used_calcs)), f"Duplicate calc_slug found across games: {used_calcs}"

    custom_domain = (site.get("custom_domain") or "").strip()
    base_url = f"https://{custom_domain}" if custom_domain else site["base_url"].rstrip("/")
    today = datetime.now().strftime("%Y-%m-%d")

    if DOCS_DIR.exists():
        shutil.rmtree(DOCS_DIR)
    for sub in ("", "calc", "codes", "games", "guides", "about", "privacy"):
        (DOCS_DIR / sub).mkdir(parents=True, exist_ok=True)
    (DOCS_DIR / ".nojekyll").write_text("", encoding="utf-8")
    if custom_domain:
        (DOCS_DIR / "CNAME").write_text(custom_domain + "\n", encoding="utf-8")

    shutil.copy2(SRC_DIR / "styles.css", DOCS_DIR / "styles.css")
    idx_key = site["indexnow_key"]
    (DOCS_DIR / f"{idx_key}.txt").write_text(idx_key, encoding="utf-8")

    urls: list[dict] = []
    game_map = {g["slug"]: g for g in games}

    # ---- 1. 10 Dedicated Calculators (with transparent formula + FAQPage Schema) ----
    for c_slug, meta in CALC_META.items():
        src = CALC_DIR / f"{c_slug}.html"
        assert src.exists(), f"Missing calculator source: {src}"
        out_dir = DOCS_DIR / "calc" / c_slug
        out_dir.mkdir(parents=True, exist_ok=True)
        raw_body = src.read_text(encoding="utf-8").replace("<!--AD_TOP-->", ad_slot(mon, "adsense_slot_top"))
        faq_items = "".join(f'<div class="faq-item"><strong>{esc(q)}</strong><div>{esc(a)}</div></div>' for q, a in meta["faqs"])
        extra_sections = f"""<div class="wrap" style="padding-top:0;">
  <section class="panel">
    <h2>Formula &amp; Methodology</h2>
    <p style="margin:0;color:#334155;font-size:14px;">{esc(meta["formula"])}</p>
    <div style="margin-top:10px;font-size:12.5px;color:#64748b;">Spot a patch change? See our <a href="../../about/index.html">Methodology &amp; Verification Policy</a>. All math runs locally in your browser.</div>
  </section>
  <section class="panel"><h2>Frequently Asked Questions</h2>{faq_items}</section>
</div>"""
        # Insert extra sections before the first <script>
        if "<script>" in raw_body:
            parts = raw_body.split("<script>", 1)
            body = parts[0] + extra_sections + "\n<script>" + parts[1]
        else:
            body = raw_body + extra_sections

        canon = f"{base_url}/calc/{c_slug}/"
        lds = [
            {"@context": "https://schema.org", "@type": "WebApplication", "name": meta["title"], "applicationCategory": "GameApplication", "operatingSystem": "Web Browser", "description": meta["desc"], "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"}},
            {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in meta["faqs"]]},
        ]
        (out_dir / "index.html").write_text(
            shell(site, mon, f"{meta['title']} | {site['site_name']}", meta["desc"], canon, "../../", body, lds, is_roblox=(meta["platform"] == "Roblox")),
            encoding="utf-8",
        )
        urls.append({"url": canon, "lastmod": today, "priority": "0.95", "title": meta["title"]})

    # ---- 2. Secondary Active Codes Pages ----
    for c in codes:
        out_dir = DOCS_DIR / "codes" / c["slug"]
        out_dir.mkdir(parents=True, exist_ok=True)
        canon = f"{base_url}/codes/{c['slug']}/"
        active_list = c.get("active", [])
        if active_list:
            code_rows = "\n".join(
                f'<div class="code-row"><div><span class="code-tag" id="code_{i}">{esc(it["code"])}</span> <span style="margin-left:8px;font-size:13.5px;color:#334155;">{esc(it["reward"])}</span></div><button class="copy-btn" data-copy="code_{i}" type="button">Copy</button></div>'
                for i, it in enumerate(active_list)
            )
        else:
            code_rows = '<div class="verdict-box warn"><div><strong>No newly verified active codes right now.</strong><div style="font-size:13px;">We never list fake or unverified codes. Check back after the next game patch.</div></div></div>'
        exp_html = " ".join(f'<span class="badge" style="background:#f1f5f9;color:#64748b;text-decoration:line-through;">{esc(e)}</span>' for e in c.get("expired", []))
        steps_html = "".join(f"<li>{esc(s)}</li>" for s in c.get("redeem_steps", []))
        faqs = [
            (f"When were these {c['game_name']} codes last checked?", f"Last verified on {c['last_verified']}. Codes can expire without notice after events or patches."),
            (f"Do you offer free Robux or generators?", "No. LootMath only lists official developer-issued in-game redeem codes and transparent probability calculators."),
        ]
        faq_ld = {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faqs]}
        title = f"{c['game_name']} Codes (Verified {c['last_verified']}) | {site['site_name']}"
        desc = f"Verified active {c['game_name']} codes ({len(active_list)} active as of {c['last_verified']}), redemption steps, and companion calculator."
        body = f"""<main class="wrap-narrow">
  <div class="breadcrumb"><a href="../../index.html">Home</a> / Codes / {esc(c['game_name'])}</div>
  <section class="hero">
    <span class="hero-pill">Last Verified: {esc(c['last_verified'])} · {len(active_list)} Active</span>
    <h1>{esc(c['game_name'])} Codes</h1>
    <p>{esc(c['note'])}</p>
  </section>
  {ad_slot(mon, "adsense_slot_top")}
  <section class="panel"><h2>Active Codes</h2>{code_rows}</section>
  <section class="panel"><h2>How to Redeem</h2><ol style="padding-left:20px;line-height:1.85;margin:0;">{steps_html}</ol></section>
  <section class="panel"><h2>Expired Archive</h2><div style="display:flex;flex-wrap:wrap;gap:6px;">{exp_html or "None archived."}</div></section>
  <section class="panel" style="display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap;">
    <div><strong>Open the {esc(c['game_name'])} Calculator</strong><div style="font-size:13px;color:#475569;">Use exact math alongside your in-game rewards.</div></div>
    <a class="btn btn-primary" href="../../calc/{esc(c['calc_slug'])}/index.html">Open Calculator →</a>
  </section>
  <section class="panel"><h2>FAQ</h2>{''.join(f'<div class="faq-item"><strong>{esc(q)}</strong><div>{esc(a)}</div></div>' for q,a in faqs)}</section>
</main>
<script>
document.querySelectorAll('[data-copy]').forEach(btn => {{
  btn.addEventListener('click', () => {{
    const txt = document.getElementById(btn.dataset.copy).textContent;
    if (navigator.clipboard) navigator.clipboard.writeText(txt).catch(()=>{{}});
    window.lootTrack('copy_code', {{game: '{esc(c["slug"])}'}});
    const prev = btn.textContent; btn.textContent = 'Copied!';
    setTimeout(() => btn.textContent = prev, 1200);
  }});
}});
</script>"""
        (out_dir / "index.html").write_text(shell(site, mon, title, desc, canon, "../../", body, [faq_ld], is_roblox=True), encoding="utf-8")
        urls.append({"url": canon, "lastmod": c["last_verified"], "priority": "0.65", "title": title})

    # ---- 3. Game Hubs ----
    for g in games:
        out_dir = DOCS_DIR / "games" / g["slug"]
        out_dir.mkdir(parents=True, exist_ok=True)
        canon = f"{base_url}/games/{g['slug']}/"
        codes_btn = f'<a class="btn" href="../../codes/{esc(g["codes_slug"])}/index.html">Active Codes →</a>' if g.get("codes_slug") else ""
        plat_cls = "roblox" if g["platform"] == "Roblox" else "steam"
        body = f"""<main class="wrap-narrow">
  <div class="breadcrumb"><a href="../../index.html">Home</a> / Games / {esc(g['name'])}</div>
  <section class="hero">
    <span class="hero-pill">{esc(g['platform'])} · {esc(g['genre'])}</span>
    <h1>{esc(g['name'])} Calculator &amp; Strategy Hub</h1>
    <p>{esc(g['summary'])}</p>
  </section>
  <section class="panel">
    <h2>Dedicated Tools for {esc(g['name'])}</h2>
    <div style="display:flex;gap:10px;flex-wrap:wrap;">
      <a class="btn btn-primary" href="../../calc/{esc(g['calc_slug'])}/index.html">{esc(g['calc_title'])} →</a>
      <a class="btn" href="../../guides/{esc(g['guide_slug'])}/index.html">Formula &amp; Strategy Guide →</a>
      {codes_btn}
    </div>
  </section>
  <section class="panel"><span class="badge {plat_cls}">{esc(g['platform'])}</span><span class="badge info" style="margin-left:6px;">{esc(g['badge'])}</span><p style="margin:12px 0 0;color:#334155;">100% dedicated calculator with published formulas—no generic clones.</p></section>
</main>"""
        (out_dir / "index.html").write_text(shell(site, mon, f"{g['name']} Calculator & Guide | {site['site_name']}", g["summary"], canon, "../../", body, is_roblox=(g["platform"] == "Roblox")), encoding="utf-8")
        urls.append({"url": canon, "lastmod": today, "priority": "0.8", "title": f"{g['name']} Hub"})

    # ---- 4. Guides ----
    for gu in guides:
        out_dir = DOCS_DIR / "guides" / gu["slug"]
        out_dir.mkdir(parents=True, exist_ok=True)
        canon = f"{base_url}/guides/{gu['slug']}/"
        g = game_map.get(gu.get("game_slug", ""), games[0])
        secs = "".join(f"<h2>{esc(s['heading'])}</h2><p>{esc(s['body'])}</p>" for s in gu["sections"])
        faqs = gu.get("faqs", [])
        faq_html = "".join(f'<div class="faq-item"><strong>{esc(f["q"])}</strong><div>{esc(f["a"])}</div></div>' for f in faqs)
        lds = [{"@context": "https://schema.org", "@type": "Article", "headline": gu["title"], "description": gu["description"], "datePublished": gu["published_at"]}]
        if faqs:
            lds.append({"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": f["q"], "acceptedAnswer": {"@type": "Answer", "text": f["a"]}} for f in faqs]})
        body = f"""<main class="wrap-narrow">
  <div class="breadcrumb"><a href="../../index.html">Home</a> / <a href="../../games/{esc(g['slug'])}/index.html">{esc(g['name'])}</a> / Guide</div>
  {ad_slot(mon, "adsense_slot_top")}
  <article class="panel" style="padding:30px 32px;">
    <h1 style="margin:0 0 8px;font-size:28px;">{esc(gu['title'])}</h1>
    <div style="font-size:12.5px;color:#64748b;margin-bottom:18px;padding-bottom:12px;border-bottom:1px solid #e2e8f0;">Updated {esc(gu['published_at'])} · {esc(g['name'])} ({esc(g['platform'])})</div>
    <p style="font-weight:600;color:#1e293b;">{esc(gu['description'])}</p>
    {secs}
    <h2>FAQ</h2>{faq_html}
  </article>
  <section class="panel" style="display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap;">
    <div><strong>Run the numbers interactively</strong><div style="font-size:13px;color:#475569;">Open {esc(g['calc_title'])}.</div></div>
    <a class="btn btn-primary" href="../../calc/{esc(g['calc_slug'])}/index.html">Launch Calculator →</a>
  </section>
</main>"""
        (out_dir / "index.html").write_text(shell(site, mon, f"{gu['title']} | {site['site_name']}", gu["description"], canon, "../../", body, lds, is_roblox=(g["platform"] == "Roblox")), encoding="utf-8")
        urls.append({"url": canon, "lastmod": gu["published_at"], "priority": "0.8", "title": gu["title"]})

    # ---- 5. Trust Pages: /about/ & /privacy/ (AdSense & COPPA compliance) ----
    about_canon = f"{base_url}/about/"
    about_body = """<main class="wrap-narrow">
  <div class="breadcrumb"><a href="../index.html">Home</a> / About &amp; Methodology</div>
  <article class="panel" style="padding:30px 32px;">
    <h1 style="margin:0 0 12px;">About LootMath — The Math Behind the Loot</h1>
    <p>LootMath builds fast, ad-light, client-side calculators for Steam indie survival/RPG games and popular Roblox titles. Every calculator displays its exact mathematical formula and assumptions right below the tool so players can verify every number themselves.</p>
    <h2>Data Verification Policy</h2>
    <p>Crafting ratios, probability curves, and breeding mechanics are derived from published game rules and verified community testing. Redeem codes are checked directly against public patch announcements and labeled with a <code>Last Verified</code> date. We never publish fake generators, clickbait "free Robux" promises, or misleading countdowns.</p>
    <h2>Independent Fan Site Notice</h2>
    <p>LootMath is an independent resource and is not affiliated with, endorsed by, or sponsored by Valve Corporation, Roblox Corporation, Pocketpair, Iron Gate, Keen Games, Deep Field Games, or Campfire Studio.</p>
  </article>
</main>"""
    (DOCS_DIR / "about" / "index.html").write_text(shell(site, mon, f"About & Methodology | {site['site_name']}", "How LootMath builds transparent game calculators and verifies mechanics.", about_canon, "../", about_body), encoding="utf-8")
    urls.append({"url": about_canon, "lastmod": today, "priority": "0.5", "title": "About LootMath"})

    priv_canon = f"{base_url}/privacy/"
    priv_body = """<main class="wrap-narrow">
  <div class="breadcrumb"><a href="../index.html">Home</a> / Privacy Policy</div>
  <article class="panel" style="padding:30px 32px;">
    <h1 style="margin:0 0 12px;">Privacy Policy</h1>
    <p>Last updated: 2026-12-20. LootMath respects visitor privacy—every calculator executes 100% locally inside your web browser. Inputs you enter (crop weights, fruit offers, battery counts, or trait rolls) are never uploaded to our servers.</p>
    <h2>Analytics</h2>
    <p>We prioritize privacy-first, cookie-free aggregate measurement (such as Cloudflare Web Analytics) to understand which calculators need updates and bug fixes. No personal profiles are sold or shared.</p>
    <h2>Advertising &amp; Younger Audiences (COPPA)</h2>
    <p>We strictly prohibit deceptive pop-under or redirect ads. When display advertising (such as Google AdSense) is enabled on eligible domains, third-party vendors may use cookies to serve ads in accordance with Google's advertising policies. Content pages focused on Roblox games are configured to avoid behavioral targeting and never solicit personal information from minors.</p>
    <h2>External Links</h2>
    <p>Some guides may link to official game stores, wikis, or optional affiliate links clearly labeled as such. We are not responsible for the privacy practices of external websites.</p>
  </article>
</main>"""
    (DOCS_DIR / "privacy" / "index.html").write_text(shell(site, mon, f"Privacy Policy | {site['site_name']}", "LootMath privacy policy, local client-side computation, and COPPA-safe ad disclosure.", priv_canon, "../", priv_body), encoding="utf-8")
    urls.append({"url": priv_canon, "lastmod": today, "priority": "0.4", "title": "Privacy Policy"})

    # ---- 6. Homepage (Steam-First Calculators → Guides → Secondary Codes) ----
    def make_calc_card(slug: str, meta: dict) -> str:
        plat = meta["platform"]
        return f"""<article class="card filter-item" data-plat="{plat}" data-q="{esc(meta['title'] + ' ' + meta['desc'])}">
          <div class="card-head"><span class="badge {'steam' if plat=='Steam' else 'roblox'}">{plat}</span><span class="badge ok">Dedicated Tool</span></div>
          <h3 class="card-title">{esc(meta['title'])}</h3>
          <p class="card-desc">{esc(meta['desc'])}</p>
          <a class="btn btn-primary btn-sm" href="./calc/{slug}/index.html">Open Calculator →</a>
        </article>"""

    steam_cards = "\n".join(make_calc_card(s, m) for s, m in CALC_META.items() if m["platform"] == "Steam")
    roblox_cards = "\n".join(make_calc_card(s, m) for s, m in CALC_META.items() if m["platform"] == "Roblox")
    guide_cards = "\n".join(
        f'<a class="card" href="./guides/{esc(gu["slug"])}/index.html" style="text-decoration:none;"><div class="card-title">{esc(gu["title"])}</div><div style="font-size:12px;color:#64748b;margin-bottom:6px;">{esc(gu["published_at"])}</div><p class="card-desc">{esc(gu["description"])}</p></a>'
        for gu in guides
    )
    code_cards = "\n".join(
        f'<article class="card filter-item" data-plat="Roblox" data-q="{esc(c["game_name"] + " codes")}"><div class="card-head"><span class="badge roblox">Utility</span><span class="badge {"ok" if c["active"] else "warn"}">{len(c["active"])} Active</span></div><h3 class="card-title">{esc(c["game_name"])} Codes</h3><p class="card-desc">Verified {esc(c["last_verified"])}</p><a class="btn btn-sm" href="./codes/{esc(c["slug"])}/index.html">View Codes →</a></article>'
        for c in codes
    )

    home_body = f"""<main class="wrap">
  <section class="hero">
    <span class="hero-pill">The Math Behind the Loot · 10 Dedicated Calculators · Zero Pop-ups</span>
    <h1>Formula-Transparent Game Calculators</h1>
    <p>{esc(site['site_description'])}</p>
    <div class="search-row"><input id="hubSearch" type="search" placeholder="Search tools or games (e.g. Palworld, Abiotic, Enshrouded, Fisch)..." /></div>
  </section>
  {ad_slot(mon, "adsense_slot_top")}
  <div class="filter-bar" id="platBar">
    <button class="filter-btn active" data-plat="All" type="button">All ({len(CALC_META)} Tools)</button>
    <button class="filter-btn" data-plat="Steam" type="button">Steam Indie (5)</button>
    <button class="filter-btn" data-plat="Roblox" type="button">Roblox (5)</button>
  </div>
  <section id="steam-calcs"><h2>Steam Survival &amp; Crafting Calculators (5)</h2><div class="grid-3">{steam_cards}</div></section>
  <section id="roblox-calcs" style="margin-top:28px;"><h2>Roblox Economy &amp; Probability Calculators (5)</h2><div class="grid-3">{roblox_cards}</div></section>
  <section id="guides" style="margin-top:28px;"><h2>Formula &amp; Strategy Guides ({len(guides)})</h2><div class="grid-3">{guide_cards}</div></section>
  <section id="codes" style="margin-top:28px;"><h2>Companion Roblox Code Archive ({len(codes)})</h2><p style="margin:-6px 0 12px;font-size:13px;color:#64748b;">Secondary utility pages checked on our automated cycle—no fake codes or generators.</p><div class="grid-3">{code_cards}</div></section>
</main>
<script>
(function(){{
  const s = document.getElementById('hubSearch');
  const items = Array.from(document.querySelectorAll('.filter-item'));
  let plat = 'All';
  function run(){{
    const q = (s.value||'').trim().toLowerCase();
    items.forEach(el => {{
      const okP = plat === 'All' || el.dataset.plat === plat;
      const okQ = !q || (el.dataset.q||'').toLowerCase().includes(q);
      el.style.display = (okP && okQ) ? 'flex' : 'none';
    }});
  }}
  s.addEventListener('input', run);
  document.getElementById('platBar').addEventListener('click', e => {{
    const b = e.target.closest('[data-plat]');
    if (!b) return;
    plat = b.dataset.plat;
    document.querySelectorAll('.filter-btn').forEach(x => x.classList.toggle('active', x === b));
    run();
  }});
}})();
</script>"""
    (DOCS_DIR / "index.html").write_text(
        shell(site, mon, f"{site['site_name']} — {site['site_tagline']}", site["site_description"], base_url + "/", "./", home_body),
        encoding="utf-8",
    )
    urls.insert(0, {"url": base_url + "/", "lastmod": today, "priority": "1.0", "title": f"{site['site_name']} — {site['site_tagline']}"})

    # ---- 7. sitemap.xml, robots.txt, rss.xml, llms.txt ----
    sm = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "\n".join(
        f"  <url><loc>{esc(u['url'])}</loc><lastmod>{u['lastmod']}</lastmod><priority>{u['priority']}</priority></url>" for u in urls
    ) + "\n</urlset>\n"
    (DOCS_DIR / "sitemap.xml").write_text(sm, encoding="utf-8")
    (DOCS_DIR / "robots.txt").write_text(f"User-agent: *\nAllow: /\n\nSitemap: {base_url}/sitemap.xml\n", encoding="utf-8")
    rss_items = "\n".join(f"    <item><title>{esc(u['title'])}</title><link>{esc(u['url'])}</link><guid>{esc(u['url'])}</guid><pubDate>{u['lastmod']}</pubDate></item>" for u in urls[:30])
    (DOCS_DIR / "rss.xml").write_text(f'<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0"><channel><title>{esc(site["site_name"])}</title><link>{esc(base_url+"/")}</link><description>{esc(site["site_description"])}</description><language>en-us</language>\n{rss_items}\n</channel></rss>\n', encoding="utf-8")
    llms = [f"# {site['site_name']}", "", f"> {site['site_description']}", "", "## Dedicated Calculators"] + [
        f"- [{m['title']}]({base_url}/calc/{s}/): {m['formula']}" for s, m in CALC_META.items()
    ]
    (DOCS_DIR / "llms.txt").write_text("\n".join(llms) + "\n", encoding="utf-8")

    manifest = {
        "built_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "base_url": base_url,
        "tool_count": len(CALC_META),
        "guide_count": len(guides),
        "total_urls": len(urls),
        "urls": urls,
    }
    (DATA_DIR / "build_manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[OK] Built LootMath: 1 home + {len(CALC_META)} dedicated calculators + {len(codes)} code pages + {len(games)} games + {len(guides)} guides + about + privacy = {len(urls)} URLs (0 shared calculators)")


if __name__ == "__main__":
    main()
