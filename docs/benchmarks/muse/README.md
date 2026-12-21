# MUSE 106-Task Benchmark — Official 3-Stage & Efficiency Report

[← Back to Main README](../../../README.md) · [Open Interactive Visual Hub (`docs/index.html`)](../../index.html)

Evaluated across **all 106 official [MUSE](https://dong7313.github.io/muse-benchmark/) CadQuery tasks** using the upstream **3-stage funnel** (Stage 1 Sandbox Execution → Stage 2 OCCT Watertight / Manifold / `<= 1%` Interpenetration-Free Gate → Stage 3 Blind 6-Category `0/1` VLM Rubric Judge with Stage 1/2 zero-gating), paired with end-to-end execution efficiency metrics (`Wall Time`, `Input Tokens`, `Output Tokens`, `Shell Cmds`).

## Official MUSE 3-Stage Funnel & Efficiency Summary (106 Tasks)

| Model | Protocol | Stage 1 Sandbox (Base → Skill) | Stage 2 OCCT Valid (Base → Skill) | Official Final Score (Base → Skill) | Wall Time (Base → Skill) | Input Tokens (Base → Skill) | Output Tokens (Base → Skill) | Shell Cmds (Base → Skill) | VLM Judge | Gallery |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **`gpt-6-luna`** | 1st Attempt | `105/106 → 105/106` | `89/106` (84.0%) → **`105/106` (99.1%)** | `80.8%` → **`93.2%`** (+12.4 pp) | `297.4s → 292.0s` (**-1.8%**) | `261.0k → 378.4k` (**+45.0%**) | `7,604 → 5,529` (**-27.3%**) | `5.8 → 5.8` (**-0.5%**) | `gpt-6-luna` | [HTML](gpt-6-luna/index.html) · [MD](gpt-6-luna/GALLERY.md) |
| **`gpt-6-luna`** | Up to 3 Attempts | `106/106 → 106/106` | `101/106` (95.3%) → **`106/106` (100.0%)** | `92.5%` → **`95.0%`** (+2.5 pp) | `297.4s → 292.0s` (**-1.8%**) | `261.0k → 378.4k` (**+45.0%**) | `7,604 → 5,529` (**-27.3%**) | `5.8 → 5.8` (**-0.5%**) | `gpt-6-luna` | [HTML](gpt-6-luna/index.html) · [MD](gpt-6-luna/GALLERY.md) |

## Official 6-Category VLM Rubric Breakdown (106 Tasks)

| Model (Protocol) | Assembly Readiness | Joint Design | Tolerance | Functional Adaptation | Usage Stability | Manufacturability |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **`gpt-6-luna`** (1st Attempt) | `81.1%` → **`95.3%`** | `79.2%` → **`91.5%`** | `79.2%` → **`92.5%`** | `81.1%` → **`91.5%`** | `83.0%` → **`96.2%`** | `81.1%` → **`92.5%`** |
| **`gpt-6-luna`** (Up to 3 Attempts) | `93.4%` → **`97.2%`** | `89.6%` → **`93.4%`** | `90.6%` → **`94.3%`** | `93.4%` → **`92.5%`** | `94.3%` → **`98.1%`** | `93.4%` → **`94.3%`** |

## Per-Model 5-Slice Official MUSE & Efficiency Breakdown

### `gpt-6-luna` — 5-Slice Official MUSE & Efficiency Breakdown

| Slice | Stage 2 OCCT (`≤3-Try`, Base → Skill) | Official Final Score (`1-Try`, Base → Skill) | Official Final Score (`≤3-Try`, Base → Skill) | Avg Attempts | Wall Time (Base → Skill) | Input Tokens (Base → Skill) | Output Tokens (Base → Skill) | Shell Cmds (Base → Skill) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **All Tasks (106)** | `101/106` → **`106/106`** | `80.8%` → **`93.2%`** (+12.4 pp) | `92.5%` → **`95.0%`** (+2.5 pp) | `1.44 → 1.03` | `297.4s → 292.0s` (**-1.8%**) | `261.0k → 378.4k` (**+45.0%**) | `7,604 → 5,529` (**-27.3%**) | `5.83 → 5.80` (**-0.5%**) |
| **Assemblies (69)** | `64/69` → **`69/69`** | `73.2%` → **`92.3%`** (+19.1 pp) | `89.6%` → **`94.9%`** (+5.3 pp) | `1.61 → 1.04` | `352.3s → 337.2s` (**-4.3%**) | `305.0k → 427.8k` (**+40.3%**) | `9,282 → 6,342` (**-31.7%**) | `6.42 → 6.17` (**-3.9%**) |
| **Single Parts (37)** | `37/37` → **`37/37`** | `95.0%` → **`95.0%`** (-0.0 pp) | `97.7%` → **`95.0%`** (-2.7 pp) | `1.14 → 1.00` | `195.2s → 207.7s` (**+6.4%**) | `178.8k → 286.3k` (**+60.1%**) | `4,475 → 4,014` (**-10.3%**) | `4.73 → 5.11` (**+8.0%**) |
| **Hard Assemblies ≥10p (21)** | `16/21` → **`21/21`** | `52.4%` → **`96.8%`** (+44.4 pp) | `74.6%` → **`96.8%`** (+22.2 pp) | `2.19 → 1.05` | `554.4s → 481.8s` (**-13.1%**) | `491.7k → 625.9k` (**+27.3%**) | `14,489 → 8,586` (**-40.7%**) | `9.57 → 8.29` (**-13.4%**) |
| **Holdout Split (96)** | `93/96` → **`96/96`** | `81.2%` → **`94.4%`** (+13.2 pp) | `94.3%` → **`95.5%`** (+1.2 pp) | `1.38 → 1.02` | `277.2s → 278.0s` (**+0.3%**) | `242.3k → 362.9k` (**+49.8%**) | `6,970 → 5,318` (**-23.7%**) | `5.41 → 5.51` (**+1.8%**) |

- **Visual Galleries (`gpt-6-luna`)**: [Interactive HTML Gallery](gpt-6-luna/index.html) · [Full 106-Task Markdown Index](gpt-6-luna/GALLERY.md)

## 17-Task Representative Visual Showcase (`gpt-6-luna`)

Each `1800 × 620` card compares **Official MUSE Reference | Baseline | With-Skill**. Browse all 106 tasks per model in [`docs/index.html`](../../index.html).

### 1. Double-Back Dining Chair (`chair_3_double_back`, 28 parts, Official Rubric `0/6 → 6/6`)

![Double-Back Dining Chair](gpt-6-luna/comparisons/compare_chair_3_double_back.png)

### 2. Multi-Tier Plant Shelf (`plant_shelf`, 36 parts, Official Rubric `6/6 → 6/6`)

![Multi-Tier Plant Shelf](gpt-6-luna/comparisons/compare_plant_shelf.png)

### 3. Octagonal Splayed Stool (`stool_octagon`, 11 parts, Official Rubric `6/6 → 6/6`)

![Octagonal Splayed Stool](gpt-6-luna/comparisons/compare_stool_octagon.png)

### 4. Slotted Ergonomic Laptop Stand (`laptop_stand_2`, 5 parts, Official Rubric `6/6 → 6/6`)

![Slotted Ergonomic Laptop Stand](gpt-6-luna/comparisons/compare_laptop_stand_2.png)

### 5. Twisted Wave Organic Vase (`vase_wave_twist`, 1 part, Official Rubric `6/6 → 6/6`)

![Twisted Wave Organic Vase](gpt-6-luna/comparisons/compare_vase_wave_twist.png)

### 6. Tall Multi-Tier Bookshelf (`bookshelf`, 44 parts, Official Rubric `6/6 → 6/6`)

![Tall Multi-Tier Bookshelf](gpt-6-luna/comparisons/compare_bookshelf.png)

### 7. Three-Tier Slatted Shoe Rack (`shoe_rack`, 38 parts, Official Rubric `5/6 → 6/6`)

![Three-Tier Slatted Shoe Rack](gpt-6-luna/comparisons/compare_shoe_rack.png)

### 8. Heavy-Duty Timber Workbench (`workbench`, 39 parts, Official Rubric `0/6 → 6/6`)

![Heavy-Duty Timber Workbench](gpt-6-luna/comparisons/compare_workbench.png)

### 9. Ladder-Back Dining Chair (`chair_ladder`, 8 parts, Official Rubric `6/6 → 6/6`)

![Ladder-Back Dining Chair](gpt-6-luna/comparisons/compare_chair_ladder.png)

### 10. Curved Z-Cantilever Rocking Chair (`chair_2_rocker`, 2 parts, Official Rubric `5/6 → 6/6`)

![Curved Z-Cantilever Rocking Chair](gpt-6-luna/comparisons/compare_chair_2_rocker.png)

### 11. Hexagonal Tall Bar Stool (`stool_hex_bar`, 13 parts, Official Rubric `6/6 → 6/6`)

![Hexagonal Tall Bar Stool](gpt-6-luna/comparisons/compare_stool_hex_bar.png)

### 12. Round Tripod Stool (`stool_round_tripod`, 7 parts, Official Rubric `6/6 → 6/6`)

![Round Tripod Stool](gpt-6-luna/comparisons/compare_stool_round_tripod.png)

### 13. Compact Sloped Laptop Stand (`laptop_stand_1`, 3 parts, Official Rubric `2/6 → 3/6`)

![Compact Sloped Laptop Stand](gpt-6-luna/comparisons/compare_laptop_stand_1.png)

### 14. Tall Frame Coat Rack with Bottom Shelf (`coat_rack`, 23 parts, Official Rubric `6/6 → 6/6`)

![Tall Frame Coat Rack with Bottom Shelf](gpt-6-luna/comparisons/compare_coat_rack.png)

### 15. CNC Dining Trestle Table (`cnc_table_dining_trestle`, 4 parts, Official Rubric `6/6 → 6/6`)

![CNC Dining Trestle Table](gpt-6-luna/comparisons/compare_cnc_table_dining_trestle.png)

### 16. Asymmetric Multi-Bay CNC TV Stand (`cnc_tv_stand_asym_media`, 9 parts, Official Rubric `6/6 → 6/6`)

![Asymmetric Multi-Bay CNC TV Stand](gpt-6-luna/comparisons/compare_cnc_tv_stand_asym_media.png)

### 17. Over-the-Door Hook Rack (`over_the_door_hook`, 21 parts, Official Rubric `0/6 → 6/6`)

![Over-the-Door Hook Rack](gpt-6-luna/comparisons/compare_over_the_door_hook.png)
