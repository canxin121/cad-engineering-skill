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

Single-pass full run across **all 106 MUSE CadQuery tasks** (`codex` + `gpt-6-luna`, `high` reasoning effort):

| Slice | Baseline Pass | With-Skill Pass | Wall Time (Base → Skill) | Input Tokens (Base → Skill) | Output Tokens (Base → Skill) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **All Tasks (106)** | `70 / 106` (66.0%) | **`94 / 106` (88.7%, +22.7 pp)** | `140.3s → 135.2s` (**-3.6%**) | `597.7k → 469.6k` (**-21.4%**) | `2,872 → 2,394` (**-16.6%**) |
| **Assemblies (69)** | `40 / 69` (58.0%) | **`58 / 69` (84.1%, +26.1 pp)** | `152.1s → 152.4s` (+0.2%) | `620.7k → 489.7k` (**-21.1%**) | `3,484 → 2,870` (**-17.6%**) |
| **Single Parts (37)** | `30 / 37` (81.1%) | **`36 / 37` (97.3%, +16.2 pp)** | `118.3s → 103.2s` (**-12.8%**) | `554.7k → 432.2k` (**-22.1%**) | `1,731 → 1,506` (**-13.0%**) |
| **Hard Assemblies ≥10p (21)** | `7 / 21` (33.3%) | **`17 / 21` (81.0%, +47.7 pp)** | `168.7s → 157.4s` (**-6.7%**) | `666.7k → 620.0k` (**-7.0%**) | `4,212 → 3,587` (**-14.8%**) |
| **Holdout Split (96)** | `65 / 96` (67.7%) | **`86 / 96` (89.6%, +21.9 pp)** | `137.1s → 129.8s` (**-5.3%**) | `592.7k → 457.7k` (**-22.8%**) | `2,867 → 2,316` (**-19.2%**) |

- **Paired Win/Loss Matrix (106 tasks)**: Both Pass `65` | **Skill-Only Win `29`** | Base-Only Win `5` | Both Fail `7`.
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
