# MUSE 106-Task Benchmark — Official 3-Stage & Efficiency Report

[← Back to Main README](../../../README.md) · [Open Interactive Visual Hub (`docs/index.html`)](../../index.html)

Evaluated across **all 106 official [MUSE](https://dong7313.github.io/muse-benchmark/) CadQuery tasks** using the upstream **3-stage funnel** (Stage 1 Sandbox Execution → Stage 2 OCCT Watertight / Manifold / `<= 1%` Interpenetration-Free Gate → Stage 3 Blind 6-Category `0/1` VLM Rubric Judge with Stage 1/2 zero-gating), paired with end-to-end execution efficiency metrics (`Wall Time`, `Input Tokens`, `Output Tokens`, `Shell Cmds`).

## Official MUSE 3-Stage Funnel & Efficiency Summary (106 Tasks)

| Model | Stage 1 Sandbox (Base → Skill) | Stage 2 OCCT Valid (Base → Skill) | Stage 3 Raw (Base → Skill) | Official Final Score (Base → Skill) | Wall Time (Base → Skill) | Input Tokens (Base → Skill) | Output Tokens (Base → Skill) | Shell Cmds (Base → Skill) | VLM Judge | Gallery |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **`gpt-6-luna`** | `105/106 → 105/106` | `89/106` (84.0%) → **`105/106` (99.1%)** | `94.3%` → `93.2%` | `80.8%` → **`93.2%`** (+12.4 pp) | `197.6s → 280.1s` (**+41.7%**) | `172.9k → 358.8k` (**+107.5%**) | `4,970 → 5,307` (**+6.8%**) | `4.0 → 5.6` (**+39.7%**) | `gpt-6-luna` | [HTML](gpt-6-luna/index.html) · [MD](gpt-6-luna/GALLERY.md) |

## Official 6-Category VLM Rubric Breakdown (106 Tasks)

| Model | Assembly Readiness | Joint Design | Tolerance | Functional Adaptation | Usage Stability | Manufacturability |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **`gpt-6-luna`** | `81.1%` → **`95.3%`** | `79.2%` → **`91.5%`** | `79.2%` → **`92.5%`** | `81.1%` → **`91.5%`** | `83.0%` → **`96.2%`** | `81.1%` → **`92.5%`** |

## Per-Model 5-Slice Official MUSE & Efficiency Breakdown

### `gpt-6-luna` — 5-Slice Official MUSE & Efficiency Breakdown

| Slice | Stage 2 OCCT (Base → Skill) | Official Final Score (Base → Skill) | Wall Time (Base → Skill) | Input Tokens (Base → Skill) | Output Tokens (Base → Skill) | Shell Cmds (Base → Skill) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **All Tasks (106)** | `89/106` → **`105/106`** | `80.8%` → **`93.2%`** (+12.4 pp) | `197.6s → 280.1s` (**+41.7%**) | `172.9k → 358.8k` (**+107.5%**) | `4,970 → 5,307` (**+6.8%**) | `3.99 → 5.58` (**+39.7%**) |
| **Assemblies (69)** | `53/69` → **`68/69`** | `73.2%` → **`92.3%`** (+19.1 pp) | `216.0s → 318.9s` (**+47.6%**) | `184.0k → 397.8k` (**+116.2%**) | `5,569 → 6,001` (**+7.7%**) | `3.97 → 5.83` (**+46.7%**) |
| **Single Parts (37)** | `36/37` → **`37/37`** | `95.0%` → **`95.0%`** (-0.0 pp) | `163.4s → 207.7s` (**+27.1%**) | `152.3k → 286.3k` (**+88.0%**) | `3,853 → 4,014` (**+4.2%**) | `4.03 → 5.11` (**+26.8%**) |
| **Hard Assemblies ≥10p (21)** | `11/21` → **`21/21`** | `52.4%` → **`96.8%`** (+44.4 pp) | `253.6s → 447.5s` (**+76.5%**) | `215.8k → 564.7k` (**+161.7%**) | `6,581 → 8,028` (**+22.0%**) | `4.33 → 7.67` (**+76.9%**) |
| **Holdout Split (96)** | `81/96` → **`95/96`** | `81.2%` → **`94.4%`** (+13.2 pp) | `193.5s → 267.5s` (**+38.3%**) | `168.5k → 345.6k` (**+105.1%**) | `4,778 → 5,153` (**+7.8%**) | `3.88 → 5.32` (**+37.4%**) |

- **Visual Galleries (`gpt-6-luna`)**: [Interactive HTML Gallery](gpt-6-luna/index.html) · [Full 106-Task Markdown Index](gpt-6-luna/GALLERY.md)

## 17-Task Representative Visual Showcase (`gpt-6-luna`)

Each `1800 × 620` card compares **Official MUSE Reference | Baseline | With-Skill**. Browse all 106 tasks per model in [`docs/index.html`](../../index.html).

### 1. Double-Back Dining Chair (`chair_3_double_back`, 28 parts, Official Rubric `6/6 → 6/6`)

![Double-Back Dining Chair](gpt-6-luna/comparisons/compare_chair_3_double_back.png)

### 2. Multi-Tier Plant Shelf (`plant_shelf`, 36 parts, Official Rubric `0/6 → 6/6`)

![Multi-Tier Plant Shelf](gpt-6-luna/comparisons/compare_plant_shelf.png)

### 3. Octagonal Splayed Stool (`stool_octagon`, 11 parts, Official Rubric `6/6 → 6/6`)

![Octagonal Splayed Stool](gpt-6-luna/comparisons/compare_stool_octagon.png)

### 4. Slotted Ergonomic Laptop Stand (`laptop_stand_2`, 5 parts, Official Rubric `6/6 → 6/6`)

![Slotted Ergonomic Laptop Stand](gpt-6-luna/comparisons/compare_laptop_stand_2.png)

### 5. Twisted Wave Organic Vase (`vase_wave_twist`, 1 part, Official Rubric `6/6 → 6/6`)

![Twisted Wave Organic Vase](gpt-6-luna/comparisons/compare_vase_wave_twist.png)

### 6. Tall Multi-Tier Bookshelf (`bookshelf`, 44 parts, Official Rubric `6/6 → 6/6`)

![Tall Multi-Tier Bookshelf](gpt-6-luna/comparisons/compare_bookshelf.png)

### 7. Three-Tier Slatted Shoe Rack (`shoe_rack`, 38 parts, Official Rubric `6/6 → 6/6`)

![Three-Tier Slatted Shoe Rack](gpt-6-luna/comparisons/compare_shoe_rack.png)

### 8. Heavy-Duty Timber Workbench (`workbench`, 39 parts, Official Rubric `0/6 → 6/6`)

![Heavy-Duty Timber Workbench](gpt-6-luna/comparisons/compare_workbench.png)

### 9. Ladder-Back Dining Chair (`chair_ladder`, 8 parts, Official Rubric `6/6 → 6/6`)

![Ladder-Back Dining Chair](gpt-6-luna/comparisons/compare_chair_ladder.png)

### 10. Curved Z-Cantilever Rocking Chair (`chair_2_rocker`, 2 parts, Official Rubric `6/6 → 1/6`)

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
