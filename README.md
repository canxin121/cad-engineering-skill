# CAD Engineering Skill

[![Python 3.12+](https://img.shields.io/badge/python-3.12+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![CAD Backend](https://img.shields.io/badge/CAD-CadQuery%20%7C%20FreeCAD-0A7E8C)](#quick-start)
[![Benchmark](https://img.shields.io/badge/MUSE%20Official-3--Stage%20Funnel-2EA44F)](#benchmark-summary-muse-106-tasks)
[![Skill](https://img.shields.io/badge/skill-zero--dependency-success)](#quick-start)

Self-contained, zero-dependency **CAD engineering skill** (`skills/cad-engineering/`) for coding agents, paired with a deterministic OCCT geometry & physics verification CLI (`cad_kit.py`).

- **Drop-in Pure-General Agent Skill**: Compact, zero-overfitting `SKILL.md` (`10.7 KB`) + pure-general OCCT verifier (`24` universal checks, `0` domain-specific heuristics) + on-demand references; requires only Python stdlib and the host CAD kernel.
- **Deterministic OCCT Verification CLI**: Checks watertightness, manifoldness, pairwise interpenetration (`<= 1%`), disconnected components, coaxial mating holes, anti-tipping stability, and STEP round-trip validity, with optional `--render-views` visual self-audit.
- **Official MUSE 3-Stage Funnel Evaluation**: Scored strictly under the upstream [MUSE](https://dong7313.github.io/muse-benchmark/) 3-stage funnel (Stage 1 Sandbox → Stage 2 OCCT Geometry & No-Overlap → Stage 3 6-Category VLM Rubric) plus Wall Time, Input/Output Tokens, and Shell Commands — reaching **80.8% → 97.8%** (+17.0 pp) on `gpt-6-luna`, **77.7% → 96.4%** (+18.7 pp) on `deepseek-v4.1-flash-1214`.

## Quick Start

Copy `skills/cad-engineering/` into your agent's skills directory (e.g., `.claude/skills/`, `.codex/skills/`, or `.agents/skills/`). No repo-specific packages are needed.

```bash
python3 skills/cad-engineering/scripts/cad_kit.py doctor                  # Check available CAD backends
python3 skills/cad-engineering/scripts/cad_kit.py check-cq model.py       # Fast numeric geometry & assembly preflight
python3 skills/cad-engineering/scripts/cad_kit.py check-cq model.py --render  # Include 4-view orthographic + isometric PNG
```

## Benchmark Summary (MUSE 106 Tasks)

Evaluated across all **106 official MUSE CadQuery tasks** (`baseline` vs. `with_skill`, max 10 workers) using the **official MUSE 3-stage funnel** (Stage 1 Sandbox → Stage 2 OCCT Watertight/Manifold/`<=1%` Overlap-Free → Stage 3 Blind 6-Category VLM Rubric with Stage 1/2 zero-gating) plus execution efficiency (`Wall Time`, `Input Tokens`, `Output Tokens`, `Shell Cmds`):

- **Interactive Visual Hub**: [`docs/index.html`](docs/index.html) (offline side-by-side 106-task viewer)
- **Full Official 6-Category Rubric & 5-Slice Breakdowns**: [`docs/benchmarks/muse/README.md`](docs/benchmarks/muse/README.md)

| Model | Stage 1 Sandbox | Stage 2 OCCT Valid | Stage 3 Raw | Official Final Score | Wall Time | Input Tokens | Output Tokens | Shell Cmds | Gallery |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **`gpt-6-luna`** | `105/106` → **`106/106`** | `89/106` → **`106/106`** | `94.3%` → **`97.8%`** | `80.8%` → **`97.8%`** (+17.0 pp) | `197.6s → 86.2s` | `172.9k → 64.0k` | `4,970 → 3,614` | `4.0 → 2.8` | [HTML](docs/benchmarks/muse/gpt-6-luna/index.html) · [MD](docs/benchmarks/muse/gpt-6-luna/GALLERY.md) |
| **`deepseek-v4.1-flash-1214`** | `91/106` → **`104/106`** | `85/106` → **`104/106`** | `82.2%` → **`96.4%`** | `77.7%` → **`96.4%`** (+18.7 pp) | `340.4s → 141.8s` | `440.8k → 113.6k` | `43,648 → 25,515` | `10.7 → 3.4` | [HTML](docs/benchmarks/muse/deepseek-v4.1-flash-1214/index.html) · [MD](docs/benchmarks/muse/deepseek-v4.1-flash-1214/GALLERY.md) |

## Visual Highlights

Representative 3-column renders (**Official MUSE Reference | Baseline | With-Skill**). Browse all 106 tasks in [`docs/index.html`](docs/index.html).

**ABS Snap-Handle Comb** (`comb_snap_handle_abs`, 2 parts, `deepseek-v4.1-flash-1214`)

![ABS Snap-Handle Comb](docs/benchmarks/muse/deepseek-v4.1-flash-1214/comparisons/compare_comb_snap_handle_abs.png)

**CNC Study Desk with Lower Shelf** (`cnc_table_study_shelf`, 5 parts, `gpt-6-luna`)

![CNC Study Desk with Lower Shelf](docs/benchmarks/muse/gpt-6-luna/comparisons/compare_cnc_table_study_shelf.png)

**Hexagonal Tall Bar Stool** (`stool_hex_bar`, 13 parts, `gpt-6-luna`)

![Hexagonal Tall Bar Stool](docs/benchmarks/muse/gpt-6-luna/comparisons/compare_stool_hex_bar.png)

**Tall Multi-Tier Bookshelf** (`bookshelf`, 44 parts, `deepseek-v4.1-flash-1214`)

![Tall Multi-Tier Bookshelf](docs/benchmarks/muse/deepseek-v4.1-flash-1214/comparisons/compare_bookshelf.png)

## Reproducing Benchmarks

```bash
# Run 106-task MUSE generation (supports --runner codex or --runner claude)
python experiments/run_muse_model.py --runner codex --model gpt-6-luna --api-model gpt-6-luna --max-attempts 1 --workers 10

# Run official 3-stage MUSE evaluation & 6-category VLM rubric judge
python experiments/run_muse_official_eval.py --models gpt-6-luna --judge-runner codex --judge-model gpt-6-luna --judge-api-model gpt-6-luna --workers 10

# Rebuild docs/ galleries & READMEs, then run lint & unit tests
python scripts/build_docs_galleries.py
make lint && make compile-check && make test
```

## Repository Layout

```text
cad-engineering-skill/
├── skills/cad-engineering/    # Self-contained agent skill (SKILL.md, references/, scripts/cad_kit.py)
├── docs/                      # Offline visual hub (index.html) & 106-task benchmark gallery
├── experiments/               # Multi-benchmark adapters, runners & official 3-stage MUSE evaluator
├── scripts/                   # VTK B-rep renderer, ISO 4-view drawing renderer & docs builder
├── data/                      # Task catalogs & release manifests
└── tests/                     # Unit tests for toolkit & benchmark agnosticism (34 tests)
```
