/* VRAMCalc — Shared Exact Memory, Bandwidth Decode Speed & API Break-Even Engine (Zero Dependencies) */
(function (root) {
  "use strict";

  const QUANTS = [
    { key: "Q2_K",   bpw: 3.35, label: "Q2_K (2-bit)",    note: "Aggressive compression; use only on large MoE/70B+" },
    { key: "Q3_K_M", bpw: 3.91, label: "Q3_K_M (3-bit)",  note: "Noticeable quality tradeoff on small dense models" },
    { key: "Q4_K_M", bpw: 4.85, label: "Q4_K_M (4-bit)",  note: "Best speed/quality balance (Ollama default)" },
    { key: "Q5_K_M", bpw: 5.68, label: "Q5_K_M (5-bit)",  note: "Near-FP16 reasoning with moderate VRAM" },
    { key: "Q6_K",   bpw: 6.56, label: "Q6_K (6-bit)",    note: "Excellent for coding & strict JSON extraction" },
    { key: "Q8_0",   bpw: 8.50, label: "Q8_0 (8-bit)",    note: "Virtually lossless quality" },
    { key: "FP16",   bpw: 16.0, label: "FP16 / BF16",     note: "Full unquantized baseline precision" }
  ];

  const KV_QUANTS = {
    fp16: { bytes: 2.0,  label: "FP16 KV (default)" },
    q8:   { bytes: 1.05, label: "Q8_0 KV (~50% smaller)" },
    q4:   { bytes: 0.55, label: "Q4_0 KV (~72% smaller)" }
  };

  function getQuant(key) {
    return QUANTS.find((q) => q.key === key) || QUANTS[2];
  }

  function computeVram(model, quantKey, ctxTokens, kvQuantKey, batchSize) {
    const q = getQuant(quantKey);
    const kv = KV_QUANTS[kvQuantKey] || KV_QUANTS.fp16;
    const ctx = Math.max(512, Number(ctxTokens) || 8192);
    const batch = Math.max(1, Number(batchSize) || 1);

    const weightsGB = ((model.total_b * q.bpw) / 8) * 1.02;
    let kvBytes = 2 * model.layers * model.kv_heads * model.head_dim * ctx * batch * kv.bytes;
    if (model.mla_kv) kvBytes *= 0.16; // DeepSeek Multi-head Latent Attention compression
    const kvGB = kvBytes / (1024 * 1024 * 1024);
    const overheadGB = 0.65 + weightsGB * 0.04;
    const totalGB = weightsGB + kvGB + overheadGB;

    return {
      quant: q.key,
      bpw: q.bpw,
      weightsGB,
      kvGB,
      overheadGB,
      totalGB
    };
  }

  function evaluateRun(gpu, gpuCount, model, quantKey, ctxTokens, kvQuantKey, batchSize) {
    const count = Math.max(1, Number(gpuCount) || 1);
    const mem = computeVram(model, quantKey, ctxTokens, kvQuantKey, batchSize);
    const usableGB = gpu.usable_vram_gb * count;
    const rawGB = gpu.vram_gb * count;
    const ratio = mem.totalGB / Math.max(0.1, usableGB);

    // Bandwidth-bound decode speed estimate
    const activeBytesGB = (model.active_b * mem.bpw) / 8;
    const baseEff = gpu.unified ? 0.72 : 0.78;
    const multiScale = count === 1 ? 1.0 : count * (0.88 - Math.min(0.12, (count - 2) * 0.02));
    const effectiveBW = gpu.bandwidth_gbs * baseEff * multiScale;
    let tokPerSec = Math.min(280, effectiveBW / Math.max(0.5, activeBytesGB));

    let status, statusLabel, badgeClass, verdictText;
    if (mem.totalGB <= usableGB * 0.88) {
      status = "fit_great";
      statusLabel = "Fits Comfortably";
      badgeClass = "ok";
      verdictText = `Runs fully in VRAM with ${(usableGB - mem.totalGB).toFixed(1)} GB headroom for longer context.`;
    } else if (mem.totalGB <= usableGB) {
      status = "fit_tight";
      statusLabel = "Fits (Tight)";
      badgeClass = "warn";
      verdictText = `Fits inside ${usableGB.toFixed(1)} GB usable VRAM. Consider Q8_0 KV-cache to keep headroom safe.`;
    } else if (mem.totalGB <= usableGB * 1.45) {
      status = "offload";
      statusLabel = "Partial CPU Offload";
      badgeClass = "warn";
      const offloadFrac = (mem.totalGB - usableGB) / mem.totalGB;
      tokPerSec = Math.max(1.5, tokPerSec * (1 - offloadFrac * 1.4) * 0.42);
      verdictText = `Exceeds VRAM by ${(mem.totalGB - usableGB).toFixed(1)} GB. Will spill to system RAM at reduced speed.`;
    } else {
      status = "no_fit";
      statusLabel = "Exceeds VRAM";
      badgeClass = "err";
      tokPerSec = 0;
      verdictText = `Needs ${mem.totalGB.toFixed(1)} GB vs ${usableGB.toFixed(1)} GB usable (${Math.ceil(mem.totalGB / gpu.usable_vram_gb)}× ${gpu.short_name} minimum or cloud API).`;
    }

    return {
      ...mem,
      rawGB,
      usableGB,
      gpuCount: count,
      ratio,
      tokPerSec,
      status,
      statusLabel,
      badgeClass,
      verdictText,
      ollamaCmd: `ollama run ${model.ollama_tag}`,
      llamaCmd: `llama-server -hf ${model.slug}-${quantKey}.gguf -c ${ctxTokens} -ngl ${status === "no_fit" ? 20 : 99}`
    };
  }

  function computeApiMonthly(model, inputMTok, outputMTok, cacheHitPct) {
    const cacheFrac = Math.max(0, Math.min(0.95, (Number(cacheHitPct) || 0) / 100));
    const inM = Math.max(0, Number(inputMTok) || 0);
    const outM = Math.max(0, Number(outputMTok) || 0);
    const uncachedCost = inM * (1 - cacheFrac) * model.api_input_per_m;
    const cachedCost = inM * cacheFrac * (model.api_cache_per_m || model.api_input_per_m * 0.25);
    const outCost = outM * model.api_output_per_m;
    return { uncachedCost, cachedCost, outCost, total: uncachedCost + cachedCost + outCost };
  }

  root.VRAMCalcEngine = {
    QUANTS,
    KV_QUANTS,
    getQuant,
    computeVram,
    evaluateRun,
    computeApiMonthly
  };
})(typeof globalThis !== "undefined" ? globalThis : window);
