"""LootMath — Automated QA Verifier (XML + Links + Unique Calculators + Code Sources/Noindex + Playwright E2E)."""

from __future__ import annotations

import argparse
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import re
import sys
import threading
import xml.etree.ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parent))
from calc_templates import validate_template_spec

HUB_DIR = Path(__file__).resolve().parent.parent
DOCS_DIR = HUB_DIR / "docs"
GAMES_PATH = HUB_DIR / "data" / "games.json"
CODES_PATH = HUB_DIR / "data" / "codes.json"
LINK_RE = re.compile(r'(?:href|src)="([^"]+)"')
THIRD_PARTY_MOCK_RE = re.compile(
    r"^https?://(static\.cloudflareinsights\.com|cloudflareinsights\.com|www\.googletagmanager\.com|pagead2\.googlesyndication\.com)/"
)


def check_unique_calcs() -> None:
    games = json.loads(GAMES_PATH.read_text(encoding="utf-8"))
    slugs = [g["calc_slug"] for g in games]
    assert len(slugs) == len(set(slugs)), f"Duplicate calculators detected: {slugs}"
    print(f"[PASS] All {len(games)} games map to unique 1-to-1 dedicated calculators")


def check_xml() -> None:
    for name in ("sitemap.xml", "rss.xml"):
        ET.parse(DOCS_DIR / name)
    assert (DOCS_DIR / "robots.txt").exists() and (DOCS_DIR / "llms.txt").exists()
    print("[PASS] sitemap.xml / rss.xml / robots.txt / llms.txt valid")


def check_codes_integrity() -> None:
    games = json.loads(GAMES_PATH.read_text(encoding="utf-8"))
    games_map = {g["slug"]: g for g in games}
    codes = json.loads(CODES_PATH.read_text(encoding="utf-8"))
    sitemap_text = (DOCS_DIR / "sitemap.xml").read_text(encoding="utf-8")
    for c in codes:
        slug = c["slug"]
        assert slug in games_map, f"Code page '{slug}' has no matching game in games.json"
        assert c["calc_slug"] == games_map[slug]["calc_slug"], (
            f"Code page '{slug}' calc_slug '{c['calc_slug']}' != game calc_slug '{games_map[slug]['calc_slug']}'"
        )
        active = c.get("active", [])
        for item in active:
            src = (item.get("source") or "").strip()
            assert src.startswith("https://"), f"Code '{item.get('code')}' in '{slug}' missing https:// source"
        page_html = (DOCS_DIR / "codes" / slug / "index.html").read_text(encoding="utf-8")
        if not active:
            assert 'name="robots" content="noindex, follow"' in page_html, f"Empty code page '{slug}' missing noindex"
            title_m = re.search(r"<title>(.*?)</title>", page_html, flags=re.IGNORECASE | re.DOTALL)
            assert title_m and "Verified" not in title_m.group(1), f"Empty code page '{slug}' title must not contain 'Verified'"
            assert f"/codes/{slug}/" not in sitemap_text, f"Empty code page '{slug}' must not appear in sitemap.xml"
    print(f"[PASS] All {len(codes)} code pages match games 1-to-1, carry https:// sources, and noindex empty pages")


def check_links() -> None:
    games = json.loads(GAMES_PATH.read_text(encoding="utf-8"))
    min_pages = len(games) * 2 + 3
    html_files = sorted(DOCS_DIR.rglob("*.html"))
    assert len(html_files) >= min_pages, f"Expected >={min_pages} HTML pages, got {len(html_files)}"
    assert (DOCS_DIR / "og-card.png").exists(), "Missing docs/og-card.png"
    broken = []
    for hf in html_files:
        cleaned = re.sub(r"<script[\s\S]*?</script>", "", hf.read_text(encoding="utf-8"), flags=re.IGNORECASE)
        for m in LINK_RE.finditer(cleaned):
            ref = m.group(1).strip()
            if not ref or ref.startswith(("http://", "https://", "mailto:", "tel:", "data:", "blob:", "#", "javascript:")):
                continue
            ref_path = ref.split("#", 1)[0].split("?", 1)[0]
            if ref_path and not (hf.parent / ref_path).resolve().exists():
                broken.append((str(hf.relative_to(DOCS_DIR)), ref))
    assert not broken, f"Broken internal links: {broken[:10]}"
    print(f"[PASS] All {len(html_files)} HTML pages have zero broken internal links (and og-card.png present)")


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args) -> None:
        pass


def check_playwright() -> None:
    from playwright.sync_api import sync_playwright

    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(QuietHandler, directory=str(DOCS_DIR)))
    port = server.server_address[1]
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{port}"

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            ctx = browser.new_context(viewport={"width": 1280, "height": 860})
            ctx.route(
                THIRD_PARTY_MOCK_RE,
                lambda route: route.fulfill(status=200, content_type="application/javascript", body=""),
            )

            def visit(path: str):
                page = ctx.new_page()
                errs: list[str] = []
                page.on("pageerror", lambda e: errs.append(f"pageerror: {e}"))
                page.on("console", lambda m: errs.append(f"console.{m.type}: {m.text}") if m.type == "error" else None)
                page.goto(base + path, wait_until="load")
                page.wait_for_timeout(120)
                return page, errs

            pg, errs = visit("/index.html")
            pg.fill("#hubSearch", "Abiotic")
            assert pg.locator(".filter-item:visible").count() >= 1
            assert not errs, errs
            pg.close()

            checks_map = {
                "palworld-breeding": (("200", "600 wheat"), lambda p: p.fill("#pwEggs", "40")),
                "valheim-crafting": (("202 Iron", "404"), lambda p: p.select_option("#vhLvl", "4")),
                "enshrouded-build": (("HP",), lambda p: p.fill("#enLvl", "30")),
                "abiotic-power": (("cap",), lambda p: p.fill("#abMk", "5")),
                "soulmask-tribe": (("Charcoal",), lambda p: p.fill("#smQty", "200")),
                "server-ram-calc": (("32 GB RAM",), lambda p: p.fill("#srPlayers", "12")),
                "core-keeper-mining": (("2 hits", "2,880 ore/hr"), lambda p: p.fill("#ckDrills", "8")),
                "v-rising-servant-calc": (("%", "base"), lambda p: p.fill("#vrGear", "74")),
                "risk-of-rain-2-proc": (("60.0%", "2.50×"), lambda p: p.fill("#rrTougher", "10")),
                "fisch-value": (("C$",), lambda p: p.click("#chkShiny")),
                "grow-a-garden": (("×",), lambda p: p.select_option("#growthMut", "50")),
                "blox-fruits-trade": (("M",), lambda p: p.click("#tabStats")),
                "anime-vanguards-traits": (("%",), lambda p: p.fill("#avRolls", "1200")),
                "sols-rng-odds": (("1 in",), lambda p: p.fill("#srLuck", "25")),
            }
            calc_pages = sorted((DOCS_DIR / "calc").glob("*/index.html"))
            for cp in calc_pages:
                slug = cp.parent.name
                path = f"/calc/{slug}/index.html"
                pg, errs = visit(path)
                if slug in checks_map:
                    must_list, action = checks_map[slug]
                    action(pg)
                    pg.wait_for_timeout(80)
                    body = pg.inner_text("body")
                    for token in must_list:
                        assert token in body, f"{path} math assertion failed: expected '{token}'"
                    assert "NaN" not in body and "Formula & Methodology" in body, f"{path} check failed"
                else:
                    assert pg.locator("h1").count() == 1, f"{path} expected 1 h1"
                    body = pg.inner_text("body")
                    assert "Formula & Methodology" in body and "NaN" not in body, f"{path} smoke check failed"
                    num_inp = pg.locator('input[type="number"]:visible').first
                    sel_inp = pg.locator("select:visible").first
                    if num_inp.count() > 0:
                        val = num_inp.input_value() or "1"
                        num_inp.fill(val)
                        num_inp.dispatch_event("change")
                    elif sel_inp.count() > 0:
                        sel_inp.dispatch_event("change")
                    pg.wait_for_timeout(80)
                    assert "NaN" not in pg.inner_text("body"), f"{path} produced NaN after input"
                assert not errs, f"{path} errors: {errs}"
                pg.close()

            # Verify URL-state Share Build Link round-trip on abiotic-power
            pg, errs = visit("/calc/abiotic-power/index.html")
            pg.fill("#abMk", "7")
            pg.click("#lmShareBtn")
            pg.wait_for_timeout(80)
            shared_url = pg.url
            assert "s=" in shared_url, f"Share button did not update URL query: {shared_url}"
            pg.close()

            pg2, errs2 = visit(shared_url.replace(base, ""))
            assert pg2.input_value("#abMk") == "7", f"Expected restored #abMk=7, got {pg2.input_value('#abMk')}"
            pg2.click("#lmDiscordBtn")
            pg2.wait_for_timeout(60)
            assert "Discord Summary Copied!" in pg2.inner_text("#lmDiscordBtn"), "Discord summary button failed"
            pg2.click("#lmEmbedBtn")
            pg2.wait_for_timeout(60)
            assert "Embed Code Copied!" in pg2.inner_text("#lmEmbedBtn"), "Embed widget button failed"
            assert "NaN" not in pg2.inner_text("body")
            assert not errs and not errs2, f"Share round-trip errors: {errs} {errs2}"
            pg2.close()

            pg_emb, errs_emb = visit("/calc/abiotic-power/index.html?embed=1")
            assert not pg_emb.locator(".topbar").is_visible(), "Embed mode should hide .topbar"
            assert "Powered by LootMath" in pg_emb.inner_text("body"), "Embed mode missing attribution link"
            assert not errs_emb, f"Embed mode errors: {errs_emb}"
            pg_emb.close()

            extra_paths = (
                "/steam/index.html",
                "/roblox/index.html",
                "/formulas/index.html",
                "/about/index.html",
                "/privacy/index.html",
                "/codes/fisch/index.html",
                "/codes/anime-vanguards/index.html",
                "/games/palworld/index.html",
                "/guides/fisch-mutation-money-guide/index.html",
            )
            for path in extra_paths:
                pg, errs = visit(path)
                assert pg.locator("h1").count() == 1 and "NaN" not in pg.inner_text("body"), f"{path} content check failed"
                assert not errs, f"{path} errors: {errs}"
                pg.close()

            browser.close()
        print(f"[PASS] Playwright verified homepage + all {len(calc_pages)} dedicated calculators + share-link round-trip + 3 hubs + about/privacy/codes/game/guide (0 errors)")
    finally:
        server.shutdown()


def check_duplicate_titles() -> None:
    seen: dict[str, str] = {}
    dupes: list[tuple[str, str, str]] = []
    for hf in sorted(DOCS_DIR.rglob("*.html")):
        txt = hf.read_text(encoding="utf-8")
        m = re.search(r"<title>(.*?)</title>", txt, flags=re.IGNORECASE | re.DOTALL)
        if not m:
            continue
        title = re.sub(r"\s+", " ", m.group(1)).strip()
        rel = str(hf.relative_to(DOCS_DIR))
        if title in seen:
            dupes.append((title, seen[title], rel))
        else:
            seen[title] = rel
    assert not dupes, f"Duplicate page titles detected: {dupes[:5]}"
    print(f"[PASS] All {len(seen)} HTML pages have unique <title> tags (0 duplicates)")


def check_coppa_and_privacy() -> None:
    site = json.loads((HUB_DIR / "config" / "site.json").read_text(encoding="utf-8"))
    games = json.loads(GAMES_PATH.read_text(encoding="utf-8"))
    guides = json.loads((HUB_DIR / "data" / "guides.json").read_text(encoding="utf-8"))
    roblox_games = {g["slug"] for g in games if g.get("platform") == "Roblox"}
    roblox_calcs = {g["calc_slug"] for g in games if g.get("platform") == "Roblox"}
    roblox_guides = {gu["slug"] for gu in guides if gu.get("game_slug") in roblox_games}

    roblox_paths = [DOCS_DIR / "roblox" / "index.html"]
    roblox_paths += [DOCS_DIR / "calc" / s / "index.html" for s in roblox_calcs]
    roblox_paths += [DOCS_DIR / "games" / s / "index.html" for s in roblox_games]
    roblox_paths += [DOCS_DIR / "guides" / s / "index.html" for s in roblox_guides if (DOCS_DIR / "guides" / s / "index.html").exists()]
    roblox_paths += list((DOCS_DIR / "codes").glob("*/index.html"))

    for rp in roblox_paths:
        txt = rp.read_text(encoding="utf-8")
        assert "googletagmanager.com" not in txt, f"COPPA violation: GA4 loaded on Roblox page {rp}"
        assert "shockbyte.com" not in txt, f"COPPA violation: Affiliate link on Roblox page {rp}"

    priv_txt = (DOCS_DIR / "privacy" / "index.html").read_text(encoding="utf-8")
    if (site.get("ga4_measurement_id") or "").strip():
        assert "Google Analytics 4" in priv_txt, "Privacy policy must disclose Google Analytics 4 when enabled"
        assert "Consent Mode v2" in priv_txt, "Privacy policy must disclose GA4 Consent Mode v2 for EEA/UK/CH"
        for sp in (DOCS_DIR / "steam" / "index.html", DOCS_DIR / "calc" / "palworld-breeding" / "index.html"):
            stxt = sp.read_text(encoding="utf-8")
            assert 'gtag("consent","default"' in stxt and '"analytics_storage":"denied"' in stxt, f"Missing GA4 Consent Mode v2 default-denied on {sp}"
    if site.get("cloudflare_pages_standby", True):
        assert (DOCS_DIR / "_headers").exists(), "Missing docs/_headers for Cloudflare Pages standby noindex"
    print(f"[PASS] COPPA, Consent Mode v2 & privacy audit passed across {len(roblox_paths)} Roblox pages + Steam GA4 pages")


def check_v6_templates_and_dataset() -> None:
    tpl_path = HUB_DIR / "data" / "template_calcs.json"
    if tpl_path.exists():
        tpls = json.loads(tpl_path.read_text(encoding="utf-8"))
        for spec in tpls:
            validate_template_spec(spec)
    ds_path = DOCS_DIR / "datasets" / "lootmath-formulas.json"
    assert ds_path.exists(), "Missing docs/datasets/lootmath-formulas.json"
    ds = json.loads(ds_path.read_text(encoding="utf-8"))
    assert ds.get("calculator_count", 0) >= 14 and len(ds.get("calculators", [])) == ds["calculator_count"]

    # Ensure non-hosting single-player / P2P games never show "Running a multiplayer world in"
    games = json.loads(GAMES_PATH.read_text(encoding="utf-8"))
    for g in games:
        if g.get("platform") == "Steam" and g.get("hosting_eligible") is False:
            hub_txt = (DOCS_DIR / "games" / g["slug"] / "index.html").read_text(encoding="utf-8")
            calc_txt = (DOCS_DIR / "calc" / g["calc_slug"] / "index.html").read_text(encoding="utf-8")
            assert "Running a multiplayer world in" not in hub_txt, f"Misleading server hosting copy on {g['slug']} hub"
            assert "Running a multiplayer world in" not in calc_txt, f"Misleading server hosting copy on {g['calc_slug']}"
    print(f"[PASS] Open formula dataset ({ds['calculator_count']} calcs), template specs & hosting-eligibility routing valid")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--fast", action="store_true")
    args = parser.parse_args()
    check_unique_calcs()
    check_xml()
    check_links()
    check_duplicate_titles()
    check_codes_integrity()
    check_coppa_and_privacy()
    check_v6_templates_and_dataset()
    if not args.fast:
        check_playwright()


if __name__ == "__main__":
    main()
