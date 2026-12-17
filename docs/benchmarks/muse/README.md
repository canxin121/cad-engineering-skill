# MUSE 106-Task Benchmark — Detailed Multi-Model Report

[← Back to Main README](../../../README.md) · [Open Interactive Multi-Model Hub (`docs/index.html`)](../../index.html)

Full evaluation across **all 106 official [MUSE](https://dong7313.github.io/muse-benchmark/) CadQuery tasks** (`codex` / `claude`, `high` reasoning effort, max 10 concurrent workers) under symmetric `fresh_pass@3_no_resume` protocol (up to 3 independent attempts from clean working directories, stopping on first pass).

## Deterministic Physics & Geometry Preflight Summary

| Model | Baseline Pass@3 (Pass@1) | With-Skill Pass@3 (Pass@1) | Paired Win / Loss | Avg Attempts | Avg Wall Time | Avg Input Tokens | 106-Task Visual Gallery |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **`gpt-6.2-sol`** | `85 / 106` (80.2%, p@1 `80`) | **`106 / 106` (100.0%, +19.8 pp, p@1 `102`)** | `+21 / -0` | `1.47 → 1.04` | `336.7s → 272.1s` | `1252.2k → 1152.4k` | [HTML](gpt-6.2-sol/index.html) · [MD](gpt-6.2-sol/GALLERY.md) |
| **`gpt-6-luna`** | `65 / 106` (61.3%, p@1 `44`) | **`106 / 106` (100.0%, +38.7 pp, p@1 `88`)** | `+41 / -0` | `2.06 → 1.19` | `307.8s → 242.4s` | `1193.7k → 883.9k` | [HTML](gpt-6-luna/index.html) · [MD](gpt-6-luna/GALLERY.md) |
| **`deepseek-v4.1-flash-1214`** | `93 / 106` (87.7%, p@1 `56`) | **`104 / 106` (98.1%, +10.4 pp, p@1 `94`)** | `+11 / -0` | `1.74 → 1.15` | `657.3s → 370.3s` | `1193.9k → 332.0k` | [HTML](deepseek-v4.1-flash-1214/index.html) · [MD](deepseek-v4.1-flash-1214/GALLERY.md) |

### `gpt-6.2-sol` — 5-Slice Breakdown

| Slice | Baseline Pass@3 (Pass@1) | With-Skill Pass@3 (Pass@1) | Avg Attempts (Base → Skill) | Wall Time (Base → Skill) | Input Tokens (Base → Skill) | Output Tokens (Base → Skill) | Shell Cmds (Base → Skill) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **All Tasks (106)** | `85 / 106` (80.2%, p@1 `80`) | **`106 / 106` (100.0%, +19.8 pp, p@1 `102`)** | `1.47 → 1.04` | `336.7s → 272.1s` (**-19.2%**) | `1252.2k → 1152.4k` (**-8.0%**) | `5,582 → 3,029` (**-45.7%**) | `5.90 → 6.08` (**+3.1%**) |
| **Assemblies (69)** | `50 / 69` (72.5%, p@1 `45`) | **`69 / 69` (100.0%, +27.5 pp, p@1 `65`)** | `1.67 → 1.06` | `410.2s → 279.7s` (**-31.8%**) | `1514.0k → 1142.9k` (**-24.5%**) | `6,784 → 3,257` (**-52.0%**) | `6.87 → 5.77` (**-16.0%**) |
| **Single Parts (37)** | `35 / 37` (94.6%, p@1 `35`) | **`37 / 37` (100.0%, +5.4 pp, p@1 `37`)** | `1.11 → 1.00` | `199.7s → 257.9s` (**+29.1%**) | `764.2k → 1170.0k` (**+53.1%**) | `3,342 → 2,604` (**-22.1%**) | `4.08 → 6.68` (**+63.7%**) |
| **Hard Assemblies ≥10p (21)** | `12 / 21` (57.1%, p@1 `10`) | **`21 / 21` (100.0%, +42.9 pp, p@1 `19`)** | `2.05 → 1.10` | `532.2s → 348.2s` (**-34.6%**) | `1690.9k → 1142.0k` (**-32.5%**) | `8,268 → 3,187` (**-61.5%**) | `7.71 → 6.19` (**-19.7%**) |
| **Holdout Split (96)** | `80 / 96` (83.3%, p@1 `75`) | **`96 / 96` (100.0%, +16.7 pp, p@1 `92`)** | `1.42 → 1.04` | `325.9s → 278.2s` (**-14.6%**) | `1185.1k → 1167.7k` (**-1.5%**) | `5,309 → 3,026` (**-43.0%**) | `5.55 → 6.21` (**+11.9%**) |

- **Paired Win/Loss (`gpt-6.2-sol`, 106 tasks)**: Both Pass `85` | **Skill-Only Win `21`** | Base-Only Win `0` | Both Fail `0`.
- **Visual Galleries (`gpt-6.2-sol`)**: [Interactive HTML Gallery](gpt-6.2-sol/index.html) · [Full 106-Task Markdown Index](gpt-6.2-sol/GALLERY.md)

### `gpt-6-luna` — 5-Slice Breakdown

| Slice | Baseline Pass@3 (Pass@1) | With-Skill Pass@3 (Pass@1) | Avg Attempts (Base → Skill) | Wall Time (Base → Skill) | Input Tokens (Base → Skill) | Output Tokens (Base → Skill) | Shell Cmds (Base → Skill) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **All Tasks (106)** | `65 / 106` (61.3%, p@1 `44`) | **`106 / 106` (100.0%, +38.7 pp, p@1 `88`)** | `2.06 → 1.19` | `307.8s → 242.4s` (**-21.2%**) | `1193.7k → 883.9k` (**-26.0%**) | `6,047 → 4,267` (**-29.4%**) | `8.85 → 6.78` (**-23.4%**) |
| **Assemblies (69)** | `32 / 69` (46.4%, p@1 `18`) | **`69 / 69` (100.0%, +53.6 pp, p@1 `52`)** | `2.36 → 1.28` | `352.9s → 290.0s` (**-17.8%**) | `1391.7k → 1026.1k` (**-26.3%**) | `7,857 → 5,439` (**-30.8%**) | `10.20 → 8.00` (**-21.6%**) |
| **Single Parts (37)** | `33 / 37` (89.2%, p@1 `26`) | **`37 / 37` (100.0%, +10.8 pp, p@1 `36`)** | `1.49 → 1.03` | `223.7s → 153.6s` (**-31.3%**) | `824.5k → 618.7k` (**-25.0%**) | `2,672 → 2,082` (**-22.1%**) | `6.32 → 4.51` (**-28.6%**) |
| **Hard Assemblies ≥10p (21)** | `3 / 21` (14.3%, p@1 `1`) | **`21 / 21` (100.0%, +85.7 pp, p@1 `13`)** | `2.86 → 1.48` | `445.5s → 384.6s` (**-13.7%**) | `1825.9k → 1280.5k` (**-29.9%**) | `10,546 → 6,721` (**-36.3%**) | `13.24 → 10.00` (**-24.5%**) |
| **Holdout Split (96)** | `62 / 96` (64.6%, p@1 `43`) | **`96 / 96` (100.0%, +35.4 pp, p@1 `81`)** | `1.98 → 1.18` | `292.6s → 231.0s` (**-21.1%**) | `1118.0k → 836.5k` (**-25.2%**) | `5,585 → 3,936` (**-29.5%**) | `8.33 → 6.44` (**-22.7%**) |

- **Paired Win/Loss (`gpt-6-luna`, 106 tasks)**: Both Pass `65` | **Skill-Only Win `41`** | Base-Only Win `0` | Both Fail `0`.
- **Visual Galleries (`gpt-6-luna`)**: [Interactive HTML Gallery](gpt-6-luna/index.html) · [Full 106-Task Markdown Index](gpt-6-luna/GALLERY.md)

### `deepseek-v4.1-flash-1214` — 5-Slice Breakdown

| Slice | Baseline Pass@3 (Pass@1) | With-Skill Pass@3 (Pass@1) | Avg Attempts (Base → Skill) | Wall Time (Base → Skill) | Input Tokens (Base → Skill) | Output Tokens (Base → Skill) | Shell Cmds (Base → Skill) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **All Tasks (106)** | `93 / 106` (87.7%, p@1 `56`) | **`104 / 106` (98.1%, +10.4 pp, p@1 `94`)** | `1.74 → 1.15` | `657.3s → 370.3s` (**-43.7%**) | `1193.9k → 332.0k` (**-72.2%**) | `32,846 → 21,617` (**-34.2%**) | `28.67 → 6.77` (**-76.4%**) |
| **Assemblies (69)** | `62 / 69` (89.9%, p@1 `33`) | **`68 / 69` (98.6%, +8.7 pp, p@1 `62`)** | `1.78 → 1.13` | `681.9s → 367.5s` (**-46.1%**) | `1302.9k → 280.3k` (**-78.5%**) | `34,625 → 22,815` (**-34.1%**) | `31.25 → 5.88` (**-81.2%**) |
| **Single Parts (37)** | `31 / 37` (83.8%, p@1 `23`) | **`36 / 37` (97.3%, +13.5 pp, p@1 `32`)** | `1.65 → 1.19` | `611.3s → 375.6s` (**-38.6%**) | `990.6k → 428.5k` (**-56.7%**) | `29,528 → 19,382` (**-34.4%**) | `23.86 → 8.43` (**-64.7%**) |
| **Hard Assemblies ≥10p (21)** | `16 / 21` (76.2%, p@1 `12`) | **`20 / 21` (95.2%, +19.0 pp, p@1 `16`)** | `1.67 → 1.33` | `672.1s → 554.1s` (**-17.6%**) | `1180.0k → 337.4k` (**-71.4%**) | `34,416 → 32,011` (**-7.0%**) | `28.19 → 6.67` (**-76.3%**) |
| **Holdout Split (96)** | `84 / 96` (87.5%, p@1 `51`) | **`94 / 96` (97.9%, +10.4 pp, p@1 `86`)** | `1.74 → 1.14` | `656.4s → 349.9s` (**-46.7%**) | `1174.1k → 329.1k` (**-72.0%**) | `32,746 → 21,121` (**-35.5%**) | `28.29 → 6.75` (**-76.1%**) |

- **Paired Win/Loss (`deepseek-v4.1-flash-1214`, 106 tasks)**: Both Pass `93` | **Skill-Only Win `11`** | Base-Only Win `0` | Both Fail `2`.
- **Visual Galleries (`deepseek-v4.1-flash-1214`)**: [Interactive HTML Gallery](deepseek-v4.1-flash-1214/index.html) · [Full 106-Task Markdown Index](deepseek-v4.1-flash-1214/GALLERY.md)

## Official MUSE 3-Stage Funnel & 6-Category VLM Rubric Evaluation

Evaluated through the full upstream [MUSE](https://github.com/dong7313/muse) 3-stage funnel across all **106 official cases** (Stage 1 sandbox execution → Stage 2 OCCT watertight / manifold / `<= 1%` interpenetration-free gate → Stage 3 blind 6-category `0/1` rubric scoring against per-case `evaluation_rubric.md` and ISO 4-view engineering drawings, max 10 concurrent workers):

| Model | Protocol | Stage 1 Sandbox (Base → Skill) | Stage 2 OCCT Valid & No-Overlap (Base → Skill) | Official Final Gated Rubric Score (Base → Skill) | VLM Judge |
| :--- | :--- | :---: | :---: | :---: | :---: |
| **`gpt-6.2-sol`** | Single-Sample (`sample_1`) | `101/106 → 105/106` | `101/106` (95.3%) → **`105/106` (99.1%)** | `74.5%` → **`75.2%` (+0.7 pp)** | `gpt-6-luna` |
| **`gpt-6.2-sol`** | Best-of-3 (`Pass@3`) | `106/106 → 106/106` | `106/106` (100.0%) → **`106/106` (100.0%)** | `78.6%` → **`75.3%` (-3.3 pp)** | `gpt-6-luna` |
| **`gpt-6-luna`** | Single-Sample (`sample_1`) | `103/106 → 106/106` | `77/106` (72.6%) → **`98/106` (92.5%)** | `53.9%` → **`65.7%` (+11.8 pp)** | `gpt-6-luna` |
| **`gpt-6-luna`** | Best-of-3 (`Pass@3`) | `105/106 → 106/106` | `90/106` (84.9%) → **`106/106` (100.0%)** | `63.4%` → **`71.4%` (+8.0 pp)** | `gpt-6-luna` |
| **`deepseek-v4.1-flash-1214`** | Single-Sample (`sample_1`) | `65/106 → 94/106` | `63/106` (59.4%) → **`94/106` (88.7%)** | `59.3%` → **`87.9%` (+28.6 pp)** | `deepseek-v4.1-flash-1214` |
| **`deepseek-v4.1-flash-1214`** | Best-of-3 (`Pass@3`) | `97/106 → 105/106` | `97/106` (91.5%) → **`104/106` (98.1%)** | `90.6%` → **`97.3%` (+6.7 pp)** | `deepseek-v4.1-flash-1214` |

| Model (Protocol) | Assembly Readiness | Joint Design | Tolerance | Functional Adaptation | Usage Stability | Manufacturability |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **`gpt-6.2-sol`** (Single-Sample (`sample_1`)) | `81.1%` → **`78.3%`** | `58.5%` → **`56.6%`** | `65.1%` → **`68.9%`** | `82.1%` → **`86.8%`** | `82.1%` → **`80.2%`** | `78.3%` → **`80.2%`** |
| **`gpt-6.2-sol`** (Best-of-3 (`Pass@3`)) | `84.0%` → **`77.4%`** | `63.2%` → **`55.7%`** | `67.9%` → **`68.9%`** | `86.8%` → **`87.7%`** | `84.0%` → **`81.1%`** | `85.8%` → **`81.1%`** |
| **`gpt-6-luna`** (Single-Sample (`sample_1`)) | `62.3%` → **`75.5%`** | `41.5%` → **`47.2%`** | `46.2%` → **`51.9%`** | `59.4%` → **`77.4%`** | `61.3%` → **`71.7%`** | `52.8%` → **`70.8%`** |
| **`gpt-6-luna`** (Best-of-3 (`Pass@3`)) | `71.7%` → **`79.2%`** | `50.0%` → **`47.2%`** | `51.9%` → **`59.4%`** | `67.9%` → **`84.0%`** | `69.8%` → **`80.2%`** | `68.9%` → **`78.3%`** |
| **`deepseek-v4.1-flash-1214`** (Single-Sample (`sample_1`)) | `59.4%` → **`88.7%`** | `59.4%` → **`86.8%`** | `59.4%` → **`86.8%`** | `59.4%` → **`88.7%`** | `58.5%` → **`87.7%`** | `59.4%` → **`88.7%`** |
| **`deepseek-v4.1-flash-1214`** (Best-of-3 (`Pass@3`)) | `90.6%` → **`98.1%`** | `90.6%` → **`96.2%`** | `90.6%` → **`96.2%`** | `90.6%` → **`98.1%`** | `90.6%` → **`97.2%`** | `90.6%` → **`98.1%`** |

## 17-Task Representative Visual Showcase (`gpt-6.2-sol`, 17 / 17 PASS)

Each `1800 × 620` card compares **Official MUSE Reference | Baseline | With-Skill**. Browse all 106 tasks per model in [`docs/index.html`](../../index.html).

### 1. Double-Back Dining Chair (`chair_3_double_back`, 28 parts)

![Double-Back Dining Chair](gpt-6.2-sol/comparisons/compare_chair_3_double_back.png)

### 2. Multi-Tier Plant Shelf (`plant_shelf`, 36 parts)

![Multi-Tier Plant Shelf](gpt-6.2-sol/comparisons/compare_plant_shelf.png)

### 3. Octagonal Splayed Stool (`stool_octagon`, 11 parts)

![Octagonal Splayed Stool](gpt-6.2-sol/comparisons/compare_stool_octagon.png)

### 4. Slotted Ergonomic Laptop Stand (`laptop_stand_2`, 5 parts)

![Slotted Ergonomic Laptop Stand](gpt-6.2-sol/comparisons/compare_laptop_stand_2.png)

### 5. Twisted Wave Organic Vase (`vase_wave_twist`, 1 part)

![Twisted Wave Organic Vase](gpt-6.2-sol/comparisons/compare_vase_wave_twist.png)

### 6. Tall Multi-Tier Bookshelf (`bookshelf`, 44 parts)

![Tall Multi-Tier Bookshelf](gpt-6.2-sol/comparisons/compare_bookshelf.png)

### 7. Three-Tier Slatted Shoe Rack (`shoe_rack`, 38 parts)

![Three-Tier Slatted Shoe Rack](gpt-6.2-sol/comparisons/compare_shoe_rack.png)

### 8. Heavy-Duty Timber Workbench (`workbench`, 39 parts)

![Heavy-Duty Timber Workbench](gpt-6.2-sol/comparisons/compare_workbench.png)

### 9. Ladder-Back Dining Chair (`chair_ladder`, 8 parts)

![Ladder-Back Dining Chair](gpt-6.2-sol/comparisons/compare_chair_ladder.png)

### 10. Curved Z-Cantilever Rocking Chair (`chair_2_rocker`, 2 parts)

![Curved Z-Cantilever Rocking Chair](gpt-6.2-sol/comparisons/compare_chair_2_rocker.png)

### 11. Hexagonal Tall Bar Stool (`stool_hex_bar`, 13 parts)

![Hexagonal Tall Bar Stool](gpt-6.2-sol/comparisons/compare_stool_hex_bar.png)

### 12. Round Tripod Stool (`stool_round_tripod`, 7 parts)

![Round Tripod Stool](gpt-6.2-sol/comparisons/compare_stool_round_tripod.png)

### 13. Compact Sloped Laptop Stand (`laptop_stand_1`, 3 parts)

![Compact Sloped Laptop Stand](gpt-6.2-sol/comparisons/compare_laptop_stand_1.png)

### 14. Tall Frame Coat Rack with Bottom Shelf (`coat_rack`, 23 parts)

![Tall Frame Coat Rack with Bottom Shelf](gpt-6.2-sol/comparisons/compare_coat_rack.png)

### 15. CNC Dining Trestle Table (`cnc_table_dining_trestle`, 4 parts)

![CNC Dining Trestle Table](gpt-6.2-sol/comparisons/compare_cnc_table_dining_trestle.png)

### 16. Asymmetric Multi-Bay CNC TV Stand (`cnc_tv_stand_asym_media`, 9 parts)

![Asymmetric Multi-Bay CNC TV Stand](gpt-6.2-sol/comparisons/compare_cnc_tv_stand_asym_media.png)

### 17. Over-the-Door Hook Rack (`over_the_door_hook`, 21 parts)

![Over-the-Door Hook Rack](gpt-6.2-sol/comparisons/compare_over_the_door_hook.png)
