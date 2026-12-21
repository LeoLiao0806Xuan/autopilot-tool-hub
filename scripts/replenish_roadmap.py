"""LootMath — Automated Steam Scenario-Answer Roadmap Replenisher.

Prevents the cloud AI worker from running out of queued tasks after 4 days.
Whenever fewer than MIN_QUEUED ('queued' guide items) remain in
automation/roadmap.json, automatically appends high-intent, formula-anchored
Steam scenario-answer topics across our 8 flagship Steam games without ever
duplicating existing roadmap or guide slugs.
"""

from __future__ import annotations

import json
from pathlib import Path

HUB_DIR = Path(__file__).resolve().parent.parent
ROADMAP_PATH = HUB_DIR / "automation" / "roadmap.json"
GUIDES_PATH = HUB_DIR / "data" / "guides.json"

MIN_QUEUED = 5
BATCH_ADD = 4

# Curated high-intent, concrete-number Steam scenario questions anchored to our verified calculators
SCENARIO_BANK = [
    ("palworld-22-cakes-90-percent-4-passive-math", "Why 22 Cakes Is the 90% Confidence Budget for Clean 4-Passive Breeding in Palworld (Steam)"),
    ("palworld-jormuntide-ignis-cake-baking-speed", "Palworld Cake Baking Speed: Lv4 vs Lv5 Kindling & Artisan Time Savings (Steam)"),
    ("palworld-16gb-vs-24gb-server-memory-leak-guide", "Palworld Dedicated Server 16 GB vs 24 GB RAM: Avoiding UE5 Co-op Crashes (Steam)"),
    ("valheim-swamp-crypt-iron-per-longship-trip", "Valheim Longship 540-Ore Cargo Math: How Many Swamp Crypts Fill One Boat? (Steam)"),
    ("valheim-ashlands-flametal-blast-furnace-coal", "Valheim Ashlands Flametal Upgrade Cost: Exact Ore & Coal for Lv4 Armor (Steam)"),
    ("valheim-6-player-bepinex-modded-server-ram", "How Much RAM Does a 6-Player Modded Valheim BepInEx Server Actually Use? (Steam)"),
    ("enshrouded-level-35-max-skill-points-shroud-roots", "Enshrouded Max Skill Points Calculator Breakdown: Level 35 + Shroud Root Totals (Steam)"),
    ("enshrouded-best-3-food-buff-combos-battlemage-tank", "Enshrouded 3-Slot Food Stacking Math: Highest HP, Stamina & Mana Combos (Steam)"),
    ("enshrouded-voxel-base-dedicated-server-ram-scaling", "Why Enshrouded Co-op Servers Scale with Active Zones: 4 vs 10 Player RAM Guide (Steam)"),
    ("abiotic-factor-industrial-vs-carbon-battery-chain", "Abiotic Factor Industrial (150) vs Carbon (350) Battery Daisy-Chain Efficiency (Steam)"),
    ("abiotic-factor-tesla-coil-night-raid-power-buffer", "Abiotic Factor Base Defense Power Math: Isolating Tesla Coils from Fridge Circuits (Steam)"),
    ("soulmask-120-kiln-proficiency-smelting-speedup", "Soulmask Kiln Proficiency 60 vs 120: Exact Furnace Batch Time Reduction (Steam)"),
    ("soulmask-steel-and-mysterious-alloy-charcoal-budget", "Soulmask Steel Ingot Charcoal Math: Preventing Wood & Fuel Bottlenecks (Steam)"),
    ("core-keeper-8-drill-boulder-10-smelter-ratio", "8 Drills on a Core Keeper Ore Boulder: Why 10 Smelters Is the Exact Zero-Backup Ratio (Steam)"),
    ("core-keeper-obsidian-solarite-1-hit-mining-threshold", "Core Keeper Mining Damage Breakpoints: Hitting 1,650+ DMG for 1-Tick Walls (Steam)"),
    ("v-rising-100-blood-servant-expertise-loot-multiplier", "V Rising 100% Blood Servant Expertise Math: Hunt Power & +20% Region Match Loot (Steam)"),
    ("v-rising-16h-vs-24h-servant-hunt-efficiency", "V Rising 2h vs 16h vs 24h Servant Hunts: Loot Yield per Check-In on 24/7 Servers (Steam)"),
    ("risk-of-rain-2-10-tougher-times-60-percent-block", "Why 10 Tougher Times Is 60% Block & 2.5x EHP in Risk of Rain 2: Hyperbolic Stacking Explained (Steam)"),
    ("risk-of-rain-2-mult-nailgun-bleed-proc-stacks", "Risk of Rain 2 MUL-T 0.6x vs Commando 1.0x Proc Coefficient: Tri-Tip Dagger Breakpoints (Steam)"),
    ("risk-of-rain-2-9-glasses-crit-cap-predatory-scythe", "Risk of Rain 2 100% Crit Math: Why 9 Lens-Maker's Glasses + Scythe + Predatory Caps Crit (Steam)"),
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
        print(f"[OK] Roadmap healthy: {len(queued_guides)} queued Steam scenario guides ready (>= {MIN_QUEUED}).")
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
        rm_data["roadmap"] = roadmap
        ROADMAP_PATH.write_text(json.dumps(rm_data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"[OK] Auto-replenished {added} high-intent Steam scenario guides into automation/roadmap.json.")
    else:
        print("[INFO] Scenario bank exhausted; add new Steam titles from data/opportunities.json.")


if __name__ == "__main__":
    main()
