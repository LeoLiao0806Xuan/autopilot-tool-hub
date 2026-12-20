"""VRAMCalc — Data-Driven Programmatic SEO Static Site Generator.

Outputs ~118 rich, interactive, zero-CDN English pages into docs/:
  - /index.html                   Master LLM VRAM & Speed Calculator
  - /api-cost/index.html          API Cost & Cloud Self-Host Break-Even Calculator
  - /gpu/<slug>/index.html        14+ GPU hub pages (all models ranked)
  - /model/<slug>/index.html      16+ Model hub pages (all quants & GPUs ranked)
  - /can-it-run/<gpu>-<model>/    80+ combinatorial "Can RTX 4090 run Qwen3 32B?" pages
  - /guides/<slug>/index.html     6+ deep technical guides with FAQPage JSON-LD
  - sitemap.xml, robots.txt, rss.xml, llms.txt, <indexnow_key>.txt, .nojekyll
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
DOCS_DIR = HUB_DIR / "docs"

QUANTS = [
    ("Q2_K", 3.35),
    ("Q3_K_M", 3.91),
    ("Q4_K_M", 4.85),
    ("Q5_K_M", 5.68),
    ("Q6_K", 6.56),
    ("Q8_0", 8.50),
    ("FP16", 16.0),
]


def esc(s: object) -> str:
    return html_mod.escape(str(s if s is not None else ""), quote=True)


def load_json(p: Path):
    return json.loads(p.read_text(encoding="utf-8"))


def py_eval(gpu: dict, model: dict, quant_bpw: float, ctx: int = 8192, kv_bytes: float = 2.0, count: int = 1) -> dict:
    weights = ((model["total_b"] * quant_bpw) / 8.0) * 1.02
    kv_raw = 2 * model["layers"] * model["kv_heads"] * model["head_dim"] * ctx * kv_bytes
    if model.get("mla_kv"):
        kv_raw *= 0.16
    kv_gb = kv_raw / (1024 ** 3)
    overhead = 0.65 + weights * 0.04
    total = weights + kv_gb + overhead
    usable = gpu["usable_vram_gb"] * count

    active_bytes = (model["active_b"] * quant_bpw) / 8.0
    eff = 0.72 if gpu.get("unified") else 0.78
    mscale = 1.0 if count == 1 else count * (0.88 - min(0.12, (count - 2) * 0.02))
    tps = min(280.0, (gpu["bandwidth_gbs"] * eff * mscale) / max(0.5, active_bytes))

    if total <= usable * 0.88:
        st, lbl, cls = "fit_great", "Fits Comfortably", "ok"
    elif total <= usable:
        st, lbl, cls = "fit_tight", "Fits (Tight)", "warn"
    elif total <= usable * 1.45:
        st, lbl, cls = "offload", "CPU Offload", "warn"
        frac = (total - usable) / total
        tps = max(1.5, tps * (1 - frac * 1.4) * 0.42)
    else:
        st, lbl, cls = "no_fit", "Exceeds VRAM", "err"
        tps = 0.0
    return {"weights": weights, "kv": kv_gb, "overhead": overhead, "total": total, "usable": usable, "tps": tps, "status": st, "label": lbl, "cls": cls}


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
    return (
        f'<div class="ad-slot"><ins class="adsbygoogle" style="display:block" '
        f'data-ad-client="{esc(cid)}" data-ad-slot="{esc(slot)}" data-ad-format="auto" '
        f'data-full-width-responsive="true"></ins><script>(adsbygoogle = window.adsbygoogle || []).push({{}});</script></div>'
    )


def header_html(site: dict, rel: str) -> str:
    return f"""<header class="topbar">
  <div class="topbar-inner">
    <a class="brand" href="{rel}index.html">
      <span class="brand-mark">VC</span>
      <span>{esc(site["site_name"])}</span>
    </a>
    <nav class="nav" aria-label="Primary">
      <a href="{rel}index.html">VRAM Calculator</a>
      <a href="{rel}api-cost/index.html">API Cost vs Local</a>
      <a href="{rel}index.html#gpus">GPUs</a>
      <a href="{rel}index.html#models">Models</a>
      <a href="{rel}index.html#guides">Guides</a>
    </nav>
  </div>
</header>"""


def footer_html(site: dict, rel: str) -> str:
    yr = datetime.now().year
    return f"""<footer class="footer">
  <div>© {yr} {esc(site["site_name"])} — Client-side LLM memory & cost math using published hardware bandwidth & GQA/MLA architecture specs.</div>
  <div style="margin-top:6px;">
    <a href="{rel}index.html">Calculator</a>·
    <a href="{rel}api-cost/index.html">API Cost</a>·
    <a href="{rel}sitemap.xml">Sitemap</a>·
    <a href="{rel}rss.xml">RSS</a>·
    <a href="{rel}llms.txt">llms.txt</a>
  </div>
</footer>"""


def cloud_cta_html(mon: dict, rel: str, context_note: str) -> str:
    cloud_url = (mon.get("cloud_gpu_affiliate_url") or "").strip()
    api_url = (mon.get("api_affiliate_url") or "").strip()
    btns = []
    if cloud_url:
        btns.append(f'<a class="btn btn-primary" href="{esc(cloud_url)}" target="_blank" rel="noopener sponsored">{esc(mon.get("cloud_gpu_affiliate_label", "Rent Cloud GPU"))} →</a>')
    else:
        btns.append(f'<a class="btn btn-primary" href="{rel}api-cost/index.html">Compare API vs Cloud Cost →</a>')
    if api_url:
        btns.append(f'<a class="btn" href="{esc(api_url)}" target="_blank" rel="noopener sponsored">{esc(mon.get("api_affiliate_label", "Compare APIs"))}</a>')
    return f"""<div class="cloud-cta">
  <div>
    <strong style="font-size:15px;color:#0f172a;">Need more VRAM or 24/7 production endpoints?</strong>
    <div style="font-size:13px;color:#334155;">{esc(context_note)}</div>
  </div>
  <div style="display:flex;gap:8px;flex-wrap:wrap;">{" ".join(btns)}</div>
</div>"""


def page_shell(site: dict, mon: dict, title: str, desc: str, canonical: str, rel: str, body: str, ld_blocks: list[dict] | None = None, extra_script: str = "") -> str:
    lds = "\n  ".join(f'<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>' for ld in (ld_blocks or []))
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{esc(title)}</title>
  <meta name="description" content="{esc(desc)}" />
  <link rel="canonical" href="{esc(canonical)}" />
  <link rel="alternate" type="application/rss+xml" title="{esc(site['site_name'])}" href="{rel}rss.xml" />
  <link rel="stylesheet" href="{rel}styles.css" />
  {lds}
  {ads_head(mon)}
</head>
<body>
  {header_html(site, rel)}
  {body}
  {footer_html(site, rel)}
  {extra_script}
</body>
</html>"""


def widget_script(gpus: list[dict], models: list[dict], default_gpu: str, default_model: str, default_quant: str = "Q4_K_M", default_ctx: int = 8192) -> str:
    data_json = json.dumps({"gpus": gpus, "models": models, "dg": default_gpu, "dm": default_model, "dq": default_quant, "dc": default_ctx}, ensure_ascii=False)
    return f"""<script>
(function(){{
  const BOOT = {data_json};
  const E = window.VRAMCalcEngine;
  const gSel = document.getElementById('gpuSel');
  const mSel = document.getElementById('modelSel');
  const qSel = document.getElementById('quantSel');
  const cSel = document.getElementById('ctxSel');
  const kvSel = document.getElementById('kvSel');
  const cntSel = document.getElementById('cntSel');

  if (gSel) gSel.innerHTML = BOOT.gpus.map(g => `<option value="${{g.slug}}" ${{g.slug===BOOT.dg?'selected':''}}>${{g.short_name}} (${{g.vram_gb}}GB)</option>`).join('');
  if (mSel) mSel.innerHTML = BOOT.models.map(m => `<option value="${{m.slug}}" ${{m.slug===BOOT.dm?'selected':''}}>${{m.name}} (${{m.is_moe?m.total_b+'B MoE':m.total_b+'B'}})</option>`).join('');
  if (qSel) qSel.innerHTML = E.QUANTS.map(q => `<option value="${{q.key}}" ${{q.key===BOOT.dq?'selected':''}}>${{q.label}}</option>`).join('');
  if (cSel) cSel.value = String(BOOT.dc);

  function render() {{
    const gpu = BOOT.gpus.find(g => g.slug === gSel.value) || BOOT.gpus[0];
    const model = BOOT.models.find(m => m.slug === mSel.value) || BOOT.models[0];
    const q = qSel.value;
    const ctx = Number(cSel.value) || 8192;
    const kv = kvSel.value;
    const cnt = Number(cntSel.value) || 1;
    const r = E.evaluateRun(gpu, cnt, model, q, ctx, kv, 1);

    const vbox = document.getElementById('verdictBox');
    vbox.className = 'verdict-box ' + r.badgeClass;
    document.getElementById('verdictTitle').textContent = `${{r.statusLabel}} — ${{r.totalGB.toFixed(1)}} GB / ${{r.usableGB.toFixed(1)}} GB usable`;
    document.getElementById('verdictSub').textContent = r.verdictText;
    document.getElementById('kTotal').textContent = r.totalGB.toFixed(1) + ' GB';
    document.getElementById('kWeights').textContent = r.weightsGB.toFixed(1) + ' GB';
    document.getElementById('kKv').textContent = r.kvGB.toFixed(2) + ' GB';
    document.getElementById('kSpeed').textContent = r.tokPerSec > 0 ? `~${{r.tokPerSec.toFixed(1)}} tok/s` : 'N/A';

    const denom = Math.max(r.usableGB, r.totalGB, 1);
    document.getElementById('segWeights').style.width = Math.min(100, (r.weightsGB / denom) * 100).toFixed(1) + '%';
    document.getElementById('segKv').style.width = Math.min(100, (r.kvGB / denom) * 100).toFixed(1) + '%';
    document.getElementById('segOver').style.width = Math.min(100, (r.overheadGB / denom) * 100).toFixed(1) + '%';
    document.getElementById('barLegend').textContent = `Weights ${{r.weightsGB.toFixed(1)}} GB · KV-Cache ${{r.kvGB.toFixed(2)}} GB · Runtime Overhead ${{r.overheadGB.toFixed(1)}} GB · Capacity ${{r.usableGB.toFixed(1)}} GB (${{cnt}}× ${{gpu.short_name}})`;
    document.getElementById('ollamaCmd').textContent = r.ollamaCmd;
    document.getElementById('llamaCmd').textContent = r.llamaCmd;
  }}

  [gSel, mSel, qSel, cSel, kvSel, cntSel].forEach(el => el && el.addEventListener('change', render));
  document.querySelectorAll('[data-copy-target]').forEach(btn => {{
    btn.addEventListener('click', () => {{
      const txt = document.getElementById(btn.dataset.copyTarget).textContent;
      if (navigator.clipboard) navigator.clipboard.writeText(txt).catch(() => {{}});
      const prev = btn.textContent; btn.textContent = 'Copied!';
      setTimeout(() => btn.textContent = prev, 1200);
    }});
  }});
  render();
}})();
</script>"""


def calc_panel_html() -> str:
    return """<section class="panel" aria-label="Interactive LLM VRAM Calculator">
  <div class="calc-grid">
    <div class="field"><label for="gpuSel">GPU / Apple Silicon</label><select id="gpuSel"></select></div>
    <div class="field"><label for="cntSel">GPU Count</label><select id="cntSel"><option value="1">1× Single</option><option value="2">2× Dual</option><option value="4">4× Quad</option><option value="8">8× Node</option></select></div>
    <div class="field"><label for="modelSel">LLM Model</label><select id="modelSel"></select></div>
    <div class="field"><label for="quantSel">Quantization</label><select id="quantSel"></select></div>
    <div class="field"><label for="ctxSel">Context Length</label><select id="ctxSel"><option value="4096">4K tokens</option><option value="8192" selected>8K tokens</option><option value="16384">16K tokens</option><option value="32768">32K tokens</option><option value="65536">64K tokens</option><option value="131072">128K tokens</option></select></div>
    <div class="field"><label for="kvSel">KV-Cache Precision</label><select id="kvSel"><option value="fp16">FP16 KV (default)</option><option value="q8">Q8_0 KV (~50% less)</option><option value="q4">Q4_0 KV (~72% less)</option></select></div>
  </div>
  <div class="verdict-box ok" id="verdictBox">
    <div>
      <div class="verdict-title" id="verdictTitle">Calculating...</div>
      <div class="verdict-sub" id="verdictSub"></div>
    </div>
    <span class="badge info">Exact GQA/MLA Formula</span>
  </div>
  <div class="kpi-row">
    <div class="kpi"><div class="kpi-lbl">Total VRAM Needed</div><div class="kpi-val" id="kTotal">-</div></div>
    <div class="kpi"><div class="kpi-lbl">Model Weights</div><div class="kpi-val" id="kWeights">-</div></div>
    <div class="kpi"><div class="kpi-lbl">KV-Cache</div><div class="kpi-val" id="kKv">-</div></div>
    <div class="kpi"><div class="kpi-lbl">Est. Decode Speed</div><div class="kpi-val" id="kSpeed">-</div></div>
  </div>
  <div class="vram-bar-wrap">
    <div class="vram-bar-track">
      <div class="seg-weights" id="segWeights"></div>
      <div class="seg-kv" id="segKv"></div>
      <div class="seg-over" id="segOver"></div>
    </div>
    <div class="bar-legend" id="barLegend"></div>
  </div>
  <div class="cmd-box"><code id="ollamaCmd">ollama run ...</code><button class="copy-btn" data-copy-target="ollamaCmd" type="button">Copy Ollama</button></div>
  <div class="cmd-box"><code id="llamaCmd">llama-server ...</code><button class="copy-btn" data-copy-target="llamaCmd" type="button">Copy llama.cpp</button></div>
</section>"""


def main() -> None:
    site = load_json(CFG_DIR / "site.json")
    mon = load_json(CFG_DIR / "monetization.json")
    gpus = load_json(DATA_DIR / "gpus.json")
    mdata = load_json(DATA_DIR / "models.json")
    models = mdata["models"]
    baselines = mdata.get("api_baselines", [])
    guides = load_json(DATA_DIR / "guides.json")

    gpu_map = {g["slug"]: g for g in gpus}
    model_map = {m["slug"]: m for m in models}
    base_url = site["base_url"].rstrip("/")
    today = datetime.now().strftime("%Y-%m-%d")

    if DOCS_DIR.exists():
        shutil.rmtree(DOCS_DIR)
    for sub in ("", "api-cost", "gpu", "model", "can-it-run", "guides"):
        (DOCS_DIR / sub).mkdir(parents=True, exist_ok=True)
    (DOCS_DIR / ".nojekyll").write_text("", encoding="utf-8")
    shutil.copy2(SRC_DIR / "styles.css", DOCS_DIR / "styles.css")
    shutil.copy2(SRC_DIR / "calc.js", DOCS_DIR / "calc.js")

    idx_key = site["indexnow_key"]
    (DOCS_DIR / f"{idx_key}.txt").write_text(idx_key, encoding="utf-8")

    urls: list[dict] = []

    # ---- 1. Homepage (Master Calculator) ----
    gpu_cards = "\n".join(
        f"""<a class="card" href="./gpu/{esc(g['slug'])}/index.html" style="text-decoration:none;">
          <div class="card-title">{esc(g['short_name'])}</div>
          <div class="card-meta">{g['vram_gb']}GB · {g['bandwidth_gbs']} GB/s · ${g['msrp_usd']}</div>
          <p class="card-desc">{esc(g['notes'])}</p>
        </a>"""
        for g in gpus
    )
    model_cards = "\n".join(
        f"""<a class="card" href="./model/{esc(m['slug'])}/index.html" style="text-decoration:none;">
          <div class="card-title">{esc(m['name'])}</div>
          <div class="card-meta">{m['total_b']}B{' MoE ('+str(m['active_b'])+'B act)' if m.get('is_moe') else ''} · ${m['api_input_per_m']}/${m['api_output_per_m']} /1M</div>
          <p class="card-desc">{esc(m['summary'])}</p>
        </a>"""
        for m in models
    )
    guide_cards = "\n".join(
        f"""<a class="card" href="./guides/{esc(gu['slug'])}/index.html" style="text-decoration:none;">
          <div class="card-title">{esc(gu['title'])}</div>
          <div class="card-meta">Technical Reference · {esc(gu['published_at'])}</div>
          <p class="card-desc">{esc(gu['description'])}</p>
        </a>"""
        for gu in guides
    )

    home_body = f"""<main class="wrap">
  <section class="hero">
    <span class="hero-pill">2025–2026 Hardware & Model Database · {len(gpus)} GPUs × {len(models)} LLMs</span>
    <h1>LLM VRAM, Local GPU Speed &amp; API Cost Calculator</h1>
    <p>{esc(site['site_description'])}</p>
  </section>
  {ad_slot(mon, "adsense_slot_top")}
  {calc_panel_html()}
  {cloud_cta_html(mon, "./", "Compare serverless token APIs against hourly RTX 4090 / H100 rentals before buying hardware.")}
  <section id="gpus" style="margin-top:28px;">
    <h2>Hardware Compatibility Hubs ({len(gpus)} GPUs &amp; Apple Silicon)</h2>
    <div class="grid-3">{gpu_cards}</div>
  </section>
  <section id="models" style="margin-top:28px;">
    <h2>Open-Weight &amp; Reasoning Model Matrix ({len(models)} Models)</h2>
    <div class="grid-3">{model_cards}</div>
  </section>
  {ad_slot(mon, "adsense_slot_mid")}
  <section id="guides" style="margin-top:28px;">
    <h2>Engineering Guides &amp; Benchmarks ({len(guides)})</h2>
    <div class="grid-3">{guide_cards}</div>
  </section>
</main>"""
    home_ld = [{
        "@context": "https://schema.org",
        "@type": "WebApplication",
        "name": site["site_name"],
        "url": base_url + "/",
        "applicationCategory": "DeveloperApplication",
        "operatingSystem": "Web Browser",
        "description": site["site_description"],
        "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"},
    }]
    home_script = '<script src="./calc.js"></script>\n' + widget_script(gpus, models, "rtx-4090", "qwen3-32b", "Q4_K_M", 8192)
    (DOCS_DIR / "index.html").write_text(
        page_shell(site, mon, f"{site['site_name']} — {site['site_tagline']}", site["site_description"], base_url + "/", "./", home_body, home_ld, home_script),
        encoding="utf-8",
    )
    urls.append({"url": base_url + "/", "lastmod": today, "priority": "1.0", "title": f"{site['site_name']} — {site['site_tagline']}"})

    # ---- 2. API Cost vs Self-Hosted Cloud GPU Break-Even ----
    all_api_models = [
        {"name": m["name"], "api_input_per_m": m["api_input_per_m"], "api_output_per_m": m["api_output_per_m"], "api_cache_per_m": m.get("api_cache_per_m", 0.04), "note": m["category"]}
        for m in models
    ] + baselines
    api_body = f"""<main class="wrap">
  <div class="breadcrumb"><a href="../index.html">Home</a> / API Cost vs Local</div>
  <section class="hero">
    <span class="hero-pill">Serverless API vs Dedicated Cloud GPU</span>
    <h1>LLM API Cost &amp; Self-Host Break-Even Calculator</h1>
    <p>Model monthly input/output token spend, prompt caching discounts, and exact utilization crossover against renting RTX 4090, A100, or H100 GPUs.</p>
  </section>
  {ad_slot(mon, "adsense_slot_top")}
  <section class="panel">
    <div class="calc-grid-4">
      <div class="field"><label for="apiIn">Monthly Input (M tokens)</label><input id="apiIn" type="number" min="0" step="1" value="80" /></div>
      <div class="field"><label for="apiOut">Monthly Output (M tokens)</label><input id="apiOut" type="number" min="0" step="1" value="25" /></div>
      <div class="field"><label for="apiCache">Prompt Cache Hit (%)</label><input id="apiCache" type="number" min="0" max="95" step="5" value="40" /></div>
      <div class="field"><label for="gpuRent">Dedicated GPU Rental</label><select id="gpuRent">{''.join(f'<option value="{g["cloud_hr_usd"]}">{esc(g["short_name"])} (${g["cloud_hr_usd"]}/hr)</option>' for g in gpus if not g.get("unified"))}</select></div>
    </div>
    <div class="kpi-row">
      <div class="kpi"><div class="kpi-lbl">Dedicated 24/7 Cloud</div><div class="kpi-val" id="apiCloudCost">-</div></div>
      <div class="kpi"><div class="kpi-lbl">Cheapest API Option</div><div class="kpi-val" id="apiBestCost">-</div></div>
      <div class="kpi"><div class="kpi-lbl">Recommended</div><div class="kpi-val" id="apiVerdict" style="font-size:17px;">-</div></div>
      <div class="kpi"><div class="kpi-lbl">Monthly Delta</div><div class="kpi-val" id="apiDelta">-</div></div>
    </div>
    <div class="table-wrap">
      <table>
        <thead><tr><th>Model / Tier</th><th>Input $/1M</th><th>Cache $/1M</th><th>Output $/1M</th><th>Est. Monthly Cost</th><th>vs Dedicated GPU</th></tr></thead>
        <tbody id="apiTableBody"></tbody>
      </table>
    </div>
  </section>
  {cloud_cta_html(mon, "../", "API pricing reflects typical open-market serverless rates; always verify current provider billing.")}
</main>"""
    api_script = f"""<script src="../calc.js"></script><script>
(function(){{
  const MODELS = {json.dumps(all_api_models, ensure_ascii=False)};
  const E = window.VRAMCalcEngine;
  function update() {{
    const inp = Number(document.getElementById('apiIn').value)||0;
    const out = Number(document.getElementById('apiOut').value)||0;
    const cache = Number(document.getElementById('apiCache').value)||0;
    const hr = Number(document.getElementById('gpuRent').value)||0.55;
    const cloudMo = hr * 730;
    const rows = MODELS.map(m => ({{...m, est: E.computeApiMonthly(m, inp, out, cache).total}})).sort((a,b)=>a.est-b.est);
    const best = rows[0];
    document.getElementById('apiCloudCost').textContent = '$' + cloudMo.toFixed(0) + '/mo';
    document.getElementById('apiBestCost').textContent = '$' + best.est.toFixed(2) + '/mo';
    document.getElementById('apiVerdict').textContent = best.est < cloudMo ? 'Use API' : 'Self-Host GPU';
    document.getElementById('apiDelta').textContent = '$' + Math.abs(cloudMo - best.est).toFixed(0) + ' saved';
    document.getElementById('apiTableBody').innerHTML = rows.map(r => {{
      const cls = r.est < cloudMo ? 'ok' : 'warn';
      const lbl = r.est < cloudMo ? 'API Cheaper' : 'GPU Cheaper';
      return `<tr><td><strong>${{r.name}}</strong></td><td class="mono">$${{r.api_input_per_m.toFixed(2)}}</td><td class="mono">$${{(r.api_cache_per_m||0).toFixed(3)}}</td><td class="mono">$${{r.api_output_per_m.toFixed(2)}}</td><td class="mono"><strong>$${{r.est.toFixed(2)}}</strong></td><td><span class="badge ${{cls}}">${{lbl}}</span></td></tr>`;
    }}).join('');
  }}
  ['apiIn','apiOut','apiCache','gpuRent'].forEach(id => document.getElementById(id).addEventListener('input', update));
  update();
}})();
</script>"""
    api_canon = f"{base_url}/api-cost/"
    (DOCS_DIR / "api-cost" / "index.html").write_text(
        page_shell(site, mon, f"LLM API Cost vs Cloud GPU Break-Even Calculator | {site['site_name']}", "Compare monthly token pricing across DeepSeek, Qwen3, Llama 3.3, Gemma 3 vs dedicated RTX 4090 / A100 / H100 rentals.", api_canon, "../", api_body, None, api_script),
        encoding="utf-8",
    )
    urls.append({"url": api_canon, "lastmod": today, "priority": "0.9", "title": "LLM API Cost vs Cloud GPU Break-Even Calculator"})

    # ---- 3. GPU Hub Pages ----
    featured_gpu_set = set(site.get("featured_pair_gpus", []))
    featured_model_set = set(site.get("featured_pair_models", []))

    for g in gpus:
        out_dir = DOCS_DIR / "gpu" / g["slug"]
        out_dir.mkdir(parents=True, exist_ok=True)
        canon = f"{base_url}/gpu/{g['slug']}/"
        rows = []
        for m in models:
            r4 = py_eval(g, m, 4.85, 8192, 2.0, 1)
            link_cell = f'<a href="../../can-it-run/{esc(g["slug"])}-{esc(m["slug"])}/index.html"><strong>{esc(m["name"])}</strong></a>' if (g["slug"] in featured_gpu_set and m["slug"] in featured_model_set) else f'<a href="../../model/{esc(m["slug"])}/index.html"><strong>{esc(m["name"])}</strong></a>'
            tps_txt = f"~{r4['tps']:.1f} tok/s" if r4["tps"] > 0 else "—"
            rows.append(f'<tr><td>{link_cell}</td><td class="mono">{m["total_b"]}B</td><td class="mono">{r4["total"]:.1f} GB</td><td class="mono">{tps_txt}</td><td><span class="badge {r4["cls"]}">{r4["label"]}</span></td></tr>')
        body = f"""<main class="wrap">
  <div class="breadcrumb"><a href="../../index.html">Home</a> / GPUs / {esc(g['short_name'])}</div>
  <section class="hero">
    <span class="hero-pill">{esc(g['vendor'])} · {esc(g['arch'])}</span>
    <h1>Best Local LLMs for {esc(g['name'])} ({g['vram_gb']}GB)</h1>
    <p>{esc(g['notes'])} Memory Bandwidth: {g['bandwidth_gbs']} GB/s · Usable VRAM: ~{g['usable_vram_gb']} GB · Est. Cloud: ${g['cloud_hr_usd']}/hr.</p>
  </section>
  {ad_slot(mon, "adsense_slot_top")}
  <section class="panel">
    <h2>All {len(models)} Models Tested on {esc(g['short_name'])} (Q4_K_M @ 8K Context)</h2>
    <div class="table-wrap">
      <table><thead><tr><th>Model</th><th>Params</th><th>Total VRAM</th><th>Est. Speed</th><th>Verdict</th></tr></thead><tbody>{''.join(rows)}</tbody></table>
    </div>
  </section>
  {calc_panel_html()}
  {cloud_cta_html(mon, "../../", f"Compare hourly {g['short_name']} cloud rental (${g['cloud_hr_usd']}/hr) vs serverless APIs.")}
</main>"""
        scr = '<script src="../../calc.js"></script>\n' + widget_script(gpus, models, g["slug"], "qwen3-32b", "Q4_K_M", 8192)
        (out_dir / "index.html").write_text(
            page_shell(site, mon, f"Can {g['short_name']} ({g['vram_gb']}GB) Run Local LLMs? Compatibility Matrix | {site['site_name']}", f"Exact VRAM and tokens/sec compatibility chart for {g['name']} across {len(models)} open-weight LLMs.", canon, "../../", body, None, scr),
            encoding="utf-8",
        )
        urls.append({"url": canon, "lastmod": today, "priority": "0.8", "title": f"Local LLM Compatibility for {g['short_name']} ({g['vram_gb']}GB)"})

    # ---- 4. Model Hub Pages ----
    for m in models:
        out_dir = DOCS_DIR / "model" / m["slug"]
        out_dir.mkdir(parents=True, exist_ok=True)
        canon = f"{base_url}/model/{m['slug']}/"
        q_rows = []
        for qk, bpw in QUANTS:
            r4k = py_eval(gpus[0], m, bpw, 4096)
            r16k = py_eval(gpus[0], m, bpw, 16384)
            r32k = py_eval(gpus[0], m, bpw, 32768)
            q_rows.append(f'<tr><td class="mono"><strong>{qk}</strong></td><td class="mono">{bpw} bpw</td><td class="mono">{r4k["weights"]:.1f} GB</td><td class="mono">{r4k["total"]:.1f} GB</td><td class="mono">{r16k["total"]:.1f} GB</td><td class="mono">{r32k["total"]:.1f} GB</td></tr>')
        g_rows = []
        for g in gpus:
            r4 = py_eval(g, m, 4.85, 8192)
            link_cell = f'<a href="../../can-it-run/{esc(g["slug"])}-{esc(m["slug"])}/index.html"><strong>{esc(g["short_name"])}</strong></a>' if (g["slug"] in featured_gpu_set and m["slug"] in featured_model_set) else f'<a href="../../gpu/{esc(g["slug"])}/index.html"><strong>{esc(g["short_name"])}</strong></a>'
            tps_txt = f"~{r4['tps']:.1f} tok/s" if r4["tps"] > 0 else "—"
            g_rows.append(f'<tr><td>{link_cell}</td><td class="mono">{g["usable_vram_gb"]} GB</td><td class="mono">{g["bandwidth_gbs"]} GB/s</td><td class="mono">{tps_txt}</td><td><span class="badge {r4["cls"]}">{r4["label"]}</span></td></tr>')
        body = f"""<main class="wrap">
  <div class="breadcrumb"><a href="../../index.html">Home</a> / Models / {esc(m['name'])}</div>
  <section class="hero">
    <span class="hero-pill">{esc(m['family'])} · {esc(m['category'])}</span>
    <h1>{esc(m['name'])} VRAM Requirements &amp; GPU Compatibility</h1>
    <p>{esc(m['summary'])} Total Params: {m['total_b']}B · Active: {m['active_b']}B · Layers: {m['layers']} · Max Context: {m['max_ctx']:,} tokens.</p>
  </section>
  {ad_slot(mon, "adsense_slot_top")}
  <section class="panel">
    <h2>VRAM by Quantization &amp; Context Length</h2>
    <div class="table-wrap"><table><thead><tr><th>Quant</th><th>BPW</th><th>Weights</th><th>@ 4K ctx</th><th>@ 16K ctx</th><th>@ 32K ctx</th></tr></thead><tbody>{''.join(q_rows)}</tbody></table></div>
  </section>
  <section class="panel">
    <h2>GPU Speed &amp; Fit Leaderboard (Q4_K_M @ 8K)</h2>
    <div class="table-wrap"><table><thead><tr><th>GPU</th><th>Usable VRAM</th><th>Bandwidth</th><th>Est. Speed</th><th>Verdict</th></tr></thead><tbody>{''.join(g_rows)}</tbody></table></div>
  </section>
  {calc_panel_html()}
  {cloud_cta_html(mon, "../../", f"Typical serverless API rate for {m['name']}: ${m['api_input_per_m']}/1M input, ${m['api_output_per_m']}/1M output.")}
</main>"""
        scr = '<script src="../../calc.js"></script>\n' + widget_script(gpus, models, "rtx-4090", m["slug"], "Q4_K_M", 8192)
        (out_dir / "index.html").write_text(
            page_shell(site, mon, f"{m['name']} VRAM Requirements & GPU Chart | {site['site_name']}", f"Exact VRAM calculator for {m['name']} across Q2_K to FP16 quants and {len(gpus)} GPUs.", canon, "../../", body, None, scr),
            encoding="utf-8",
        )
        urls.append({"url": canon, "lastmod": today, "priority": "0.8", "title": f"{m['name']} VRAM Requirements"})

    # ---- 5. Combinatorial "Can GPU Run Model?" Pages (80 high-intent pages) ----
    pair_count = 0
    for g_slug in site.get("featured_pair_gpus", []):
        for m_slug in site.get("featured_pair_models", []):
            g, m = gpu_map[g_slug], model_map[m_slug]
            pair_slug = f"{g_slug}-{m_slug}"
            out_dir = DOCS_DIR / "can-it-run" / pair_slug
            out_dir.mkdir(parents=True, exist_ok=True)
            canon = f"{base_url}/can-it-run/{pair_slug}/"

            r4 = py_eval(g, m, 4.85, 8192)
            q_rows = []
            for qk, bpw in QUANTS:
                rq = py_eval(g, m, bpw, 8192)
                tps_txt = f"~{rq['tps']:.1f} tok/s" if rq["tps"] > 0 else "—"
                q_rows.append(f'<tr><td class="mono"><strong>{qk}</strong></td><td class="mono">{rq["weights"]:.1f} GB</td><td class="mono">{rq["kv"]:.2f} GB</td><td class="mono">{rq["total"]:.1f} GB</td><td class="mono">{tps_txt}</td><td><span class="badge {rq["cls"]}">{rq["label"]}</span></td></tr>')

            verdict_short = "Yes" if r4["status"].startswith("fit") else ("Partial" if r4["status"] == "offload" else "No (single GPU)")
            title = f"Can {g['short_name']} Run {m['name']}? VRAM & Speed (2026)"
            desc = f"{verdict_short}: {m['name']} at Q4_K_M (8K ctx) needs {r4['total']:.1f} GB VRAM vs {g['usable_vram_gb']} GB usable on {g['short_name']}."
            min_gpus = max(1, int((r4["total"] + g["usable_vram_gb"] - 0.01) // g["usable_vram_gb"]))
            faqs = [
                {"q": f"Can a single {g['short_name']} run {m['name']} at Q4_K_M?", "a": f"{verdict_short}. At Q4_K_M with 8K context, {m['name']} needs approximately {r4['total']:.1f} GB VRAM (weights {r4['weights']:.1f} GB + KV-cache {r4['kv']:.2f} GB + runtime overhead) against {g['usable_vram_gb']} GB usable on {g['short_name']}."},
                {"q": f"How fast is {m['name']} on {g['short_name']}?", "a": f"When kept inside VRAM, estimated single-user decode speed is around {r4['tps']:.1f} tokens/sec based on {g['bandwidth_gbs']} GB/s memory bandwidth." if r4["tps"] > 0 else f"A single {g['short_name']} does not fit {m['name']} in VRAM; you would need approximately {min_gpus}× {g['short_name']} or a serverless API."},
            ]
            faq_ld = {
                "@context": "https://schema.org",
                "@type": "FAQPage",
                "mainEntity": [{"@type": "Question", "name": f["q"], "acceptedAnswer": {"@type": "Answer", "text": f["a"]}} for f in faqs],
            }
            faq_html = "".join(f'<div class="faq-item"><strong>{esc(f["q"])}</strong><div>{esc(f["a"])}</div></div>' for f in faqs)

            body = f"""<main class="wrap">
  <div class="breadcrumb"><a href="../../index.html">Home</a> / <a href="../../gpu/{esc(g_slug)}/index.html">{esc(g['short_name'])}</a> / <a href="../../model/{esc(m_slug)}/index.html">{esc(m['name'])}</a></div>
  <section class="hero">
    <span class="hero-pill">VRAM Compatibility · {esc(r4['label'])}</span>
    <h1>Can {esc(g['short_name'])} Run {esc(m['name'])}?</h1>
    <p>{esc(desc)}{f' Estimated speed: ~{r4["tps"]:.1f} tokens/sec.' if r4['tps']>0 else f' Minimum recommended count: {min_gpus}× {g["short_name"]}.'}</p>
  </section>
  {ad_slot(mon, "adsense_slot_top")}
  {calc_panel_html()}
  <section class="panel">
    <h2>Quantization Breakdown: {esc(m['name'])} on {esc(g['short_name'])} (8K Context)</h2>
    <div class="table-wrap"><table><thead><tr><th>Quant</th><th>Weights</th><th>KV-Cache</th><th>Total VRAM</th><th>Est. Speed</th><th>Verdict</th></tr></thead><tbody>{''.join(q_rows)}</tbody></table></div>
  </section>
  <section class="panel">
    <h2>Frequently Asked Questions</h2>
    {faq_html}
  </section>
  {cloud_cta_html(mon, "../../", f"If {g['short_name']} runs out of VRAM, rent cloud GPUs from ${g['cloud_hr_usd']}/hr or compare {m['name']} API pricing.")}
</main>"""
            scr = '<script src="../../calc.js"></script>\n' + widget_script(gpus, models, g_slug, m_slug, "Q4_K_M", 8192)
            (out_dir / "index.html").write_text(page_shell(site, mon, title, desc, canon, "../../", body, [faq_ld], scr), encoding="utf-8")
            urls.append({"url": canon, "lastmod": today, "priority": "0.7", "title": title})
            pair_count += 1

    # ---- 6. Technical Reference Guides ----
    for gu in guides:
        out_dir = DOCS_DIR / "guides" / gu["slug"]
        out_dir.mkdir(parents=True, exist_ok=True)
        canon = f"{base_url}/guides/{gu['slug']}/"
        secs = "".join(f"<h2>{esc(s['heading'])}</h2><p>{esc(s['body'])}</p>" for s in gu["sections"])
        faqs = gu.get("faqs", [])
        faq_html = "".join(f'<div class="faq-item"><strong>{esc(f["q"])}</strong><div>{esc(f["a"])}</div></div>' for f in faqs)
        ld_list = [{
            "@context": "https://schema.org",
            "@type": "TechArticle",
            "headline": gu["title"],
            "description": gu["description"],
            "datePublished": gu["published_at"],
            "author": {"@type": "Organization", "name": site["site_name"]},
        }]
        if faqs:
            ld_list.append({
                "@context": "https://schema.org",
                "@type": "FAQPage",
                "mainEntity": [{"@type": "Question", "name": f["q"], "acceptedAnswer": {"@type": "Answer", "text": f["a"]}} for f in faqs],
            })
        body = f"""<main class="wrap-narrow">
  <div class="breadcrumb"><a href="../../index.html">Home</a> / Guides</div>
  {ad_slot(mon, "adsense_slot_top")}
  <article class="panel" style="padding:30px 32px;">
    <h1 style="margin:0 0 8px;font-size:28px;line-height:1.25;">{esc(gu['title'])}</h1>
    <div style="font-size:12.5px;color:#64748b;margin-bottom:20px;padding-bottom:12px;border-bottom:1px solid #e2e8f0;">Published {esc(gu['published_at'])} · {esc(site['author'])}</div>
    <p style="font-weight:600;color:#1e293b;">{esc(gu['description'])}</p>
    {secs}
    <h2>FAQ</h2>
    {faq_html}
  </article>
  {cloud_cta_html(mon, "../../", "Run interactive GPU VRAM & API cost simulations back on the calculator.")}
</main>"""
        (out_dir / "index.html").write_text(page_shell(site, mon, f"{gu['title']} | {site['site_name']}", gu["description"], canon, "../../", body, ld_list), encoding="utf-8")
        urls.append({"url": canon, "lastmod": gu["published_at"], "priority": "0.75", "title": gu["title"]})

    # ---- 7. sitemap.xml, robots.txt, rss.xml, llms.txt ----
    sm_xml = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "\n".join(
        f"  <url><loc>{esc(u['url'])}</loc><lastmod>{u['lastmod']}</lastmod><priority>{u['priority']}</priority></url>" for u in urls
    ) + "\n</urlset>\n"
    (DOCS_DIR / "sitemap.xml").write_text(sm_xml, encoding="utf-8")
    (DOCS_DIR / "robots.txt").write_text(f"User-agent: *\nAllow: /\n\nSitemap: {base_url}/sitemap.xml\n", encoding="utf-8")

    rss_items = "\n".join(
        f"    <item><title>{esc(u['title'])}</title><link>{esc(u['url'])}</link><guid>{esc(u['url'])}</guid><pubDate>{u['lastmod']}</pubDate></item>"
        for u in urls[:30]
    )
    (DOCS_DIR / "rss.xml").write_text(
        f'<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0"><channel><title>{esc(site["site_name"])}</title><link>{esc(base_url+"/")}</link><description>{esc(site["site_description"])}</description><language>en-us</language>\n{rss_items}\n</channel></rss>\n',
        encoding="utf-8",
    )

    llms_txt = [
        f"# {site['site_name']}", "", f"> {site['site_description']}", "",
        f"- [Master VRAM Calculator]({base_url}/)",
        f"- [API Cost vs Local Break-Even]({base_url}/api-cost/)", "",
        "## GPUs",
    ] + [f"- [{g['name']}]({base_url}/gpu/{g['slug']}/): {g['vram_gb']}GB, {g['bandwidth_gbs']} GB/s" for g in gpus] + ["", "## Models"] + [
        f"- [{m['name']}]({base_url}/model/{m['slug']}/): {m['total_b']}B ({m['category']})" for m in models
    ]
    (DOCS_DIR / "llms.txt").write_text("\n".join(llms_txt) + "\n", encoding="utf-8")

    manifest = {
        "built_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "base_url": base_url,
        "tool_count": len(gpus) + len(models),
        "guide_count": len(guides),
        "pair_count": pair_count,
        "total_urls": len(urls),
        "urls": urls,
    }
    (DATA_DIR / "build_manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[OK] Built VRAMCalc: 1 home + 1 api-cost + {len(gpus)} GPUs + {len(models)} models + {pair_count} pairs + {len(guides)} guides = {len(urls)} URLs")


if __name__ == "__main__":
    main()
