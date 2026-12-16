# CAD Engineering Skill

[![Python 3.12+](https://img.shields.io/badge/python-3.12+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![CAD Backend](https://img.shields.io/badge/CAD-CadQuery-0A7E8C)](#)
[![Benchmark](https://img.shields.io/badge/MUSE-106%2F106%20(100.0%25)-2EA44F)](#benchmark-results-muse-106-tasks)
[![Skill](https://img.shields.io/badge/skill-zero--dependency-success)](#using-the-skill)

A self-contained, zero-dependency **CAD engineering skill** (`skills/cad-engineering/`) for coding agents—paired with a deterministic geometry & assembly verification CLI (`cad_kit.py`) and evaluated on the full **106-task [MUSE](https://dong7313.github.io/muse-benchmark/) CadQuery benchmark**.

---

## Highlights

- **Drop-in Agent Skill (`skills/cad-engineering/`)**: Concise `SKILL.md` with on-demand engineering references and zero external runtime dependencies beyond Python stdlib + the host CAD kernel.
- **Deterministic Geometry & Assembly Verification (`cad_kit.py`)**:
  - OCCT validity, watertightness, manifoldness, and bounding-box checks.
  - Pairwise solid interpenetration (`<= 1%` threshold) and `DISCONNECTED_ASSEMBLY` per-part gap/`dxyz` localization.
  - Physics-based coaxial mating-hole & pin verification (`MISALIGNED_MATING_HOLES`), STEP round-trip re-import validation, and `45s` fail-fast execution guard.
  - **Pass-Minimal JSON** (`~376 B` on clean pass) to minimize context tokens, with 4-way parallel SVG→PNG rendering and lightweight `overview.png` (`~9 KB`) on demand.
- **Benchmark-Agnostic & Battle-Tested**: Strictly free of benchmark-specific leakage, achieving **100.0% Pass@3 (106/106)** (`88/106` = **83.0% Pass@1**, vs. `65/106` = `61.3%` baseline) with **0 baseline-only wins** under unified physics & ergonomic preflight.

---

## Benchmark Results (MUSE 106 Tasks)

Full run across **all 106 MUSE CadQuery tasks** (`codex` + `gpt-6-luna`, `high` reasoning effort), evaluated symmetrically for both `baseline` and `with_skill` with up to **3 fresh attempts from scratch** (clean working directory per attempt, no session resume, stopping on first pass) under strict geometry, connectivity, interference, and coaxial mating-hole verification:

| Slice | Baseline Pass@3 (Pass@1) | With-Skill Pass@3 (Pass@1) | Avg Attempts (Base → Skill) | Wall Time (Base → Skill) | Input Tokens (Base → Skill) | Output Tokens (Base → Skill) | Shell Cmds (Base → Skill) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **All Tasks (106)** | `65 / 106` (61.3%, p@1 `44`) | **`106 / 106` (100.0%, +38.7 pp, p@1 `88`)** | `2.06 → 1.19` | `307.8s → 242.4s` (**-21.2%**) | `1193.7k → 883.9k` (**-26.0%**) | `6,047 → 4,267` (**-29.4%**) | `8.85 → 6.78` (**-23.4%**) |
| **Assemblies (69)** | `32 / 69` (46.4%, p@1 `18`) | **`69 / 69` (100.0%, +53.6 pp, p@1 `52`)** | `2.36 → 1.28` | `352.9s → 290.0s` (**-17.8%**) | `1391.7k → 1026.1k` (**-26.3%**) | `7,857 → 5,439` (**-30.8%**) | `10.20 → 8.00` (**-21.6%**) |
| **Single Parts (37)** | `33 / 37` (89.2%, p@1 `26`) | **`37 / 37` (100.0%, +10.8 pp, p@1 `36`)** | `1.49 → 1.03` | `223.7s → 153.6s` (**-31.3%**) | `824.5k → 618.7k` (**-25.0%**) | `2,672 → 2,082` (**-22.1%**) | `6.32 → 4.51` (**-28.6%**) |
| **Hard Assemblies ≥10p (21)** | `3 / 21` (14.3%, p@1 `1`) | **`21 / 21` (100.0%, +85.7 pp, p@1 `13`)** | `2.86 → 1.48` | `445.5s → 384.6s` (**-13.7%**) | `1825.9k → 1280.5k` (**-29.9%**) | `10,546 → 6,721` (**-36.3%**) | `13.24 → 10.00` (**-24.5%**) |
| **Holdout Split (96)** | `62 / 96` (64.6%, p@1 `43`) | **`96 / 96` (100.0%, +35.4 pp, p@1 `81`)** | `1.98 → 1.18` | `292.6s → 231.0s` (**-21.1%**) | `1118.0k → 836.5k` (**-25.2%**) | `5,585 → 3,936` (**-29.5%**) | `8.33 → 6.44` (**-22.7%**) |

- **Paired Win/Loss (106 tasks, Pass@3)**: Both Pass `65` | **Skill-Only Win `41`** | Base-Only Win `0` | Both Fail `0`.
- **Full 106-Task 3-Column Visual Galleries (`Official MUSE GT | Baseline | With-Skill`)**:
  - **Interactive Offline HTML Gallery**: [`docs/gallery/index.html`](docs/gallery/index.html) (search, filter by outcome/mode, click-to-zoom `1800 × 620` VTK renders)
  - **Complete 106-Task Markdown Visual Index**: [`docs/MUSE_106_GALLERY.md`](docs/MUSE_106_GALLERY.md) (all 106 3-column comparison cards embedded directly)

---

## Unified Visual Showcase: Official Reference vs. Baseline vs. With-Skill (17 / 17 PASS)

All 17 diverse MUSE tasks below were freshly generated in a **single unified run** using the latest strictly general, benchmark-agnostic `cad-engineering` skill (`SKILL.md` + `cq_probe.py`) — enforcing watertight/manifold B-rep geometry, 0 rigid-body interference, coaxial fastener alignment, anti-tipping stability (`COM_OUTSIDE_FOOTPRINT`, `NARROW_UNSTABLE_BASE`), upper-span ergonomic framing (`UNBRACED_TOP_POST_HORNS`), upward gravity-retaining hook geometry (`DOWNWARD_CANTILEVER_TIP`), and material-efficient open frames / interior lightening cutouts (`EXCESSIVE_SOLID_SHEET_WALL`). All 3-column views (**Official GT | Baseline | With-Skill**) are rendered with a Z-buffered VTK CAD renderer with crisp B-rep feature edges.

| Task | Parts (Target / Actual) | Bounding Box (mm) | Overlaps | Strict Physics Preflight |
| :--- | :---: | :---: | :---: | :---: |
| `chair_3_double_back` | 28 / 28 | `425.0 × 420.0 × 750.0` | 0 | ✅ PASS |
| `plant_shelf` | 36 / 36 | `630.0 × 310.0 × 750.0` | 0 | ✅ PASS |
| `stool_octagon` | 11 / 11 | `352.0 × 352.0 × 464.0` | 0 | ✅ PASS |
| `laptop_stand_2` | 5 / 5 | `800.0 × 800.0 × 347.0` | 0 | ✅ PASS |
| `vase_wave_twist` | 1 / 1 | `101.0 × 101.0 × 230.0` | 0 | ✅ PASS |
| `bookshelf` | 44 / 44 | `600.0 × 280.0 × 1200.0` | 0 | ✅ PASS |
| `shoe_rack` | 38 / 38 | `600.0 × 280.0 × 500.0` | 0 | ✅ PASS |
| `workbench` | 39 / 39 | `1200.0 × 600.0 × 864.0` | 0 | ✅ PASS |
| `chair_ladder` | 8 / 8 | `420.0 × 400.0 × 900.0` | 0 | ✅ PASS |
| `chair_2_rocker` | 2 / 2 | `674.0 × 460.0 × 872.0` | 0 | ✅ PASS |
| `stool_hex_bar` | 13 / 13 | `344.0 × 344.0 × 720.0` | 0 | ✅ PASS |
| `stool_round_tripod` | 7 / 7 | `344.0 × 344.0 × 454.0` | 0 | ✅ PASS |
| `laptop_stand_1` | 3 / 3 | `30.0 × 200.0 × 85.0` | 0 | ✅ PASS |
| `coat_rack` | 23 / 23 | `530.0 × 360.0 × 1700.0` | 0 | ✅ PASS |
| `cnc_table_dining_trestle` | 4 / 4 | `1600.0 × 820.0 × 750.0` | 0 | ✅ PASS |
| `cnc_tv_stand_asym_media` | 9 / 9 | `1640.0 × 420.0 × 500.0` | 0 | ✅ PASS |
| `over_the_door_hook` | 21 / 21 | `142.0 × 860.0 × 300.0` | 0 | ✅ PASS |

### 1. Double-Back Dining Chair (`chair_3_double_back`, 28 parts)

![Double-Back Dining Chair](docs/assets/showcase/compare_chair_3_double_back.png)

### 2. Multi-Tier Plant Shelf (`plant_shelf`, 36 parts)

![Multi-Tier Plant Shelf](docs/assets/showcase/compare_plant_shelf.png)

### 3. Octagonal Splayed Stool (`stool_octagon`, 11 parts)

![Octagonal Splayed Stool](docs/assets/showcase/compare_stool_octagon.png)

### 4. Slotted Ergonomic Laptop Stand (`laptop_stand_2`, 5 parts)

![Slotted Ergonomic Laptop Stand](docs/assets/showcase/compare_laptop_stand_2.png)

### 5. Twisted Wave Organic Vase (`vase_wave_twist`, 1 part)

![Twisted Wave Organic Vase](docs/assets/showcase/compare_vase_wave_twist.png)

### 6. Tall Multi-Tier Bookshelf (`bookshelf`, 44 parts)

![Tall Multi-Tier Bookshelf](docs/assets/showcase/compare_bookshelf.png)

### 7. Three-Tier Slatted Shoe Rack (`shoe_rack`, 38 parts)

![Three-Tier Slatted Shoe Rack](docs/assets/showcase/compare_shoe_rack.png)

### 8. Heavy-Duty Timber Workbench (`workbench`, 39 parts)

![Heavy-Duty Timber Workbench](docs/assets/showcase/compare_workbench.png)

### 9. Ladder-Back Dining Chair (`chair_ladder`, 8 parts)

![Ladder-Back Dining Chair](docs/assets/showcase/compare_chair_ladder.png)

### 10. Curved Z-Cantilever Rocking Chair (`chair_2_rocker`, 2 parts)

![Curved Z-Cantilever Rocking Chair](docs/assets/showcase/compare_chair_2_rocker.png)

### 11. Hexagonal Tall Bar Stool (`stool_hex_bar`, 13 parts)

![Hexagonal Tall Bar Stool](docs/assets/showcase/compare_stool_hex_bar.png)

### 12. Round Tripod Stool (`stool_round_tripod`, 7 parts)

![Round Tripod Stool](docs/assets/showcase/compare_stool_round_tripod.png)

### 13. Compact Sloped Laptop Stand (`laptop_stand_1`, 3 parts)

![Compact Sloped Laptop Stand](docs/assets/showcase/compare_laptop_stand_1.png)

### 14. Tall Frame Coat Rack with Bottom Shelf (`coat_rack`, 23 parts)

![Tall Frame Coat Rack with Bottom Shelf](docs/assets/showcase/compare_coat_rack.png)

### 15. CNC Dining Trestle Table (`cnc_table_dining_trestle`, 4 parts)

![CNC Dining Trestle Table](docs/assets/showcase/compare_cnc_table_dining_trestle.png)

### 16. Asymmetric Multi-Bay CNC TV Stand (`cnc_tv_stand_asym_media`, 9 parts)

![Asymmetric Multi-Bay CNC TV Stand](docs/assets/showcase/compare_cnc_tv_stand_asym_media.png)

### 17. Over-the-Door Hook Rack (`over_the_door_hook`, 21 parts)

![Over-the-Door Hook Rack](docs/assets/showcase/compare_over_the_door_hook.png)

---

## Using the Skill

Copy `skills/cad-engineering/` into your coding agent's skills directory (e.g., `.codex/skills/`, `.agents/skills/`, or your agent's configured skill path). It is completely self-contained and requires no repo-specific imports.

### Standalone Verification CLI

```bash
# Check available CAD backends
python3 skills/cad-engineering/scripts/cad_kit.py doctor

# Verify a CadQuery script (numeric-first, fast)
python3 skills/cad-engineering/scripts/cad_kit.py check-cq model.py

# Verify with rendered orthographic + isometric overview
python3 skills/cad-engineering/scripts/cad_kit.py check-cq model.py --render
```

---

## Benchmark Harness (MUSE)

| Benchmark | Backend | Modality | Tasks |
| :--- | :--- | :--- | :---: |
| [MUSE](https://dong7313.github.io/muse-benchmark/) | CadQuery | Text | 106 |

### Setup & Development

```bash
# Install Python dependencies with uv
make sync

# Run unit tests, bytecode compile check, and ruff lint
make test
make compile-check
make lint
```

---

## Repository Structure

```text
cad-engineering-skill/
├── skills/cad-engineering/          # Self-contained drop-in agent skill
│   ├── SKILL.md                     # Core workflow & CadQuery modeling rules
│   ├── references/                  # On-demand engineering references
│   └── scripts/                     # Zero-dependency verification toolkit
│       ├── cad_kit.py               # Unified CLI (doctor, inspect, check-cq, check-fc)
│       ├── cq_probe.py              # CadQuery/OCCT geometry, assembly & STEP probe
│       └── static_checks.py         # AST / static CAD lint checks
├── docs/                            # 106-task VTK 3-column galleries (gallery/index.html, MUSE_106_GALLERY.md, assets/)
├── cadprobe/                        # Benchmark registry, paths & task loaders
├── experiments/                     # Evaluation & scoring runners
├── data/                            # Benchmark task catalog
├── tests/                           # Unit tests for toolkit & benchmarks
├── Makefile
└── pyproject.toml
```
