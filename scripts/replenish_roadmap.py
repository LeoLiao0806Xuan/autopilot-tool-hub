"""LootMath — Focused '3 Deep High-Ticket Clusters + Breakout Radar' Replenisher.

Strategy (Zero-Capital v5):
  - Concentrates daily AI output on the 3 highest-converting dedicated-server
    Steam clusters so LootMath builds real topical authority instead of spreading
    1-2 thin pages across 15 games:
      1. Palworld (16-24 GB high-ticket server orders, highest Shockbyte commission)
      2. Abiotic Factor (blue-ocean co-op hit, lowest SERP competition)
      3. V Rising (24/7 offline servant hunt timer pain point, strong server conversion)
  - Other 5 Steam calculators stay live and maintained, while discover_opportunities.py
    monitors Steam New Releases + Top Sellers for breakout co-op launches.
"""

from __future__ import annotations

import json
from pathlib import Path

HUB_DIR = Path(__file__).resolve().parent.parent
ROADMAP_PATH = HUB_DIR / "automation" / "roadmap.json"
GUIDES_PATH = HUB_DIR / "data" / "guides.json"

MIN_QUEUED = 5
BATCH_ADD = 4

# 24 deep, concrete-number scenario pages concentrated across our 3 flagship server clusters
SCENARIO_BANK = [
    # --- Cluster 1: Palworld (8 deep scenario pages) ---
    ("palworld-4-vs-8-player-server-ram", "How Much RAM Does a 4-Player vs 8-Player Palworld Dedicated Server Need? (Steam)"),
    ("palworld-22-cakes-90-percent-4-passive-math", "Why 22 Cakes Is the 90% Confidence Budget for Clean 4-Passive Breeding in Palworld (Steam)"),
    ("palworld-jormuntide-ignis-cake-baking-speed", "Palworld Cake Baking Speed: Lv4 vs Lv5 Kindling & Artisan Time Savings (Steam)"),
    ("palworld-16gb-vs-24gb-server-memory-leak-guide", "Palworld Dedicated Server 16 GB vs 24 GB RAM: Avoiding UE5 Co-op Crashes (Steam)"),
    ("palworld-nocturnal-vs-artisan-24-7-server-output", "Palworld Nocturnal on 24/7 Dedicated Servers: Overnight Ranch & Mining Output Math (Steam)"),
    ("palworld-120-cake-raid-army-ranch-ratio", "Breeding a 15-Pal Raid Army in Palworld: Exact Mozzarina, Chikipi & Beegarde Ranch Ratios (Steam)"),
    ("palworld-junk-passive-dilution-57-vs-22-eggs", "Why 1 Junk Passive Doubles Your Palworld Breeding Cost from 22 to 57 Cakes (Steam)"),
    ("palworld-huge-egg-incubator-count-wall-time", "Palworld Huge Egg Hatch Wall-Time: How Many Incubators Cut 40 Eggs Under 4 Hours? (Steam)"),

    # --- Cluster 2: Abiotic Factor (8 deep blue-ocean scenario pages) ---
    ("abiotic-factor-industrial-vs-carbon-battery-chain", "Abiotic Factor Industrial (150) vs Carbon (350) Battery Daisy-Chain Efficiency (Steam)"),
    ("abiotic-factor-tesla-coil-night-raid-power-buffer", "Abiotic Factor Base Defense Power Math: Isolating Tesla Coils from Fridge Circuits (Steam)"),
    ("abiotic-factor-2-fridges-crafting-bench-night-wattage", "How Many Makeshift Batteries Keep 2 Fridges & Crafting Benches Alive All Night in Abiotic Factor? (Steam)"),
    ("abiotic-factor-6-scientist-coop-server-ram-guide", "Abiotic Factor Dedicated Server RAM Sizing: 4 vs 8 Scientists Across Facility Sectors (Steam)"),
    ("abiotic-factor-plug-strip-parasitic-drain-math", "Why Abiotic Factor Battery Chains Die Before 6:00 AM: Plug Strip & Turret Spike Buffer Math (Steam)"),
    ("abiotic-factor-laser-collector-overnight-converter-loop", "Abiotic Factor Cascade Lab Laser Collector & Converter Math: True 24/7 Blackout Immunity (Steam)"),
    ("abiotic-factor-cafeteria-vs-manufacturing-base-power", "Abiotic Factor Starter Cafeteria vs Manufacturing West Base: Exact Socket & Battery Budget (Steam)"),
    ("abiotic-factor-choppinator-tesla-lever-switch-saving", "Saving 40% Night Battery Charge in Abiotic Factor: Lever-Switched Defense Circuit Layout (Steam)"),

    # --- Cluster 3: V Rising (8 deep offline-hunt server scenario pages) ---
    ("v-rising-dedicated-server-offline-hunts", "How Much RAM Does a V Rising Co-op Server Need for 24/7 Servant Hunts? (Steam)"),
    ("v-rising-100-blood-servant-expertise-loot-multiplier", "V Rising 100% Blood Servant Expertise Math: Hunt Power & +20% Region Match Loot (Steam)"),
    ("v-rising-16h-vs-24h-servant-hunt-efficiency", "V Rising 2h vs 16h vs 24h Servant Hunts: Loot Yield per Check-In on 24/7 Servers (Steam)"),
    ("v-rising-silverlight-gold-jewelry-servant-gear-threshold", "V Rising Silverlight Hills 760 Power Threshold: Minimum Gear Level & Expertise for Safe Hunts (Steam)"),
    ("v-rising-mortium-stygian-shard-servant-fleet-math", "Farming Ruins of Mortium (830 Power) in V Rising: 2-Servant Draculin Match vs Solo Risk (Steam)"),
    ("v-rising-castle-heart-blood-essence-24-7-server-drain", "V Rising 24/7 Server Castle Heart Upkeep: How Many Days One Full Blood Essence Stack Lasts (Steam)"),
    ("v-rising-dunley-cotton-quartz-overnight-servant-loop", "Automating Dunley Cotton & Quartz in V Rising: 520-Power Servant Setup for 4-Player Clans (Steam)"),
    ("v-rising-gloomrot-radium-tech-scrap-hunt-odds", "V Rising Gloomrot North 780-Power Hunts: Optimal Trancendum Servant Expertise & Duration (Steam)"),
]


def main() -> None:
    rm_data = json.loads(ROADMAP_PATH.read_text(encoding="utf-8"))
    roadmap = rm_data.get("roadmap", [])
    guides = json.loads(GUIDES_PATH.read_text(encoding="utf-8")) if GUIDES_PATH.exists() else []

    existing_slugs = {item.get("slug", "") for item in roadmap} | {g.get("slug", "") for g in guides}
    queued_guides = [
        item for item in roadmap
        if item.get("status") == "queued" and item.get("kind") == "guide"
    ]

    if len(queued_guides) >= MIN_QUEUED:
        print(f"[OK] Roadmap healthy: {len(queued_guides)} queued 3-cluster Steam scenario guides ready (>= {MIN_QUEUED}).")
        return

    max_num = 0
    for item in roadmap:
        raw_id = str(item.get("id") or "")
        if raw_id.startswith("lm-") and raw_id[3:].isdigit():
            max_num = max(max_num, int(raw_id[3:]))

    added = 0
    for slug, title in SCENARIO_BANK:
        if slug in existing_slugs:
            continue
        max_num += 1
        roadmap.append({
            "id": f"lm-{max_num:02d}",
            "kind": "guide",
            "slug": slug,
            "title": title,
            "status": "queued",
        })
        existing_slugs.add(slug)
        added += 1
        if len(queued_guides) + added >= MIN_QUEUED or added >= BATCH_ADD:
            break

    if added > 0:
        rm_data["policy"] = (
            "Zero-Capital v5: Concentrate daily AI scenario pages on 3 flagship high-ticket server clusters "
            "(Palworld, Abiotic Factor, V Rising) + monitor breakout new Steam co-op launches; Roblox & other 5 Steam tools in maintenance."
        )
        rm_data["roadmap"] = roadmap
        ROADMAP_PATH.write_text(json.dumps(rm_data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"[OK] Auto-replenished {added} focused 3-cluster Steam scenario guides into automation/roadmap.json.")
    else:
        print("[INFO] 24-topic 3-cluster scenario bank completed; review GSC top impressions to select next cluster.")


if __name__ == "__main__":
    main()
