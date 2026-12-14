# CAD Engineering Skill

[![Python 3.12+](https://img.shields.io/badge/python-3.12+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![CAD Backend](https://img.shields.io/badge/CAD-CadQuery-0A7E8C)](#)
[![Benchmark](https://img.shields.io/badge/MUSE-104%2F106%20(98.1%25)-2EA44F)](#benchmark-results-muse-106-tasks)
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
- **Benchmark-Agnostic & Battle-Tested**: Strictly free of benchmark-specific leakage, achieving **98.1% pass rate (104/106)** with **0 unpaired mating holes** across multi-part assemblies (up to 44 parts), angled/splayed furniture, functional enclosures, and organic lofted shells.

---

## Benchmark Results (MUSE 106 Tasks)

Full run across **all 106 MUSE CadQuery tasks** (`codex` + `gpt-6-luna`, `high` reasoning effort), evaluated symmetrically for both `baseline` and `with_skill` with up to **3 fresh attempts from scratch** (clean working directory per attempt, no session resume, stopping on first pass) under strict geometry, connectivity, interference, and coaxial mating-hole verification:

| Slice | Baseline Pass | With-Skill Pass | Avg Attempts (Base → Skill) | Wall Time (Base → Skill) | Input Tokens (Base → Skill) | Output Tokens (Base → Skill) | Shell Cmds (Base → Skill) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **All Tasks (106)** | `84 / 106` (79.2%) | **`104 / 106` (98.1%, +18.9 pp)** | `1.67 → 1.09` | `250.2s → 124.0s` (**-50.4%**) | `966.4k → 503.1k` (**-47.9%**) | `4,894 → 2,863` (**-41.5%**) | `7.29 → 3.58` (**-50.9%**) |
| **Assemblies (69)** | `50 / 69` (72.5%) | **`68 / 69` (98.6%, +26.1 pp)** | `1.86 → 1.12` | `279.0s → 136.8s` (**-51.0%**) | `1100.0k → 521.3k` (**-52.6%**) | `6,254 → 3,419` (**-45.3%**) | `8.16 → 3.74` (**-54.2%**) |
| **Single Parts (37)** | `34 / 37` (91.9%) | **`36 / 37` (97.3%, +5.4 pp)** | `1.32 → 1.05` | `196.4s → 100.1s` (**-49.0%**) | `717.3k → 469.1k` (**-34.6%**) | `2,358 → 1,826` (**-22.6%**) | `5.68 → 3.30` (**-41.9%**) |
| **Hard Assemblies ≥10p (21)** | `6 / 21` (28.6%) | **`20 / 21` (95.2%, +66.6 pp)** | `2.62 → 1.29` | `404.4s → 185.0s` (**-54.3%**) | `1658.5k → 663.5k` (**-60.0%**) | `9,620 → 4,940` (**-48.6%**) | `12.14 → 5.10` (**-58.0%**) |
| **Holdout Split (96)** | `77 / 96` (80.2%) | **`94 / 96` (97.9%, +17.7 pp)** | `1.66 → 1.10` | `242.7s → 122.1s` (**-49.7%**) | `919.9k → 500.1k` (**-45.6%**) | `4,611 → 2,763` (**-40.1%**) | `6.99 → 3.57` (**-48.9%**) |

- **Paired Win/Loss (106 tasks)**: Both Pass `84` | **Skill-Only Win `20`** | Base-Only Win `0` | Both Fail `2`.

---

## Visual Case Studies: Official Reference vs. Baseline vs. With-Skill

Three-column 3D comparisons from the MUSE 106-task evaluation: **MUSE Official Reference (left)** (ground-truth STEP renders from [`dongxiaoyu/MUSE`](https://huggingface.co/datasets/dongxiaoyu/MUSE)), **Baseline (center)** with solids flagged by geometric verification (floating/disconnected parts or rigid-body collisions) highlighted in **red**, and **With-Skill (right)** (VTK Z-buffered Shaded-with-Edges)—every generated model is watertight, manifold, symmetric, properly connected, and free of interference or misaligned mating holes.

### 1. Symmetric Multi-Part Assembly & Coaxial Joinery (`chair_3_double_back`, 28 parts)

Baseline leaves **8 disconnected components** (`DISCONNECTED_ASSEMBLY`) with unseated slats and rails. With-Skill enforces symmetric datums, flush Y-axis under-seat rails, and shared coaxial dowel coordinates across all 28 parts (`1` connected component, `0` overlaps, `0` unpaired mating holes, exact `425 × 420 × 750 mm` envelope, passing on attempt 1).

![Double-Back Chair Assembly Comparison](docs/assets/compare_chair_3_double_back.png)

### 2. Eliminating Floating Tiers & Envelope Drift (`plant_shelf`, 36 parts)

Baseline fractures into **26 disconnected components** (`DISCONNECTED_ASSEMBLY`) and overshoots the depth envelope (`540 mm` vs `300 mm`, `BBOX_DEVIATION`). With-Skill seats every shelf slat, rail, and upright cleanly on the first attempt (`36` solids, `1` connected component, `0` overlaps, exact `600 × 300 × 750 mm`).

![Multi-Tier Plant Shelf Comparison](docs/assets/compare_plant_shelf.png)

### 3. Resolving Angled / Splayed Joint Collisions (`stool_octagon`, 11 parts)

Baseline creates **6 pairwise rigid-body collisions** (`RIGID_BODY_INTERFERENCE`) where splayed legs pierce the seat and octagonal stretchers, and shrinks the footprint (`325.2 × 325.2 mm` vs `352 × 352 mm`). With-Skill computes exact splayed-leg and brace intersections (`11` solids, `1` connected component, `0` overlaps, exact `352 × 352 × 464 mm`).

![Octagonal Splayed Stool Comparison](docs/assets/compare_stool_octagon.png)

### 4. Connecting Slotted Support Assemblies (`laptop_stand_2`, 5 parts)

Baseline produces **5 completely disconnected parts** (`DISCONNECTED_ASSEMBLY`) with an oversized depth (`840 mm` vs `800 mm`). With-Skill seats all 5 slotted panels flush on attempt 1 (`1` connected component, `0` overlaps, exact `800 × 800 × 347 mm`).

![Ergonomic Laptop Stand Comparison](docs/assets/compare_laptop_stand_2.png)

### 5. Preventing OCCT Kernel Hangs on Complex Lofts (`vase_wave_twist`, organic shell)

Baseline triggers **`EXEC_TIMEOUT` (>45s)** on all 3 fresh attempts due to unbounded multi-profile OCCT loft complexity and produces no geometry. With-Skill builds a smooth, watertight twisted wave vase cleanly on attempt 1 (`100.6 × 100.9 × 230.0 mm`).

![Twisted Wave Vase Comparison](docs/assets/compare_vase_wave_twist.png)

---

## Unseen Generalization Showcase (12 Diverse MUSE Tasks — 12/12 PASS)

All 12 unseen tasks below were evaluated with the strictly general, benchmark-agnostic `cad-engineering` skill (`SKILL.md` + `cq_probe.py`) — enforcing gravity/underside bearing, ergonomic human/object proportions, upper-span backrest framing (`UNBRACED_TOP_POST_HORNS`), anti-tipping multi-leg base stability (`NARROW_UNSTABLE_BASE`), upward gravity-retaining hook orientation (`DOWNWARD_CANTILEVER_TIP`), open-frame/strap & lightening-cutout material efficiency, and coaxial fastener alignment. All 3-column comparisons (`Official Reference | Baseline | With-Skill`) are rendered with a Z-buffered VTK CAD renderer with crisp B-rep feature edges.

| Task | Parts (Target / Actual) | Bounding Box (mm) | Overlaps | Strict Physics Preflight |
| :--- | :---: | :---: | :---: | :---: |
| `bookshelf` | 44 / 44 | `600.0 × 280.0 × 1200.0` | 0 | ✅ PASS |
| `shoe_rack` | 38 / 38 | `600.0 × 280.0 × 500.0` | 0 | ✅ PASS |
| `workbench` | 39 / 39 | `1200.0 × 600.0 × 864.0` | 0 | ✅ PASS |
| `chair_ladder` | 8 / 8 | `420.0 × 400.0 × 900.0` | 0 | ✅ PASS |
| `chair_2_rocker` | 2 / 2 | `460.0 × 674.0 × 872.0` | 0 | ✅ PASS |
| `stool_hex_bar` | 13 / 13 | `344.0 × 297.9 × 720.0` | 0 | ✅ PASS |
| `stool_round_tripod` | 7 / 7 | `344.0 × 344.0 × 454.0` | 0 | ✅ PASS |
| `laptop_stand_1` | 3 / 3 | `30.0 × 199.8 × 85.0` | 0 | ✅ PASS |
| `coat_rack` | 23 / 23 | `530.0 × 360.0 × 1700.0` | 0 | ✅ PASS |
| `cnc_table_dining_trestle` | 4 / 4 | `1600.0 × 820.0 × 750.0` | 0 | ✅ PASS |
| `cnc_tv_stand_asym_media` | 9 / 9 | `1640.0 × 420.0 × 500.0` | 0 | ✅ PASS |
| `over_the_door_hook` | 21 / 21 | `142.0 × 860.0 × 300.0` | 0 | ✅ PASS |

### Tall Multi-Tier Bookshelf (`bookshelf`, 44 parts)
![Tall Multi-Tier Bookshelf](docs/assets/gen/compare_bookshelf.png)

### Three-Tier Slatted Shoe Rack (`shoe_rack`, 38 parts)
![Three-Tier Slatted Shoe Rack](docs/assets/gen/compare_shoe_rack.png)

### Heavy-Duty Timber Workbench (`workbench`, 39 parts)
![Heavy-Duty Timber Workbench](docs/assets/gen/compare_workbench.png)

### Ladder-Back Dining Chair (`chair_ladder`, 8 parts)
![Ladder-Back Dining Chair](docs/assets/gen/compare_chair_ladder.png)

### Curved Z-Cantilever Rocking Chair (`chair_2_rocker`, 2 parts)
![Curved Z-Cantilever Rocking Chair](docs/assets/gen/compare_chair_2_rocker.png)

### Hexagonal Tall Bar Stool (`stool_hex_bar`, 13 parts)
![Hexagonal Tall Bar Stool](docs/assets/gen/compare_stool_hex_bar.png)

### Round Tripod Stool (`stool_round_tripod`, 7 parts)
![Round Tripod Stool](docs/assets/gen/compare_stool_round_tripod.png)

### Compact Sloped Laptop Stand (`laptop_stand_1`, 3 parts)
![Compact Sloped Laptop Stand](docs/assets/gen/compare_laptop_stand_1.png)

### Tall Frame Coat Rack with Bottom Shelf (`coat_rack`, 23 parts)
![Tall Frame Coat Rack with Bottom Shelf](docs/assets/gen/compare_coat_rack.png)

### CNC Dining Trestle Table (`cnc_table_dining_trestle`, 4 parts)
![CNC Dining Trestle Table](docs/assets/gen/compare_cnc_table_dining_trestle.png)

### Asymmetric Multi-Bay CNC TV Stand (`cnc_tv_stand_asym_media`, 9 parts)
![Asymmetric Multi-Bay CNC TV Stand](docs/assets/gen/compare_cnc_tv_stand_asym_media.png)

### Over-the-Door Hook Rack (`over_the_door_hook`, 21 parts)
![Over-the-Door Hook Rack](docs/assets/gen/compare_over_the_door_hook.png)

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
├── docs/assets/                     # Side-by-side 3D CAD comparison renders
├── cadprobe/                        # Benchmark registry, paths & task loaders
├── experiments/                     # Evaluation & scoring runners
├── data/                            # Benchmark task catalog
├── tests/                           # Unit tests for toolkit & benchmarks
├── Makefile
└── pyproject.toml
```
