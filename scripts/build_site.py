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

from datetime import datetime, timedelta
import hashlib
import html as html_mod
import json
from pathlib import Path
import shutil
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from calc_templates import render_template_calc_html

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
    "server-ram-calc": {
        "title": "Steam Co-op Server RAM & Spec Calculator",
        "platform": "Steam",
        "game_slug": "server-ram-calc",
        "desc": "Estimate exact dedicated server RAM (GB), vCPU cores, and crash headroom for Palworld, Valheim, Enshrouded, Abiotic Factor, and Soulmask.",
        "formula": "PeakGB = (BaseWorldGB + Players × PerPlayerGB) × ModFactor × WorldAgeFactor. Recommended plan rounds up PeakGB × 1.10 to standard hosting tiers (4–64 GB).",
        "faqs": [
            ("How much RAM does an 8-player Palworld dedicated server need?", "An 8-player mid-game Palworld world peaks near 18–21 GB RAM; a 24 GB plan with daily auto-restarts prevents UE5 out-of-memory crashes."),
            ("Why does Valheim need much less RAM than Palworld or Enshrouded?", "Valheim runs a lightweight Unity dedicated server (~3 GB base + 0.25 GB/player), whereas UE5 and voxel worlds hold far more world state in RAM."),
        ],
    },
    "core-keeper-mining": {
        "title": "Core Keeper Mining Damage & Drill Calculator",
        "platform": "Steam",
        "game_slug": "core-keeper",
        "desc": "Compute exact biome wall hits, 1,800-ore boulder Scarlet Drill depletion timers, and Smelter ratios.",
        "formula": "HitsToBreak = ceil(WallHP / MiningDamage). DrillOrePerHr = Drills × 360 (1 ore / 10s). SmeltersNeeded = ceil(DrillOrePerHr / 300).",
        "faqs": [
            ("How many Drills can fit around one Core Keeper ore boulder?", "Up to 8 Drills fit around a standard 2×2 boulder, yielding 2,880 ore/hr and emptying ~1,800 ore in ~38 minutes."),
            ("How many Smelters keep up with 8 Drills?", "At ~300 bars/hr per Smelter, 10 Smelters keep pace with an 8-drill boulder without belt backups."),
        ],
    },
    "v-rising-servant-calc": {
        "title": "V Rising Servant Expertise & Hunt Calculator",
        "platform": "Steam",
        "game_slug": "v-rising",
        "desc": "Plan castle servant hunts with gear level, Expertise %, region/blood bonuses, and 2h–24h loot scaling.",
        "formula": "EffectivePower = (GearLevel × 10 + TraitBonus) × (1 + Expertise%) × SquadFactor + DurationBonus.",
        "faqs": [
            ("Do servant hunts progress while offline on a dedicated server?", "Yes. On a 24/7 dedicated server, 16h and 24h hunts tick down continuously even when no clan members are online."),
            ("Why prioritize 90–100% Blood Quality servants?", "Higher blood quality rolls much higher Servant Expertise %, boosting both Hunt Power and mission loot yield."),
        ],
    },
    "risk-of-rain-2-proc": {
        "title": "Risk of Rain 2 Proc & Tougher Times Calculator",
        "platform": "Steam",
        "game_slug": "risk-of-rain-2",
        "desc": "Exact Tougher Times hyperbolic block odds, Effective HP scaling, Crit breakpoints, and survivor Proc Coefficients.",
        "formula": "BlockChance = 1 − 1 / (1 + 0.15 × n), EffectiveHP = 1 + 0.15 × n, EffectiveProc = min(100%, ItemChance × SkillProcCoeff).",
        "faqs": [
            ("What block chance does 10 Tougher Times give?", "Exactly 60.0% block chance (2.50× Effective HP) via the hyperbolic formula 1 − 1 / (1 + 1.5)."),
            ("How many Lens-Maker's Glasses reach 100% Crit?", "Survivors have 1% base crit, so 10 Glasses (or 9 Glasses + Predatory Instincts + Harvester's Scythe) hits 100%."),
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
    if ga4 and not is_roblox:
        eea_regions = '["AT","BE","BG","HR","CY","CZ","DK","EE","FI","FR","DE","GR","HU","IE","IT","LV","LT","LU","MT","NL","PL","PT","RO","SK","SI","ES","SE","IS","LI","NO","GB","CH"]'
        parts.append(
            f'<script>window.dataLayer=window.dataLayer||[];function gtag(){{dataLayer.push(arguments);}}'
            f'gtag("consent","default",{{"ad_storage":"denied","analytics_storage":"denied","ad_user_data":"denied","ad_personalization":"denied","region":{eea_regions}}});'
            f'</script>'
            f'<script async src="https://www.googletagmanager.com/gtag/js?id={esc(ga4)}"></script>'
            f'<script>gtag("js",new Date());gtag("config","{esc(ga4)}",{{"allow_google_signals":false,"allow_ad_personalization_signals":false}});'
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


GAME_SERVER_RAM_HINTS = {
    "Palworld": "Typical 4–8 player Palworld co-op worlds need 16–24 GB RAM for smooth UE5 performance.",
    "Valheim": "A 4–6 GB dedicated server comfortably hosts 6–10 Vikings with zero tether lag.",
    "Enshrouded": "Voxel bases scale fast—plan 12–16 GB RAM for 4–10 Flameborn exploring together.",
    "Abiotic Factor": "6–8 GB RAM keeps 4–8 scientists, turrets, and facility sectors running 24/7.",
    "Soulmask": "12–16 GB RAM prevents tick-rate drops once your tribe automates multiple bases.",
    "Core Keeper": "4–6 GB RAM keeps automated drill farms and 4–8 underground explorers running 24/7.",
    "V Rising": "8–12 GB RAM lets your castle servant hunts tick down continuously 24/7 while your clan is offline.",
    "Risk of Rain 2": "Host lag-free co-op survival & modding sessions with dedicated hardware.",
}


def server_affiliate_box(mon: dict, game_name: str, is_steam: bool, rel: str = "../../", hosting_eligible: bool = True) -> str:
    if not is_steam:
        return ""
    slug_tag = "".join(ch if ch.isalnum() else "-" for ch in game_name.lower()).strip("-")
    if not hosting_eligible:
        deals_url = (mon.get("game_deals_affiliate_url") or "").strip()
        deals_lbl = (mon.get("game_deals_affiliate_label") or "Compare Verified Steam Deals").strip()
        if deals_url:
            sep_d = "&" if "?" in deals_url else "?"
            tr_deals = f"{deals_url}{sep_d}utm_source=lootmath&utm_campaign=deals-{slug_tag}"
            return f"""<section class="panel" style="display:flex;justify-content:space-between;align-items:center;gap:14px;flex-wrap:wrap;border-top:2px solid #38bdf8;">
  <div>
    <span class="badge info" style="margin-bottom:6px;">Steam Edition &amp; DLC Deals</span>
    <div><strong>Looking for {esc(game_name)} or expansions on Steam?</strong></div>
    <div style="font-size:12px;color:var(--subtle);margin-top:4px;">Affiliate partner link — supports LootMath at no extra cost.</div>
  </div>
  <a class="btn btn-primary btn-sm" href="{esc(tr_deals)}" target="_blank" rel="sponsored nofollow noopener noreferrer" onclick="window.lootTrack('affiliate_click',{{type:'game_deals',game:'{esc(game_name)}'}})">{esc(deals_lbl)} →</a>
</section>"""
        return f"""<section class="panel" style="display:flex;justify-content:space-between;align-items:center;gap:14px;flex-wrap:wrap;">
  <div>
    <span class="badge steam" style="margin-bottom:6px;">Co-op Server Tools</span>
    <div><strong>Also running Palworld, Valheim, Enshrouded, or V Rising with friends?</strong></div>
    <div style="font-size:13px;color:var(--muted);margin-top:3px;">Estimate exact dedicated server RAM (4–64 GB) and compare co-op hosting specs.</div>
  </div>
  <a class="btn btn-sm btn-primary" href="{rel}calc/server-ram-calc/index.html">Open Server RAM Sizer →</a>
</section>"""
    url = (mon.get("server_host_affiliate_url") or "").strip()
    if not url:
        return ""
    label = (mon.get("server_host_affiliate_label") or "Host a Dedicated Multiplayer Server").strip()
    note = (mon.get("server_host_affiliate_note") or "Affiliate partner link — supports LootMath at no extra cost.").strip()
    ram_hint = GAME_SERVER_RAM_HINTS.get(game_name, f"Keep your {game_name} co-op world online 24/7 with dedicated hardware.")
    sep = "&" if "?" in url else "?"
    tracked_url = f"{url}{sep}utm_source=lootmath&utm_campaign={slug_tag}"
    return f"""<section class="panel" style="display:flex;justify-content:space-between;align-items:center;gap:14px;flex-wrap:wrap;border-top:2px solid var(--brand);background:linear-gradient(135deg, rgba(245,158,11,0.08), var(--card));">
  <div>
    <span class="badge steam" style="margin-bottom:6px;">Dedicated Co-op Hosting</span>
    <div><strong>Running a multiplayer world in {esc(game_name)}?</strong></div>
    <div style="font-size:13.5px;color:var(--muted);margin-top:3px;">{esc(ram_hint)}</div>
    <div style="font-size:12px;color:var(--subtle);margin-top:4px;">{esc(note)}</div>
  </div>
  <div style="display:flex;gap:8px;flex-wrap:wrap;">
    <a class="btn btn-sm" href="{rel}calc/server-ram-calc/index.html">Size Your RAM</a>
    <a class="btn btn-primary btn-sm" href="{esc(tracked_url)}" target="_blank" rel="sponsored nofollow noopener noreferrer" onclick="window.lootTrack('affiliate_click',{{type:'server_host',game:'{esc(game_name)}'}})">{esc(label)} →</a>
  </div>
</section>"""


def breadcrumb_ld(items: list[tuple[str, str]]) -> dict:
    return {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": i + 1, "name": name, "item": url}
            for i, (name, url) in enumerate(items)
        ],
    }


def header_html(site: dict, rel: str) -> str:
    return f"""<header class="topbar">
  <div class="topbar-inner">
    <a class="brand" href="{rel}index.html"><span class="brand-mark">LM</span><span>{esc(site["site_name"])}</span></a>
    <nav class="nav" aria-label="Primary">
      <a href="{rel}steam/index.html">Steam Tools</a>
      <a href="{rel}roblox/index.html">Roblox Tools</a>
      <a href="{rel}calc/server-ram-calc/index.html">Server RAM</a>
      <a href="{rel}formulas/index.html">Formulas</a>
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
    <a href="{rel}llms.txt">llms.txt</a>·
    <a href="https://github.com/LeoLiao0806Xuan/autopilot-tool-hub/issues/new" target="_blank" rel="noopener noreferrer">Report Formula / Request Game</a>
  </div>
</footer>"""


def shell(site: dict, mon: dict, title: str, desc: str, canon: str, rel: str, body: str, lds: list[dict] | None = None, is_roblox: bool = False, noindex: bool = False, og_image_url: str = "") -> str:
    ld_html = "\n  ".join(f'<script type="application/ld+json">{json.dumps(x, ensure_ascii=False)}</script>' for x in (lds or []))
    robots_meta = '\n  <meta name="robots" content="noindex, follow" />' if noindex else ""
    og_img = og_image_url or f"{('https://' + site['custom_domain'].strip()) if (site.get('custom_domain') or '').strip() else site['base_url'].rstrip('/')}/og-card.png"
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{esc(title)}</title>
  <meta name="description" content="{esc(desc)}" />{robots_meta}
  <link rel="canonical" href="{esc(canon)}" />
  <meta property="og:site_name" content="{esc(site['site_name'])}" />
  <meta property="og:title" content="{esc(title)}" />
  <meta property="og:description" content="{esc(desc)}" />
  <meta property="og:type" content="website" />
  <meta property="og:url" content="{esc(canon)}" />
  <meta property="og:image" content="{esc(og_img)}" />
  <meta name="twitter:card" content="summary_large_image" />
  <meta name="twitter:title" content="{esc(title)}" />
  <meta name="twitter:description" content="{esc(desc)}" />
  <meta name="twitter:image" content="{esc(og_img)}" />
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
    tpl_path = DATA_DIR / "template_calcs.json"
    tpl_list = load_json(tpl_path) if tpl_path.exists() else []
    lifecycle_path = DATA_DIR / "page_lifecycle.json"
    lifecycle = load_json(lifecycle_path) if lifecycle_path.exists() else {}
    soft_noindex_set = set(lifecycle.get("soft_noindex_urls") or [])
    title_overrides = lifecycle.get("title_overrides") or {}

    all_calcs: dict[str, dict] = dict(CALC_META)
    for t_spec in tpl_list:
        cs = t_spec["calc_slug"]
        assert cs not in all_calcs, f"Duplicate template calc_slug '{cs}'"
        all_calcs[cs] = {
            "title": t_spec["title"],
            "platform": t_spec.get("platform", "Steam"),
            "game_slug": t_spec["game_slug"],
            "desc": t_spec["desc"],
            "formula": t_spec["formula"],
            "faqs": [tuple(pair) for pair in t_spec["faqs"]],
            "added_at": t_spec.get("added_at", ""),
            "hosting_eligible": bool(t_spec.get("hosting_eligible", True)),
            "_template_spec": t_spec,
        }

    # 校验 10 款游戏绝对零共用计算器
    used_calcs = [g["calc_slug"] for g in games]
    assert len(used_calcs) == len(set(used_calcs)), f"Duplicate calc_slug found across games: {used_calcs}"

    custom_domain = (site.get("custom_domain") or "").strip()
    base_url = f"https://{custom_domain}" if custom_domain else site["base_url"].rstrip("/")
    og_image_url = f"{base_url}/og-card.png"
    today = datetime.now().strftime("%Y-%m-%d")

    prev_urls: dict[str, dict] = {}
    manifest_path = DATA_DIR / "build_manifest.json"
    if manifest_path.exists():
        try:
            prev_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            prev_urls = {u["url"]: u for u in prev_manifest.get("urls", []) if u.get("url")}
        except Exception:
            prev_urls = {}

    def resolve_lastmod(url: str, payload_text: str, explicit_date: str | None = None) -> tuple[str, str]:
        h = hashlib.sha256(payload_text.encode("utf-8")).hexdigest()[:16]
        prev = prev_urls.get(url)
        if prev and prev.get("content_hash") == h:
            return (prev.get("lastmod") or explicit_date or today, h)
        if prev and "content_hash" not in prev:
            return (explicit_date or prev.get("lastmod") or today, h)
        return (today if prev else (explicit_date or today), h)

    if DOCS_DIR.exists():
        shutil.rmtree(DOCS_DIR)
    for sub in ("", "calc", "codes", "games", "guides", "steam", "roblox", "formulas", "datasets", "about", "privacy"):
        (DOCS_DIR / sub).mkdir(parents=True, exist_ok=True)
    (DOCS_DIR / ".nojekyll").write_text("", encoding="utf-8")
    if custom_domain:
        (DOCS_DIR / "CNAME").write_text(custom_domain + "\n", encoding="utf-8")

    shutil.copy2(SRC_DIR / "styles.css", DOCS_DIR / "styles.css")
    og_src = SRC_DIR / "og-card.png"
    if og_src.exists():
        shutil.copy2(og_src, DOCS_DIR / "og-card.png")
    assets_src = SRC_DIR / "assets"
    if assets_src.exists():
        shutil.copytree(assets_src, DOCS_DIR / "assets", dirs_exist_ok=True)
    idx_key = site["indexnow_key"]
    (DOCS_DIR / f"{idx_key}.txt").write_text(idx_key, encoding="utf-8")
    if site.get("cloudflare_pages_standby", True):
        # Ignored by GitHub Pages; respected natively by Cloudflare Pages so the standby mirror never competes in search indices
        (DOCS_DIR / "_headers").write_text("/*\n  X-Robots-Tag: noindex, nofollow\n", encoding="utf-8")

    def game_img_rel(g_slug: str, rel: str) -> str:
        if not g_slug:
            return ""
        for ext in ("jpg", "png", "webp"):
            if (SRC_DIR / "assets" / "games" / f"{g_slug}.{ext}").exists():
                return f"{rel}assets/games/{g_slug}.{ext}"
        return ""

    def hero_bg_style(img_path: str) -> str:
        if not img_path:
            return ""
        return (
            f"background-image:linear-gradient(95deg,rgba(12,15,20,0.94) 0%,rgba(12,15,20,0.78) 55%,rgba(12,15,20,0.38) 100%),"
            f"url('{img_path}');"
        )

    urls: list[dict] = []
    game_map = {g["slug"]: g for g in games}
    aff_games_path = DATA_DIR / "affiliate_games.json"
    aff_games_map = load_json(aff_games_path).get("games", {}) if aff_games_path.exists() else {}

    def is_shockbyte_eligible(g_slug: str, base_flag: bool) -> bool:
        if not base_flag:
            return False
        if g_slug in aff_games_map:
            return bool(aff_games_map[g_slug].get("dedicated_server")) and bool(aff_games_map[g_slug].get("shockbyte_supported"))
        return base_flag

    guides_by_game: dict[str, list[dict]] = {}
    for idx_g, gu_item in enumerate(guides):
        gs_key = gu_item.get("game_slug", "")
        if gs_key:
            guides_by_game.setdefault(gs_key, []).append((idx_g, gu_item))
    for gs_key in guides_by_game:
        guides_by_game[gs_key].sort(key=lambda pair: (pair[1].get("published_at", ""), pair[0]), reverse=True)

    # ---- 1. Dedicated Calculators (hand-crafted + JSON-parameterized templates + Embed + Discord Share) ----
    for c_slug, meta in all_calcs.items():
        src = CALC_DIR / f"{c_slug}.html"
        if "_template_spec" in meta and not src.exists():
            raw_html = render_template_calc_html(meta["_template_spec"], aff_url=(mon.get("server_host_affiliate_url") or ""))
        else:
            assert src.exists(), f"Missing calculator source: {src}"
            raw_html = src.read_text(encoding="utf-8")
        out_dir = DOCS_DIR / "calc" / c_slug
        out_dir.mkdir(parents=True, exist_ok=True)
        is_steam = meta["platform"] == "Steam"
        g_slug = meta.get("game_slug", "")
        g_obj = game_map.get(g_slug, {})
        g_name = g_obj.get("name") or meta["title"].split()[0]
        host_ok = is_shockbyte_eligible(g_slug, bool(g_obj.get("hosting_eligible", meta.get("hosting_eligible", True))))
        raw_body = raw_html.replace("<!--AD_TOP-->", ad_slot(mon, "adsense_slot_top"))
        c_hero_img = game_img_rel(g_slug, "../../")
        if c_hero_img and '<section class="hero">' in raw_body:
            raw_body = raw_body.replace(
                '<section class="hero">',
                f'<section class="hero hero-art" style="{hero_bg_style(c_hero_img)}">',
                1,
            )
        faq_items = "".join(f'<div class="faq-item"><strong>{esc(q)}</strong><div>{esc(a)}</div></div>' for q, a in meta["faqs"])
        related = [(s, m) for s, m in all_calcs.items() if s != c_slug and m["platform"] == meta["platform"] and m.get("game_slug")][:3]
        related_cards = "".join(
            f'<a class="card game-card" href="../{esc(rs)}/index.html" style="text-decoration:none;">'
            f'<div class="card-media"><img src="{game_img_rel(rm.get("game_slug",""), "../../")}" alt="{esc(rm["title"])}" loading="lazy" /></div>'
            f'<div class="card-body"><div class="card-title">{esc(rm["title"])}</div><p class="card-desc">{esc(rm["desc"])}</p></div></a>'
            for rs, rm in related
        )
        mid_ad = ad_slot(mon, "adsense_slot_mid") if is_steam else ""
        bot_ad = ad_slot(mon, "adsense_slot_bottom") if is_steam else ""
        aff_box = "" if c_slug == "server-ram-calc" else server_affiliate_box(mon, g_name, is_steam=is_steam, rel="../../", hosting_eligible=host_ok)
        game_guides_pairs = guides_by_game.get(g_slug, [])
        game_guides_sec = ""
        if game_guides_pairs:
            gg_links = "".join(
                f'<a class="card" href="../../guides/{esc(gu_it["slug"])}/index.html" style="text-decoration:none;">'
                f'<div style="font-size:12px;color:var(--subtle);margin-bottom:4px;">{esc(gu_it["published_at"])}</div>'
                f'<div class="card-title">{esc(gu_it["title"])}</div>'
                f'<p class="card-desc">{esc(gu_it["description"])}</p></a>'
                for _, gu_it in game_guides_pairs[:6]
            )
            game_guides_sec = f'<section class="panel"><h2>{esc(g_name)} Scenario &amp; Formula Guides</h2><div class="grid-3">{gg_links}</div></section>'
        canon = f"{base_url}/calc/{c_slug}/"
        extra_sections = f"""<div class="wrap" id="lmExtraWrap" style="padding-top:0;">
  <section class="panel" style="display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap;padding:14px 18px;">
    <div><strong>Share or Embed This Calculator</strong><div style="font-size:13px;color:var(--subtle);">Copy a Discord squad summary, a pre-filled build URL, or an embeddable widget for your wiki/blog.</div></div>
    <div style="display:flex;gap:8px;flex-wrap:wrap;">
      <button class="btn btn-primary btn-sm" id="lmDiscordBtn" type="button">Copy Discord Summary</button>
      <button class="btn btn-sm" id="lmShareBtn" type="button">Copy Share Link</button>
      <button class="btn btn-sm" id="lmEmbedBtn" type="button">Embed &lt;iframe&gt;</button>
      <button class="btn btn-sm" id="lmResetBtn" type="button">Reset</button>
    </div>
  </section>
  {mid_ad}
  <section class="panel">
    <h2>Formula &amp; Methodology</h2>
    <p style="margin:0;color:var(--muted);font-size:14px;">{esc(meta["formula"])}</p>
    <div style="margin-top:10px;font-size:12.5px;color:var(--subtle);">Spot a patch change? <a href="https://github.com/LeoLiao0806Xuan/autopilot-tool-hub/issues/new" target="_blank" rel="noopener noreferrer">Report a formula update</a>, read our <a href="../../about/index.html">Verification Policy</a>, or download our <a href="../../datasets/lootmath-formulas.json">Open JSON Formula Dataset</a>.</div>
  </section>
  {aff_box}
  {game_guides_sec}
  <section class="panel"><h2>Frequently Asked Questions</h2>{faq_items}</section>
  {bot_ad}
  <section class="panel"><h2>Related {esc(meta["platform"])} Calculators</h2><div class="grid-3">{related_cards}</div></section>
</div>"""
        share_script = f"""<script>
(function(){{
  const btn = document.getElementById('lmShareBtn');
  const dsc = document.getElementById('lmDiscordBtn');
  const emb = document.getElementById('lmEmbedBtn');
  const rst = document.getElementById('lmResetBtn');
  const scope = document.querySelector('main') || document;
  const storeKey = 'lootmath_state_{esc(c_slug)}';
  if (new URLSearchParams(window.location.search).get('embed') === '1') {{
    ['.topbar', '.breadcrumb', '#lmExtraWrap', '.footer'].forEach(sel => {{
      const n = document.querySelector(sel); if (n) n.style.display = 'none';
    }});
    const credit = document.createElement('div');
    credit.style.cssText = 'text-align:right;font-size:12px;padding:4px 16px 12px;color:#94a3b8;';
    credit.innerHTML = 'Powered by <a href="{esc(canon)}" target="_blank" rel="noopener">LootMath — {esc(meta["title"])} ↗</a>';
    document.body.appendChild(credit);
  }}
  function collectState(){{
    const st = {{}};
    scope.querySelectorAll('input[id], select[id]').forEach(el => {{
      if (el.type === 'checkbox' || el.type === 'radio') st[el.id] = !!el.checked;
      else st[el.id] = el.value;
    }});
    return st;
  }}
  function applyState(st){{
    if (!st || typeof st !== 'object') return;
    Object.keys(st).forEach(id => {{
      const el = document.getElementById(id);
      if (!el) return;
      if (el.type === 'checkbox' || el.type === 'radio') el.checked = !!st[id];
      else el.value = String(st[id]);
      el.dispatchEvent(new Event('input', {{bubbles: true}}));
      el.dispatchEvent(new Event('change', {{bubbles: true}}));
    }});
  }}
  function saveLocal(){{
    try {{ localStorage.setItem(storeKey, JSON.stringify(collectState())); }} catch (_) {{}}
  }}
  try {{
    const raw = new URLSearchParams(window.location.search).get('s');
    if (raw) {{
      applyState(JSON.parse(raw));
    }} else {{
      const saved = localStorage.getItem(storeKey);
      if (saved) applyState(JSON.parse(saved));
    }}
  }} catch (_) {{}}
  scope.addEventListener('input', saveLocal);
  scope.addEventListener('change', saveLocal);
  function buildShareUrl(){{
    const u = new URL(window.location.href);
    u.searchParams.set('s', JSON.stringify(collectState()));
    window.history.replaceState(null, '', u.toString());
    return u.toString();
  }}
  if (btn) btn.addEventListener('click', () => {{
    try {{
      const shareUrl = buildShareUrl();
      if (navigator.clipboard && navigator.clipboard.writeText) {{
        navigator.clipboard.writeText(shareUrl).catch(() => {{}});
      }}
      window.lootTrack('copy_share_link', {{calc: '{esc(c_slug)}'}});
      const prev = btn.textContent;
      btn.textContent = 'Link Copied!';
      setTimeout(() => {{ btn.textContent = prev; }}, 1400);
    }} catch (_) {{}}
  }});
  if (dsc) dsc.addEventListener('click', () => {{
    try {{
      const shareUrl = buildShareUrl();
      const kpis = [];
      scope.querySelectorAll('.kpi').forEach(k => {{
        const l = (k.querySelector('.kpi-lbl') || {{}}).textContent || '';
        const v = (k.querySelector('.kpi-val') || {{}}).textContent || '';
        if (l.trim() && v.trim()) kpis.push(l.trim() + ': **' + v.trim() + '**');
      }});
      const titleTxt = ((document.querySelector('h1') || {{}}).textContent || '{esc(meta["title"])}').trim();
      const summary = '**' + titleTxt + '**\\n' + kpis.slice(0, 4).join(' · ') + '\\nInteractive calc: ' + shareUrl;
      if (navigator.clipboard && navigator.clipboard.writeText) {{
        navigator.clipboard.writeText(summary).catch(() => {{}});
      }}
      window.lootTrack('copy_discord_summary', {{calc: '{esc(c_slug)}'}});
      const prev = dsc.textContent;
      dsc.textContent = 'Discord Summary Copied!';
      setTimeout(() => {{ dsc.textContent = prev; }}, 1500);
    }} catch (_) {{}}
  }});
  if (emb) emb.addEventListener('click', () => {{
    try {{
      const snippet = '<iframe src="{esc(canon)}?embed=1" width="100%" height="640" style="border:1px solid #253045;border-radius:12px;" loading="lazy"></iframe>\\n<p style="font-size:12px;"><a href="{esc(canon)}">Powered by LootMath — {esc(meta["title"])}</a></p>';
      if (navigator.clipboard && navigator.clipboard.writeText) {{
        navigator.clipboard.writeText(snippet).catch(() => {{}});
      }}
      window.lootTrack('copy_embed_widget', {{calc: '{esc(c_slug)}'}});
      const prev = emb.textContent;
      emb.textContent = 'Embed Code Copied!';
      setTimeout(() => {{ emb.textContent = prev; }}, 1500);
    }} catch (_) {{}}
  }});
  if (rst) rst.addEventListener('click', () => {{
    try {{ localStorage.removeItem(storeKey); }} catch (_) {{}}
    const u = new URL(window.location.href);
    u.searchParams.delete('s');
    window.location.href = u.toString();
  }});
}})();
</script>"""
        # Insert extra sections before the first <script>, and append share_script at the end (after calc listeners bind)
        if "<script>" in raw_body:
            parts = raw_body.split("<script>", 1)
            body = parts[0] + extra_sections + "\n<script>" + parts[1] + "\n" + share_script
        else:
            body = raw_body + extra_sections + "\n" + share_script

        plat_hub_url = f"{base_url}/{'steam' if is_steam else 'roblox'}/"
        lds = [
            {"@context": "https://schema.org", "@type": "WebApplication", "name": meta["title"], "url": canon, "isAccessibleForFree": True, "applicationCategory": "GameApplication", "operatingSystem": "Any", "description": meta["desc"], "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"}},
            {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in meta["faqs"]]},
            breadcrumb_ld([("Home", base_url + "/"), (f"{meta['platform']} Tools", plat_hub_url), (meta["title"], canon)]),
        ]
        ovr = title_overrides.get(canon) or {}
        page_title = ovr.get("title") or f"{meta['title']} | {site['site_name']}"
        page_desc = ovr.get("desc") or meta["desc"]
        tpl_noidx = bool((meta.get("_template_spec") or {}).get("noindex", False))
        is_soft_noidx = (canon in soft_noindex_set) or tpl_noidx
        (out_dir / "index.html").write_text(
            shell(site, mon, page_title, page_desc, canon, "../../", body, lds, is_roblox=(meta["platform"] == "Roblox"), noindex=is_soft_noidx, og_image_url=og_image_url),
            encoding="utf-8",
        )
        lm, ch = resolve_lastmod(canon, page_title + "\n" + page_desc + "\n" + body)
        urls.append({"url": canon, "lastmod": lm, "priority": "0.95", "title": meta["title"], "content_hash": ch, "indexable": not is_soft_noidx})

    # ---- 2. Secondary Active Codes Pages ----
    for c in codes:
        out_dir = DOCS_DIR / "codes" / c["slug"]
        out_dir.mkdir(parents=True, exist_ok=True)
        canon = f"{base_url}/codes/{c['slug']}/"
        active_list = c.get("active", [])
        is_empty = len(active_list) == 0
        if active_list:
            rows = []
            for i, it in enumerate(active_list):
                src_html = ""
                if it.get("source"):
                    src_lbl = it.get("source_label") or "Official Source"
                    src_html = f'<div style="margin-top:4px;font-size:12px;color:var(--subtle);">Source: <a href="{esc(it["source"])}" target="_blank" rel="noopener noreferrer">{esc(src_lbl)}</a></div>'
                rows.append(
                    f'<div class="code-row"><div><span class="code-tag" id="code_{i}">{esc(it["code"])}</span> <span style="margin-left:8px;font-size:13.5px;color:var(--muted);">{esc(it["reward"])}</span>{src_html}</div><button class="copy-btn" data-copy="code_{i}" type="button">Copy</button></div>'
                )
            code_rows = "\n".join(rows)
        else:
            code_rows = '<div class="verdict-box warn"><div><strong>No newly confirmed active codes right now.</strong><div style="font-size:13px;">We never list fake or unverified codes. Check back after the next game patch.</div></div></div>'
        exp_html = " ".join(f'<span class="badge" style="background:rgba(148,163,184,0.12);color:var(--subtle);text-decoration:line-through;">{esc(e)}</span>' for e in c.get("expired", []))
        steps_html = "".join(f"<li>{esc(s)}</li>" for s in c.get("redeem_steps", []))
        faqs = [
            (f"When were these {c['game_name']} codes last checked?", f"Last checked on {c['last_verified']}. Codes can expire without notice after events or patches."),
            (f"Do you offer free Robux or generators?", "No. LootMath only lists official developer-issued in-game redeem codes and transparent probability calculators."),
        ]
        faq_ld = {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faqs]}
        if is_empty:
            title = f"{c['game_name']} Codes Status (Last Checked {c['last_verified']}) | {site['site_name']}"
            desc = f"Last checked {c['last_verified']}: no currently confirmed active {c['game_name']} codes. Includes redemption steps and companion calculator."
            hero_pill = f"Last Checked: {esc(c['last_verified'])} · 0 Active"
        else:
            title = f"{c['game_name']} Codes (Checked {c['last_verified']}) | {site['site_name']}"
            desc = f"Checked {c['last_verified']}: {len(active_list)} sourced active {c['game_name']} codes, redemption steps, and companion calculator."
            hero_pill = f"Last Checked: {esc(c['last_verified'])} · {len(active_list)} Active"
        code_hero_img = game_img_rel(c["slug"], "../../")
        code_hero_attr = f'class="hero hero-art" style="{hero_bg_style(code_hero_img)}"' if code_hero_img else 'class="hero"'
        body = f"""<main class="wrap-narrow">
  <div class="breadcrumb"><a href="../../index.html">Home</a> / Codes / {esc(c['game_name'])}</div>
  <section {code_hero_attr}>
    <span class="hero-pill">{hero_pill}</span>
    <h1>{esc(c['game_name'])} Codes</h1>
    <p>{esc(c['note'])}</p>
  </section>
  {ad_slot(mon, "adsense_slot_top")}
  <section class="panel"><h2>Active Codes</h2>{code_rows}</section>
  <section class="panel"><h2>How to Redeem</h2><ol style="padding-left:20px;line-height:1.85;margin:0;">{steps_html}</ol></section>
  <section class="panel"><h2>Expired Archive</h2><div style="display:flex;flex-wrap:wrap;gap:6px;">{exp_html or "None archived."}</div></section>
  <section class="panel" style="display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap;">
    <div><strong>Open the {esc(c['game_name'])} Calculator</strong><div style="font-size:13px;color:var(--subtle);">Use exact math alongside your in-game rewards.</div></div>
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
        (out_dir / "index.html").write_text(
            shell(site, mon, title, desc, canon, "../../", body, [faq_ld], is_roblox=True, noindex=is_empty, og_image_url=og_image_url),
            encoding="utf-8",
        )
        lm, ch = resolve_lastmod(canon, title + "\n" + desc + "\n" + body, explicit_date=c["last_verified"])
        urls.append({"url": canon, "lastmod": lm, "priority": "0.65", "title": title, "content_hash": ch, "indexable": not is_empty})

    # ---- 3. Game Hubs ----
    for g in games:
        out_dir = DOCS_DIR / "games" / g["slug"]
        out_dir.mkdir(parents=True, exist_ok=True)
        canon = f"{base_url}/games/{g['slug']}/"
        codes_btn = f'<a class="btn" href="../../codes/{esc(g["codes_slug"])}/index.html">Active Codes →</a>' if g.get("codes_slug") else ""
        plat_cls = "roblox" if g["platform"] == "Roblox" else "steam"
        g_hero_img = game_img_rel(g["slug"], "../../")
        g_hero_attr = f'class="hero hero-art" style="{hero_bg_style(g_hero_img)}"' if g_hero_img else 'class="hero"'
        hub_guides_pairs = guides_by_game.get(g["slug"], [])
        hub_guides_html = ""
        if hub_guides_pairs:
            hg_cards = "".join(
                f'<a class="card" href="../../guides/{esc(gu_it["slug"])}/index.html" style="text-decoration:none;">'
                f'<div style="font-size:12px;color:var(--subtle);margin-bottom:4px;">{esc(gu_it["published_at"])}</div>'
                f'<div class="card-title">{esc(gu_it["title"])}</div>'
                f'<p class="card-desc">{esc(gu_it["description"])}</p></a>'
                for _, gu_it in hub_guides_pairs
            )
            hub_guides_html = f'<section class="panel"><h2>All {esc(g["name"])} Guides ({len(hub_guides_pairs)})</h2><div class="grid-3">{hg_cards}</div></section>'
        body = f"""<main class="wrap-narrow">
  <div class="breadcrumb"><a href="../../index.html">Home</a> / Games / {esc(g['name'])}</div>
  <section {g_hero_attr}>
    <span class="hero-pill">{esc(g['platform'])} · {esc(g['genre'])}</span>
    <h1>{esc(g['name'])} Calculator &amp; Strategy Hub</h1>
    <p>{esc(g['summary'])}</p>
  </section>
  <section class="panel">
    <h2>Dedicated Tools for {esc(g['name'])}</h2>
    <div style="display:flex;gap:10px;flex-wrap:wrap;">
      <a class="btn btn-primary" href="../../calc/{esc(g['calc_slug'])}/index.html">{esc(g['calc_title'])} →</a>
      <a class="btn" href="../../guides/{esc(g['guide_slug'])}/index.html">Primary Formula Guide →</a>
      {codes_btn}
    </div>
  </section>
  {hub_guides_html}
  <section class="panel"><span class="badge {plat_cls}">{esc(g['platform'])}</span><span class="badge info" style="margin-left:6px;">{esc(g['badge'])}</span><p style="margin:12px 0 0;color:var(--muted);">100% dedicated calculator with published formulas—no generic clones.</p></section>
  {server_affiliate_box(mon, g['name'], is_steam=(g['platform'] == 'Steam'), hosting_eligible=is_shockbyte_eligible(g['slug'], bool(g.get('hosting_eligible', True))))}
</main>"""
        g_ovr = title_overrides.get(canon) or {}
        page_title = g_ovr.get("title") or f"{g['name']} Calculator & Guide | {site['site_name']}"
        g_desc = g_ovr.get("desc") or g["summary"]
        g_noidx = canon in soft_noindex_set
        (out_dir / "index.html").write_text(shell(site, mon, page_title, g_desc, canon, "../../", body, is_roblox=(g["platform"] == "Roblox"), noindex=g_noidx, og_image_url=og_image_url), encoding="utf-8")
        lm, ch = resolve_lastmod(canon, page_title + "\n" + g_desc + "\n" + body)
        urls.append({"url": canon, "lastmod": lm, "priority": "0.8", "title": f"{g['name']} Hub", "content_hash": ch, "indexable": not g_noidx})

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
    <div style="font-size:12.5px;color:var(--subtle);margin-bottom:18px;padding-bottom:12px;border-bottom:1px solid var(--border);">Updated {esc(gu['published_at'])} · {esc(g['name'])} ({esc(g['platform'])})</div>
    <p style="font-weight:600;color:var(--ink);">{esc(gu['description'])}</p>
    {secs}
    <h2>FAQ</h2>{faq_html}
  </article>
  <section class="panel" style="display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap;">
    <div><strong>Run the numbers interactively</strong><div style="font-size:13px;color:var(--subtle);">Open {esc(g['calc_title'])}.</div></div>
    <a class="btn btn-primary" href="../../calc/{esc(g['calc_slug'])}/index.html">Launch Calculator →</a>
  </section>
  {server_affiliate_box(mon, g['name'], is_steam=(g['platform'] == 'Steam'), hosting_eligible=is_shockbyte_eligible(g['slug'], bool(g.get('hosting_eligible', True))))}
</main>"""
        gu_ovr = title_overrides.get(canon) or {}
        page_title = gu_ovr.get("title") or f"{gu['title']} | {site['site_name']}"
        gu_desc = gu_ovr.get("desc") or gu["description"]
        gu_noidx = canon in soft_noindex_set
        (out_dir / "index.html").write_text(shell(site, mon, page_title, gu_desc, canon, "../../", body, lds, is_roblox=(g["platform"] == "Roblox"), noindex=gu_noidx, og_image_url=og_image_url), encoding="utf-8")
        lm, ch = resolve_lastmod(canon, page_title + "\n" + gu_desc + "\n" + body, explicit_date=gu["published_at"])
        urls.append({"url": canon, "lastmod": lm, "priority": "0.8", "title": gu["title"], "content_hash": ch, "indexable": not gu_noidx})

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
    about_title = f"About & Methodology | {site['site_name']}"
    about_desc = "How LootMath builds transparent game calculators and verifies mechanics."
    (DOCS_DIR / "about" / "index.html").write_text(shell(site, mon, about_title, about_desc, about_canon, "../", about_body, og_image_url=og_image_url), encoding="utf-8")
    lm, ch = resolve_lastmod(about_canon, about_title + "\n" + about_desc + "\n" + about_body)
    urls.append({"url": about_canon, "lastmod": lm, "priority": "0.5", "title": "About LootMath", "content_hash": ch, "indexable": True})

    priv_canon = f"{base_url}/privacy/"
    active_analytics = []
    if (site.get("cloudflare_beacon_token") or "").strip():
        active_analytics.append("Cloudflare Web Analytics (cookie-free aggregate traffic measurement across the site)")
    if (site.get("ga4_measurement_id") or "").strip():
        active_analytics.append(
            "Google Analytics 4 (loaded strictly on non-Roblox Steam & general portal pages with Google Signals and Ad Personalization disabled, and Google Consent Mode v2 default-denied for EEA, UK, and Switzerland visitors; completely omitted from all Roblox pages)"
        )
    analytics_disclosure = "; and ".join(active_analytics) if active_analytics else "minimal server-free aggregate logs"
    has_aff = bool((mon.get("server_host_affiliate_url") or "").strip())
    aff_disclosure = (
        "Steam multiplayer pages include clearly labeled sponsored partner links (such as Shockbyte dedicated server hosting with rel=\"sponsored nofollow\") that may earn a referral commission at no extra cost to you. All Roblox pages contain zero affiliate links."
        if has_aff
        else "We currently do not run third-party affiliate links."
    )
    priv_body = f"""<main class="wrap-narrow">
  <div class="breadcrumb"><a href="../index.html">Home</a> / Privacy Policy</div>
  <article class="panel" style="padding:30px 32px;">
    <h1 style="margin:0 0 12px;">Privacy Policy</h1>
    <p>Last updated: {esc(site.get("last_updated") or today)}. LootMath respects visitor privacy—every calculator executes 100% locally inside your web browser. Inputs you enter (server player counts, battery counts, breeding pairs, crop weights, or trait rolls) are never uploaded to our servers.</p>
    <h2>Active Analytics &amp; Scripts Disclosure</h2>
    <p>To understand which calculators need updates and measure aggregate button interactions, LootMath currently uses: {esc(analytics_disclosure)}. No personal profiles are sold or shared.</p>
    <h2>Younger Audiences &amp; Roblox Pages (COPPA Protection)</h2>
    <p>We strictly prohibit deceptive pop-under or redirect ads. All pages focused on Roblox games omit Google Analytics 4, omit affiliate links, disable behavioral ad personalization, and never solicit personal information from minors.</p>
    <h2>Affiliate Links &amp; Future Advertising</h2>
    <p>{esc(aff_disclosure)} When display advertising (such as Google AdSense) is enabled on eligible custom domains in the future, third-party vendors may use cookies in accordance with Google's advertising policies.</p>
  </article>
</main>"""
    priv_title = f"Privacy Policy | {site['site_name']}"
    priv_desc = "LootMath privacy policy, local client-side computation, and COPPA-safe ad disclosure."
    (DOCS_DIR / "privacy" / "index.html").write_text(shell(site, mon, priv_title, priv_desc, priv_canon, "../", priv_body, og_image_url=og_image_url), encoding="utf-8")
    lm, ch = resolve_lastmod(priv_canon, priv_title + "\n" + priv_desc + "\n" + priv_body)
    urls.append({"url": priv_canon, "lastmod": lm, "priority": "0.4", "title": "Privacy Policy", "content_hash": ch, "indexable": True})

    # ---- 5.5 Auto-Synced Category & Formula Hubs (/steam/, /roblox/, /formulas/) ----
    traffic_rank_path = DATA_DIR / "traffic_rank.json"
    traffic_rank = load_json(traffic_rank_path) if traffic_rank_path.exists() else {"mode": "rotate", "ctr_scores": {}}
    rank_mode = (traffic_rank.get("mode") or "rotate").strip().lower()
    ctr_scores = traffic_rank.get("ctr_scores") or {}

    # Sort guides newest-first (preserve reverse insertion order for ties so newest cloud guide appears #1)
    indexed_guides = list(enumerate(guides))
    indexed_guides.sort(key=lambda pair: (pair[1].get("published_at", ""), pair[0]), reverse=True)
    sorted_guides = [g for _, g in indexed_guides]
    newest_guide_date = sorted_guides[0].get("published_at", "") if sorted_guides else ""

    def server_ram_media_html(plat: str, badge_label: str) -> str:
        return (
            '<div class="card-media" style="background:radial-gradient(circle at 25% 25%, rgba(245,158,11,0.28), transparent 55%),'
            'radial-gradient(circle at 80% 75%, rgba(56,189,248,0.22), transparent 55%),'
            'linear-gradient(135deg,#0f172a 0%,#151b26 55%,#1f2937 100%);display:flex;align-items:center;justify-content:center;">'
            '<div style="text-align:center;padding:12px;">'
            '<div style="font-family:ui-monospace,Consolas,monospace;font-size:11px;letter-spacing:.12em;color:var(--brand);text-transform:uppercase;font-weight:700;">Dedicated Server Sizer</div>'
            '<div style="font-size:22px;font-weight:800;color:#f8fafc;margin-top:4px;letter-spacing:-0.02em;">4 GB → 64 GB RAM</div>'
            '<div style="font-size:11.5px;color:var(--muted);margin-top:4px;">Palworld · Valheim · Enshrouded · Abiotic · Soulmask</div>'
            '</div>'
            f'<div class="card-media-badges"><span class="badge {"steam" if plat=="Steam" else "roblox"}">{plat}</span><span class="badge ok">{badge_label}</span></div></div>'
        )

    def make_sub_calc_card(slug: str, meta: dict) -> str:
        plat = meta["platform"]
        img = game_img_rel(meta.get("game_slug", ""), "../")
        if img:
            media = (
                f'<div class="card-media"><img src="{img}" alt="{esc(meta["title"])}" loading="lazy" />'
                f'<div class="card-media-badges"><span class="badge {"steam" if plat=="Steam" else "roblox"}">{plat}</span><span class="badge ok">Calculator</span></div></div>'
            )
        else:
            media = server_ram_media_html(plat, "Calculator")
        return f"""<article class="card game-card">
          {media}
          <div class="card-body">
            <h3 class="card-title">{esc(meta['title'])}</h3>
            <p class="card-desc">{esc(meta['desc'])}</p>
            <a class="btn btn-primary btn-sm" href="../calc/{slug}/index.html">Open Calculator →</a>
          </div>
        </article>"""

    steam_hub_cards = "\n".join(make_sub_calc_card(s, m) for s, m in all_calcs.items() if m["platform"] == "Steam")
    steam_guides_html = "\n".join(
        f'<a class="card" href="../guides/{esc(gu["slug"])}/index.html" style="text-decoration:none;"><div class="card-title">{esc(gu["title"])}</div><div style="font-size:12px;color:var(--subtle);margin-bottom:6px;">{esc(gu["published_at"])}</div><p class="card-desc">{esc(gu["description"])}</p></a>'
        for gu in sorted_guides if game_map.get(gu.get("game_slug", ""), {}).get("platform") == "Steam"
    )
    steam_canon = f"{base_url}/steam/"
    steam_title = f"Steam Indie & Survival Calculators | {site['site_name']}"
    steam_desc = "Formula-transparent crafting, breeding, power-grid, and skill calculators for Steam survival and indie RPG games."
    steam_body = f"""<main class="wrap">
  <div class="breadcrumb"><a href="../index.html">Home</a> / Steam Calculators</div>
  <section class="hero">
    <span class="hero-pill">Steam Indie &amp; Survival · Client-Side Math</span>
    <h1>Steam Survival &amp; Crafting Calculators</h1>
    <p>{esc(steam_desc)}</p>
  </section>
  {ad_slot(mon, "adsense_slot_top")}
  <section><h2>Dedicated Steam Tools</h2><div class="grid-3">{steam_hub_cards}</div></section>
  <section style="margin-top:28px;"><h2>Steam Formula &amp; Strategy Guides</h2><div class="grid-3">{steam_guides_html}</div></section>
</main>"""
    (DOCS_DIR / "steam" / "index.html").write_text(
        shell(site, mon, steam_title, steam_desc, steam_canon, "../", steam_body, [breadcrumb_ld([("Home", base_url + "/"), ("Steam Tools", steam_canon)])], og_image_url=og_image_url),
        encoding="utf-8",
    )
    lm, ch = resolve_lastmod(steam_canon, steam_title + "\n" + steam_desc + "\n" + steam_body)
    urls.append({"url": steam_canon, "lastmod": lm, "priority": "0.9", "title": "Steam Calculators Hub", "content_hash": ch, "indexable": True})

    roblox_hub_cards = "\n".join(make_sub_calc_card(s, m) for s, m in all_calcs.items() if m["platform"] == "Roblox")
    roblox_guides_html = "\n".join(
        f'<a class="card" href="../guides/{esc(gu["slug"])}/index.html" style="text-decoration:none;"><div class="card-title">{esc(gu["title"])}</div><div style="font-size:12px;color:var(--subtle);margin-bottom:6px;">{esc(gu["published_at"])}</div><p class="card-desc">{esc(gu["description"])}</p></a>'
        for gu in sorted_guides if game_map.get(gu.get("game_slug", ""), {}).get("platform") == "Roblox"
    )
    roblox_canon = f"{base_url}/roblox/"
    roblox_title = f"Roblox Economy, Trade & Odds Calculators | {site['site_name']}"
    roblox_desc = "Exact probability, mutation stacking, and trade-value calculators for popular Roblox games. Zero pop-ups, zero fake generators."
    roblox_body = f"""<main class="wrap">
  <div class="breadcrumb"><a href="../index.html">Home</a> / Roblox Calculators</div>
  <section class="hero">
    <span class="hero-pill">Roblox Math Tools · COPPA-Safe &amp; Ad-Light</span>
    <h1>Roblox Economy &amp; Probability Calculators</h1>
    <p>{esc(roblox_desc)}</p>
  </section>
  <section><h2>Dedicated Roblox Tools</h2><div class="grid-3">{roblox_hub_cards}</div></section>
  <section style="margin-top:28px;"><h2>Roblox Formula Guides</h2><div class="grid-3">{roblox_guides_html}</div></section>
</main>"""
    (DOCS_DIR / "roblox" / "index.html").write_text(
        shell(site, mon, roblox_title, roblox_desc, roblox_canon, "../", roblox_body, [breadcrumb_ld([("Home", base_url + "/"), ("Roblox Tools", roblox_canon)])], is_roblox=True, og_image_url=og_image_url),
        encoding="utf-8",
    )
    lm, ch = resolve_lastmod(roblox_canon, roblox_title + "\n" + roblox_desc + "\n" + roblox_body)
    urls.append({"url": roblox_canon, "lastmod": lm, "priority": "0.85", "title": "Roblox Calculators Hub", "content_hash": ch, "indexable": True})

    formula_rows = "\n".join(
        f'<section class="panel"><div style="display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap;"><h2 style="margin:0;font-size:18px;">{esc(m["title"])}</h2><span class="badge {"steam" if m["platform"]=="Steam" else "roblox"}">{esc(m["platform"])}</span></div><p style="margin:10px 0 12px;color:var(--muted);font-size:14px;"><code>{esc(m["formula"])}</code></p><a class="btn btn-sm btn-primary" href="../calc/{esc(s)}/index.html">Open Calculator →</a></section>'
        for s, m in all_calcs.items()
    )
    formulas_canon = f"{base_url}/formulas/"
    formulas_title = f"Game Math Formula Cheat Sheet | {site['site_name']}"
    formulas_desc = "Every published formula behind LootMath's Steam and Roblox calculators—breeding, smelting, power grids, mutation stacking, and RNG probability."
    formulas_body = f"""<main class="wrap-narrow">
  <div class="breadcrumb"><a href="../index.html">Home</a> / Formulas</div>
  <section class="hero">
    <span class="hero-pill">Open Formulas · {len(all_calcs)} Calculators</span>
    <h1>Game Math Formula Cheat Sheet</h1>
    <p>{esc(formulas_desc)}</p>
    <div style="margin-top:12px;"><a class="btn btn-sm" href="../datasets/lootmath-formulas.json">Download Open Formula Dataset (JSON) ↓</a></div>
  </section>
  {formula_rows}
</main>"""
    (DOCS_DIR / "formulas" / "index.html").write_text(
        shell(site, mon, formulas_title, formulas_desc, formulas_canon, "../", formulas_body, [breadcrumb_ld([("Home", base_url + "/"), ("Formulas", formulas_canon)])], og_image_url=og_image_url),
        encoding="utf-8",
    )
    lm, ch = resolve_lastmod(formulas_canon, formulas_title + "\n" + formulas_desc + "\n" + formulas_body)
    urls.append({"url": formulas_canon, "lastmod": lm, "priority": "0.85", "title": "Game Math Formulas", "content_hash": ch, "indexable": True})

    # ---- 6. Layered Homepage (Newly Added 14d Spotlight → Top 12 Flagships + Expand All → Guides → Codes) ----
    def make_calc_card(slug: str, meta: dict, is_overflow: bool = False, badge_override: str = "") -> str:
        plat = meta["platform"]
        img = game_img_rel(meta.get("game_slug", ""), "./")
        ctr_val = float(ctr_scores.get(slug, 0) or 0)
        b_lbl = badge_override or "Dedicated Tool"
        if img:
            media = (
                f'<div class="card-media"><img src="{img}" alt="{esc(meta["title"])}" loading="lazy" />'
                f'<div class="card-media-badges"><span class="badge {"steam" if plat=="Steam" else "roblox"}">{plat}</span><span class="badge ok">{esc(b_lbl)}</span></div></div>'
            )
        else:
            media = server_ram_media_html(plat, b_lbl)
        ov_cls = " steam-overflow" if is_overflow else ""
        ov_style = ' style="display:none;"' if is_overflow else ""
        return f"""<article class="card game-card filter-item{ov_cls}"{ov_style} data-overflow="{'1' if is_overflow else '0'}" data-plat="{plat}" data-slug="{esc(slug)}" data-ctr="{ctr_val}" data-q="{esc(meta['title'] + ' ' + meta['desc'])}">
          {media}
          <div class="card-body">
            <h3 class="card-title">{esc(meta['title'])}</h3>
            <p class="card-desc">{esc(meta['desc'])}</p>
            <a class="btn btn-primary btn-sm" href="./calc/{slug}/index.html">Open Calculator →</a>
          </div>
        </article>"""

    dock_items = "\n".join(
        f'<a class="dock-item" data-slug="{esc(g["calc_slug"])}" data-ctr="{float(ctr_scores.get(g["calc_slug"], 0) or 0)}" href="./calc/{esc(g["calc_slug"])}/index.html">'
        f'<img class="dock-thumb" src="{game_img_rel(g["slug"], "./")}" alt="{esc(g["name"])}" loading="lazy" />'
        f'<div class="dock-meta"><div class="dock-name">{esc(g["name"])}</div><div class="dock-plat">{esc(g["platform"])}</div></div></a>'
        for g in games
    )
    cutoff_14d = (datetime.now() - timedelta(days=14)).strftime("%Y-%m-%d")
    newly_added_items = [
        (s, m) for s, m in all_calcs.items()
        if m.get("added_at") and m["added_at"] >= cutoff_14d
    ]
    newly_added_items.sort(key=lambda pair: pair[1].get("added_at", ""), reverse=True)
    newly_added_sec = ""
    if newly_added_items:
        na_cards = "\n".join(make_calc_card(s, m, is_overflow=False, badge_override="NEW · " + m.get("added_at", "")) for s, m in newly_added_items[:6])
        newly_added_sec = f'<section id="newly-added" style="margin-bottom:28px;"><h2>Newly Added Calculators ({len(newly_added_items)})</h2><div class="grid-3">{na_cards}</div></section>'

    steam_items = [(s, m) for s, m in all_calcs.items() if m["platform"] == "Steam"]
    roblox_items = [(s, m) for s, m in all_calcs.items() if m["platform"] == "Roblox"]
    if rank_mode == "ctr" and ctr_scores:
        steam_items.sort(key=lambda pair: float(ctr_scores.get(pair[0], 0) or 0), reverse=True)
        roblox_items.sort(key=lambda pair: float(ctr_scores.get(pair[0], 0) or 0), reverse=True)
    steam_cards = "\n".join(make_calc_card(s, m, is_overflow=(idx >= 12)) for idx, (s, m) in enumerate(steam_items))
    steam_expand_btn = (
        f'<div style="margin-top:16px;text-align:center;"><button class="btn" id="showAllSteamBtn" type="button">Show All {len(steam_items)} Steam Calculators ↓</button></div>'
        if len(steam_items) > 12 else ""
    )
    roblox_cards = "\n".join(make_calc_card(s, m) for s, m in roblox_items)
    new_badge_html = '<span class="badge steam">NEW</span>'
    guide_cards = "\n".join(
        f'<a class="card filter-item" data-plat="{esc(game_map.get(gu.get("game_slug", ""), {}).get("platform", "Steam"))}" data-q="{esc(gu["title"] + " " + gu["description"])}" href="./guides/{esc(gu["slug"])}/index.html" style="text-decoration:none;">'
        f'<div style="display:flex;justify-content:space-between;align-items:center;gap:8px;margin-bottom:6px;">'
        f'<span style="font-size:12px;color:var(--subtle);">{esc(gu["published_at"])}</span>'
        f'{new_badge_html if gu.get("published_at") == newest_guide_date else ""}'
        f'</div>'
        f'<div class="card-title">{esc(gu["title"])}</div>'
        f'<p class="card-desc">{esc(gu["description"])}</p></a>'
        for gu in sorted_guides
    )
    code_cards = "\n".join(
        f'<article class="card game-card filter-item" data-plat="Roblox" data-q="{esc(c["game_name"] + " codes")}">'
        f'<div class="card-media"><img src="{game_img_rel(c["slug"], "./")}" alt="{esc(c["game_name"])} Codes" loading="lazy" />'
        f'<div class="card-media-badges"><span class="badge roblox">Codes</span><span class="badge {"ok" if c["active"] else "warn"}">{len(c["active"])} Active</span></div></div>'
        f'<div class="card-body"><h3 class="card-title">{esc(c["game_name"])} Codes</h3><p class="card-desc">{esc(("Checked " + c["last_verified"] + " · Sourced") if c["active"] else ("Last checked " + c["last_verified"]))}</p><a class="btn btn-sm" href="./codes/{esc(c["slug"])}/index.html">View Codes →</a></div></article>'
        for c in codes
    )

    home_hero_img = game_img_rel("valheim", "./")
    home_hero_attr = f'class="hero hero-art" style="{hero_bg_style(home_hero_img)}"' if home_hero_img else 'class="hero"'
    home_body = f"""<main class="wrap">
  <section {home_hero_attr}>
    <span class="hero-pill">The Math Behind the Loot · {len(all_calcs)} Calculators · {len(sorted_guides)} Guides · Zero Pop-ups</span>
    <h1>Formula-Transparent Game Calculators</h1>
    <p>{esc(site['site_description'])}</p>
    <div class="search-row"><input id="hubSearch" type="search" placeholder="Search tools or games (e.g. Palworld, Valheim, Abiotic, Fisch)..." /></div>
  </section>
  <nav class="game-dock" id="gameDock" aria-label="Quick Game Jump">{dock_items}</nav>
  {ad_slot(mon, "adsense_slot_top")}
  <div class="filter-bar" id="platBar">
    <button class="filter-btn active" data-plat="All" type="button">All ({len(all_calcs)} Tools)</button>
    <button class="filter-btn" data-plat="Steam" type="button">Steam Indie ({sum(1 for m in all_calcs.values() if m['platform']=='Steam')})</button>
    <button class="filter-btn" data-plat="Roblox" type="button">Roblox ({sum(1 for m in all_calcs.values() if m['platform']=='Roblox')})</button>
  </div>
  {newly_added_sec}
  <section id="steam-calcs"><h2>Flagship Steam Calculators ({len(steam_items)})</h2><div class="grid-3" id="steamGrid">{steam_cards}</div>{steam_expand_btn}</section>
  <section id="roblox-calcs" style="margin-top:30px;"><h2>Roblox Economy &amp; Probability Calculators</h2><div class="grid-3" id="robloxGrid">{roblox_cards}</div></section>
  <section id="guides" style="margin-top:30px;"><h2>Latest Formula &amp; Strategy Guides ({len(sorted_guides)})</h2><div class="grid-3">{guide_cards}</div></section>
  <section id="codes" style="margin-top:30px;"><h2>Companion Roblox Code Archive ({len(codes)})</h2><p style="margin:-6px 0 12px;font-size:13px;color:var(--subtle);">Secondary utility pages with linked sources—no fake codes or generators.</p><div class="grid-3">{code_cards}</div></section>
</main>
<script>
(function(){{
  // Fair random rotation until CTR data is populated; switches to CTR-descending automatically when mode === 'ctr'
  const RANK_MODE = {json.dumps(rank_mode)};
  function reorderContainer(id){{
    const box = document.getElementById(id);
    if (!box) return;
    const kids = Array.from(box.children);
    if (RANK_MODE === 'ctr') {{
      kids.sort((a, b) => (Number(b.dataset.ctr) || 0) - (Number(a.dataset.ctr) || 0));
    }} else {{
      for (let i = kids.length - 1; i > 0; i--) {{
        const j = Math.floor(Math.random() * (i + 1));
        [kids[i], kids[j]] = [kids[j], kids[i]];
      }}
    }}
    kids.forEach(k => box.appendChild(k));
  }}
  // Only top Quick Game Jump dock rotates fairly until CTR data is populated; main grids stay fixed
  reorderContainer('gameDock');

  const s = document.getElementById('hubSearch');
  const expandBtn = document.getElementById('showAllSteamBtn');
  let steamExpanded = false;
  const items = Array.from(document.querySelectorAll('.filter-item'));
  let plat = 'All';
  const filterSections = ['newly-added', 'steam-calcs', 'roblox-calcs', 'guides', 'codes']
    .map(id => document.getElementById(id))
    .filter(Boolean);
  function run(){{
    const q = (s.value||'').trim().toLowerCase();
    items.forEach(el => {{
      const okP = plat === 'All' || el.dataset.plat === plat;
      const okQ = !q || (el.dataset.q||'').toLowerCase().includes(q);
      const hideOverflow = !steamExpanded && !q && plat === 'All' && el.dataset.overflow === '1';
      el.style.display = (okP && okQ && !hideOverflow) ? '' : 'none';
    }});
    if (expandBtn) expandBtn.style.display = (steamExpanded || q || plat !== 'All') ? 'none' : '';
    filterSections.forEach(sec => {{
      const anyVisible = Array.from(sec.querySelectorAll('.filter-item')).some(el => el.style.display !== 'none');
      sec.style.display = anyVisible ? '' : 'none';
    }});
  }}
  if (expandBtn) expandBtn.addEventListener('click', () => {{ steamExpanded = true; run(); }});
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
    home_title = f"{site['site_name']} — {site['site_tagline']}"
    (DOCS_DIR / "index.html").write_text(
        shell(site, mon, home_title, site["site_description"], base_url + "/", "./", home_body, og_image_url=og_image_url),
        encoding="utf-8",
    )
    lm, ch = resolve_lastmod(base_url + "/", home_title + "\n" + site["site_description"] + "\n" + home_body)
    urls.insert(0, {"url": base_url + "/", "lastmod": lm, "priority": "1.0", "title": home_title, "content_hash": ch, "indexable": True})

    # ---- 7. sitemap.xml, robots.txt, rss.xml, llms.txt ----
    indexable_urls = [u for u in urls if u.get("indexable", True)]
    sm = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "\n".join(
        f"  <url><loc>{esc(u['url'])}</loc><lastmod>{u['lastmod']}</lastmod><priority>{u['priority']}</priority></url>" for u in indexable_urls
    ) + "\n</urlset>\n"
    (DOCS_DIR / "sitemap.xml").write_text(sm, encoding="utf-8")
    (DOCS_DIR / "robots.txt").write_text(f"User-agent: *\nAllow: /\n\nSitemap: {base_url}/sitemap.xml\n", encoding="utf-8")
    rss_items = "\n".join(f"    <item><title>{esc(u['title'])}</title><link>{esc(u['url'])}</link><guid>{esc(u['url'])}</guid><pubDate>{u['lastmod']}</pubDate></item>" for u in indexable_urls[:30])
    (DOCS_DIR / "rss.xml").write_text(f'<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0"><channel><title>{esc(site["site_name"])}</title><link>{esc(base_url+"/")}</link><description>{esc(site["site_description"])}</description><language>en-us</language>\n{rss_items}\n</channel></rss>\n', encoding="utf-8")
    llms = [
        f"# {site['site_name']}",
        "",
        f"> {site['site_description']}",
        f"> Open JSON Dataset: {base_url}/datasets/lootmath-formulas.json",
        "",
        "## Dedicated Calculators",
    ] + [
        f"- [{m['title']}]({base_url}/calc/{s}/): {m['formula']}" for s, m in all_calcs.items()
    ]
    (DOCS_DIR / "llms.txt").write_text("\n".join(llms) + "\n", encoding="utf-8")

    dataset_payload = {
        "site": site["site_name"],
        "base_url": base_url,
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "license": "CC-BY-4.0 (Attribution to LootMath URL required)",
        "calculator_count": len(all_calcs),
        "calculators": [
            {
                "slug": s,
                "title": m["title"],
                "platform": m["platform"],
                "game_slug": m.get("game_slug", ""),
                "url": f"{base_url}/calc/{s}/",
                "embed_url": f"{base_url}/calc/{s}/?embed=1",
                "formula": m["formula"],
                "faqs": [{"q": q, "a": a} for q, a in m["faqs"]],
            }
            for s, m in all_calcs.items()
        ],
    }
    (DOCS_DIR / "datasets" / "lootmath-formulas.json").write_text(
        json.dumps(dataset_payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    manifest = {
        "built_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "base_url": base_url,
        "tool_count": len(all_calcs),
        "guide_count": len(guides),
        "total_urls": len(urls),
        "indexable_urls": len(indexable_urls),
        "urls": urls,
    }
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    health_path = DATA_DIR / "site_health.json"
    if health_path.exists():
        try:
            sh = load_json(health_path)
            sh["indexable_pages"] = len(indexable_urls)
            if sh.get("source") == "gsc_api" and len(indexable_urls) > 0:
                idx_n = int(sh.get("indexed_pages") or 0)
                sh["unindexed_ratio"] = round(max(0.0, 1.0 - idx_n / len(indexable_urls)), 3)
            health_path.write_text(json.dumps(sh, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        except Exception:
            pass
    print(f"[OK] Built LootMath: 1 home + {len(all_calcs)} dedicated calculators + 3 category hubs + {len(codes)} code pages + {len(games)} games + {len(guides)} guides + about + privacy = {len(urls)} HTML pages ({len(indexable_urls)} indexable in sitemap, 0 shared calculators)")


if __name__ == "__main__":
    main()
