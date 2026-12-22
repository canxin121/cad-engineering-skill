# MUSE 106-Task Benchmark — Official 3-Stage & Efficiency Report

[← Back to Main README](../../../README.md) · [Open Interactive Visual Hub (`docs/index.html`)](../../index.html)

Evaluated across **all 106 official [MUSE](https://dong7313.github.io/muse-benchmark/) CadQuery tasks** using the upstream **3-stage funnel** (Stage 1 Sandbox Execution → Stage 2 OCCT Watertight / Manifold / `<= 1%` Interpenetration-Free Gate → Stage 3 Blind 6-Category `0/1` VLM Rubric Judge with Stage 1/2 zero-gating), paired with end-to-end execution efficiency metrics (`Wall Time`, `Input Tokens`, `Output Tokens`, `Shell Cmds`).

## Official MUSE 3-Stage Funnel & Efficiency Summary (106 Tasks)

| Model | Stage 1 Sandbox (Base → Skill) | Stage 2 OCCT Valid (Base → Skill) | Stage 3 Raw (Base → Skill) | Official Final Score (Base → Skill) | Wall Time (Base → Skill) | Input Tokens (Base → Skill) | Output Tokens (Base → Skill) | Shell Cmds (Base → Skill) | VLM Judge | Gallery |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **`gpt-6-luna`** | `105/106 → 106/106` | `89/106` (84.0%) → **`106/106` (100.0%)** | `94.3%` → **`97.8%`** | `80.8%` → **`97.8%`** (+17.0 pp) | `197.6s → 86.2s` (**-56.4%**) | `172.9k → 64.0k` (**-63.0%**) | `4,970 → 3,614` (**-27.3%**) | `4.0 → 2.8` (**-28.6%**) | `gpt-6-luna` | [HTML](gpt-6-luna/index.html) · [MD](gpt-6-luna/GALLERY.md) |
| **`deepseek-v4.1-flash-1214`** | `91/106 → 104/106` | `85/106` (80.2%) → **`104/106` (98.1%)** | `82.2%` → **`96.4%`** | `77.7%` → **`96.4%`** (+18.7 pp) | `340.4s → 141.8s` (**-58.3%**) | `440.8k → 113.6k` (**-74.2%**) | `43,648 → 25,515` (**-41.5%**) | `10.7 → 3.4` (**-67.8%**) | `gpt-6-luna` | [HTML](deepseek-v4.1-flash-1214/index.html) · [MD](deepseek-v4.1-flash-1214/GALLERY.md) |

## Official 6-Category VLM Rubric Breakdown (106 Tasks)

| Model | Assembly Readiness | Joint Design | Tolerance | Functional Adaptation | Usage Stability | Manufacturability |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **`gpt-6-luna`** | `81.1%` → **`100.0%`** | `79.2%` → **`95.3%`** | `79.2%` → **`98.1%`** | `81.1%` → **`98.1%`** | `83.0%` → **`98.1%`** | `81.1%` → **`97.2%`** |
| **`deepseek-v4.1-flash-1214`** | `78.3%` → **`96.2%`** | `74.5%` → **`97.2%`** | `77.4%` → **`97.2%`** | `79.2%` → **`95.3%`** | `78.3%` → **`96.2%`** | `78.3%` → **`96.2%`** |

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

### `deepseek-v4.1-flash-1214` — 5-Slice Official MUSE & Efficiency Breakdown

| Slice | Stage 2 OCCT (Base → Skill) | Official Final Score (Base → Skill) | Wall Time (Base → Skill) | Input Tokens (Base → Skill) | Output Tokens (Base → Skill) | Shell Cmds (Base → Skill) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **All Tasks (106)** | `85/106` → **`104/106`** | `77.7%` → **`96.4%`** (+18.7 pp) | `340.4s → 141.8s` (**-58.3%**) | `440.8k → 113.6k` (**-74.2%**) | `43,648 → 25,515` (**-41.5%**) | `10.68 → 3.43` (**-67.8%**) |
| **Assemblies (69)** | `56/69` → **`67/69`** | `77.3%` → **`95.7%`** (+18.4 pp) | `350.0s → 155.9s` (**-55.5%**) | `418.9k → 118.5k` (**-71.7%**) | `49,981 → 29,549` (**-40.9%**) | `9.30 → 3.17` (**-65.9%**) |
| **Single Parts (37)** | `29/37` → **`37/37`** | `78.4%` → **`97.7%`** (+19.4 pp) | `322.5s → 115.6s` (**-64.1%**) | `481.6k → 104.3k` (**-78.3%**) | `31,837 → 17,993` (**-43.5%**) | `13.24 → 3.92` (**-70.4%**) |
| **Hard Assemblies ≥10p (21)** | `13/21` → **`20/21`** | `61.1%` → **`92.1%`** (+31.0 pp) | `452.1s → 204.2s` (**-54.8%**) | `511.5k → 107.4k` (**-79.0%**) | `60,982 → 35,243` (**-42.2%**) | `9.00 → 3.05` (**-66.1%**) |
| **Holdout Split (96)** | `77/96` → **`94/96`** | `78.5%` → **`96.2%`** (+17.7 pp) | `337.8s → 137.6s` (**-59.3%**) | `439.8k → 109.1k` (**-75.2%**) | `42,396 → 24,046` (**-43.3%**) | `10.82 → 3.39` (**-68.7%**) |

- **Visual Galleries (`deepseek-v4.1-flash-1214`)**: [Interactive HTML Gallery](deepseek-v4.1-flash-1214/index.html) · [Full 106-Task Markdown Index](deepseek-v4.1-flash-1214/GALLERY.md)

## 17-Task Representative Visual Showcase (`gpt-6-luna`)

Each `1800 × 620` card compares **Official MUSE Reference | Baseline | With-Skill**. Browse all 106 tasks per model in [`docs/index.html`](../../index.html).

### 1. Tall Multi-Tier Bookshelf (`bookshelf`, 44 parts, Official Rubric `6/6 → 6/6`)

![Tall Multi-Tier Bookshelf](gpt-6-luna/comparisons/compare_bookshelf.png)

### 2. Heavy-Duty Timber Workbench (`workbench`, 39 parts, Official Rubric `0/6 → 6/6`)

![Heavy-Duty Timber Workbench](gpt-6-luna/comparisons/compare_workbench.png)

### 3. Three-Tier Slatted Shoe Rack (`shoe_rack`, 38 parts, Official Rubric `6/6 → 6/6`)

![Three-Tier Slatted Shoe Rack](gpt-6-luna/comparisons/compare_shoe_rack.png)

### 4. Multi-Tier Slatted Plant Shelf (`plant_shelf`, 36 parts, Official Rubric `0/6 → 6/6`)

![Multi-Tier Slatted Plant Shelf](gpt-6-luna/comparisons/compare_plant_shelf.png)

### 5. Tall Frame Coat Rack with Bottom Shelf (`coat_rack`, 23 parts, Official Rubric `6/6 → 6/6`)

![Tall Frame Coat Rack with Bottom Shelf](gpt-6-luna/comparisons/compare_coat_rack.png)

### 6. Hexagonal Tall Bar Stool (`stool_hex_bar`, 13 parts, Official Rubric `6/6 → 6/6`)

![Hexagonal Tall Bar Stool](gpt-6-luna/comparisons/compare_stool_hex_bar.png)

### 7. Square Timber Bar Stool (`stool_bar_square`, 13 parts, Official Rubric `0/6 → 6/6`)

![Square Timber Bar Stool](gpt-6-luna/comparisons/compare_stool_bar_square.png)

### 8. Tapered-Leg Timber Stool (`stool_tapered_legs`, 11 parts, Official Rubric `0/6 → 6/6`)

![Tapered-Leg Timber Stool](gpt-6-luna/comparisons/compare_stool_tapered_legs.png)

### 9. Round Tripod Bar Stool (`stool_tripod_bar`, 10 parts, Official Rubric `0/6 → 6/6`)

![Round Tripod Bar Stool](gpt-6-luna/comparisons/compare_stool_tripod_bar.png)

### 10. Asymmetric Multi-Bay CNC TV Stand (`cnc_tv_stand_asym_media`, 9 parts, Official Rubric `6/6 → 6/6`)

![Asymmetric Multi-Bay CNC TV Stand](gpt-6-luna/comparisons/compare_cnc_tv_stand_asym_media.png)

### 11. Ladder-Back Dining Chair (`chair_ladder`, 8 parts, Official Rubric `6/6 → 6/6`)

![Ladder-Back Dining Chair](gpt-6-luna/comparisons/compare_chair_ladder.png)

### 12. Four-Legged Timber Dining Chair (`chair`, 6 parts, Official Rubric `0/6 → 6/6`)

![Four-Legged Timber Dining Chair](gpt-6-luna/comparisons/compare_chair.png)

### 13. CNC Study Desk with Lower Shelf (`cnc_table_study_shelf`, 5 parts, Official Rubric `0/6 → 5/6`)

![CNC Study Desk with Lower Shelf](gpt-6-luna/comparisons/compare_cnc_table_study_shelf.png)

### 14. CNC Dining Trestle Table (`cnc_table_dining_trestle`, 4 parts, Official Rubric `6/6 → 6/6`)

![CNC Dining Trestle Table](gpt-6-luna/comparisons/compare_cnc_table_dining_trestle.png)

### 15. ABS Snap-Handle Comb (`comb_snap_handle_abs`, 2 parts, Official Rubric `4/6 → 6/6`)

![ABS Snap-Handle Comb](gpt-6-luna/comparisons/compare_comb_snap_handle_abs.png)

### 16. Hexagonal Pegboard Display Stand (`pegboard_hex_stand`, 2 parts, Official Rubric `6/6 → 6/6`)

![Hexagonal Pegboard Display Stand](gpt-6-luna/comparisons/compare_pegboard_hex_stand.png)

### 17. 3D-Printed Fluted Square Pen Holder (`pen_holder_print_fluted_square`, 1 part, Official Rubric `6/6 → 6/6`)

![3D-Printed Fluted Square Pen Holder](gpt-6-luna/comparisons/compare_pen_holder_print_fluted_square.png)
