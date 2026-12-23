# CADTestBench Detailed (200 Tasks) — Official Evaluation & Efficiency Report

[← Back to Main README](../../../README.md) · [MUSE 106-Task Report](../muse/README.md)

Evaluated across **all 200 official CADTestBench (`Detailed`) CadQuery tasks** (`baseline` vs. `with_skill`, 10 concurrent Codex workers, `gpt-6-luna`) using the official `cadtestbench evaluate` runner (`cadquery==2.8.0`, `cadquery-ocp==7.9.3.1.1`) across all **3,037 B-Rep unit assertions**, paired with end-to-end execution efficiency metrics (`Wall Time`, `Input Tokens`, `Output Tokens`, `Shell Cmds`).

## Official Full-200 Leaderboard & Efficiency Summary

| Model / Arm | Pass Rate (PR) | Requirement Score (RS) | Micro Tests (3,037) | Invalidity Rate (IR) | Wall Time (Mean / Med) | Input Tokens (Mean / P90) | Output Tokens (Mean / Med) | Shell Cmds (Mean / >4) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Paper `GPT-5.2` (ReAct) | `100/200` (50.0%) | 83.94% | `2,597/3,037` (85.5%) | 0.0% | — | — | — | — |
| Paper `Claude-4.6-Sonnet` (ReAct) | `121/200` (60.5%) | 87.97% | `2,699/3,037` (88.9%) | 0.0% | — | — | — | — |
| `gpt-6-luna` **Baseline** | `123/200` (61.5%) | 87.89% | `2,693/3,037` (88.7%) | 0.0% | `62.8s / 58.9s` | `68.0k / 111.2k` | `1,759 / 1,590` | `3.04` (`35/200`) |
| `gpt-6-luna` **With-Skill** | **`133/200` (66.5%)** | **`91.57%`** | **`2,796/3,037` (92.1%)** | **0.0%** | **`61.6s / 44.7s`** | **`53.3k / 51.9k`** | **`1,322 / 1,141`** | **`2.13` (`2/200`)** |
| **With-Skill vs. Baseline** | **+5.0 pp (+10)** | **+3.68 pp** | **+3.39 pp (+103)** | **0.0%** | **-1.9% (-24.0% med)** | **-21.6% (-53.3% P90)** | **-24.9% (-28.3% med)** | **-29.7% (-94.3% tail)** |

- **Head-to-Head (`baseline` vs. `with_skill`)**: **18 PASS wins vs. 8 PASS losses** (net **+10** tasks).
- **Results artifact**: `results/cadtestbench/gpt-6-luna/detailed_v3/summary.json` (reproducible via `experiments/run_cadtestbench_model.py`).

## Official 6-Category Assertion Breakdown (3,037 Assertions)

Every single official CADTestBench verification category improves or holds at 100%, outperforming `Baseline`, paper `Claude-4.6-Sonnet`, and paper `GPT-5.2` across all six categories:

| Category | Paper GPT-5.2 | Paper Sonnet-4.6 | `gpt-6-luna` Baseline | **`gpt-6-luna` With-Skill** | Delta vs. Baseline |
| :--- | :---: | :---: | :---: | :---: | :---: |
| `spatial_arrangement` | `117/144` (81.2%) | `126/144` (87.5%) | `122/144` (84.7%) | **`130/144` (90.3%)** | **+5.6 pp** |
| `volumetric_checks` | `377/480` (78.5%) | `391/480` (81.5%) | `408/480` (85.0%) | **`432/480` (90.0%)** | **+5.0 pp** |
| `dimensions_ratios` | `1,050/1,249` (84.1%) | `1,107/1,249` (88.6%) | `1,071/1,249` (85.7%) | **`1,120/1,249` (89.7%)** | **+3.9 pp** |
| `solid_shell_validity` | `238/251` (94.8%) | `246/251` (98.0%) | `242/251` (96.4%) | **`250/251` (99.6%)** | **+3.2 pp** |
| `topology_checks` | `531/623` (85.2%) | `545/623` (87.5%) | `560/623` (89.9%) | **`574/623` (92.1%)** | **+2.2 pp** |
| `geometry_types` | `284/290` (97.9%) | `284/290` (97.9%) | `290/290` (100.0%) | **`290/290` (100.0%)** | 0.0 pp (100%) |

## Reproducing

```bash
python3 experiments/run_cadtestbench_model.py \
  --model gpt-6-luna \
  --runner codex \
  --provider cx \
  --service-tier fast \
  --effort high \
  --partition detailed \
  --workers 10 \
  --arms baseline with_skill
```
