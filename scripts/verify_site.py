"""LootMath — Automated QA Verifier (XML + Links + Unique Calculators + Playwright E2E on all 10 calculators)."""

from __future__ import annotations

import argparse
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import re
import threading
import xml.etree.ElementTree as ET

HUB_DIR = Path(__file__).resolve().parent.parent
DOCS_DIR = HUB_DIR / "docs"
GAMES_PATH = HUB_DIR / "data" / "games.json"
LINK_RE = re.compile(r'(?:href|src)="([^"]+)"')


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


def check_links() -> None:
    html_files = sorted(DOCS_DIR.rglob("*.html"))
    assert len(html_files) >= 39, f"Expected >=39 HTML pages, got {len(html_files)}"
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
    print(f"[PASS] All {len(html_files)} HTML pages have zero broken internal links")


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

            checks = [
                ("/calc/palworld-breeding/index.html", "wheat", lambda p: p.fill("#pwEggs", "40")),
                ("/calc/valheim-crafting/index.html", "Iron", lambda p: p.select_option("#vhLvl", "4")),
                ("/calc/enshrouded-build/index.html", "HP", lambda p: p.fill("#enLvl", "30")),
                ("/calc/abiotic-power/index.html", "cap", lambda p: p.fill("#abMk", "5")),
                ("/calc/soulmask-tribe/index.html", "Charcoal", lambda p: p.fill("#smQty", "200")),
                ("/calc/fisch-value/index.html", "C$", lambda p: p.click("#chkShiny")),
                ("/calc/grow-a-garden/index.html", "×", lambda p: p.select_option("#growthMut", "50")),
                ("/calc/blox-fruits-trade/index.html", "M", lambda p: p.click("#tabStats")),
                ("/calc/anime-vanguards-traits/index.html", "%", lambda p: p.fill("#avRolls", "1200")),
                ("/calc/sols-rng-odds/index.html", "1 in", lambda p: p.fill("#srLuck", "25")),
            ]
            for path, must_contain, action in checks:
                pg, errs = visit(path)
                action(pg)
                pg.wait_for_timeout(80)
                body = pg.inner_text("body")
                assert must_contain in body and "NaN" not in body and "Formula & Methodology" in body, f"{path} check failed"
                assert not errs, f"{path} errors: {errs}"
                pg.close()

            for path in ("/about/index.html", "/privacy/index.html", "/codes/fisch/index.html", "/games/palworld/index.html", "/guides/fisch-mutation-money-guide/index.html"):
                pg, errs = visit(path)
                assert pg.locator("h1").count() == 1 and "NaN" not in pg.inner_text("body")
                assert not errs, f"{path} errors: {errs}"
                pg.close()

            browser.close()
        print("[PASS] Playwright verified homepage + all 10 dedicated calculators + about/privacy/codes/game/guide (0 errors)")
    finally:
        server.shutdown()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--fast", action="store_true")
    args = parser.parse_args()
    check_unique_calcs()
    check_xml()
    check_links()
    if not args.fast:
        check_playwright()


if __name__ == "__main__":
    main()
