"""LootMath — Programmatic Gaming Calculators, Verified Codes & Patch Guides Builder."""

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
    "fisch-value": ("Fisch Catch & Mutation Value Calculator", "Roblox", "fisch", "Calculate exact C$ sell values with Shiny, Sparkling, and mutation multipliers."),
    "grow-a-garden": ("Grow a Garden Mutation Stack Calculator", "Roblox", "grow-a-garden", "Weight-squared scaling with Gold/Rainbow and stacked environmental mutations."),
    "blox-fruits-trade": ("Blox Fruits Trade Value (W/F/L) & Stat Calculator", "Roblox", "blox-fruits", "Check fruit trade fairness, 40% Beli gap rules, and optimal Level 2600 stat splits."),
    "gacha-rng-odds": ("Trait Reroll & RNG Aura Odds Calculator", "Roblox", "anime-vanguards", "Exact hit probability, 50%/90% rolls, and AFK hours for Anime Vanguards & Sol's RNG."),
    "palworld-breeding": ("Palworld Cake & 4-Passive Breeding Calculator", "Steam", "palworld", "Bulk Cake ingredients, egg incubation timers, and clean parent inheritance odds."),
    "valheim-crafting": ("Valheim Ore, Coal & Upgrade Calculator", "Steam", "valheim", "Exact ingot, coal (2:1 ratio), smelter time, and boat trip totals for Lv1-Lv4 gear."),
}


def esc(s: object) -> str:
    return html_mod.escape(str(s if s is not None else ""), quote=True)


def load_json(p: Path):
    return json.loads(p.read_text(encoding="utf-8"))


def ads_head(mon: dict) -> str:
    cid = (mon.get("adsense_client") or "").strip()
    if not cid:
        return ""
    return f'<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client={esc(cid)}" crossorigin="anonymous"></script>'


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
      <a href="{rel}index.html#calculators">Calculators</a>
      <a href="{rel}index.html#codes">Active Codes</a>
      <a href="{rel}index.html#games">Games</a>
      <a href="{rel}index.html#guides">Guides</a>
    </nav>
  </div>
</header>"""


def footer_html(site: dict, rel: str) -> str:
    yr = datetime.now().year
    return f"""<footer class="footer">
  <div>© {yr} {esc(site["site_name"])} — Independent fan-made gaming calculators & verified code tracker. Not affiliated with Roblox Corporation or Valve.</div>
  <div style="margin-top:6px;">
    <a href="{rel}index.html">Home</a>·
    <a href="{rel}sitemap.xml">Sitemap</a>·
    <a href="{rel}rss.xml">RSS</a>·
    <a href="{rel}llms.txt">llms.txt</a>
  </div>
</footer>"""


def shell(site: dict, mon: dict, title: str, desc: str, canon: str, rel: str, body: str, lds: list[dict] | None = None) -> str:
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
  {ads_head(mon)}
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

    base_url = site["base_url"].rstrip("/")
    today = datetime.now().strftime("%Y-%m-%d")

    if DOCS_DIR.exists():
        shutil.rmtree(DOCS_DIR)
    for sub in ("", "calc", "codes", "games", "guides"):
        (DOCS_DIR / sub).mkdir(parents=True, exist_ok=True)
    (DOCS_DIR / ".nojekyll").write_text("", encoding="utf-8")
    shutil.copy2(SRC_DIR / "styles.css", DOCS_DIR / "styles.css")
    idx_key = site["indexnow_key"]
    (DOCS_DIR / f"{idx_key}.txt").write_text(idx_key, encoding="utf-8")

    urls: list[dict] = []
    game_map = {g["slug"]: g for g in games}

    # ---- 1. Calculators ----
    calc_count = 0
    for c_slug, (c_title, c_plat, _g_slug, c_desc) in CALC_META.items():
        src = CALC_DIR / f"{c_slug}.html"
        if not src.exists():
            continue
        out_dir = DOCS_DIR / "calc" / c_slug
        out_dir.mkdir(parents=True, exist_ok=True)
        body = src.read_text(encoding="utf-8").replace("<!--AD_TOP-->", ad_slot(mon, "adsense_slot_top"))
        canon = f"{base_url}/calc/{c_slug}/"
        ld = [{"@context": "https://schema.org", "@type": "WebApplication", "name": c_title, "applicationCategory": "GameApplication", "operatingSystem": "Web Browser", "description": c_desc, "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"}}]
        (out_dir / "index.html").write_text(shell(site, mon, f"{c_title} | {site['site_name']}", c_desc, canon, "../../", body, ld), encoding="utf-8")
        urls.append({"url": canon, "lastmod": today, "priority": "0.9", "title": c_title})
        calc_count += 1

    # ---- 2. Active Codes Pages ----
    for c in codes:
        out_dir = DOCS_DIR / "codes" / c["slug"]
        out_dir.mkdir(parents=True, exist_ok=True)
        canon = f"{base_url}/codes/{c['slug']}/"
        active_list = c.get("active", [])
        if active_list:
            code_rows = "\n".join(
                f"""<div class="code-row">
                  <div><span class="code-tag" id="code_{i}">{esc(item["code"])}</span> <span style="margin-left:8px;font-size:13.5px;color:#334155;">{esc(item["reward"])}</span></div>
                  <button class="copy-btn" data-copy="code_{i}" type="button">Copy</button>
                </div>"""
                for i, item in enumerate(active_list)
            )
        else:
            code_rows = '<div class="verdict-box warn"><div><strong>No newly verified active codes right now.</strong><div style="font-size:13px;">Check back after the next developer patch—we never post fake or unverified codes.</div></div></div>'

        exp_html = " ".join(f'<span class="badge" style="background:#f1f5f9;color:#64748b;text-decoration:line-through;">{esc(e)}</span>' for e in c.get("expired", []))
        steps_html = "".join(f"<li>{esc(s)}</li>" for s in c.get("redeem_steps", []))
        faqs = [
            {"q": f"When were these {c['game_name']} codes last checked?", "a": f"Last verified on {c['last_verified']}. Developer codes can expire quickly after events or patches."},
            {"q": f"Why is my {c['game_name']} code not working?", "a": "Check exact capitalization/spelling, make sure the code is not in the expired list below, and verify any level or server requirements."},
        ]
        faq_ld = {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": f["q"], "acceptedAnswer": {"@type": "Answer", "text": f["a"]}} for f in faqs]}
        faq_html = "".join(f'<div class="faq-item"><strong>{esc(f["q"])}</strong><div>{esc(f["a"])}</div></div>' for f in faqs)

        title = f"{c['game_name']} Codes (Verified {c['last_verified']}) | {site['site_name']}"
        desc = f"Verified active {c['game_name']} Roblox codes ({len(active_list)} active as of {c['last_verified']}), redemption steps, and expired code archive."
        body = f"""<main class="wrap-narrow">
  <div class="breadcrumb"><a href="../../index.html">Home</a> / Active Codes / {esc(c['game_name'])}</div>
  <section class="hero">
    <span class="hero-pill">Last Verified: {esc(c['last_verified'])} · {len(active_list)} Active</span>
    <h1>{esc(c['game_name'])} Codes</h1>
    <p>{esc(c['note'])}</p>
  </section>
  {ad_slot(mon, "adsense_slot_top")}
  <section class="panel">
    <h2>Active {esc(c['game_name'])} Codes</h2>
    {code_rows}
  </section>
  <section class="panel">
    <h2>How to Redeem Codes in {esc(c['game_name'])}</h2>
    <ol style="padding-left:20px;line-height:1.85;margin:0;">{steps_html}</ol>
  </section>
  <section class="panel">
    <h2>Expired Codes Archive</h2>
    <div style="display:flex;flex-wrap:wrap;gap:6px;">{exp_html or "None archived yet."}</div>
  </section>
  <section class="panel" style="display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap;">
    <div><strong>Try the {esc(c['game_name'])} Calculator</strong><div style="font-size:13px;color:#475569;">Plan your progression and odds alongside these rewards.</div></div>
    <a class="btn btn-primary" href="../../calc/{esc(c['calc_slug'])}/index.html">Open Calculator →</a>
  </section>
  <section class="panel"><h2>FAQ</h2>{faq_html}</section>
</main>
<script>
document.querySelectorAll('[data-copy]').forEach(btn => {{
  btn.addEventListener('click', () => {{
    const txt = document.getElementById(btn.dataset.copy).textContent;
    if (navigator.clipboard) navigator.clipboard.writeText(txt).catch(()=>{{}});
    const prev = btn.textContent; btn.textContent = 'Copied!';
    setTimeout(() => btn.textContent = prev, 1200);
  }});
}});
</script>"""
        (out_dir / "index.html").write_text(shell(site, mon, title, desc, canon, "../../", body, [faq_ld]), encoding="utf-8")
        urls.append({"url": canon, "lastmod": c["last_verified"], "priority": "0.9", "title": title})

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
    <h1>{esc(g['name'])} Calculators, Codes &amp; Guides</h1>
    <p>{esc(g['summary'])}</p>
  </section>
  {ad_slot(mon, "adsense_slot_top")}
  <section class="panel">
    <h2>Quick Tools for {esc(g['name'])}</h2>
    <div style="display:flex;gap:10px;flex-wrap:wrap;">
      <a class="btn btn-primary" href="../../calc/{esc(g['calc_slug'])}/index.html">{esc(g['calc_title'])} →</a>
      {codes_btn}
      <a class="btn" href="../../guides/{esc(g['guide_slug'])}/index.html">Strategy &amp; Math Guide →</a>
    </div>
  </section>
  <section class="panel">
    <span class="badge {plat_cls}">{esc(g['platform'])}</span>
    <span class="badge info" style="margin-left:6px;">{esc(g['badge'])}</span>
    <p style="margin:12px 0 0;color:#334155;">Bookmark this {esc(g['name'])} hub—our automated tracker checks patches and verified code updates daily.</p>
  </section>
</main>"""
        (out_dir / "index.html").write_text(shell(site, mon, f"{g['name']} Calculators, Codes & Guides | {site['site_name']}", g["summary"], canon, "../../", body), encoding="utf-8")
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
    <h2>FAQ</h2>
    {faq_html}
  </article>
  <section class="panel" style="display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap;">
    <div><strong>Run the numbers yourself</strong><div style="font-size:13px;color:#475569;">Open {esc(g['calc_title'])} for interactive calculations.</div></div>
    <a class="btn btn-primary" href="../../calc/{esc(g['calc_slug'])}/index.html">Launch Calculator →</a>
  </section>
</main>"""
        (out_dir / "index.html").write_text(shell(site, mon, f"{gu['title']} | {site['site_name']}", gu["description"], canon, "../../", body, lds), encoding="utf-8")
        urls.append({"url": canon, "lastmod": gu["published_at"], "priority": "0.75", "title": gu["title"]})

    # ---- 5. Homepage ----
    calc_cards = "\n".join(
        f"""<article class="card filter-item" data-plat="{plat}" data-q="{esc(title + ' ' + desc)}">
          <div class="card-head"><span class="badge {'roblox' if plat=='Roblox' else 'steam'}">{plat}</span><span class="badge ok">Interactive</span></div>
          <h3 class="card-title">{esc(title)}</h3>
          <p class="card-desc">{esc(desc)}</p>
          <a class="btn btn-primary btn-sm" href="./calc/{slug}/index.html">Open Calculator →</a>
        </article>"""
        for slug, (title, plat, _gs, desc) in CALC_META.items()
    )
    code_cards = "\n".join(
        f"""<article class="card filter-item" data-plat="Roblox" data-q="{esc(c['game_name'] + ' codes')}">
          <div class="card-head"><span class="badge roblox">Roblox</span><span class="badge {'ok' if c['active'] else 'warn'}">{len(c['active'])} Active</span></div>
          <h3 class="card-title">{esc(c['game_name'])} Codes</h3>
          <p class="card-desc">Verified {esc(c['last_verified'])} · One-click copy + redemption guide.</p>
          <a class="btn btn-sm" href="./codes/{esc(c['slug'])}/index.html">View Codes →</a>
        </article>"""
        for c in codes
    )
    game_cards = "\n".join(
        f"""<article class="card filter-item" data-plat="{esc(g['platform'])}" data-q="{esc(g['name'] + ' ' + g['genre'])}">
          <div class="card-head"><span class="badge {'roblox' if g['platform']=='Roblox' else 'steam'}">{esc(g['platform'])}</span><span class="badge info">{esc(g['badge'])}</span></div>
          <h3 class="card-title">{esc(g['name'])}</h3>
          <p class="card-desc">{esc(g['summary'])}</p>
          <a class="btn btn-sm" href="./games/{esc(g['slug'])}/index.html">Open Hub →</a>
        </article>"""
        for g in games
    )
    guide_cards = "\n".join(
        f"""<a class="card" href="./guides/{esc(gu['slug'])}/index.html" style="text-decoration:none;">
          <div class="card-title">{esc(gu['title'])}</div>
          <div style="font-size:12px;color:#64748b;margin-bottom:6px;">{esc(gu['published_at'])}</div>
          <p class="card-desc">{esc(gu['description'])}</p>
        </a>"""
        for gu in guides
    )

    home_body = f"""<main class="wrap">
  <section class="hero">
    <span class="hero-pill">Updated {esc(site['last_updated'])} · {calc_count} Calculators · {len(codes)} Code Trackers · {len(games)} Games</span>
    <h1>Game Value Calculators, Verified Codes &amp; Patch Guides</h1>
    <p>{esc(site['site_description'])}</p>
    <div class="search-row"><input id="hubSearch" type="search" placeholder="Search games, calculators, or codes (e.g. Fisch, Blox Fruits, Valheim)..." /></div>
  </section>
  {ad_slot(mon, "adsense_slot_top")}
  <div class="filter-bar" id="platBar">
    <button class="filter-btn active" data-plat="All" type="button">All Platforms</button>
    <button class="filter-btn" data-plat="Roblox" type="button">Roblox</button>
    <button class="filter-btn" data-plat="Steam" type="button">Steam Indie</button>
  </div>
  <section id="calculators"><h2>Interactive Value &amp; Odds Calculators ({calc_count})</h2><div class="grid-3">{calc_cards}</div></section>
  <section id="codes" style="margin-top:28px;"><h2>Verified Roblox Active Codes ({len(codes)})</h2><div class="grid-3">{code_cards}</div></section>
  <section id="games" style="margin-top:28px;"><h2>Trending Game Hubs ({len(games)})</h2><div class="grid-3">{game_cards}</div></section>
  <section id="guides" style="margin-top:28px;"><h2>Strategy &amp; Math Guides ({len(guides)})</h2><div class="grid-3">{guide_cards}</div></section>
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

    # ---- 6. sitemap.xml, robots.txt, rss.xml, llms.txt ----
    sm = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "\n".join(
        f"  <url><loc>{esc(u['url'])}</loc><lastmod>{u['lastmod']}</lastmod><priority>{u['priority']}</priority></url>" for u in urls
    ) + "\n</urlset>\n"
    (DOCS_DIR / "sitemap.xml").write_text(sm, encoding="utf-8")
    (DOCS_DIR / "robots.txt").write_text(f"User-agent: *\nAllow: /\n\nSitemap: {base_url}/sitemap.xml\n", encoding="utf-8")
    rss_items = "\n".join(f"    <item><title>{esc(u['title'])}</title><link>{esc(u['url'])}</link><guid>{esc(u['url'])}</guid><pubDate>{u['lastmod']}</pubDate></item>" for u in urls[:30])
    (DOCS_DIR / "rss.xml").write_text(f'<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0"><channel><title>{esc(site["site_name"])}</title><link>{esc(base_url+"/")}</link><description>{esc(site["site_description"])}</description><language>en-us</language>\n{rss_items}\n</channel></rss>\n', encoding="utf-8")
    llms = [f"# {site['site_name']}", "", f"> {site['site_description']}", "", "## Calculators"] + [
        f"- [{t}]({base_url}/calc/{s}/): {d}" for s, (t, _p, _g, d) in CALC_META.items()
    ] + ["", "## Active Codes"] + [f"- [{c['game_name']} Codes]({base_url}/codes/{c['slug']}/): Verified {c['last_verified']}" for c in codes]
    (DOCS_DIR / "llms.txt").write_text("\n".join(llms) + "\n", encoding="utf-8")

    manifest = {
        "built_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "base_url": base_url,
        "tool_count": calc_count + len(codes),
        "guide_count": len(guides),
        "total_urls": len(urls),
        "urls": urls,
    }
    (DATA_DIR / "build_manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[OK] Built LootMath: 1 home + {calc_count} calculators + {len(codes)} code pages + {len(games)} games + {len(guides)} guides = {len(urls)} URLs")


if __name__ == "__main__":
    main()
