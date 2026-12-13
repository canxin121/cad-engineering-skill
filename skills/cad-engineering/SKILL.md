---
name: cad-engineering
description: Verification-driven mechanical CAD workflow for CadQuery and FreeCAD covering assemblies, parametric modeling, drawing reconstruction, and CAM/FEM pipelines with zero-dependency local checks (`scripts/cad_kit.py`).
---

# CAD Engineering Methodology (Fast-Path)

Workflow: **1. Code Directly -> 2. Numeric Verify (`cad_kit.py`) -> 3. Patch Locally until Pass**.
After reading this file, write `solution.py` and run `cad_kit.py` immediately—do **not** run `ls`/`rg`/`pwd` or read `references/` for standard CadQuery parts/assemblies.

## Core Rules

- **CadQuery — Parts & Assemblies**: Put driving dimensions in top-level constants; export module-level `result` as `cq.Compound` (multi-part) or `cq.Workplane`/`cq.Solid` (single part)—**never raw `cq.Assembly`**. Share global datums (`Z = 0` ground, symmetry planes); for interlocking/mortise-tenon joints (especially splayed/radial legs), align stretchers along interpolated leg-axis points `P_i(z) = lerp(P_bot_i, P_top_i, z / H)` with shallow tenons (never slicing through a leg's cross-section), then cut mortises via `receiver = receiver.cut(entering_part)` with **0 mm nominal clearance** (no `> 0.10 mm` clearance shells); derive coaxial holes from shared coordinate tables; add `>= 0.2 mm` margin to through-cuts; `import math` explicitly with zero GUI calls.
- **CadQuery — Vessels & Lofts**:
  - **Axisymmetric vessels/vases/cups (circular profile, no twist/ripple)**: Build one closed 2D wall-section on `"XZ"` and `.revolve(360, (0, 0, 0), (0, 1, 0))` (`<0.2s`, 1-shot watertight; **never loft/sew axisymmetric shapes**).
  - **Non-axisymmetric dense/twisted/rippled hollow lofts (`>= 12` layers)**: Never use `makeLoft(ruled=False)` + `outer.cut(inner)` (hangs OCCT `>60s`); loft open outer/inner skins via `BRepOffsetAPI_ThruSections(False, True)` + planar bottom/rim faces + `BRepBuilderAPI_Sewing` -> `BRepBuilderAPI_MakeSolid`, reversing orientation if `Volume() < 0` (`cq.Solid(s.wrapped.Reversed())`).
- **FreeCAD**: Put `PartDesign` features in a `PartDesign::Body`; keep sketches fully constrained (`DOF == 0`); attach to origin/datum planes + `AttachmentOffset` (never `FaceN`); use `FreeCAD.openDocument(...)` when editing `.FCStd`; call `doc.recompute()` before `save()`/`saveAs()` with zero `Error`/`Invalid` objects.

## On-Demand Reference Routing (Load ONLY When Triggered)

| Trigger | Reference |
| :--- | :--- |
| Engineering drawing reconstruction | `references/03-engineering-drawing-reconstruction.md` |
| CAM, FEM, TechDraw, or specialized workbenches | `references/04-downstream-cam-fem.md` |
| Complex freeform/sweeps/gears or advanced FreeCAD | `references/02-parametric-feature-modeling.md` |
| Complex kinematic joints/mechanisms or DFM edge cases | `references/01-assembly-and-kinematics.md` |
| First `check-cq` / `check-fc` fails with non-obvious errors | Matching reference above |

## Verification (`scripts/cad_kit.py`)

Skip `doctor` and `--help` when Python/FreeCAD paths are known. Keep default compact JSON (never `--pretty`).

```bash
python3 <skill_dir>/scripts/cad_kit.py check-cq <m.py> --python <py> --mode {assembly|single} --expected-solids <N> --target-bbox <dx,dy,dz> [--no-stability] [--export-step /tmp/out.step]
python3 <skill_dir>/scripts/cad_kit.py check-fc <target.FCStd|script.py> --expect-mode <mode> [--python <py>] [--base <pre.FCStd>] [--precondition] [--check-csv result.csv]
```

- **Fast-path**: Run numeric-only `check-cq` first (no `--render-views`). As soon as `pass_preflight: true` and `actionable_fixes: []`, **STOP and deliver immediately**—never run extra edits or re-checks.
- **Visual escalation (`--render-views /tmp/cad_views`)**: Inspect `/tmp/cad_views/overview.png` ONLY when numeric checks fail/warn and need spatial debugging, on non-axisymmetric twisted/organic shapes, or when requested.
- **Flags**: Pass `--expected-solids` + `--target-bbox` on run 1; pass `--no-stability` for wall/door-mounted/hanging parts; put temp files in `/tmp/`; never write ad-hoc OCP check scripts.
- **Never deliver while `pass_preflight` is `false`**: Patch only failing coordinates, colliding solid bboxes, `shift_dxyz` detached gaps, sketch DOF, or invalid features from `actionable_fixes` until `pass_preflight: true`.
