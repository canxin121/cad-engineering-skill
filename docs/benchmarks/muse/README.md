# MUSE 106-Task Benchmark — Official 3-Stage & Efficiency Report

[← Back to Main README](../../../README.md) · [Open Interactive Visual Hub (`docs/index.html`)](../../index.html)

Evaluated across **all 106 official [MUSE](https://dong7313.github.io/muse-benchmark/) CadQuery tasks** using the upstream **3-stage funnel** (Stage 1 Sandbox Execution → Stage 2 OCCT Watertight / Manifold / `<= 1%` Interpenetration-Free Gate → Stage 3 Blind 6-Category `0/1` VLM Rubric Judge with Stage 1/2 zero-gating), paired with end-to-end execution efficiency metrics (`Wall Time`, `Input Tokens`, `Output Tokens`, `Shell Cmds`).

## Official MUSE 3-Stage Funnel & Efficiency Summary (106 Tasks)

| Model | Protocol | Stage 1 Sandbox (Base → Skill) | Stage 2 OCCT Valid (Base → Skill) | Official Final Score (Base → Skill) | Wall Time (Base → Skill) | Input Tokens (Base → Skill) | Output Tokens (Base → Skill) | Shell Cmds (Base → Skill) | VLM Judge | Gallery |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **`deepseek-v4.1-flash-1214`** | 1st Attempt | `65/106 → 102/106` | `63/106` (59.4%) → **`100/106` (94.3%)** | `59.3%` → **`93.4%`** (+34.1 pp) | `657.3s → 368.2s` (**-44.0%**) | `1193.9k → 198.6k` (**-83.4%**) | `32,846 → 19,687` (**-40.1%**) | `28.7 → 4.5` (**-84.4%**) | `deepseek-v4.1-flash-1214` | [HTML](deepseek-v4.1-flash-1214/index.html) · [MD](deepseek-v4.1-flash-1214/GALLERY.md) |
| **`deepseek-v4.1-flash-1214`** | Up to 3 Attempts | `97/106 → 106/106` | `97/106` (91.5%) → **`106/106` (100.0%)** | `90.6%` → **`100.0%`** (+9.4 pp) | `657.3s → 368.2s` (**-44.0%**) | `1193.9k → 198.6k` (**-83.4%**) | `32,846 → 19,687` (**-40.1%**) | `28.7 → 4.5` (**-84.4%**) | `deepseek-v4.1-flash-1214` | [HTML](deepseek-v4.1-flash-1214/index.html) · [MD](deepseek-v4.1-flash-1214/GALLERY.md) |

## Official 6-Category VLM Rubric Breakdown (106 Tasks)

| Model (Protocol) | Assembly Readiness | Joint Design | Tolerance | Functional Adaptation | Usage Stability | Manufacturability |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **`deepseek-v4.1-flash-1214`** (1st Attempt) | `59.4%` → **`93.4%`** | `59.4%` → **`93.4%`** | `59.4%` → **`93.4%`** | `59.4%` → **`93.4%`** | `58.5%` → **`93.4%`** | `59.4%` → **`93.4%`** |
| **`deepseek-v4.1-flash-1214`** (Up to 3 Attempts) | `90.6%` → **`100.0%`** | `90.6%` → **`100.0%`** | `90.6%` → **`100.0%`** | `90.6%` → **`100.0%`** | `90.6%` → **`100.0%`** | `90.6%` → **`100.0%`** |

## Per-Model 5-Slice Official MUSE & Efficiency Breakdown

### `deepseek-v4.1-flash-1214` — 5-Slice Official MUSE & Efficiency Breakdown

| Slice | Stage 2 OCCT (`≤3-Try`, Base → Skill) | Official Final Score (`1-Try`, Base → Skill) | Official Final Score (`≤3-Try`, Base → Skill) | Avg Attempts | Wall Time (Base → Skill) | Input Tokens (Base → Skill) | Output Tokens (Base → Skill) | Shell Cmds (Base → Skill) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **All Tasks (106)** | `97/106` → **`106/106`** | `59.3%` → **`93.4%`** (+34.1 pp) | `90.6%` → **`100.0%`** (+9.4 pp) | `1.74 → 1.10` | `657.3s → 368.2s` (**-44.0%**) | `1193.9k → 198.6k` (**-83.4%**) | `32,846 → 19,687` (**-40.1%**) | `28.67 → 4.47` (**-84.4%**) |
| **Assemblies (69)** | `65/69` → **`69/69`** | `55.1%` → **`91.3%`** (+36.2 pp) | `94.2%` → **`100.0%`** (+5.8 pp) | `1.78 → 1.14` | `681.9s → 410.3s` (**-39.8%**) | `1302.9k → 204.8k` (**-84.3%**) | `34,625 → 22,871` (**-33.9%**) | `31.25 → 4.54` (**-85.5%**) |
| **Single Parts (37)** | `32/37` → **`37/37`** | `67.1%` → **`97.3%`** (+30.2 pp) | `83.8%` → **`100.0%`** (+16.2 pp) | `1.65 → 1.03` | `611.3s → 289.7s` (**-52.6%**) | `990.6k → 187.1k` (**-81.1%**) | `29,528 → 13,749` (**-53.4%**) | `23.86 → 4.35` (**-81.8%**) |
| **Hard Assemblies ≥10p (21)** | `19/21` → **`21/21`** | `61.9%` → **`85.7%`** (+23.8 pp) | `90.5%` → **`100.0%`** (+9.5 pp) | `1.67 → 1.24` | `672.1s → 556.1s` (**-17.3%**) | `1180.0k → 239.9k` (**-79.7%**) | `34,416 → 29,777` (**-13.5%**) | `28.19 → 5.10` (**-81.9%**) |
| **Holdout Split (96)** | `88/96` → **`96/96`** | `59.2%` → **`93.8%`** (+34.5 pp) | `90.6%` → **`100.0%`** (+9.4 pp) | `1.74 → 1.10` | `656.4s → 357.6s` (**-45.5%**) | `1174.1k → 186.0k` (**-84.2%**) | `32,746 → 18,748` (**-42.7%**) | `28.29 → 4.31` (**-84.8%**) |

- **Visual Galleries (`deepseek-v4.1-flash-1214`)**: [Interactive HTML Gallery](deepseek-v4.1-flash-1214/index.html) · [Full 106-Task Markdown Index](deepseek-v4.1-flash-1214/GALLERY.md)

## 17-Task Representative Visual Showcase (`deepseek-v4.1-flash-1214`)

Each `1800 × 620` card compares **Official MUSE Reference | Baseline | With-Skill**. Browse all 106 tasks per model in [`docs/index.html`](../../index.html).

### 1. Double-Back Dining Chair (`chair_3_double_back`, 28 parts, Official Rubric `6/6 → 6/6`)

![Double-Back Dining Chair](deepseek-v4.1-flash-1214/comparisons/compare_chair_3_double_back.png)

### 2. Multi-Tier Plant Shelf (`plant_shelf`, 36 parts, Official Rubric `6/6 → 6/6`)

![Multi-Tier Plant Shelf](deepseek-v4.1-flash-1214/comparisons/compare_plant_shelf.png)

### 3. Octagonal Splayed Stool (`stool_octagon`, 11 parts, Official Rubric `6/6 → 6/6`)

![Octagonal Splayed Stool](deepseek-v4.1-flash-1214/comparisons/compare_stool_octagon.png)

### 4. Slotted Ergonomic Laptop Stand (`laptop_stand_2`, 5 parts, Official Rubric `6/6 → 6/6`)

![Slotted Ergonomic Laptop Stand](deepseek-v4.1-flash-1214/comparisons/compare_laptop_stand_2.png)

### 5. Twisted Wave Organic Vase (`vase_wave_twist`, 1 part, Official Rubric `6/6 → 6/6`)

![Twisted Wave Organic Vase](deepseek-v4.1-flash-1214/comparisons/compare_vase_wave_twist.png)

### 6. Tall Multi-Tier Bookshelf (`bookshelf`, 44 parts, Official Rubric `6/6 → 6/6`)

![Tall Multi-Tier Bookshelf](deepseek-v4.1-flash-1214/comparisons/compare_bookshelf.png)

### 7. Three-Tier Slatted Shoe Rack (`shoe_rack`, 38 parts, Official Rubric `6/6 → 6/6`)

![Three-Tier Slatted Shoe Rack](deepseek-v4.1-flash-1214/comparisons/compare_shoe_rack.png)

### 8. Heavy-Duty Timber Workbench (`workbench`, 39 parts, Official Rubric `6/6 → 6/6`)

![Heavy-Duty Timber Workbench](deepseek-v4.1-flash-1214/comparisons/compare_workbench.png)

### 9. Ladder-Back Dining Chair (`chair_ladder`, 8 parts, Official Rubric `6/6 → 6/6`)

![Ladder-Back Dining Chair](deepseek-v4.1-flash-1214/comparisons/compare_chair_ladder.png)

### 10. Curved Z-Cantilever Rocking Chair (`chair_2_rocker`, 2 parts, Official Rubric `6/6 → 6/6`)

![Curved Z-Cantilever Rocking Chair](deepseek-v4.1-flash-1214/comparisons/compare_chair_2_rocker.png)

### 11. Hexagonal Tall Bar Stool (`stool_hex_bar`, 13 parts, Official Rubric `6/6 → 6/6`)

![Hexagonal Tall Bar Stool](deepseek-v4.1-flash-1214/comparisons/compare_stool_hex_bar.png)

### 12. Round Tripod Stool (`stool_round_tripod`, 7 parts, Official Rubric `6/6 → 6/6`)

![Round Tripod Stool](deepseek-v4.1-flash-1214/comparisons/compare_stool_round_tripod.png)

### 13. Compact Sloped Laptop Stand (`laptop_stand_1`, 3 parts, Official Rubric `0/6 → 6/6`)

![Compact Sloped Laptop Stand](deepseek-v4.1-flash-1214/comparisons/compare_laptop_stand_1.png)

### 14. Tall Frame Coat Rack with Bottom Shelf (`coat_rack`, 23 parts, Official Rubric `0/6 → 6/6`)

![Tall Frame Coat Rack with Bottom Shelf](deepseek-v4.1-flash-1214/comparisons/compare_coat_rack.png)

### 15. CNC Dining Trestle Table (`cnc_table_dining_trestle`, 4 parts, Official Rubric `6/6 → 6/6`)

![CNC Dining Trestle Table](deepseek-v4.1-flash-1214/comparisons/compare_cnc_table_dining_trestle.png)

### 16. Asymmetric Multi-Bay CNC TV Stand (`cnc_tv_stand_asym_media`, 9 parts, Official Rubric `6/6 → 6/6`)

![Asymmetric Multi-Bay CNC TV Stand](deepseek-v4.1-flash-1214/comparisons/compare_cnc_tv_stand_asym_media.png)

### 17. Over-the-Door Hook Rack (`over_the_door_hook`, 21 parts, Official Rubric `0/6 → 6/6`)

![Over-the-Door Hook Rack](deepseek-v4.1-flash-1214/comparisons/compare_over_the_door_hook.png)
