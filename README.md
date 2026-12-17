# CAD Engineering Skill

[![Python 3.12+](https://img.shields.io/badge/python-3.12+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![CAD Backend](https://img.shields.io/badge/CAD-CadQuery%20%7C%20FreeCAD-0A7E8C)](#quick-start)
[![Benchmark](https://img.shields.io/badge/MUSE-106%2F106%20(100.0%25)-2EA44F)](#benchmark-summary-muse-106-tasks)
[![Skill](https://img.shields.io/badge/skill-zero--dependency-success)](#quick-start)

Self-contained, zero-dependency **CAD engineering skill** (`skills/cad-engineering/`) for coding agents, paired with a deterministic OCCT geometry & physics verification CLI (`cad_kit.py`).

- **Drop-in Agent Skill**: Concise 56-line `SKILL.md` + on-demand references; requires only Python stdlib and the host CAD kernel.
- **Deterministic Geometry & Assembly Preflight**: Checks watertightness, manifoldness, pairwise interpenetration (`<= 1%`), `DISCONNECTED_ASSEMBLY` per-part gap/`dxyz` vectors, coaxial mating holes, anti-tipping stability, and STEP round-trip validity with compact `~376 B` pass output.
- **Benchmark-Agnostic**: Zero benchmark-specific leakage (`35/35` unit tests), achieving **106/106 (100.0%)** on `gpt-6.2-sol`, **106/106 (100.0%)** on `gpt-6-luna`, **104/106 (98.1%)** on `deepseek-v4.1-flash-1214` on the full 106-task [MUSE](https://dong7313.github.io/muse-benchmark/) benchmark.

## Quick Start

Copy `skills/cad-engineering/` into your agent's skills directory (e.g., `.claude/skills/`, `.codex/skills/`, or `.agents/skills/`). No repo-specific packages are needed.

```bash
python3 skills/cad-engineering/scripts/cad_kit.py doctor                  # Check available CAD backends
python3 skills/cad-engineering/scripts/cad_kit.py check-cq model.py       # Fast numeric geometry & assembly preflight
python3 skills/cad-engineering/scripts/cad_kit.py check-cq model.py --render  # Include 4-view orthographic + isometric PNG
```

## Benchmark Summary (MUSE 106 Tasks)

Evaluated across all **106 official MUSE CadQuery tasks** (`fresh_pass@3_no_resume`, `baseline` vs. `with_skill`, max 10 workers) under both deterministic OCCT physics preflight and the official 3-stage VLM rubric funnel:

- **Interactive Multi-Model Visual Hub**: [`docs/index.html`](docs/index.html) (offline side-by-side 106-task viewer)
- **Full 5-Slice & 6-Category Breakdowns**: [`docs/benchmarks/muse/README.md`](docs/benchmarks/muse/README.md)

| Model | Preflight Pass@1 | Preflight Pass@3 | Official Rubric (`sample_1`) | Official Rubric (`Pass@3`) | Time / Input Tok Δ | Gallery |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **`gpt-6.2-sol`** | `80/106` → **`102/106`** | `85/106` → **`106/106`** (+19.8 pp) | `74.5%` → **`75.2%`** | `78.6%` → **`75.3%`** | `-19.2%` / `-8.0%` | [HTML](docs/benchmarks/muse/gpt-6.2-sol/index.html) · [MD](docs/benchmarks/muse/gpt-6.2-sol/GALLERY.md) |
| **`gpt-6-luna`** | `44/106` → **`88/106`** | `65/106` → **`106/106`** (+38.7 pp) | `53.9%` → **`65.7%`** | `63.4%` → **`71.4%`** | `-21.2%` / `-26.0%` | [HTML](docs/benchmarks/muse/gpt-6-luna/index.html) · [MD](docs/benchmarks/muse/gpt-6-luna/GALLERY.md) |
| **`deepseek-v4.1-flash-1214`** | `56/106` → **`94/106`** | `93/106` → **`104/106`** (+10.4 pp) | `59.3%` → **`87.9%`** | `90.6%` → **`97.3%`** | `-43.7%` / `-72.2%` | [HTML](docs/benchmarks/muse/deepseek-v4.1-flash-1214/index.html) · [MD](docs/benchmarks/muse/deepseek-v4.1-flash-1214/GALLERY.md) |

## Visual Highlights

Representative 3-column renders (**Official MUSE Reference | Baseline | With-Skill**). Browse all 106 tasks in [`docs/index.html`](docs/index.html).

**Tall Multi-Tier Bookshelf** (`bookshelf`, 44 parts)

![Tall Multi-Tier Bookshelf](docs/benchmarks/muse/gpt-6.2-sol/comparisons/compare_bookshelf.png)

**Double-Back Dining Chair** (`chair_3_double_back`, 28 parts)

![Double-Back Dining Chair](docs/benchmarks/muse/gpt-6.2-sol/comparisons/compare_chair_3_double_back.png)

**Over-the-Door Hook Rack** (`over_the_door_hook`, 21 parts)

![Over-the-Door Hook Rack](docs/benchmarks/muse/gpt-6.2-sol/comparisons/compare_over_the_door_hook.png)

**Twisted Wave Organic Vase** (`vase_wave_twist`, 1 part)

![Twisted Wave Organic Vase](docs/benchmarks/muse/gpt-6.2-sol/comparisons/compare_vase_wave_twist.png)

## Reproducing Benchmarks

```bash
# Run 106-task MUSE generation (supports --runner codex or --runner claude)
python experiments/run_muse_model.py --runner codex --model gpt-6.2-sol --workers 10
python experiments/run_muse_model.py --runner claude --model deepseek-v4.1-flash-1214 --api-model deepseek/deepseek-v4.1-flash --workers 10

# Run official 3-stage MUSE evaluation & 6-category VLM rubric judge
python experiments/run_muse_official_eval.py --models deepseek-v4.1-flash-1214 --judge-runner claude --judge-model deepseek-v4.1-flash-1214 --workers 10

# Rebuild docs/ galleries & READMEs, then run lint & unit tests
python scripts/build_docs_galleries.py
make lint && make compile-check && make test
```

## Repository Layout

```text
cad-engineering-skill/
├── skills/cad-engineering/    # Self-contained agent skill (SKILL.md, references/, scripts/cad_kit.py)
├── docs/                      # Offline multi-model hub (index.html) & per-model 106-task galleries
├── experiments/               # Multi-benchmark adapters, runners & official 3-stage MUSE evaluator
├── scripts/                   # VTK B-rep renderer, ISO 4-view drawing renderer & docs builder
├── data/                      # Task catalogs & release manifests
└── tests/                     # Unit tests for toolkit & benchmark agnosticism (35 tests)
```
