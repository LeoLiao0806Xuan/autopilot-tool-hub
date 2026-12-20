"""极简工具港 ClearTool Hub - 零成本确定性静态站构建器。

自动完成：
1. 生成首页 docs/index.html（搜索 + 分类筛选 + 精选工具 + 最新 SEO 指南 + Pro 变现卡）
2. 同步简页工坊旗舰在线版至 docs/tools/resume-craft/index.html（注入返回导航与 SEO Meta，不破坏 ECDSA 验签）
3. 构建其余所有微工具页 docs/tools/<slug>/index.html（含 JSON-LD SoftwareApplication）
4. 构建全部 SEO 指南页 docs/guides/<slug>/index.html（含 FAQPage JSON-LD 与直达工具卡片）
5. 自动生成 sitemap.xml、robots.txt、rss.xml、llms.txt、<indexnow-key>.txt、.nojekyll
6. 写出 data/build_manifest.json 供 promote_ping.py 做增量收录推送
"""

from __future__ import annotations

from datetime import datetime
import html as html_mod
import json
from pathlib import Path
import re
import shutil

HUB_DIR = Path(__file__).resolve().parent.parent
CFG_DIR = HUB_DIR / "config"
SRC_DIR = HUB_DIR / "site_src"
DOCS_DIR = HUB_DIR / "docs"
DATA_DIR = HUB_DIR / "data"
ARTICLES_PATH = HUB_DIR / "content" / "seo_articles.json"
RESUME_CRAFT_SRC = HUB_DIR.parent / "resume-craft-studio" / "dist" / "online" / "index.html"


def esc(s: str) -> str:
    return html_mod.escape(str(s or ""), quote=True)


def load_json(path: Path) -> dict | list:
    return json.loads(path.read_text(encoding="utf-8"))


def build_adsense_head(mon: dict) -> str:
    client = (mon.get("adsense_client") or "").strip()
    if not client:
        return ""
    return (
        f'<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client={esc(client)}" '
        f'crossorigin="anonymous"></script>'
    )


def build_ad_slot(mon: dict, slot_key: str) -> str:
    client = (mon.get("adsense_client") or "").strip()
    slot = (mon.get(slot_key) or "").strip()
    if not (client and slot):
        return ""
    return (
        f'<div class="ad-slot"><ins class="adsbygoogle" style="display:block" '
        f'data-ad-client="{esc(client)}" data-ad-slot="{esc(slot)}" '
        f'data-ad-format="auto" data-full-width-responsive="true"></ins>'
        f'<script>(adsbygoogle = window.adsbygoogle || []).push({{}});</script></div>'
    )


def nav_html(site: dict, rel_root: str) -> str:
    return f"""<header class="hub-nav no-print">
  <div class="hub-nav-inner">
    <a class="hub-brand" href="{rel_root}index.html">
      <span class="hub-logo">港</span>
      <span>{esc(site["short_name"])}</span>
    </a>
    <nav class="hub-links" aria-label="主导航">
      <a href="{rel_root}index.html">全部工具</a>
      <a href="{rel_root}tools/resume-craft/index.html">简历工坊</a>
      <a href="{rel_root}index.html#guides">实用指南</a>
      <a href="{rel_root}rss.xml">RSS</a>
    </nav>
  </div>
</header>"""


def footer_html(site: dict, rel_root: str) -> str:
    year = datetime.now().year
    return f"""<footer class="hub-footer no-print">
  <div>© {year} {esc(site["site_name"])} · 全部工具纯浏览器本地运行 · 零上传隐私保护</div>
  <div style="margin-top:6px;">
    <a href="{rel_root}index.html">首页</a>·
    <a href="{rel_root}tools/resume-craft/index.html">简页工坊</a>·
    <a href="{rel_root}sitemap.xml">Sitemap</a>·
    <a href="{rel_root}llms.txt">llms.txt</a>
  </div>
</footer>"""


def cta_strip_html(mon: dict, rel_root: str) -> str:
    pro_url = (mon.get("checkout_url_pro") or "").strip()
    btn_href = pro_url if pro_url else f"{rel_root}tools/resume-craft/index.html"
    btn_label = "立即获取旗舰永久版 →" if pro_url else "免费试用简页工坊 →"
    extra = ' target="_blank" rel="noopener"' if pro_url else ""
    return f"""<section class="cta-strip no-print">
  <div>
    <h3>需要无水印矢量 PDF 简历、保研学术 CV 与作品集网页？</h3>
    <p>基础版 ¥{mon.get("pro_price_basic", 19.9)} / 旗舰版 ¥{mon.get("pro_price_flagship", 39.9)} 一次买断无自动续费 · 本地零上传隐私安全。</p>
  </div>
  <a class="btn btn-primary" href="{esc(btn_href)}"{extra}>{btn_label}</a>
</section>"""


def main() -> None:
    site = load_json(CFG_DIR / "site.json")
    mon = load_json(CFG_DIR / "monetization.json")
    articles = load_json(ARTICLES_PATH)
    base_url = site["base_url"].rstrip("/")
    today = datetime.now().strftime("%Y-%m-%d")

    if DOCS_DIR.exists():
        shutil.rmtree(DOCS_DIR)
    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    (DOCS_DIR / "tools").mkdir(exist_ok=True)
    (DOCS_DIR / "guides").mkdir(exist_ok=True)
    (DOCS_DIR / ".nojekyll").write_text("", encoding="utf-8")

    # 拷贝公共样式
    shutil.copy2(SRC_DIR / "common.css", DOCS_DIR / "common.css")

    # IndexNow 验证文件
    idx_key = site["indexnow_key"]
    (DOCS_DIR / f"{idx_key}.txt").write_text(idx_key, encoding="utf-8")

    urls_manifest: list[dict] = []
    ads_head = build_adsense_head(mon)
    ad_top = build_ad_slot(mon, "adsense_slot_top")
    ad_bot = build_ad_slot(mon, "adsense_slot_bottom")

    # ---- 1. 构建全部工具页 ----
    tools = site["tools"]
    for tool in tools:
        slug = tool["slug"]
        out_dir = DOCS_DIR / "tools" / slug
        out_dir.mkdir(parents=True, exist_ok=True)
        out_file = out_dir / "index.html"
        canonical = f"{base_url}/tools/{slug}/"

        if tool.get("source_type") == "sync_resume_craft" and RESUME_CRAFT_SRC.exists():
            html = RESUME_CRAFT_SRC.read_text(encoding="utf-8")
            back_pill = (
                '<a href="../../index.html" class="no-print" '
                'style="position:fixed;left:12px;bottom:12px;z-index:99;background:#0f172a;color:#fff;'
                'padding:6px 12px;border-radius:999px;font-size:12px;font-weight:700;text-decoration:none;'
                'box-shadow:0 6px 16px rgba(15,23,42,0.25);">← 极简工具港</a>'
            )
            ld_json = json.dumps({
                "@context": "https://schema.org",
                "@type": "SoftwareApplication",
                "name": tool["name"],
                "operatingSystem": "Web Browser",
                "applicationCategory": "BusinessApplication",
                "description": tool["short_desc"],
                "offers": {"@type": "Offer", "price": "0", "priceCurrency": "CNY"},
            }, ensure_ascii=False)
            meta_inject = (
                f'<link rel="canonical" href="{esc(canonical)}" />\n'
                f'<meta name="description" content="{esc(tool["short_desc"])}" />\n'
                f'<script type="application/ld+json">{ld_json}</script>\n'
                f'{ads_head}\n'
            )
            html = html.replace("</head>", meta_inject + "</head>", 1)
            html = html.replace("</body>", back_pill + "\n</body>", 1)
            # 替换为独立站纯网页自动发卡文案，彻底去除旧平台字样
            html = html.replace(
                "粘贴小红书自动发货给你的激活码...",
                "粘贴自动发卡系统发送给你的永久激活码...",
            )
            pro_url = (mon.get("checkout_url_pro") or "").strip()
            if pro_url:
                new_tip = (
                    f'支持微信/支付宝在线购买，系统 24h 自动秒发永久激活码，零等待、一次买断不自动续费。<br>'
                    f'<a href="{esc(pro_url)}" target="_blank" rel="noopener" '
                    f'style="display:inline-block;margin-top:6px;font-weight:800;color:#1e40af;">点此直达自动发卡购买页 →</a>'
                )
            else:
                new_tip = "支持微信/支付宝在线购买永久激活码（爱发电 / 面包多自动发卡通道接入中），一次买断不自动续费。"
            html = html.replace(
                "请在小红书搜索「简页工坊」或在对应笔记左下角商品卡拍下，系统自动秒发激活码 + 离线备用包，零等待、永久买断不自动续费。",
                new_tip,
            )
            out_file.write_text(html, encoding="utf-8")
        else:
            src_file = SRC_DIR / "tools" / slug / "index.html"
            if not src_file.exists():
                raise FileNotFoundError(f"Missing tool source: {src_file}")
            html = src_file.read_text(encoding="utf-8")
            ld_json = json.dumps({
                "@context": "https://schema.org",
                "@type": "SoftwareApplication",
                "name": tool["name"],
                "operatingSystem": "Web Browser",
                "applicationCategory": "UtilitiesApplication",
                "description": tool["short_desc"],
                "offers": {"@type": "Offer", "price": "0", "priceCurrency": "CNY"},
            }, ensure_ascii=False)
            head_inject = (
                f'<link rel="canonical" href="{esc(canonical)}" />\n'
                f'<meta name="keywords" content="{esc(",".join(tool.get("keywords", [])))}" />\n'
                f'<script type="application/ld+json">{ld_json}</script>\n'
                f'{ads_head}\n'
            )
            html = html.replace("</head>", head_inject + "</head>", 1)
            html = html.replace("<!--HUB_NAV-->", nav_html(site, "../../") + ad_top)
            html = html.replace("<!--HUB_CTA-->", cta_strip_html(mon, "../../") + ad_bot)
            html = html.replace("<!--HUB_FOOTER-->", footer_html(site, "../../"))
            out_file.write_text(html, encoding="utf-8")

        urls_manifest.append({"url": canonical, "lastmod": today, "priority": "0.9", "kind": "tool", "title": tool["name"]})

    # ---- 2. 构建全部 SEO 指南文章页 ----
    tool_map = {t["slug"]: t for t in tools}
    for art in articles:
        slug = art["slug"]
        out_dir = DOCS_DIR / "guides" / slug
        out_dir.mkdir(parents=True, exist_ok=True)
        canonical = f"{base_url}/guides/{slug}/"
        rel_tool = tool_map.get(art.get("related_tool", ""), tools[0])

        sections_html = "\n".join(
            f"<h2>{esc(sec['heading'])}</h2>\n<p>{esc(sec['body'])}</p>"
            for sec in art.get("sections", [])
        )
        faqs = art.get("faqs", [])
        faq_html = ""
        faq_ld = None
        if faqs:
            faq_html = "<h2>常见问题 FAQ</h2>\n" + "\n".join(
                f'<div class="faq-item"><strong>Q：{esc(f["q"])}</strong><div>{esc(f["a"])}</div></div>'
                for f in faqs
            )
            faq_ld = {
                "@context": "https://schema.org",
                "@type": "FAQPage",
                "mainEntity": [
                    {"@type": "Question", "name": f["q"], "acceptedAnswer": {"@type": "Answer", "text": f["a"]}}
                    for f in faqs
                ],
            }
        art_ld = {
            "@context": "https://schema.org",
            "@type": "Article",
            "headline": art["title"],
            "description": art["description"],
            "datePublished": art.get("published_at", today),
            "author": {"@type": "Organization", "name": site["short_name"]},
        }
        related_guides = [a for a in articles if a["slug"] != slug][:4]
        rel_links = "\n".join(
            f'<li><a href="../{esc(a["slug"])}/index.html">{esc(a["title"])}</a></li>'
            for a in related_guides
        )

        page_html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{esc(art["title"])} - {esc(site["short_name"])}</title>
  <meta name="description" content="{esc(art["description"])}" />
  <meta name="keywords" content="{esc(",".join(art.get("keywords", [])))}" />
  <link rel="canonical" href="{esc(canonical)}" />
  <link rel="stylesheet" href="../../common.css" />
  <script type="application/ld+json">{json.dumps(art_ld, ensure_ascii=False)}</script>
  {f'<script type="application/ld+json">{json.dumps(faq_ld, ensure_ascii=False)}</script>' if faq_ld else ""}
  {ads_head}
</head>
<body>
  {nav_html(site, "../../")}
  <main class="wrap-narrow">
    {ad_top}
    <article class="article-body">
      <div style="font-size:12.5px;color:#64748b;margin-bottom:8px;">
        <a href="../../index.html">首页</a> / 实用指南 / {esc(rel_tool["category"])}
      </div>
      <h1>{esc(art["title"])}</h1>
      <div class="article-meta">发布于 {esc(art.get("published_at", today))} · 纯本地隐私效率指南 · 关联工具：<a href="../../tools/{esc(rel_tool['slug'])}/index.html">{esc(rel_tool["name"])}</a></div>
      <p style="font-weight:600;color:#1e293b;">{esc(art["description"])}</p>
      {sections_html}
      <div class="panel" style="margin-top:24px;background:#eff6ff;border-color:#93c5fd;display:flex;justify-content:space-between;align-items:center;gap:14px;flex-wrap:wrap;">
        <div>
          <strong style="display:block;font-size:16px;color:#1e3a8a;">{esc(rel_tool["icon"])} 立刻体验：{esc(rel_tool["name"])}</strong>
          <span style="font-size:13px;color:#334155;">{esc(rel_tool["short_desc"])}</span>
        </div>
        <a class="btn btn-primary btn-sm" href="../../tools/{esc(rel_tool['slug'])}/index.html">打开免费工具 →</a>
      </div>
      {faq_html}
      <h2>延伸阅读</h2>
      <ul style="line-height:1.9;padding-left:20px;">{rel_links}</ul>
    </article>
    {cta_strip_html(mon, "../../")}
    {ad_bot}
  </main>
  {footer_html(site, "../../")}
</body>
</html>"""
        (out_dir / "index.html").write_text(page_html, encoding="utf-8")
        urls_manifest.append({"url": canonical, "lastmod": art.get("published_at", today), "priority": "0.7", "kind": "guide", "title": art["title"]})

    # ---- 3. 构建首页 docs/index.html ----
    categories = ["全部"] + sorted({t["category"] for t in tools})
    cat_buttons = "\n".join(
        f'<button class="cat-btn{" active" if c == "全部" else ""}" data-cat="{esc(c)}" type="button">{esc(c)}</button>'
        for c in categories
    )
    tool_cards = "\n".join(
        f"""<article class="card tool-card" data-cat="{esc(t["category"])}" data-search="{esc(t["name"] + " " + t["short_desc"] + " " + " ".join(t.get("keywords", [])))}">
          <div class="tool-icon">{esc(t.get("icon", "🛠️"))}</div>
          <div class="card-head">
            <h3>{esc(t["name"])}</h3>
            <span class="badge{" badge-green" if not t.get("featured") else ""}">{esc(t.get("badge", t["category"]))}</span>
          </div>
          <p>{esc(t["short_desc"])}</p>
          <a class="btn btn-primary btn-sm" href="./tools/{esc(t["slug"])}/index.html">立即打开使用 →</a>
        </article>"""
        for t in tools
    )
    guide_cards = "\n".join(
        f"""<article class="card">
          <div class="card-head">
            <span class="badge">{esc(tool_map.get(a.get("related_tool",""), tools[0])["category"])}</span>
            <span style="font-size:12px;color:#64748b;">{esc(a.get("published_at", today))}</span>
          </div>
          <h3 style="margin-bottom:6px;font-size:16px;"><a href="./guides/{esc(a["slug"])}/index.html" style="color:inherit;">{esc(a["title"])}</a></h3>
          <p>{esc(a["description"])}</p>
          <a href="./guides/{esc(a["slug"])}/index.html" style="font-size:13px;font-weight:700;">阅读完整教程 →</a>
        </article>"""
        for a in articles
    )

    home_html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{esc(site["site_name"])} - 免费零上传浏览器效率微工具站</title>
  <meta name="description" content="{esc(site["tagline"])}" />
  <link rel="canonical" href="{esc(base_url + "/")}" />
  <link rel="alternate" type="application/rss+xml" title="{esc(site["short_name"])}" href="./rss.xml" />
  <link rel="stylesheet" href="./common.css" />
  {ads_head}
</head>
<body>
  {nav_html(site, "./")}
  <main class="wrap">
    <section class="hero">
      <span class="hero-kicker">● 纯浏览器本地运行 · 无需注册 · 零上传隐私保护</span>
      <h1>{esc(site["site_name"])}</h1>
      <p>{esc(site["tagline"])}。简历排版、图片压缩水印、知识卡片、CSV 乱码修复与利润个税精算，一站即开即用。</p>
      <div class="search-bar">
        <input id="hubSearch" type="search" placeholder="搜索工具名称或场景，如：保研、乱码、压缩、个税..." aria-label="搜索工具" />
      </div>
    </section>

    {ad_top}

    <div class="sec-title">
      <h2>在线实用微工具</h2>
      <span>当前收录 {len(tools)} 款零上传工具</span>
    </div>
    <div class="cat-bar" id="catBar">{cat_buttons}</div>
    <div class="grid-3" id="toolGrid">{tool_cards}</div>

    {cta_strip_html(mon, "./")}

    <div class="sec-title" id="guides">
      <h2>高搜索实用指南与避坑教程</h2>
      <span>共 {len(articles)} 篇原创长尾指南</span>
    </div>
    <div class="grid-3">{guide_cards}</div>
    {ad_bot}
  </main>
  {footer_html(site, "./")}
  <script>
    (function () {{
      var search = document.getElementById("hubSearch");
      var cards = Array.from(document.querySelectorAll(".tool-card"));
      var curCat = "全部";
      function filter() {{
        var q = (search.value || "").trim().toLowerCase();
        cards.forEach(function (c) {{
          var okCat = curCat === "全部" || c.dataset.cat === curCat;
          var okQ = !q || (c.dataset.search || "").toLowerCase().includes(q);
          c.style.display = (okCat && okQ) ? "flex" : "none";
        }});
      }}
      search.addEventListener("input", filter);
      document.getElementById("catBar").addEventListener("click", function (e) {{
        var b = e.target.closest("[data-cat]");
        if (!b) return;
        curCat = b.dataset.cat;
        document.querySelectorAll(".cat-btn").forEach(function (x) {{ x.classList.toggle("active", x === b); }});
        filter();
      }});
    }})();
  </script>
</body>
</html>"""
    (DOCS_DIR / "index.html").write_text(home_html, encoding="utf-8")
    urls_manifest.insert(0, {"url": base_url + "/", "lastmod": today, "priority": "1.0", "kind": "home", "title": site["site_name"]})

    # ---- 4. sitemap.xml / robots.txt / rss.xml / llms.txt ----
    sm_entries = "\n".join(
        f"  <url><loc>{esc(u['url'])}</loc><lastmod>{u['lastmod']}</lastmod><priority>{u['priority']}</priority></url>"
        for u in urls_manifest
    )
    sitemap_xml = f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{sm_entries}\n</urlset>\n'
    (DOCS_DIR / "sitemap.xml").write_text(sitemap_xml, encoding="utf-8")

    robots_txt = f"User-agent: *\nAllow: /\n\nSitemap: {base_url}/sitemap.xml\n"
    (DOCS_DIR / "robots.txt").write_text(robots_txt, encoding="utf-8")

    rss_items = "\n".join(
        f"""    <item>
      <title>{esc(u["title"])}</title>
      <link>{esc(u["url"])}</link>
      <guid>{esc(u["url"])}</guid>
      <pubDate>{u["lastmod"]}</pubDate>
    </item>"""
        for u in urls_manifest[:20]
    )
    rss_xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
  <channel>
    <title>{esc(site["site_name"])}</title>
    <link>{esc(base_url + "/")}</link>
    <description>{esc(site["tagline"])}</description>
    <language>zh-cn</language>
{rss_items}
  </channel>
</rss>
"""
    (DOCS_DIR / "rss.xml").write_text(rss_xml, encoding="utf-8")

    llms_lines = [
        f"# {site['site_name']}",
        "",
        f"> {site['tagline']}",
        "",
        "## Tools",
    ]
    for t in tools:
        llms_lines.append(f"- [{t['name']}]({base_url}/tools/{t['slug']}/): {t['short_desc']}")
    llms_lines.append("")
    llms_lines.append("## Guides")
    for a in articles:
        llms_lines.append(f"- [{a['title']}]({base_url}/guides/{a['slug']}/): {a['description']}")
    (DOCS_DIR / "llms.txt").write_text("\n".join(llms_lines) + "\n", encoding="utf-8")

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    manifest = {
        "built_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "base_url": base_url,
        "tool_count": len(tools),
        "guide_count": len(articles),
        "total_urls": len(urls_manifest),
        "urls": urls_manifest,
    }
    (DATA_DIR / "build_manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[OK] 构建完成：{len(tools)} 款工具 + {len(articles)} 篇 SEO 指南 + sitemap/rss/robots/llms/IndexNow（共 {len(urls_manifest)} 个 URL）")


if __name__ == "__main__":
    main()
