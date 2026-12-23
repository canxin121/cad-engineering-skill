# CAD Engineering Skill

[![Python 3.12+](https://img.shields.io/badge/python-3.12+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![CAD Backend](https://img.shields.io/badge/CAD-CadQuery%20%7C%20FreeCAD-0A7E8C)](#quick-start)
[![MUSE](https://img.shields.io/badge/MUSE%20106-97.8%25%20(+17.0pp)-2EA44F)](#benchmark-summary)
[![CADTestBench](https://img.shields.io/badge/CADTestBench%20200-66.5%25%20PR%20%7C%2091.6%25%20RS-0969DA)](#cadtestbench-detailed-200-tasks)
[![Skill](https://img.shields.io/badge/skill-zero--dependency-success)](#quick-start)

Self-contained, zero-dependency **CAD engineering skill** (`skills/cad-engineering/`) for coding agents, paired with a deterministic OCCT geometry & physics verification CLI (`cad_kit.py`).

- **Drop-in Pure-General Agent Skill**: Unified, benchmark-agnostic `SKILL.md` (`13.5 KB`) + pure-general static/OCCT verifier (`cad_kit.py`, scale-adaptive from unit/meter parts to mm-scale multi-body assemblies) + on-demand references; requires only Python stdlib and the host CAD kernel.
- **Deterministic OCCT Verification CLI**: Checks watertightness, manifoldness, pairwise interpenetration (`<= 1%`), disconnected components, single-part topology (`faces`/`edges`/`vertices`/`surfaces`/`cyl_radii`), coaxial mating holes, anti-tipping stability, CadQuery kernel pitfalls (`.extrude(d, both=True)`, `.cutBlind(+d)`, unfiltered `.edges().fillet()`), and STEP round-trip validity, with optional `--render-views` visual self-audit.
- **Proven Across Two Distinct Benchmarks**:
  - **[MUSE](https://dong7313.github.io/muse-benchmark/) (106 multi-part & single-part tasks, 3-stage funnel)**: **80.8% → 97.8%** (+17.0 pp; unified `HEAD` skill re-validated at **96.7%** gated / **97.6%** raw) on `gpt-6-luna`, **77.7% → 96.4%** (+18.7 pp) on `deepseek-v4.1-flash-1214`, cutting latency and input tokens dramatically.
  - **CADTestBench Detailed (200 official B-Rep unit-tested tasks, 3,037 assertions)**: **61.5% → 66.5% PR** (+5.0 pp), **87.89% → 91.57% RS** (+3.68 pp), and **88.7% → 92.1% Micro** (+103 assertions) on `gpt-6-luna` (surpassing paper `Claude-4.6-Sonnet` `60.5% / 87.97%` and `GPT-5.2` `50.0% / 83.94%`), while cutting median wall time by **24.0%**, mean/P90 input tokens by **21.6% / 53.3%**, output tokens by **24.9%**, and shell commands by **29.7%**.

## Quick Start

Copy `skills/cad-engineering/` into your agent's skills directory (e.g., `.claude/skills/`, `.codex/skills/`, or `.agents/skills/`). No repo-specific packages are needed.

```bash
python3 skills/cad-engineering/scripts/cad_kit.py doctor                            # Check available CAD backends
python3 skills/cad-engineering/scripts/cad_kit.py check-cq model.py               # Fast numeric geometry & assembly preflight
python3 skills/cad-engineering/scripts/cad_kit.py check-cq model.py --mode single # Single-part B-Rep topology & volume preflight
python3 skills/cad-engineering/scripts/cad_kit.py check-cq model.py --render-views ./cad_views  # Include 4-view PNGs
```

## Benchmark Summary

### MUSE (106 Tasks)

Evaluated across all **106 official MUSE CadQuery tasks** (`baseline` vs. `with_skill`, max 10 workers) using the **official MUSE 3-stage funnel** (Stage 1 Sandbox → Stage 2 OCCT Watertight/Manifold/`<=1%` Overlap-Free → Stage 3 Blind 6-Category VLM Rubric with Stage 1/2 zero-gating) plus execution efficiency (`Wall Time`, `Input Tokens`, `Output Tokens`, `Shell Cmds`):

- **Interactive Visual Hub**: [`docs/index.html`](docs/index.html) (offline side-by-side 106-task viewer)
- **Full Official 6-Category Rubric & 5-Slice Breakdowns**: [`docs/benchmarks/muse/README.md`](docs/benchmarks/muse/README.md)

| Model | Stage 1 Sandbox | Stage 2 OCCT Valid | Stage 3 Raw | Official Final Score | Wall Time | Input Tokens | Output Tokens | Shell Cmds | Gallery |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **`gpt-6-luna`** | `105/106` → **`106/106`** | `89/106` → **`106/106`** | `94.3%` → **`97.8%`** | `80.8%` → **`97.8%`** (+17.0 pp) | `197.6s → 86.2s` | `172.9k → 64.0k` | `4,970 → 3,614` | `4.0 → 2.8` | [HTML](docs/benchmarks/muse/gpt-6-luna/index.html) · [MD](docs/benchmarks/muse/gpt-6-luna/GALLERY.md) |
| **`deepseek-v4.1-flash-1214`** | `91/106` → **`104/106`** | `85/106` → **`104/106`** | `82.2%` → **`96.4%`** | `77.7%` → **`96.4%`** (+18.7 pp) | `340.4s → 141.8s` | `440.8k → 113.6k` | `43,648 → 25,515` | `10.7 → 3.4` | [HTML](docs/benchmarks/muse/deepseek-v4.1-flash-1214/index.html) · [MD](docs/benchmarks/muse/deepseek-v4.1-flash-1214/GALLERY.md) |

> Full-106 MUSE re-validation with the latest unified `SKILL.md` on `gpt-6-luna`: **106/106** Stage 1, **105/106** Stage 2 (`99.1%`), **97.6%** Stage 3 Raw, **96.7%** Official Final Score (+15.9 pp vs. baseline `80.8%`), `140.4s` wall time (`-28.9%`), `94.1k` input tokens (`-45.6%`), `4,188` output tokens (`-15.7%`), `3.4` shell cmds (`-15.8%`).

### CADTestBench Detailed (200 Tasks)

Evaluated across all **200 official CADTestBench (`Detailed`) CadQuery tasks** (`3,037` deterministic B-Rep assertions across 6 official categories, `baseline` vs. `with_skill`, 10 workers) using the official `cadtestbench evaluate` runner:

- **Full Official 6-Category & Efficiency Report**: [`docs/benchmarks/cadtestbench/README.md`](docs/benchmarks/cadtestbench/README.md)

| Model / Arm | Pass Rate (PR) | Requirement Score (RS) | Micro Tests (3,037) | Invalidity Rate (IR) | Wall Time (Mean / Med) | Input Tokens (Mean / P90) | Output Tokens | Shell Cmds |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Paper `GPT-5.2` (ReAct) | `100/200` (50.0%) | `83.94%` | `2,597/3,037` (85.5%) | `0.0%` | — | — | — | — |
| Paper `Claude-4.6-Sonnet` (ReAct) | `121/200` (60.5%) | `87.97%` | `2,699/3,037` (88.9%) | `0.0%` | — | — | — | — |
| **`gpt-6-luna`** (`Base → Skill`) | `61.5%` → **`66.5%`** (+5.0 pp) | `87.89%` → **`91.57%`** (+3.68 pp) | `88.7%` → **`92.1%`** (+103) | `0.0%` → **`0.0%`** | `62.8s → 61.6s` (`med 58.9s → 44.7s`) | `68.0k → 53.3k` (`P90 -53.3%`) | `1,759 → 1,322` | `3.04 → 2.13` |

Every single official CADTestBench assertion category improves or remains at 100% (`spatial_arrangement +5.6 pp`, `volumetric_checks +5.0 pp`, `dimensions_ratios +3.9 pp`, `solid_shell_validity +3.2 pp` to `99.6%`, `topology_checks +2.2 pp`, `geometry_types 100.0%`), with **18 PASS wins vs. 8 PASS losses** (net `+10` tasks) and `0.0%` invalidity rate.

## Reproducing Benchmarks

```bash
# Run 106-task MUSE generation (supports --runner codex or --runner claude)
python experiments/run_muse_model.py --runner codex --model gpt-6-luna --api-model gpt-6-luna --max-attempts 1 --workers 10

# Run official 3-stage MUSE evaluation & 6-category VLM rubric judge
python experiments/run_muse_official_eval.py --models gpt-6-luna --judge-runner codex --judge-model gpt-6-luna --judge-api-model gpt-6-luna --workers 10

# Run 200-task CADTestBench (Detailed) generation + official `cadtestbench evaluate`
python experiments/run_cadtestbench_model.py --runner codex --model gpt-6-luna --provider cx --service-tier fast --effort high --partition detailed --workers 10

# Rebuild docs/ galleries & READMEs, then run lint & unit tests
python scripts/build_docs_galleries.py
make lint && make compile-check && uv run python -m unittest tests/test_toolkit.py -q
```

## Repository Layout

```text
cad-engineering-skill/
├── skills/cad-engineering/    # Self-contained agent skill (SKILL.md, references/, scripts/cad_kit.py)
├── docs/                      # Offline visual hub (index.html), MUSE 106-task gallery & CADTestBench 200-task report
├── experiments/               # Multi-benchmark adapters, runners & official MUSE / CADTestBench evaluators
├── scripts/                   # VTK B-rep renderer, ISO 4-view drawing renderer & docs builder
├── data/                      # Task catalogs & release manifests
└── tests/                     # Unit tests for toolkit & benchmark agnosticism (38 toolkit tests)
```
