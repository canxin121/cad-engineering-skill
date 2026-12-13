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
| **All Tasks (106)** | `70 / 106` (66.0%) | **`106 / 106` (100.0%, +34.0 pp)** | `140.3s → 103.9s` (**-25.9%**) | `597.7k → 471.5k` (**-21.1%**) | `2,872 → 2,486` (**-13.4%**) |
| **Assemblies (69)** | `40 / 69` (58.0%) | **`69 / 69` (100.0%, +42.0 pp)** | `152.1s → 115.2s` (**-24.3%**) | `620.7k → 501.8k` (**-19.2%**) | `3,484 → 2,968` (**-14.8%**) |
| **Single Parts (37)** | `30 / 37` (81.1%) | **`37 / 37` (100.0%, +18.9 pp)** | `118.3s → 82.8s` (**-30.0%**) | `554.7k → 415.1k` (**-25.2%**) | `1,731 → 1,589` (**-8.2%**) |
| **Hard Assemblies ≥10p (21)** | `7 / 21` (33.3%) | **`21 / 21` (100.0%, +66.7 pp)** | `168.7s → 138.6s` (**-17.8%**) | `666.7k → 630.8k` (**-5.4%**) | `4,212 → 3,496` (**-17.0%**) |
| **Holdout Split (96)** | `65 / 96` (67.7%) | **`96 / 96` (100.0%, +32.3 pp)** | `137.1s → 102.9s` (**-24.9%**) | `592.7k → 468.6k` (**-21.0%**) | `2,867 → 2,451` (**-14.5%**) |

- **Paired Win/Loss Matrix (106 tasks)**: Both Pass `70` | **Skill-Only Win `36`** | **Base-Only Win `0`** | Both Fail `0`.
- **Cross-Agent Pilot (`agy` / `gemini-4-neon-high`, 3 hard tasks)**: `1 / 3` (33.3%) → **`3 / 3` (100%)**, `-27%` avg time, `-20%` total tokens, `-34%` output tokens.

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
