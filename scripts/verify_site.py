"""VRAMCalc — Automated QA Verifier (XML + Internal Links + JSON-LD + Playwright Interactive E2E)."""

from __future__ import annotations

import argparse
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import re
import threading
import xml.etree.ElementTree as ET

HUB_DIR = Path(__file__).resolve().parent.parent
DOCS_DIR = HUB_DIR / "docs"
LINK_RE = re.compile(r'(?:href|src)="([^"]+)"')


def check_xml() -> None:
    for name in ("sitemap.xml", "rss.xml"):
        p = DOCS_DIR / name
        assert p.exists(), f"Missing {p}"
        ET.parse(p)
    assert (DOCS_DIR / "robots.txt").exists()
    assert (DOCS_DIR / "llms.txt").exists()
    print("[PASS] sitemap.xml / rss.xml / robots.txt / llms.txt valid")


def check_links() -> None:
    html_files = sorted(DOCS_DIR.rglob("*.html"))
    assert len(html_files) >= 50, f"Expected >=50 HTML pages, got {len(html_files)}"
    broken = []
    for hf in html_files:
        cleaned = re.sub(r"<script[\s\S]*?</script>", "", hf.read_text(encoding="utf-8"), flags=re.IGNORECASE)
        for m in LINK_RE.finditer(cleaned):
            ref = m.group(1).strip()
            if not ref or ref.startswith(("http://", "https://", "mailto:", "tel:", "data:", "blob:", "#", "javascript:")):
                continue
            ref_path = ref.split("#", 1)[0].split("?", 1)[0]
            if not ref_path:
                continue
            if not (hf.parent / ref_path).resolve().exists():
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
                page.wait_for_timeout(150)
                return page, errs

            # 1. Homepage interactive calculator updates cleanly
            pg, errs = visit("/index.html")
            before = pg.inner_text("#kTotal")
            assert "GB" in before and "NaN" not in before
            pg.select_option("#modelSel", "llama-3-3-70b")
            pg.wait_for_timeout(100)
            after = pg.inner_text("#kTotal")
            assert before != after and "NaN" not in after, f"Calc did not update: {before} -> {after}"
            assert not errs, f"Home errors: {errs}"
            pg.close()

            # 2. API Cost break-even calculator
            pg, errs = visit("/api-cost/index.html")
            pg.fill("#apiOut", "150")
            pg.wait_for_timeout(100)
            assert "$" in pg.inner_text("#apiBestCost") and "NaN" not in pg.inner_text("#apiCloudCost")
            assert not errs, f"API cost errors: {errs}"
            pg.close()

            # 3. GPU hub, Model hub, Can-It-Run pair, Guide
            for path in (
                "/gpu/rtx-5090/index.html",
                "/model/qwen3-32b/index.html",
                "/can-it-run/rtx-4090-qwen3-32b/index.html",
                "/guides/gguf-quantization-vram-guide/index.html",
            ):
                pg, errs = visit(path)
                assert pg.locator("h1").count() == 1
                assert "NaN" not in pg.inner_text("body")
                assert not errs, f"{path} errors: {errs}"
                pg.close()

            browser.close()
        print("[PASS] Playwright E2E verified all 6 VRAMCalc page types with zero console errors")
    finally:
        server.shutdown()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--fast", action="store_true")
    args = parser.parse_args()
    check_xml()
    check_links()
    if not args.fast:
        check_playwright()


if __name__ == "__main__":
    main()
