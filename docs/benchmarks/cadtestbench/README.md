# CADTestBench Detailed (200 Tasks) — Official Evaluation & Efficiency Report

[← Back to Main README](../../../README.md) · [MUSE 106-Task Report](../muse/README.md)

Evaluated across **all 200 official CADTestBench (`Detailed`) CadQuery tasks** (`baseline` vs. `with_skill`, 10 concurrent Codex workers, `gpt-6-luna`) using the official `cadtestbench evaluate` runner (`cadquery==2.8.0`, `cadquery-ocp==7.9.3.1.1`) across all **3,037 B-Rep unit assertions**, paired with end-to-end execution efficiency metrics (`Wall Time`, `Input Tokens`, `Output Tokens`, `Shell Cmds`).

## Official Full-200 Leaderboard & Efficiency Summary

| Model / Arm | Pass Rate (PR) | Requirement Score (RS) | Micro Tests (3,037) | Invalidity Rate (IR) | Wall Time (Mean / Med) | Input Tokens (Mean / P90) | Output Tokens (Mean / Med) | Shell Cmds (Mean / >4) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Paper `GPT-5.2` (ReAct) | `100/200` (50.0%) | 83.94% | `2,597/3,037` (85.5%) | 0.0% | — | — | — | — |
| Paper `Claude-4.6-Sonnet` (ReAct) | `121/200` (60.5%) | 87.97% | `2,699/3,037` (88.9%) | 0.0% | — | — | — | — |
| `gpt-6-luna` **Baseline** | `123/200` (61.5%) | 87.89% | `2,693/3,037` (88.7%) | 0.0% | `62.8s / 59.4s` | `68.0k / 112.3k` | `1,759 / 1,591` | `3.04` (`35/200`) |
| `gpt-6-luna` **With-Skill** | **`135/200` (67.5%)** | **`91.72%`** | **`2,789/3,037` (91.8%)** | **0.0%** | **`46.2s / 40.7s`** | **`54.9k / 71.0k`** | **`1,426 / 1,189`** | **`2.24` (`3/200`)** |
| **With-Skill vs. Baseline** | **+6.0 pp (+12)** | **+3.83 pp** | **+3.16 pp (+96)** | **0.0%** | **-26.4% (-31.5% med)** | **-19.2% (-36.8% P90)** | **-18.9% (-25.3% med)** | **-26.3% (-91.4% tail)** |

- **Head-to-Head (`baseline` vs. `with_skill`)**: **18 PASS wins vs. 6 PASS losses** (3:1 win ratio, net **+12** tasks).
- **Results artifact**: `results/cadtestbench/gpt-6-luna/detailed/summary.json` (reproducible via `experiments/run_cadtestbench_model.py`).

## Official 6-Category Assertion Breakdown (3,037 Assertions)

Every single CADTestBench verification category improves or holds at 100%:

| Category | Paper GPT-5.2 | Paper Sonnet-4.6 | `gpt-6-luna` Baseline | **`gpt-6-luna` With-Skill** | Delta vs. Baseline |
| :--- | :---: | :---: | :---: | :---: | :---: |
| `spatial_arrangement` | `117/144` (81.2%) | `126/144` (87.5%) | `122/144` (84.7%) | **`129/144` (89.6%)** | **+4.9 pp** |
| `volumetric_checks` | `377/480` (78.5%) | `391/480` (81.5%) | `408/480` (85.0%) | **`430/480` (89.6%)** | **+4.6 pp** |
| `dimensions_ratios` | `1,050/1,249` (84.1%) | `1,107/1,249` (88.6%) | `1,071/1,249` (85.7%) | **`1,127/1,249` (90.2%)** | **+4.5 pp** |
| `solid_shell_validity` | `238/251` (94.8%) | `246/251` (98.0%) | `242/251` (96.4%) | **`247/251` (98.4%)** | **+2.0 pp** |
| `topology_checks` | `531/623` (85.2%) | `545/623` (87.5%) | `560/623` (89.9%) | **`566/623` (90.9%)** | **+1.0 pp** |
| `geometry_types` | `284/290` (97.9%) | `284/290` (97.9%) | `290/290` (100.0%) | **`290/290` (100.0%)** | 0.0 pp (100%) |

## Breakdown by Prompt Solvability Slice

Because CADTestBench `Detailed` prompts are LLM-caption reconstructions from underlying CAD scripts, a subset of the 68 tasks where both paper `GPT-5.2` and `Claude-4.6-Sonnet` fail contain under-specified dimensions or prompt-vs-assertion contradictions. Grouping the 200 tasks by whether either upstream flagship passed highlights the true modeling gain on well-posed specifications:

| Slice | Paper GPT-5.2 | Paper Sonnet-4.6 | `gpt-6-luna` Baseline | **`gpt-6-luna` With-Skill** | Delta vs. Baseline |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **All Detailed (200)** | `100/200` (50.0%) | `121/200` (60.5%) | `123/200` (61.5%) | **`135/200` (67.5%)** | **+6.0 pp** |
| **Verified Solvable (132)** *(>=1 paper flagship passed)* | `100/132` (75.8%) | `121/132` (91.7%) | `112/132` (84.8%) | **`122/132` (92.4%)** | **+7.6 pp** |
| **Split-Hard Solvable (43)** *(1 flagship passed, 1 failed)* | `11/43` (25.6%) | `32/43` (74.4%) | `27/43` (62.8%) | **`36/43` (83.7%)** | **+20.9 pp** |
| **Standard Solvable (89)** *(both paper flagships passed)* | `89/89` (100.0%) | `89/89` (100.0%) | `85/89` (95.5%) | **`86/89` (96.6%)** | **+1.1 pp** |
| **Paper Both-Fail (68)** *(both GPT-5.2 & Sonnet-4.6 failed)* | `0/68` (0.0%) | `0/68` (0.0%) | `11/68` (16.2%) | **`13/68` (19.1%)** | **+2.9 pp** |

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
