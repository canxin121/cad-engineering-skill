# MUSE 106-Task Benchmark — Official 3-Stage & Efficiency Report

[← Back to Main README](../../../README.md) · [Open Interactive Visual Hub (`docs/index.html`)](../../index.html)

Evaluated across **all 106 official [MUSE](https://dong7313.github.io/muse-benchmark/) CadQuery tasks** using the upstream **3-stage funnel** (Stage 1 Sandbox Execution → Stage 2 OCCT Watertight / Manifold / `<= 1%` Interpenetration-Free Gate → Stage 3 Blind 6-Category `0/1` VLM Rubric Judge with Stage 1/2 zero-gating), paired with end-to-end execution efficiency metrics (`Wall Time`, `Input Tokens`, `Output Tokens`, `Shell Cmds`).

## Official MUSE 3-Stage Funnel & Efficiency Summary (106 Tasks)

| Model | Stage 1 Sandbox (Base → Skill) | Stage 2 OCCT Valid (Base → Skill) | Stage 3 Raw (Base → Skill) | Official Final Score (Base → Skill) | Wall Time (Base → Skill) | Input Tokens (Base → Skill) | Output Tokens (Base → Skill) | Shell Cmds (Base → Skill) | VLM Judge | Gallery |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **`gpt-6-luna`** | `105/106 → 106/106` | `89/106` (84.0%) → **`106/106` (100.0%)** | `94.3%` → **`97.8%`** | `80.8%` → **`97.8%`** (+17.0 pp) | `197.6s → 86.2s` (**-56.4%**) | `172.9k → 64.0k` (**-63.0%**) | `4,970 → 3,614` (**-27.3%**) | `4.0 → 2.8` (**-28.6%**) | `gpt-6-luna` | [HTML](gpt-6-luna/index.html) · [MD](gpt-6-luna/GALLERY.md) |

## Official 6-Category VLM Rubric Breakdown (106 Tasks)

| Model | Assembly Readiness | Joint Design | Tolerance | Functional Adaptation | Usage Stability | Manufacturability |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **`gpt-6-luna`** | `81.1%` → **`100.0%`** | `79.2%` → **`95.3%`** | `79.2%` → **`98.1%`** | `81.1%` → **`98.1%`** | `83.0%` → **`98.1%`** | `81.1%` → **`97.2%`** |

## Per-Model 5-Slice Official MUSE & Efficiency Breakdown

### `gpt-6-luna` — 5-Slice Official MUSE & Efficiency Breakdown

| Slice | Stage 2 OCCT (Base → Skill) | Official Final Score (Base → Skill) | Wall Time (Base → Skill) | Input Tokens (Base → Skill) | Output Tokens (Base → Skill) | Shell Cmds (Base → Skill) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **All Tasks (106)** | `89/106` → **`106/106`** | `80.8%` → **`97.8%`** (+17.0 pp) | `197.6s → 86.2s` (**-56.4%**) | `172.9k → 64.0k` (**-63.0%**) | `4,970 → 3,614` (**-27.3%**) | `3.99 → 2.85` (**-28.6%**) |
| **Assemblies (69)** | `53/69` → **`69/69`** | `73.2%` → **`98.6%`** (+25.4 pp) | `216.0s → 99.3s` (**-54.0%**) | `184.0k → 71.0k` (**-61.4%**) | `5,569 → 4,245` (**-23.8%**) | `3.97 → 3.07` (**-22.6%**) |
| **Single Parts (37)** | `36/37` → **`37/37`** | `95.0%` → **`96.4%`** (+1.4 pp) | `163.4s → 61.8s` (**-62.2%**) | `152.3k → 50.9k` (**-66.6%**) | `3,853 → 2,439` (**-36.7%**) | `4.03 → 2.43` (**-39.6%**) |
| **Hard Assemblies ≥10p (21)** | `11/21` → **`21/21`** | `52.4%` → **`100.0%`** (+47.6 pp) | `253.6s → 131.9s` (**-48.0%**) | `215.8k → 97.1k` (**-55.0%**) | `6,581 → 5,599` (**-14.9%**) | `4.33 → 4.10` (**-5.5%**) |
| **Holdout Split (96)** | `81/96` → **`96/96`** | `81.2%` → **`97.9%`** (+16.7 pp) | `193.5s → 83.5s` (**-56.9%**) | `168.5k → 61.5k` (**-63.5%**) | `4,778 → 3,494` (**-26.9%**) | `3.88 → 2.75` (**-29.0%**) |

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

### 10. Curved Z-Cantilever Rocking Chair (`chair_2_rocker`, 2 parts, Official Rubric `6/6 → 6/6`)

![Curved Z-Cantilever Rocking Chair](gpt-6-luna/comparisons/compare_chair_2_rocker.png)

### 11. Hexagonal Tall Bar Stool (`stool_hex_bar`, 13 parts, Official Rubric `6/6 → 6/6`)

![Hexagonal Tall Bar Stool](gpt-6-luna/comparisons/compare_stool_hex_bar.png)

### 12. Round Tripod Stool (`stool_round_tripod`, 7 parts, Official Rubric `6/6 → 6/6`)

![Round Tripod Stool](gpt-6-luna/comparisons/compare_stool_round_tripod.png)

### 13. Compact Sloped Laptop Stand (`laptop_stand_1`, 3 parts, Official Rubric `2/6 → 4/6`)

![Compact Sloped Laptop Stand](gpt-6-luna/comparisons/compare_laptop_stand_1.png)

### 14. Tall Frame Coat Rack with Bottom Shelf (`coat_rack`, 23 parts, Official Rubric `6/6 → 6/6`)

![Tall Frame Coat Rack with Bottom Shelf](gpt-6-luna/comparisons/compare_coat_rack.png)

### 15. CNC Dining Trestle Table (`cnc_table_dining_trestle`, 4 parts, Official Rubric `6/6 → 6/6`)

![CNC Dining Trestle Table](gpt-6-luna/comparisons/compare_cnc_table_dining_trestle.png)

### 16. Asymmetric Multi-Bay CNC TV Stand (`cnc_tv_stand_asym_media`, 9 parts, Official Rubric `6/6 → 6/6`)

![Asymmetric Multi-Bay CNC TV Stand](gpt-6-luna/comparisons/compare_cnc_tv_stand_asym_media.png)

### 17. Over-the-Door Hook Rack (`over_the_door_hook`, 21 parts, Official Rubric `0/6 → 6/6`)

![Over-the-Door Hook Rack](gpt-6-luna/comparisons/compare_over_the_door_hook.png)
