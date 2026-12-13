# CAD Engineering Skill

[![Python 3.12+](https://img.shields.io/badge/python-3.12+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![CAD Backends](https://img.shields.io/badge/CAD-CadQuery%20%7C%20FreeCAD-0A7E8C)](#)
[![Benchmarks](https://img.shields.io/badge/benchmarks-406%20tasks-4C1)](#multi-benchmark-harness)
[![Skill](https://img.shields.io/badge/skill-zero--dependency-success)](#using-the-skill)

A self-contained, zero-dependency **CAD engineering skill** (`skills/cad-engineering/`) for coding agents—paired with a lightweight verification CLI and a reproducible multi-benchmark evaluation harness covering **406 tasks** across **CadQuery** and **FreeCAD**.

---

## Highlights

- **Drop-in Agent Skill (`skills/cad-engineering/`)**: Concise 48-line `SKILL.md` with on-demand topic references (assemblies, parametric feature modeling, engineering drawings, CAM/FEM) and zero external runtime dependencies beyond Python stdlib + the host CAD backend.
- **Deterministic Geometry & Assembly Verification (`cad_kit.py`)**:
  - OCCT validity, watertightness, manifoldness, and bounding-box checks.
  - Pairwise solid interpenetration (`<= 1%` threshold) and `DISCONNECTED_ASSEMBLY` per-part gap/`dxyz` localization.
  - Coaxial cylinder–hole pairing, STEP round-trip re-import validation, and `45s` fail-fast execution guard.
  - **Pass-Minimal JSON** (`~376 B` on clean pass) to minimize context tokens, with 4-way parallel SVG→PNG rendering and lightweight `overview.png` (`~9 KB`) on demand.
- **Benchmark-Agnostic & Battle-Tested**: Strictly free of benchmark-specific leakage, validated on multi-part assemblies (21–44 parts) and complex lofted shells.

---

## Full Benchmark Results (MUSE 106 Tasks)

Evaluated across **all 106 MUSE CadQuery tasks** (`codex` + `gpt-6-luna`, `high` reasoning effort):

| Slice | Baseline Pass | With-Skill Pass | Wall Time (Base → Skill) | Input Tokens (Base → Skill) | Output Tokens (Base → Skill) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **All Tasks (106)** | `70 / 106` (66.0%) | **`106 / 106` (100.0%, +34.0 pp)** | `140.3s → 86.6s` (**-38.3%**) | `597.7k → 471.6k` (**-21.1%**) | `2,872 → 2,572` (**-10.4%**) |
| **Assemblies (69)** | `40 / 69` (58.0%) | **`69 / 69` (100.0%, +42.0 pp)** | `152.1s → 96.9s` (**-36.3%**) | `620.7k → 491.8k` (**-20.8%**) | `3,484 → 3,094` (**-11.2%**) |
| **Single Parts (37)** | `30 / 37` (81.1%) | **`37 / 37` (100.0%, +18.9 pp)** | `118.3s → 67.5s` (**-42.9%**) | `554.7k → 433.8k` (**-21.8%**) | `1,731 → 1,599` (**-7.6%**) |
| **Hard Assemblies ≥10p (21)** | `7 / 21` (33.3%) | **`21 / 21` (100.0%, +66.7 pp)** | `168.7s → 109.0s` (**-35.4%**) | `666.7k → 532.4k` (**-20.1%**) | `4,212 → 3,478` (**-17.4%**) |
| **Holdout Split (96)** | `65 / 96` (67.7%) | **`96 / 96` (100.0%, +32.3 pp)** | `137.1s → 85.4s` (**-37.7%**) | `592.7k → 468.1k` (**-21.0%**) | `2,867 → 2,506` (**-12.6%**) |

- **Paired Win/Loss Matrix (106 tasks)**: Both Pass `70` | **Skill-Only Win `36`** | **Base-Only Win `0`** | Both Fail `0`.
---

## Using the Skill

Copy `skills/cad-engineering/` into your coding agent's skills directory (e.g., `.codex/skills/`, `.agents/skills/`, or your agent's configured skill path). It is completely self-contained and requires no repo-specific imports.

### Standalone Verification CLI

```bash
# Check available CAD backends (CadQuery / FreeCAD)
python3 skills/cad-engineering/scripts/cad_kit.py doctor

# Verify a CadQuery script (numeric-first, fast)
python3 skills/cad-engineering/scripts/cad_kit.py check-cq model.py

# Verify with rendered orthographic + isometric overview
python3 skills/cad-engineering/scripts/cad_kit.py check-cq model.py --render

# Verify a FreeCAD script or .FCStd archive
python3 skills/cad-engineering/scripts/cad_kit.py check-fc part.py
python3 skills/cad-engineering/scripts/cad_kit.py inspect model.FCStd
```

---

## Multi-Benchmark Harness

The repository also includes a unified catalog (`data/public/tasks.json`, **406 tasks**) and evaluation scaffolding for three public CAD benchmarks:

| Benchmark | Backend | Modality | Tasks |
| :--- | :--- | :--- | :---: |
| [MUSE](https://dong7313.github.io/muse-benchmark/) | CadQuery | Text | 106 |
| [Parametric CAD Bench v3](https://www.gnucleus.ai/cad-bench) | FreeCAD Script | Text + Image | 100 |
| [CADWorld](https://cad-world.github.io/) | FreeCAD GUI | GUI + Vision | 200 |

### Setup & Development

```bash
# Install Python dependencies with uv
make sync

# Run unit tests, bytecode compile check, and ruff lint
make test
make compile-check
make lint

# (Optional) Sync upstream benchmark repositories into vendor/
make sync-benchmarks
make benchmark-status
```

---

## Repository Structure

```text
cad-engineering-skill/
├── skills/cad-engineering/          # Self-contained drop-in agent skill
│   ├── SKILL.md                     # Core workflow & CadQuery/FreeCAD rules
│   ├── references/                  # On-demand engineering references (4 docs)
│   └── scripts/                     # Zero-dependency verification toolkit
│       ├── cad_kit.py               # Unified CLI (doctor, inspect, check-cq, check-fc)
│       ├── cq_probe.py              # CadQuery/OCCT geometry, assembly & STEP probe
│       ├── fc_probe.py              # FreeCAD script probe
│       ├── fc_archive_probe.py      # .FCStd archive inspector
│       └── static_checks.py         # AST / static CAD lint checks
├── cadprobe/                        # Benchmark registry, paths & task loaders
├── experiments/                     # Evaluation & scoring runners
├── scripts/                         # Benchmark sync helper
├── data/                            # Unified public task catalog (406 tasks)
├── tests/                           # Unit tests for toolkit & benchmarks
├── Makefile
└── pyproject.toml
```
