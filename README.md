# CAD Engineering Skill

[![Python 3.12+](https://img.shields.io/badge/python-3.12+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![CAD Backend](https://img.shields.io/badge/CAD-CadQuery%20%7C%20FreeCAD-0A7E8C)](#quick-start)
[![Benchmark](https://img.shields.io/badge/MUSE%20Official-3--Stage%20Funnel-2EA44F)](#benchmark-summary-muse-106-tasks)
[![Skill](https://img.shields.io/badge/skill-zero--dependency-success)](#quick-start)

Self-contained, zero-dependency **CAD engineering skill** (`skills/cad-engineering/`) for coding agents, paired with a deterministic OCCT geometry & physics verification CLI (`cad_kit.py`).

- **Drop-in Pure-General Agent Skill**: Compact, zero-overfitting `SKILL.md` (`18.7 KB`) + pure-general OCCT verifier (`22` universal checks, `0` domain-specific heuristics) + on-demand references; requires only Python stdlib and the host CAD kernel.
- **Deterministic OCCT Verification CLI**: Checks watertightness, manifoldness, pairwise interpenetration (`<= 1%`), disconnected components, coaxial mating holes, anti-tipping stability, and STEP round-trip validity, with optional `--render-views` visual self-audit.
- **Official MUSE 3-Stage Funnel Evaluation**: Scored strictly under the upstream [MUSE](https://dong7313.github.io/muse-benchmark/) 3-stage funnel (Stage 1 Sandbox → Stage 2 OCCT Geometry & No-Overlap → Stage 3 6-Category VLM Rubric) plus Wall Time, Input/Output Tokens, and Shell Commands — reaching **97.0%** `1-Try` / **98.0%** `≤3-Try` on `deepseek-v4.1-flash-1214`.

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
- **Current Skill Version (`v13`, `18.7 KB`)**: Pure-general `SKILL.md` updated with sharpened open-frame & multi-tier side-frame topology rules (visually verified on `chair_3_double_back` and `over_the_door_hook` below). The 106-task table below reflects the completed pure-general `v5` full-106 run; full-106 `v13` re-benchmark is queued next.

| Model | Stage 1 Sandbox (`≤3-Try`) | Stage 2 OCCT Valid (`≤3-Try`) | Official Final Score (`1-Try`) | Official Final Score (`≤3-Try`) | Wall Time Δ | Input Tok Δ | Output Tok Δ | Shell Cmds Δ | Gallery |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **`deepseek-v4.1-flash-1214`** | `97/106` → **`106/106`** | `97/106` → **`106/106`** | `59.3%` → **`97.0%`** | `90.6%` → **`98.0%`** | `-45.6%` | `-78.7%` | `-33.5%` | `-82.7%` | [HTML](docs/benchmarks/muse/deepseek-v4.1-flash-1214/index.html) · [MD](docs/benchmarks/muse/deepseek-v4.1-flash-1214/GALLERY.md) |

## Visual Highlights

Representative 3-column renders (**Official MUSE Reference | Baseline | With-Skill**). Browse all 106 tasks in [`docs/index.html`](docs/index.html).

**Tall Multi-Tier Bookshelf** (`bookshelf`, 44 parts)

![Tall Multi-Tier Bookshelf](docs/benchmarks/muse/deepseek-v4.1-flash-1214/comparisons/compare_bookshelf.png)

**Double-Back Dining Chair** (`chair_3_double_back`, 28 parts — `v13` verified preview; full-106 `v5` render preserved in `docs/benchmarks/muse/`)

![Double-Back Dining Chair](docs/assets/v13_preview/compare_chair_3_double_back.png)

**Over-the-Door Hook Rack** (`over_the_door_hook`, 21 parts — `v13` verified preview; full-106 `v5` render preserved in `docs/benchmarks/muse/`)

![Over-the-Door Hook Rack](docs/assets/v13_preview/compare_over_the_door_hook.png)

**Twisted Wave Organic Vase** (`vase_wave_twist`, 1 part)

![Twisted Wave Organic Vase](docs/benchmarks/muse/deepseek-v4.1-flash-1214/comparisons/compare_vase_wave_twist.png)

## Reproducing Benchmarks

```bash
# Run 106-task MUSE generation (supports --runner codex or --runner claude)
python experiments/run_muse_model.py --runner claude --model deepseek-v4.1-flash-1214 --api-model deepseek/deepseek-v4.1-flash --workers 10

# Run official 3-stage MUSE evaluation & 6-category VLM rubric judge
python experiments/run_muse_official_eval.py --models deepseek-v4.1-flash-1214 --judge-runner claude --judge-model deepseek-v4.1-flash-1214 --judge-api-model deepseek/deepseek-v4.1-flash --workers 10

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
└── tests/                     # Unit tests for toolkit & benchmark agnosticism (35 tests)
```
