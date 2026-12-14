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

Full run across **all 106 MUSE CadQuery tasks** (`codex` + `gpt-6-luna`, `high` reasoning effort), evaluated symmetrically for both `baseline` and `with_skill` with up to **3 fresh attempts from scratch** (`pass@3`, clean working directory per attempt, no session resume, stopping on first pass):

| Slice | Baseline `pass@1` → `pass@3` | With-Skill `pass@1` → `pass@3` | Avg Attempts (Base → Skill) | Wall Time (Base → Skill) | Input Tokens (Base → Skill) | Output Tokens (Base → Skill) | Shell Cmds (Base → Skill) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **All Tasks (106)** | `61/106` (57.5%) → `78/106` (73.6%) | **`97/106` (91.5%) → `106/106` (100.0%, +26.4 pp)** | `1.72 → 1.09` | `325.3s → 160.9s` (**-50.5%**) | `998.0k → 519.8k` (**-47.9%**) | `4,812 → 2,864` (**-40.5%**) | `7.74 → 3.69` (**-52.3%**) |
| **Assemblies (69)** | `34/69` (49.3%) → `46/69` (66.7%) | **`61/69` (88.4%) → `69/69` (100.0%, +33.3 pp)** | `1.88 → 1.12` | `306.9s → 157.7s` (**-48.6%**) | `1,207.9k → 581.4k` (**-51.9%**) | `6,292 → 3,553` (**-43.5%**) | `8.91 → 4.16` (**-53.3%**) |
| **Single Parts (37)** | `27/37` (73.0%) → `32/37` (86.5%) | **`36/37` (97.3%) → `37/37` (100.0%, +13.5 pp)** | `1.41 → 1.05` | `359.6s → 166.8s` (**-53.6%**) | `606.5k → 405.1k` (**-33.2%**) | `2,053 → 1,580` (**-23.0%**) | `5.54 → 2.81` (**-49.3%**) |
| **Hard Assemblies ≥10p (21)** | `7/21` (33.3%) → `9/21` (42.9%) | **`14/21` (66.7%) → `21/21` (100.0%, +57.1 pp)** | `2.29 → 1.33` | `370.2s → 226.3s` (**-38.9%**) | `1,516.2k → 834.0k` (**-45.0%**) | `8,183 → 5,460` (**-33.3%**) | `11.00 → 5.95` (**-45.9%**) |
| **Holdout Split (96)** | `58/96` (60.4%) → `73/96` (76.0%) | **`90/96` (93.8%) → `96/96` (100.0%, +24.0 pp)** | `1.67 → 1.07` | `327.0s → 155.1s` (**-52.6%**) | `973.5k → 494.0k` (**-49.3%**) | `4,701 → 2,631` (**-44.0%**) | `7.59 → 3.48` (**-54.2%**) |

- **Paired Win/Loss (`pass@3`, 106 tasks)**: Both Pass `78` | **Skill-Only Win `28`** | Base-Only Win `0` | Both Fail `0`.
- **Paired Win/Loss (`pass@1`, 106 tasks)**: Both Pass `57` | **Skill-Only Win `40`** | Base-Only Win `4` | Both Fail `5`.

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
