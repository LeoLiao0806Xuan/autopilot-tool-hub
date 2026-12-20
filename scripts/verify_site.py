"""极简工具港 ClearTool Hub - 全站自动化 QA 校验器（链接/XML + Playwright 实测交互）。"""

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
    print("[PASS] sitemap.xml / rss.xml / robots.txt / llms.txt 校验通过")


def check_internal_links() -> int:
    html_files = sorted(DOCS_DIR.rglob("*.html"))
    assert len(html_files) >= 15, f"Too few HTML files: {len(html_files)}"
    broken = []
    for hf in html_files:
        text = hf.read_text(encoding="utf-8")
        # 剔除 <script> 内容避免误判 JS 模板字符串里的占位链接
        cleaned = re.sub(r"<script[\s\S]*?</script>", "", text, flags=re.IGNORECASE)
        for m in LINK_RE.finditer(cleaned):
            ref = m.group(1).strip()
            if not ref or ref.startswith(("http://", "https://", "mailto:", "tel:", "data:", "blob:", "#", "javascript:")):
                continue
            ref_path = ref.split("#", 1)[0].split("?", 1)[0]
            if not ref_path:
                continue
            target = (hf.parent / ref_path).resolve()
            if not target.exists():
                broken.append((str(hf.relative_to(DOCS_DIR)), ref))
    assert not broken, f"Broken internal links found: {broken[:10]}"
    print(f"[PASS] 全站 {len(html_files)} 个 HTML 文件内部链接零死链")
    return len(html_files)


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args) -> None:
        pass


def check_playwright() -> None:
    from playwright.sync_api import sync_playwright

    handler = partial(QuietHandler, directory=str(DOCS_DIR))
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    port = server.server_address[1]
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()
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
                page.wait_for_timeout(200)
                return page, errs

            # 1. 首页搜索过滤
            pg, errs = visit("/index.html")
            pg.fill("#hubSearch", "压缩")
            visible_cards = pg.locator(".tool-card:visible").count()
            assert visible_cards >= 1, "Homepage search failed"
            assert not errs, f"Home errors: {errs}"
            pg.close()

            # 2. 简历工坊
            pg, errs = visit("/tools/resume-craft/index.html")
            assert pg.locator("#resumeSheet").count() == 1
            assert not errs, f"resume-craft errors: {errs}"
            pg.close()

            # 3. 图片批量压缩
            pg, errs = visit("/tools/image-compress/index.html")
            pg.click("#btnSample")
            pg.wait_for_timeout(400)
            sum_txt = pg.inner_text("#summaryBar")
            assert "已处理 1 张图片" in sum_txt, f"image-compress failed: {sum_txt}"
            assert not errs, f"image-compress errors: {errs}"
            pg.close()

            # 4. Markdown 知识卡片
            pg, errs = visit("/tools/pdf-poster-studio/index.html")
            pg.click("#btnGenPng")
            pg.wait_for_timeout(250)
            href = pg.get_attribute("#dlPngLink", "href") or ""
            assert href.startswith("data:image/png;base64,"), "pdf-poster PNG failed"
            assert not errs, f"pdf-poster errors: {errs}"
            pg.close()

            # 5. CSV 乱码修复与去重
            pg, errs = visit("/tools/csv-cleaner/index.html")
            pg.click("#btnSample")
            pg.wait_for_timeout(200)
            st = pg.inner_text("#statBar")
            assert "清洗后 4 行" in st, f"csv-cleaner unexpected stat: {st}"
            assert not errs, f"csv-cleaner errors: {errs}"
            pg.close()

            # 6. 利润定价与个税计算器
            pg, errs = visit("/tools/profit-tax-calc/index.html")
            qty_txt = pg.inner_text("#kNeedQty")
            assert "单/天" in qty_txt, f"profit-calc failed: {qty_txt}"
            pg.click("#tabTax")
            pg.wait_for_timeout(150)
            best = pg.inner_text("#kBestPlan")
            assert "更省" in best, f"tax-calc failed: {best}"
            assert not errs, f"profit-tax errors: {errs}"
            pg.close()

            # 7. SEO 指南页
            pg, errs = visit("/guides/how-to-fit-resume-on-one-page/index.html")
            assert "一页" in pg.inner_text("h1")
            assert not errs, f"guide errors: {errs}"
            pg.close()

            browser.close()
        print("[PASS] Playwright 实测首页 + 5 款工具 + SEO 指南全部零报错、交互全部通过")
    finally:
        server.shutdown()


def main() -> None:
    parser = argparse.ArgumentParser(description="极简工具港自动化 QA 校验器")
    parser.add_argument("--fast", action="store_true", help="跳过 Playwright，仅校验 XML 与内部死链")
    args = parser.parse_args()
    check_xml()
    check_internal_links()
    if not args.fast:
        check_playwright()


if __name__ == "__main__":
    main()
