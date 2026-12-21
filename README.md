# LootMath — Formula-Transparent Game Calculators

**Live Portal:** https://leoliao0806xuan.github.io/autopilot-tool-hub/  
**Formula Cheat Sheet:** https://leoliao0806xuan.github.io/autopilot-tool-hub/formulas/

LootMath builds fast, zero-bloat, **100% client-side numerical calculators** for Steam co-op survival/RPG games and popular Roblox titles. Every tool publishes its exact mathematical formula, supports shareable `?s=...` build URLs and one-click Discord squad summaries, and runs locally in the browser with zero pop-ups.

---

## Steam Survival & Co-op Calculators (9 Tools)

| Game / Tool | Live Calculator | Core Published Formula |
| :--- | :--- | :--- |
| **Steam Server RAM Sizer** | [Open Calculator](https://leoliao0806xuan.github.io/autopilot-tool-hub/calc/server-ram-calc/) | `PeakGB = (BaseWorldGB + Players × PerPlayerGB) × ModFactor × WorldAgeFactor` |
| **Palworld** | [Cake & 4-Passive Breeding](https://leoliao0806xuan.github.io/autopilot-tool-hub/calc/palworld-breeding/) | `1 Cake = 5 Flour (15 Wheat) + 8 Berries + 7 Milk + 8 Eggs + 2 Honey` (~10% zero-noise 4-passive odds) |
| **Valheim** | [Biome Ore, Coal & Upgrade](https://leoliao0806xuan.github.io/autopilot-tool-hub/calc/valheim-crafting/) | `TotalIngots = (Base + UpgradePerLv × (Lv − 1)) × Players` (2:1 Coal-to-Ore smelter ratio) |
| **Enshrouded** | [Skill Points, Food & Altar](https://leoliao0806xuan.github.io/autopilot-tool-hub/calc/enshrouded-build/) | `SkillPoints = (Level − 1) × 2 + ShroudRootBonus` (3 distinct food buff slots) |
| **Abiotic Factor** | [Night Blackout Battery Sizer](https://leoliao0806xuan.github.io/autopilot-tool-hub/calc/abiotic-power/) | `NightlyNeed = Sum(WattDraw) × 9h` vs daisy-chained Makeshift (50) / Industrial (150) / Carbon (350) |
| **Soulmask** | [Tribe Smelting & Charcoal](https://leoliao0806xuan.github.io/autopilot-tool-hub/calc/soulmask-tribe/) | `SpeedMult = 1 + (KilnProficiency / 120) × 0.65` |
| **Core Keeper** | [Mining Breakpoints & Drills](https://leoliao0806xuan.github.io/autopilot-tool-hub/calc/core-keeper-mining/) | `Hits = ceil(WallHP / MiningDMG)` · `DrillOreHr = Drills × 360` · `Smelters = ceil(OreHr / 300)` |
| **V Rising** | [Servant Expertise & Hunts](https://leoliao0806xuan.github.io/autopilot-tool-hub/calc/v-rising-servant-calc/) | `Power = (GearLv × 10 + TraitBonus) × (1 + Expertise%) × SquadFactor + DurationBonus` |
| **Risk of Rain 2** | [Proc & Tougher Times Math](https://leoliao0806xuan.github.io/autopilot-tool-hub/calc/risk-of-rain-2-proc/) | `Block = 1 − 1 / (1 + 0.15n)` · `EHP = 1 + 0.15n` · `EffProc = ItemChance × ProcCoeff` |

---

## Roblox Economy & Probability Calculators (5 Tools)

- **Fisch** — [Catch & Mutation Value Calculator](https://leoliao0806xuan.github.io/autopilot-tool-hub/calc/fisch-value/)
- **Grow a Garden** — [Weight-Squared & Mutation Stack Calculator](https://leoliao0806xuan.github.io/autopilot-tool-hub/calc/grow-a-garden/)
- **Blox Fruits** — [W/F/L Trade Gap (40% Rule) & Level 2600 Stat Planner](https://leoliao0806xuan.github.io/autopilot-tool-hub/calc/blox-fruits-trade/)
- **Anime Vanguards** — [Monarch / Ethereal Trait Reroll Geometric Odds](https://leoliao0806xuan.github.io/autopilot-tool-hub/calc/anime-vanguards-traits/)
- **Sol's RNG** — [Aura Luck Multiplier & AFK Hours Calculator](https://leoliao0806xuan.github.io/autopilot-tool-hub/calc/sols-rng-odds/)

---

## Verification & Quality Gates

Every build runs through deterministic static + headless browser verification (`scripts/verify_site.py`):
- 1-to-1 unique calculator enforcement (zero duplicate/cloned tools)
- Headless Playwright E2E known-answer numerical assertions across all 14 calculators
- URL-state `?s=...` share-link round-trip verification
- Zero broken internal links, unique `<title>` enforcement, content-hash `sitemap.xml` `lastmod` preservation, and `noindex` protection on empty code archives

Spot an outdated formula after a game patch? [Open an Issue](https://github.com/LeoLiao0806Xuan/autopilot-tool-hub/issues/new).
