---
name: cad-engineering
description: Verification-driven mechanical CAD workflow for CadQuery and FreeCAD covering assemblies, parametric modeling, drawing reconstruction, and CAM/FEM pipelines with zero-dependency local checks (`scripts/cad_kit.py`).
---

# CAD Engineering Methodology (Fast-Path)

3-stage workflow: **1. Plan & Code Directly -> 2. Numeric Verify (`cad_kit.py`) -> 3. Patch Locally & Persist** (start writing `solution.py` immediately after reading this file; do **not** run exploratory `ls`/`rg`/`pwd` or read `references/` for standard CadQuery parts/assemblies).

## Core Modeling Rules (Self-Contained Default)

- **Plan first (5–8 lines)**: Lock datum (`Z = 0` ground, symmetry planes), part/feature breakdown, and exact output paths (`.py`, `.FCStd`, `.csv`, `.step`, `.nc`).
- **CadQuery — Structure & Assemblies**: Centralize driving dimensions in top-level constants; export module-level `result` as `cq.Compound` (multi-part) or `cq.Workplane`/`cq.Solid` (single part)—**never raw `cq.Assembly`**. Share global datums across parts; for interlocking/mortise-tenon joints (especially sloped/radial legs), build the mortise by exact boolean subtraction of the entering solid (`receiver = receiver.cut(entering_part)` with **0 mm nominal clearance**—do NOT add `> 0.10 mm` clearance shells that disconnect angled joints); derive coaxial holes from shared coordinate tables; add `>= 0.2 mm` margin to through-cuts; `import math` explicitly with zero GUI calls.
- **CadQuery — Vessels & Lofts**:
  - **Axisymmetric vessels/vases/cups (circular profile, no twist/ripple)**: ALWAYS build a closed 2D wall-thickness profile on `"XZ"` (outer spline/lines -> top rim -> inner profile -> inner floor -> axis -> flat outer base) and `.revolve(360, (0, 0, 0), (0, 1, 0))` — instant (`<0.2s`), 1-shot watertight; **never use loft/sewing for axisymmetric shapes**.
  - **Non-axisymmetric dense/twisted/rippled hollow lofts (`>= 12` layers)**: NEVER use `makeLoft(ruled=False)` + `outer.cut(inner)` (hangs OCCT `>60s`); loft open outer/inner skins via `BRepOffsetAPI_ThruSections(False, True)` + planar bottom/rim faces + `BRepBuilderAPI_Sewing` -> `BRepBuilderAPI_MakeSolid`, and fix inverted orientation (`if s.Volume() < 0: s = cq.Solid(s.wrapped.Reversed())`).
- **FreeCAD**: Place all `PartDesign` features inside a `PartDesign::Body`; keep sketches fully constrained (`DOF == 0`); attach to origin/datum planes + `AttachmentOffset` (never fragile `FaceN`); always `FreeCAD.openDocument(...)` when editing an existing `.FCStd`; call `doc.recompute()` before `save()`/`saveAs()` with zero `Error`/`Invalid` objects.

## On-Demand Reference Routing (Do NOT Read by Default)

Read **at most 1** matching reference ONLY when triggered:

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
- **Visual escalation (`--render-views /tmp/cad_views`)**: Append `--render-views /tmp/cad_views` and inspect only `/tmp/cad_views/overview.png` ONLY when: (1) numeric checks fail/warn and spatial debugging is needed; (2) complex non-axisymmetric freeform/twisted lofts or curved pipes where BBox cannot represent geometry; or (3) the user explicitly requests rendered views. Never run `which convert` or manually convert SVGs.
- **Built-in checks & flags**: Pass `--expected-solids` and `--target-bbox` together on the first run; put temporary views/STEP exports in `/tmp/`; pass `--no-stability` for wall-mounted, over-door, or hanging parts not resting on `Z = 0`. Rely on built-in `export_smoke_test.step_reimport_ok` and `assembly.coaxial_holes`—never write ad-hoc OCP check scripts.
- **Modes & exit codes**: `--expect-mode` accepts `partdesign|part|sketch|assembly|cam|fem|techdraw|mesh|measure|appearance|spreadsheet|cloudpoint|auto`. Keep default compact JSON (never `--pretty`; `--full` only if needed). Exit `0` = pass; `1` = fix `actionable_fixes`; `2` = kernel unavailable (pass `--python <py>`).

## Repair & Persistence Discipline

- **Never deliver while `pass_preflight` is `false`**: Patch locally—fixing only exact failing coordinates, colliding solid bboxes, `shift_dxyz` detached gaps, sketch DOF, or invalid features from `actionable_fixes` (never blind full-file rewrites)—until `pass_preflight: true` and `actionable_fixes: []`.
- **Persist cleanly**: Call `doc.recompute()` before saving `.FCStd` with zero `Error`/`Invalid` objects; delete temporary helper solids; verify all contracted output paths exist.
