---
name: cad-engineering
description: Verification-driven mechanical CAD workflow for CadQuery and FreeCAD covering assemblies, parametric modeling, drawing reconstruction, and CAM/FEM pipelines with zero-dependency local checks (`scripts/cad_kit.py`).
---

# CAD Engineering Methodology (Fast-Path)

3-stage workflow: **1. Plan & Code Directly -> 2. Numeric Verify (`cad_kit.py`) -> 3. Patch Locally & Persist** (load a reference only when triggered below).

## Core Modeling Rules (Self-Contained Default)

- **Plan first (5–8 lines)**: Lock datum (`Z = 0` ground, symmetry planes), part/feature breakdown, and exact output paths (`.py`, `.FCStd`, `.csv`, `.step`, `.nc`).
- **CadQuery**: Centralize driving dimensions in top-level constants; export module-level `result` as `cq.Compound` (multi-part) or `cq.Workplane`/`cq.Solid` (single part)—**never raw `cq.Assembly`**. Share global datums across assembly parts, subtract all entering tenons/pins for zero overlap (`<= 1%`), derive coaxial holes from shared coordinate tables, add `>= 0.2 mm` margin to through-cuts, and `import math` explicitly with zero GUI calls. For dense/twisted hollow lofts (`>= 12` layers), NEVER use `makeLoft(ruled=False)` + `outer.cut(inner)` (hangs OCCT >60s); loft open outer/inner skins via `BRepOffsetAPI_ThruSections(False, True)` + planar bottom/rim faces + `BRepBuilderAPI_Sewing` -> `MakeSolid` (~3s).
- **FreeCAD**: Place all `PartDesign` features inside a `PartDesign::Body`; keep sketches fully constrained (`DOF == 0`); attach to origin/datum planes + `AttachmentOffset` (never fragile `FaceN`); always `FreeCAD.openDocument(...)` when editing an existing `.FCStd`; call `doc.recompute()` before `save()`/`saveAs()` with zero `Error`/`Invalid` objects.

## On-Demand Reference Routing (Do NOT Read by Default)

**Standard CadQuery assemblies and single parts**: Code directly from this `SKILL.md`—do **not** read `references/` or run `ls`. Read **at most 1** matching reference ONLY when triggered:

| Trigger | Reference Path |
| :--- | :--- |
| Engineering drawing reconstruction | `references/03-engineering-drawing-reconstruction.md` |
| CAM, FEM, TechDraw, or specialized workbenches | `references/04-downstream-cam-fem.md` |
| Complex freeform/sweeps/gears or advanced FreeCAD features | `references/02-parametric-feature-modeling.md` |
| Complex kinematic joints/mechanisms or DFM/shell edge cases | `references/01-assembly-and-kinematics.md` |
| First `check-cq` / `check-fc` fails with non-obvious errors | Matching reference above |

## Verification Commands (`scripts/cad_kit.py`)

Skip `doctor` and `--help` when Python/FreeCAD paths are already known (use `doctor` only if paths are unknown, or `inspect <file>` for zero-dependency archive inspection).

```bash
# CadQuery fast-path (numeric-only default; omit --render-views; never pass --pretty)
python3 <skill_dir>/scripts/cad_kit.py check-cq <m.py> --python <py> --mode {assembly|single} --expected-solids <N> --target-bbox <dx,dy,dz> [--no-stability] [--export-step /tmp/out.step]

# FreeCAD (static check on <script.py> in <50 ms, then verify output .FCStd)
python3 <skill_dir>/scripts/cad_kit.py check-fc <target.FCStd|script.py> --expect-mode <mode> [--python <py>] [--base <pre.FCStd>] [--precondition] [--check-csv result.csv]
```

- **Fast-path visual skip**: For standard orthogonal/prismatic/plate assemblies and standard parts, run numeric-only `check-cq` first (no `--render-views`). If `pass_preflight: true`, `actionable_fixes: []`, `overlaps: 0`, zero unpaired coaxial holes, and `step_reimport_ok: true`, **deliver immediately and skip rendering/image inspection**.
- **Visual escalation (`--render-views /tmp/cad_views`)**: Append `--render-views /tmp/cad_views` and inspect only `/tmp/cad_views/overview.png` ONLY when: (1) numeric checks fail/warn and spatial debugging is needed; (2) complex freeform, twisted lofts, organic shapes, or curved pipes where BBox cannot represent geometry; or (3) the user explicitly requests rendered views. Never run `which convert` or manually convert SVGs.
- **Built-in checks & flags**: Pass `--expected-solids` and `--target-bbox` together on the first run; put temporary views/STEP exports in `/tmp/`; pass `--no-stability` for wall-mounted, over-door, or hanging parts not resting on `Z = 0`. Rely on built-in `export_smoke_test.step_reimport_ok` and `assembly.coaxial_holes`—never write ad-hoc OCP check scripts.
- **Modes & exit codes**: `--expect-mode` accepts `partdesign|part|sketch|assembly|cam|fem|techdraw|mesh|measure|appearance|spreadsheet|cloudpoint|auto`. Keep default compact JSON (never `--pretty`; `--full` only if needed). Exit `0` = pass; `1` = fix `actionable_fixes`; `2` = kernel unavailable (pass `--python <py>`).

## Repair & Persistence Discipline

- **Patch locally (max 2 rounds)**: Fix only exact failing coordinates, interference pairs, sketch DOF, or invalid features from `actionable_fixes`; never blind full-file rewrites. Stop once checks pass and geometry matches spec.
- **Persist cleanly**: Call `doc.recompute()` before saving `.FCStd` with zero `Error`/`Invalid` objects; delete temporary helper solids; verify all contracted output paths exist.
