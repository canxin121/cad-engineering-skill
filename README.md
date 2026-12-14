# CAD Engineering Skill

[![Python 3.12+](https://img.shields.io/badge/python-3.12+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![CAD Backend](https://img.shields.io/badge/CAD-CadQuery-0A7E8C)](#)
[![Benchmark](https://img.shields.io/badge/MUSE-106%2F106%20(100%25)-2EA44F)](#benchmark-results-muse-106-tasks)
[![Skill](https://img.shields.io/badge/skill-zero--dependency-success)](#using-the-skill)

A self-contained, zero-dependency **CAD engineering skill** (`skills/cad-engineering/`) for coding agents—paired with a deterministic geometry & assembly verification CLI (`cad_kit.py`) and evaluated on the full **106-task [MUSE](https://dong7313.github.io/muse-benchmark/) CadQuery benchmark**.

---

## Highlights

- **Drop-in Agent Skill (`skills/cad-engineering/`)**: Concise `SKILL.md` with on-demand engineering references and zero external runtime dependencies beyond Python stdlib + the host CAD kernel.
- **Deterministic Geometry & Assembly Verification (`cad_kit.py`)**:
  - OCCT validity, watertightness, manifoldness, and bounding-box checks.
  - Pairwise solid interpenetration (`<= 1%` threshold) and `DISCONNECTED_ASSEMBLY` per-part gap/`dxyz` localization.
  - Coaxial cylinder–hole pairing, STEP round-trip re-import validation, and `45s` fail-fast execution guard.
  - **Pass-Minimal JSON** (`~376 B` on clean pass) to minimize context tokens, with 4-way parallel SVG→PNG rendering and lightweight `overview.png` (`~9 KB`) on demand.
- **Benchmark-Agnostic & Battle-Tested**: Strictly free of benchmark-specific leakage, achieving **100% pass rate (106/106)** across multi-part assemblies (up to 44 parts), angled/splayed furniture, functional enclosures, and organic lofted shells.

---

## Benchmark Results (MUSE 106 Tasks)

Full run across **all 106 MUSE CadQuery tasks** (`codex` + `gpt-6-luna`, `high` reasoning effort), evaluated symmetrically for both `baseline` and `with_skill` with up to **3 fresh attempts from scratch** (clean working directory per attempt, no session resume, stopping on first pass):

| Slice | Baseline Pass | With-Skill Pass | Avg Attempts (Base → Skill) | Wall Time (Base → Skill) | Input Tokens (Base → Skill) | Output Tokens (Base → Skill) | Shell Cmds (Base → Skill) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **All Tasks (106)** | `78 / 106` (73.6%) | **`106 / 106` (100.0%, +26.4 pp)** | `1.72 → 1.09` | `325.3s → 160.9s` (**-50.5%**) | `998.0k → 519.8k` (**-47.9%**) | `4,812 → 2,864` (**-40.5%**) | `7.74 → 3.69` (**-52.3%**) |
| **Assemblies (69)** | `46 / 69` (66.7%) | **`69 / 69` (100.0%, +33.3 pp)** | `1.88 → 1.12` | `306.9s → 157.7s` (**-48.6%**) | `1,207.9k → 581.4k` (**-51.9%**) | `6,292 → 3,553` (**-43.5%**) | `8.91 → 4.16` (**-53.3%**) |
| **Single Parts (37)** | `32 / 37` (86.5%) | **`37 / 37` (100.0%, +13.5 pp)** | `1.41 → 1.05` | `359.6s → 166.8s` (**-53.6%**) | `606.5k → 405.1k` (**-33.2%**) | `2,053 → 1,580` (**-23.0%**) | `5.54 → 2.81` (**-49.3%**) |
| **Hard Assemblies ≥10p (21)** | `9 / 21` (42.9%) | **`21 / 21` (100.0%, +57.1 pp)** | `2.29 → 1.33` | `370.2s → 226.3s` (**-38.9%**) | `1,516.2k → 834.0k` (**-45.0%**) | `8,183 → 5,460` (**-33.3%**) | `11.00 → 5.95` (**-45.9%**) |
| **Holdout Split (96)** | `73 / 96` (76.0%) | **`96 / 96` (100.0%, +24.0 pp)** | `1.67 → 1.07` | `327.0s → 155.1s` (**-52.6%**) | `973.5k → 494.0k` (**-49.3%**) | `4,701 → 2,631` (**-44.0%**) | `7.59 → 3.48` (**-54.2%**) |

- **Paired Win/Loss (106 tasks)**: Both Pass `78` | **Skill-Only Win `28`** | Base-Only Win `0` | Both Fail `0`.

---

## Visual Case Studies: Baseline vs. With-Skill

Side-by-side 3D shaded renders from the MUSE 106-task evaluation. On the **Baseline (left)**, solids flagged by geometric verification (floating/disconnected parts or rigid-body collisions) are highlighted in **red**; on **With-Skill (right)**, every model is watertight, manifold, properly connected, and free of interference.

### 1. Eliminating Disconnected Multi-Part Assemblies (`chair_3_double_back`, 28 parts)

Baseline leaves **7 disconnected floating components** (`DISCONNECTED_ASSEMBLY`) and misses the target envelope (`410 × 400 mm` vs `425 × 420 mm`). With-Skill uses `cad_kit.py` per-part gap/`dxyz` diagnostics to close every joint cleanly (`28` solids, `1` connected component, `0` overlaps, exact `425 × 420 × 750 mm`).

![Double-Back Chair Assembly Comparison](docs/assets/compare_chair_3_double_back.png)

### 2. Resolving Severe Rigid-Body Collisions (`plant_shelf`, 36 parts)

Baseline produces **48 pairwise solid overlaps** (`RIGID_BODY_INTERFERENCE`) across stacked tiers and frame members. With-Skill enforces boolean-trimmed flush seating across all 36 parts (`1` connected component, `0` overlaps).

![Multi-Tier Plant Shelf Comparison](docs/assets/compare_plant_shelf.png)

### 3. Fixing Angled / Splayed Joint Geometry (`stool_octagon`, 11 parts)

Baseline explodes into **16 solids** (`SOLID_COUNT_MISMATCH`), **6 disconnected components**, and a massive bounding-box overshoot (`559 × 542.7 mm` vs `352 × 352 mm`). With-Skill computes exact splayed-leg and octagonal-brace intersections (`11` solids, `1` connected component, `0` overlaps, exact `352 × 352 × 464 mm`).

![Octagonal Splayed Stool Comparison](docs/assets/compare_stool_octagon.png)

### 4. Catching Invalid Solids, Orientation & Part Count (`laptop_stand_1`, 3 parts)

Baseline fails four checks at once (`INVALID_OCCT_SOLID`, `DISCONNECTED_ASSEMBLY`, `SOLID_COUNT_MISMATCH`, `BBOX_DEVIATION`) with 4 broken solids and flipped axes (`184 × 45 mm` vs `30 × 200 mm`). With-Skill passes on the first attempt with a valid, connected 3-part assembly (`30 × 200 × 81 mm`).

![Ergonomic Laptop Stand Comparison](docs/assets/compare_laptop_stand_1.png)

### 5. Preventing OCCT Kernel Hangs on Complex Lofts (`vase_wave_twist`, organic shell)

Baseline triggers **`EXEC_TIMEOUT` (>45s)** on all 3 fresh attempts due to unbounded multi-profile OCCT loft complexity and produces no geometry. With-Skill builds a smooth, watertight twisted wave vase cleanly on the first attempt.

![Twisted Wave Vase Comparison](docs/assets/compare_vase_wave_twist.png)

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
