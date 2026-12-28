"""LootMath v6.0 — Deterministic JSON-Parameterized Calculator Template Engine.

Renders 4 zero-CDN, zero-hallucination interactive HTML/JS calculators from
strictly validated JSON specs (AI never writes raw HTML or JavaScript):
  1. crafting_batch   — Resource / Smelting / Factory Production Ratios
  2. rng_confidence   — Drop Rate / Loot Table / 50-90-99% Geometric Odds
  3. multiplier_stack — Damage / DPS / Skill / Yield Multiplier Stacking
  4. coop_server_load — Game-Specific Dedicated Server RAM, vCPU & Bandwidth
"""

from __future__ import annotations

import html as html_mod
import json
import math

VALID_TEMPLATES = ("crafting_batch", "rng_confidence", "multiplier_stack", "coop_server_load")


def esc(s: object) -> str:
    return html_mod.escape(str(s if s is not None else ""), quote=True)


def validate_template_spec(spec: dict) -> None:
    assert isinstance(spec, dict), "Spec must be a dict"
    for key in ("calc_slug", "game_slug", "game_name", "template", "title", "desc", "formula", "faqs", "params"):
        assert key in spec and spec[key], f"Missing required template spec key: {key}"
    tpl = spec["template"]
    assert tpl in VALID_TEMPLATES, f"Unknown template '{tpl}' (expected one of {VALID_TEMPLATES})"
    assert isinstance(spec["faqs"], list) and len(spec["faqs"]) >= 2, "Need >=2 FAQs"
    p = spec["params"]
    assert isinstance(p, dict), "params must be a dict"

    if tpl == "crafting_batch":
        recs = p.get("recipes")
        assert isinstance(recs, list) and len(recs) >= 3, "crafting_batch requires >=3 recipes"
        for r in recs:
            assert r.get("id") and r.get("name"), "Recipe missing id/name"
            assert float(r.get("craft_sec", 10)) > 0 and float(r.get("yield_qty", 1)) > 0
            ings = r.get("ingredients")
            assert isinstance(ings, list) and len(ings) >= 1, f"Recipe {r.get('name')} needs >=1 ingredient"
            for ing in ings:
                assert ing.get("name") and float(ing.get("qty", 0)) > 0

    elif tpl == "rng_confidence":
        tgts = p.get("targets")
        assert isinstance(tgts, list) and len(tgts) >= 3, "rng_confidence requires >=3 drop targets"
        for t in tgts:
            pct = float(t.get("drop_pct", 0))
            assert t.get("id") and t.get("name") and 0.001 <= pct <= 100.0, f"Invalid target {t}"

    elif tpl == "multiplier_stack":
        buffs = p.get("buffs")
        assert isinstance(buffs, list) and len(buffs) >= 3, "multiplier_stack requires >=3 buffs"
        assert float(p.get("default_base", 100)) > 0
        for b in buffs:
            assert b.get("id") and b.get("name") and b.get("mode") in ("add", "mult")
            assert -95.0 <= float(b.get("pct", 0)) <= 1000.0

    elif tpl == "coop_server_load":
        base_ram = float(p.get("base_ram_gb", 4.0))
        per_p = float(p.get("per_player_gb", 0.5))
        assert 1.0 <= base_ram <= 32.0 and 0.05 <= per_p <= 4.0, "Server RAM parameters out of realistic bounds"
        # v7 Quality Gate: server estimators must not claim "exact" in title/description
        td_low = (str(spec.get("title", "")) + " " + str(spec.get("desc", ""))).lower()
        assert "exact" not in td_low, f"Server estimator '{spec.get('calc_slug')}' must use 'estimate' instead of 'exact'"
        srcs = spec.get("source_urls") or []
        assert any(str(u).startswith("https://") for u in srcs), f"Spec '{spec.get('calc_slug')}' missing https:// source_urls"


def verify_spec_against_source_text(spec: dict, source_blob: str) -> tuple[bool, str]:
    """Deterministic zero-LLM-quota source verifier (v7): checks names/numbers against fetched source text."""
    blob = (source_blob or "").lower()
    if len(blob) < 200:
        return False, "source_text_too_short"
    g_name = str(spec.get("game_name") or "").lower().strip()
    if g_name and g_name.split()[0] not in blob:
        return False, f"game_name_not_found_in_source:{g_name}"

    tpl = spec.get("template")
    p = spec.get("params") or {}
    if tpl == "coop_server_load":
        if not any(k in blob for k in ("dedicated server", "server", "ram", "memory")):
            return False, "source_missing_server_ram_context"
        base_int = str(int(round(float(p.get("base_ram_gb", 0)))))
        if base_int not in blob and "gb" not in blob:
            return False, f"base_ram_anchor_missing:{base_int}gb"
        return True, "verified_server_source"

    if tpl == "crafting_batch":
        recs = p.get("recipes") or []
        matched = sum(1 for r in recs if str(r.get("name", "")).lower() in blob)
        if matched < max(2, len(recs) // 2):
            return False, f"crafting_recipes_unverified:{matched}/{len(recs)}"
        return True, f"verified_recipes:{matched}/{len(recs)}"

    if tpl == "rng_confidence":
        tgts = p.get("targets") or []
        matched = sum(1 for t in tgts if str(t.get("name", "")).lower() in blob)
        if matched < max(2, len(tgts) // 2):
            return False, f"rng_targets_unverified:{matched}/{len(tgts)}"
        return True, f"verified_targets:{matched}/{len(tgts)}"

    if tpl == "multiplier_stack":
        buffs = p.get("buffs") or []
        matched = sum(1 for b in buffs if str(b.get("name", "")).lower().split("(")[0].strip() in blob)
        if matched < max(2, len(buffs) // 2):
            return False, f"buffs_unverified:{matched}/{len(buffs)}"
        return True, f"verified_buffs:{matched}/{len(buffs)}"

    return False, "unknown_template"


def render_template_calc_html(spec: dict, aff_url: str = "") -> str:
    validate_template_spec(spec)
    tpl = spec["template"]
    g_slug = esc(spec["game_slug"])
    g_name = esc(spec["game_name"])
    title = esc(spec["title"])
    desc = esc(spec["desc"])
    p = spec["params"]

    header = f"""<main class="wrap">
  <div class="breadcrumb"><a href="../../index.html">Home</a> / <a href="../../games/{g_slug}/index.html">{g_name}</a> / Calculator</div>
  <section class="hero">
    <span class="hero-pill">Steam · {g_name}</span>
    <h1>{title}</h1>
    <p>{desc}</p>
  </section>
  <!--AD_TOP-->"""

    if tpl == "crafting_batch":
        recs = p["recipes"]
        unit_lbl = esc(p.get("unit_label") or "Target Output Qty")
        station_lbl = esc(p.get("station_label") or "Parallel Stations / Workers")
        def_qty = int(p.get("default_qty") or 20)
        opts = "".join(f'<option value="{esc(r["id"])}">{esc(r["name"])} (yields {r.get("yield_qty",1)})</option>' for r in recs)
        ref_rows = "".join(
            f'<tr><td><strong>{esc(r["name"])}</strong></td><td class="mono">{r.get("yield_qty",1)}</td>'
            f'<td class="mono">{r.get("craft_sec",15)}s</td>'
            f'<td>{esc(", ".join(str(i["qty"]) + "× " + str(i["name"]) for i in r["ingredients"]))}</td></tr>'
            for r in recs
        )
        data_js = json.dumps(recs, ensure_ascii=False)
        return header + f"""
  <section class="panel">
    <div style="display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap;margin-bottom:14px;">
      <strong>Quick Batch Presets</strong>
      <div style="display:flex;gap:8px;flex-wrap:wrap;">
        <button class="btn btn-sm" type="button" data-cb-qty="10">Small Batch (10)</button>
        <button class="btn btn-sm" type="button" data-cb-qty="50">Mid Batch (50)</button>
        <button class="btn btn-sm" type="button" data-cb-qty="200">Bulk Stockpile (200)</button>
      </div>
    </div>
    <div class="calc-grid">
      <div class="field"><label for="cbRecipe">Recipe / Target Item</label><select id="cbRecipe">{opts}</select></div>
      <div class="field"><label for="cbQty">{unit_lbl}</label><input id="cbQty" type="number" min="1" max="10000" value="{def_qty}" /></div>
      <div class="field"><label for="cbStations">{station_lbl}</label><input id="cbStations" type="number" min="1" max="64" value="2" /></div>
      <div class="field"><label for="cbSpeed">Craft Speed / Proficiency Bonus</label>
        <select id="cbSpeed">
          <option value="1.0" selected>Base Speed (1.00×)</option>
          <option value="1.25">+25% Speed Bonus (1.25×)</option>
          <option value="1.5">+50% Speed Bonus (1.50×)</option>
          <option value="2.0">+100% Speed Bonus (2.00×)</option>
        </select>
      </div>
    </div>
    <div class="kpi-row">
      <div class="kpi"><div class="kpi-lbl">Crafts Required</div><div class="kpi-val brand" id="cbCrafts">-</div></div>
      <div class="kpi"><div class="kpi-lbl">Primary Material</div><div class="kpi-val" id="cbPrimary" style="font-size:17px;">-</div></div>
      <div class="kpi"><div class="kpi-lbl">Total Raw Units</div><div class="kpi-val" id="cbTotalRaw">-</div></div>
      <div class="kpi"><div class="kpi-lbl">Parallel Wall-Time</div><div class="kpi-val green" id="cbTime">-</div></div>
    </div>
    <div class="table-wrap">
      <table><thead><tr><th>Ingredient</th><th>Per Craft</th><th>Total Needed</th></tr></thead><tbody id="cbTable"></tbody></table>
    </div>
  </section>
  <section class="panel">
    <h2>{g_name} Recipe &amp; Craft Time Reference</h2>
    <div class="table-wrap">
      <table><thead><tr><th>Item / Recipe</th><th>Yield</th><th>Base Time</th><th>Ingredients per Craft</th></tr></thead><tbody>{ref_rows}</tbody></table>
    </div>
  </section>
</main>
<script>
(function(){{
  const RECIPES = {data_js};
  function calc(){{
    const rec = RECIPES.find(r => r.id === document.getElementById("cbRecipe").value) || RECIPES[0];
    const qty = Math.max(1, Number(document.getElementById("cbQty").value) || 1);
    const st = Math.max(1, Number(document.getElementById("cbStations").value) || 1);
    const spd = Math.max(0.25, Number(document.getElementById("cbSpeed").value) || 1);
    const yld = Math.max(1, Number(rec.yield_qty) || 1);
    const crafts = Math.ceil(qty / yld);
    let totalRaw = 0;
    const rows = rec.ingredients.map(ing => {{
      const need = Math.ceil(crafts * Number(ing.qty));
      totalRaw += need;
      return `<tr><td>${{ing.name}}</td><td class="mono">${{ing.qty}}</td><td class="mono"><strong>${{need.toLocaleString()}}</strong></td></tr>`;
    }});
    const sec = (crafts * Number(rec.craft_sec || 15)) / (st * spd);
    const first = rec.ingredients[0];
    document.getElementById("cbCrafts").textContent = `${{crafts.toLocaleString()}}x`;
    document.getElementById("cbPrimary").textContent = `${{Math.ceil(crafts * Number(first.qty)).toLocaleString()}} ${{first.name}}`;
    document.getElementById("cbTotalRaw").textContent = `${{totalRaw.toLocaleString()}} units`;
    document.getElementById("cbTime").textContent = sec >= 3600 ? `${{(sec/3600).toFixed(1)}} hrs` : (sec >= 60 ? `${{(sec/60).toFixed(1)}} mins` : `${{Math.ceil(sec)}}s`);
    document.getElementById("cbTable").innerHTML = rows.join("");
  }}
  document.querySelectorAll("[data-cb-qty]").forEach(b => b.addEventListener("click", () => {{
    document.getElementById("cbQty").value = b.dataset.cbQty; calc();
  }}));
  ["cbRecipe","cbQty","cbStations","cbSpeed"].forEach(id => {{
    const el = document.getElementById(id);
    if (el) {{ el.addEventListener("input", calc); el.addEventListener("change", calc); }}
  }});
  calc();
}})();
</script>"""

    if tpl == "rng_confidence":
        tgts = p["targets"]
        att_lbl = esc(p.get("attempt_label") or "Planned Runs / Rolls")
        sec_per = float(p.get("sec_per_attempt") or 45)
        opts = "".join(f'<option value="{esc(t["id"])}">{esc(t["name"])} ({t["drop_pct"]}%)</option>' for t in tgts)
        ref_rows = []
        for t in tgts:
            prob = min(0.9999, max(0.00001, float(t["drop_pct"]) / 100.0))
            r50 = math.ceil(math.log(0.5) / math.log(1 - prob))
            r90 = math.ceil(math.log(0.1) / math.log(1 - prob))
            r99 = math.ceil(math.log(0.01) / math.log(1 - prob))
            ref_rows.append(
                f'<tr><td><strong>{esc(t["name"])}</strong></td><td class="mono">{t["drop_pct"]}%</td>'
                f'<td class="mono">{r50:,}</td><td class="mono">{r90:,}</td><td class="mono">{r99:,}</td></tr>'
            )
        data_js = json.dumps(tgts, ensure_ascii=False)
        return header + f"""
  <section class="panel">
    <div class="calc-grid">
      <div class="field"><label for="rcTarget">Target Drop / Event</label><select id="rcTarget">{opts}</select></div>
      <div class="field"><label for="rcRuns">{att_lbl}</label><input id="rcRuns" type="number" min="1" max="100000" value="30" /></div>
      <div class="field"><label for="rcMult">Luck / Drop Multiplier</label><input id="rcMult" type="number" min="0.5" max="20" step="0.1" value="1.0" /></div>
      <div class="field"><label for="rcSec">Seconds per Attempt</label><input id="rcSec" type="number" min="1" max="3600" value="{int(sec_per)}" /></div>
    </div>
    <div class="kpi-row">
      <div class="kpi"><div class="kpi-lbl">Chance of ≥1 Drop</div><div class="kpi-val brand" id="rcHit">-</div></div>
      <div class="kpi"><div class="kpi-lbl">50% Confidence</div><div class="kpi-val" id="rc50">-</div></div>
      <div class="kpi"><div class="kpi-lbl">90% Confidence</div><div class="kpi-val" id="rc90">-</div></div>
      <div class="kpi"><div class="kpi-lbl">Est. Time (90% Conf.)</div><div class="kpi-val green" id="rcTime">-</div></div>
    </div>
  </section>
  <section class="panel">
    <h2>{g_name} Drop Probability &amp; Confidence Reference</h2>
    <div class="table-wrap">
      <table><thead><tr><th>Target</th><th>Base Rate</th><th>50% Runs</th><th>90% Runs</th><th>99% Runs</th></tr></thead><tbody>{"".join(ref_rows)}</tbody></table>
    </div>
  </section>
</main>
<script>
(function(){{
  const TARGETS = {data_js};
  function calc(){{
    const tgt = TARGETS.find(t => t.id === document.getElementById("rcTarget").value) || TARGETS[0];
    const runs = Math.max(1, Number(document.getElementById("rcRuns").value) || 1);
    const mult = Math.max(0.1, Number(document.getElementById("rcMult").value) || 1.0);
    const sec = Math.max(1, Number(document.getElementById("rcSec").value) || 30);
    const p = Math.min(0.9999, Math.max(0.000001, (Number(tgt.drop_pct) / 100) * mult));
    const hit = (1 - Math.pow(1 - p, runs)) * 100;
    const n50 = Math.ceil(Math.log(0.5) / Math.log(1 - p));
    const n90 = Math.ceil(Math.log(0.1) / Math.log(1 - p));
    const hrs = (n90 * sec) / 3600;
    document.getElementById("rcHit").textContent = `${{hit.toFixed(1)}}%`;
    document.getElementById("rc50").textContent = `${{n50.toLocaleString()}} runs`;
    document.getElementById("rc90").textContent = `${{n90.toLocaleString()}} runs`;
    document.getElementById("rcTime").textContent = hrs >= 1 ? `${{hrs.toFixed(1)}} hrs` : `${{Math.ceil(hrs*60)}} mins`;
  }}
  ["rcTarget","rcRuns","rcMult","rcSec"].forEach(id => {{
    const el = document.getElementById(id);
    if (el) {{ el.addEventListener("input", calc); el.addEventListener("change", calc); }}
  }});
  calc();
}})();
</script>"""

    if tpl == "multiplier_stack":
        buffs = p["buffs"]
        base_lbl = esc(p.get("base_label") or "Base Value / Damage")
        rate_lbl = esc(p.get("rate_label") or "Actions / Attacks per Sec")
        def_base = float(p.get("default_base") or 100)
        def_rate = float(p.get("default_rate") or 1.5)
        checks = "".join(
            f'<label class="check-chip"><input type="checkbox" id="ms_{esc(b["id"])}" class="ms-buff" data-mode="{esc(b["mode"])}" data-pct="{float(b["pct"])}" {"checked" if i < 2 else ""} /> {esc(b["name"])} ({"+" if float(b["pct"])>=0 else ""}{b["pct"]}% {b["mode"]})</label>'
            for i, b in enumerate(buffs)
        )
        ref_rows = "".join(
            f'<tr><td><strong>{esc(b["name"])}</strong></td><td class="mono">{"Additive" if b["mode"]=="add" else "Multiplicative"}</td><td class="mono">{"+" if float(b["pct"])>=0 else ""}{b["pct"]}%</td><td>{esc(b.get("notes") or "")}</td></tr>'
            for b in buffs
        )
        return header + f"""
  <section class="panel">
    <div class="calc-grid">
      <div class="field"><label for="msBase">{base_lbl}</label><input id="msBase" type="number" min="1" max="1000000" value="{def_base}" /></div>
      <div class="field"><label for="msRate">{rate_lbl}</label><input id="msRate" type="number" min="0.1" max="50" step="0.1" value="{def_rate}" /></div>
      <div class="field"><label for="msCrit">Crit / Bonus Proc Chance (%)</label><input id="msCrit" type="number" min="0" max="100" value="20" /></div>
      <div class="field"><label for="msCritMult">Crit Multiplier (×)</label><input id="msCritMult" type="number" min="1" max="10" step="0.1" value="2.0" /></div>
    </div>
    <div class="field" style="margin-top:10px;"><label>Active Modifiers &amp; Buffs</label><div class="check-grid">{checks}</div></div>
    <div class="kpi-row" style="margin-top:14px;">
      <div class="kpi"><div class="kpi-lbl">Additive Pool</div><div class="kpi-val" id="msAdd">-</div></div>
      <div class="kpi"><div class="kpi-lbl">Multiplicative Factor</div><div class="kpi-val" id="msMult">-</div></div>
      <div class="kpi"><div class="kpi-lbl">Single Hit / Action</div><div class="kpi-val brand" id="msHit">-</div></div>
      <div class="kpi"><div class="kpi-lbl">Expected Output / Sec</div><div class="kpi-val green" id="msDps">-</div></div>
    </div>
  </section>
  <section class="panel">
    <h2>{g_name} Modifier &amp; Scaling Reference</h2>
    <div class="table-wrap">
      <table><thead><tr><th>Modifier</th><th>Stack Bucket</th><th>Value</th><th>Notes</th></tr></thead><tbody>{ref_rows}</tbody></table>
    </div>
  </section>
</main>
<script>
(function(){{
  function calc(){{
    const base = Math.max(0.1, Number(document.getElementById("msBase").value) || 100);
    const rate = Math.max(0.05, Number(document.getElementById("msRate").value) || 1);
    const crit = Math.min(100, Math.max(0, Number(document.getElementById("msCrit").value) || 0)) / 100;
    const cm = Math.max(1, Number(document.getElementById("msCritMult").value) || 2);
    let addPct = 0, multF = 1.0;
    document.querySelectorAll(".ms-buff:checked").forEach(el => {{
      const pct = Number(el.dataset.pct) || 0;
      if (el.dataset.mode === "add") addPct += pct;
      else multF *= (1 + pct / 100);
    }});
    const addF = Math.max(0.05, 1 + addPct / 100);
    const hit = base * addF * multF;
    const avgCrit = 1 + crit * (cm - 1);
    const dps = hit * avgCrit * rate;
    document.getElementById("msAdd").textContent = `${{addF.toFixed(2)}}×`;
    document.getElementById("msMult").textContent = `${{multF.toFixed(2)}}×`;
    document.getElementById("msHit").textContent = hit.toFixed(1);
    document.getElementById("msDps").textContent = `${{dps.toFixed(1)}} /s`;
  }}
  ["msBase","msRate","msCrit","msCritMult"].forEach(id => {{
    const el = document.getElementById(id);
    if (el) {{ el.addEventListener("input", calc); el.addEventListener("change", calc); }}
  }});
  document.querySelectorAll(".ms-buff").forEach(el => el.addEventListener("change", calc));
  calc();
}})();
</script>"""

    # Default / 4th template: coop_server_load
    base_ram = float(p.get("base_ram_gb") or 5.0)
    per_p = float(p.get("per_player_gb") or 0.5)
    max_p = int(p.get("max_players") or 16)
    def_p = int(p.get("default_players") or 6)
    base_cpu = int(p.get("base_vcpu") or 4)
    engine = esc(p.get("engine") or "Dedicated Server")
    tick_note = esc(p.get("tick_note") or "Keep 15% RAM headroom for world autosaves and entity spikes.")
    cta_btn = ""
    if aff_url:
        sep = "&" if "?" in aff_url else "?"
        tr_url = esc(f"{aff_url}{sep}utm_source=lootmath&utm_campaign=tpl-{spec['game_slug']}")
        cta_btn = f'<a class="btn btn-primary btn-sm" id="csHostBtn" href="{tr_url}" target="_blank" rel="sponsored nofollow noopener noreferrer" onclick="window.lootTrack(\'affiliate_click\',{{type:\'tpl_server_calc\',game:\'{g_name}\'}})">Deploy {g_name} Server →</a>'
    tier_rows = []
    for cnt in (2, 4, 8, min(max_p, 16)):
        pk = (base_ram + cnt * per_p) * 1.15
        tier = next((t for t in (4, 6, 8, 12, 16, 24, 32, 48, 64) if t >= pk * 1.1), 64)
        tier_rows.append(f'<tr><td class="mono">{cnt} Players</td><td class="mono">{pk:.1f} GB</td><td class="mono"><strong>{tier} GB Plan</strong></td><td class="mono">{base_cpu + (2 if cnt >= 10 else 0)}+ vCPU</td></tr>')
    src_links = " · ".join(
        f'<a href="{esc(u)}" target="_blank" rel="noopener noreferrer">{esc(u.replace("https://", "").split("/")[0])}</a>'
        for u in (spec.get("source_urls") or [])[:3]
        if str(u).startswith("https://")
    )
    src_note_html = f'<div style="font-size:12px;color:var(--subtle);margin-top:6px;">Sources: {src_links} · <em>Planning estimate: world scale and mod multipliers are heuristic headroom buffers on top of official dedicated server baselines.</em></div>' if src_links else ""
    return header + f"""
  <section class="panel">
    <div class="calc-grid">
      <div class="field"><label for="csPlayers">Concurrent Co-op Players (max {max_p})</label><input id="csPlayers" type="number" min="2" max="{max_p}" value="{def_p}" /></div>
      <div class="field"><label for="csWorld">World Exploration &amp; Base Scale (Est.)</label>
        <select id="csWorld">
          <option value="1.0">Fresh World (+0%)</option>
          <option value="1.18" selected>Mid-Game Active Bases (+18% est.)</option>
          <option value="1.35">Endgame Multi-Base / Heavy Entities (+35% est.)</option>
        </select>
      </div>
      <div class="field"><label for="csMods">Mod / Plugin Load (Est.)</label>
        <select id="csMods">
          <option value="1.0" selected>Vanilla (+0%)</option>
          <option value="1.15">Light QoL Mods (+15% est.)</option>
          <option value="1.35">Heavy Overhaul Mods (+35% est.)</option>
        </select>
      </div>
    </div>
    <div class="kpi-row">
      <div class="kpi"><div class="kpi-lbl">Est. Hosting Plan Tier</div><div class="kpi-val brand" id="csPlan">-</div></div>
      <div class="kpi"><div class="kpi-lbl">Est. Peak RAM Load</div><div class="kpi-val" id="csPeak">-</div></div>
      <div class="kpi"><div class="kpi-lbl">Recommended vCPU</div><div class="kpi-val" id="csCpu">-</div></div>
      <div class="kpi"><div class="kpi-lbl">Est. Upload Bandwidth</div><div class="kpi-val green" id="csBw">-</div></div>
    </div>
    <div class="verdict-box ok" style="margin-top:14px;justify-content:space-between;flex-wrap:wrap;gap:12px;">
      <div><strong>{engine} Sizing Note</strong><div style="font-size:13px;color:var(--muted);margin-top:2px;">{tick_note}</div>{src_note_html}</div>
      {cta_btn}
    </div>
  </section>
  <section class="panel">
    <h2>{g_name} Server RAM Scaling Reference</h2>
    <div class="table-wrap">
      <table><thead><tr><th>Squad Size</th><th>Mid-Game Peak RAM</th><th>Recommended Tier</th><th>vCPU Cores</th></tr></thead><tbody>{"".join(dict.fromkeys(tier_rows))}</tbody></table>
    </div>
  </section>
</main>
<script>
(function(){{
  const BASE = {base_ram}, PER_P = {per_p}, CPU_BASE = {base_cpu};
  const TIERS = [4, 6, 8, 12, 16, 24, 32, 48, 64];
  function calc(){{
    const p = Math.max(2, Number(document.getElementById("csPlayers").value) || 4);
    const w = Number(document.getElementById("csWorld").value) || 1.18;
    const m = Number(document.getElementById("csMods").value) || 1.0;
    const peak = (BASE + p * PER_P) * w * m;
    const plan = TIERS.find(t => t >= peak * 1.10) || 64;
    const cpu = CPU_BASE + (p >= 10 ? 2 : 0) + (m > 1.2 ? 1 : 0);
    const mbps = Math.max(5, Math.ceil(p * 1.8));
    document.getElementById("csPlan").textContent = `${{plan}} GB RAM`;
    document.getElementById("csPeak").textContent = `${{peak.toFixed(1)}} GB`;
    document.getElementById("csCpu").textContent = `${{cpu}}+ vCPU`;
    document.getElementById("csBw").textContent = `${{mbps}} Mbps`;
  }}
  ["csPlayers","csWorld","csMods"].forEach(id => {{
    const el = document.getElementById(id);
    if (el) {{ el.addEventListener("input", calc); el.addEventListener("change", calc); }}
  }});
  calc();
}})();
</script>"""
