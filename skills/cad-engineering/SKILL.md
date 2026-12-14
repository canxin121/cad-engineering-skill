---
name: cad-engineering
description: Verification-driven mechanical CAD workflow for CadQuery and FreeCAD covering assemblies, parametric modeling, drawing reconstruction, and CAM/FEM pipelines with zero-dependency local checks (`scripts/cad_kit.py`).
---

# CAD Engineering Methodology (Fast-Path)

Workflow: **1. Code Directly -> 2. Numeric Verify (`cad_kit.py`) -> 3. Patch & Re-Verify in a Loop until `pass_preflight: true` (NEVER stop on failure)**.
After reading this file, write `solution.py` and run `cad_kit.py` in the **same shell command**—do **not** run `ls`/`rg`/`pwd`, read `references/`, or inspect `cad_kit.py`/`cq_probe.py`/OCP source files for standard CadQuery parts/assemblies. Always invoke `cad_kit.py` with `--python <cadquery_py>` (never run bare `python3 solution.py`). If a text patch fails once, overwrite `solution.py` cleanly instead of retrying edits.

## Core Rules

- **CadQuery — Parts & Single-Solid Invariant**: Put driving dimensions in top-level constants; export module-level `result` as `cq.Compound` (multi-part) or `cq.Workplane`/`cq.Solid` (single part)—**never raw `cq.Assembly`**. Sub-features of one logical part (e.g., body + tenon/tab/lip) MUST overlap by `>= 0.2–0.5 mm` before `.union()` (never leave assembly clearance between a part and its own protrusion—disjoint `.union()` silently creates extra solids). Verify pocket/slot/mortise cuts never bisect a solid into fragments. Extend **every** through-cut AND blind-hole/pocket cutter `>= 0.5 mm` **outside** the entry face (never start a cutter coplanar with a face—coplanar OCCT cuts cause open edges/`NOT_WATERTIGHT`); `import math` explicitly with zero GUI calls.
- **CadQuery — Mating Assemblies**: Share global datums (`Z = 0` ground, `X = 0` / `Y = 0` symmetry planes) and center symmetric frames using `centered=(True, True, False)` or explicit `±(span/2 - t/2)` offsets (never place mirrored left/right members at `±L/2` with `centered=False`, which shifts one side by `+thickness` and breaks symmetry). Before coding, map every mating pair in the assembly graph to its exact contact plane and span direction so rails/beams span **flush between** their mating uprights/supports along the specified axis (never floating under slats with unsupported overhanging ends). Define every dowel/screw/pin joint once as a shared `(point, axis)` list and cut **both** mating solids from that same list so every mating hole is coaxial and paired (`0` `MISALIGNED_MATING_HOLES`). For splayed/angled/radial members, extend cross-members **into** the mating member's centerline `P(z) = lerp(P_bot, P_top, z / H)` (guaranteed overlap, zero gap), then trim each cross-member sequentially against **all mating posts AND all previously placed cross-members** (`member = member.cut(mating_post).cut(prev_member)` for flush butt/miter joints, or `receiver = receiver.cut(entering_part)` for shallow mortise-tenon joints)—or stagger coplanar braces in Z so they never collide. For **any** persistent `RIGID_BODY_INTERFERENCE` between two mating solids `A` and `B` (angled, curved, stepped, or mortise-tenon), resolve it in one shot via exact boolean subtraction (`B = B.cut(A)`; if that splits `B` into >1 solids, cut `A = A.cut(B)` instead) rather than nudging coordinates across turns. Never glue zero-overlap bosses onto curved faces with `.fuse().clean()`; model nominal mating contact at **0 mm** (or `<= 0.20 mm` radial clearance for pin/bore or slot/tab fits).
- **CadQuery — 2D Wires, Manifoldness & Lofts**:
  - **2D profiles & pockets**: Deduplicate consecutive coincident points before `.polyline().close()`; keep perimeter vertices in consistent non-crossing order (never blind string-replace isolated coordinates). Keep `>= 1 mm` wall margin between separate pockets or `.union()` overlapping cutters into one tool before `.cut()` to avoid 4-face non-manifold edges. Keep spline/polyline discretization moderate (`<= 60` segments).
  - **Axisymmetric revolves (circular profile, no twist/ripple)**: Build one closed 2D wall-section on `cq.Workplane("XZ")` with 2D points `(R, Z)` (radius first, height second) and `.revolve(360, (0, 0, 0), (0, 1, 0))` (revolves around local `+Y` = global `+Z`; `<0.2s`, 1-shot watertight—**never loft/sew axisymmetric shapes**).
  - **Non-axisymmetric dense/twisted/rippled hollow lofts (`>= 12` layers)**: Never use `makeLoft(ruled=False)` + `outer.cut(inner)` (hangs OCCT `>60s`); loft open `outer_skin` (`z=0..H`) and `inner_skin` (`z=t_base..H`) via `BRepOffsetAPI_ThruSections(False, True)` (**always `ruled=True`**—never `(False, False)` which overshoots XY bounds) and sew **all 5** faces/shells—`outer_skin`, `inner_skin`, `outer_bottom` (`z=0`), `inner_bottom` (`z=t_base`), and annular `rim` (`z=H`, outer wire + inner hole wire)—reusing the exact boundary wires (`BRepBuilderAPI_Sewing(1e-3)` -> `BRepBuilderAPI_MakeSolid`), reversing orientation if `Volume() < 0` (`cq.Solid(s.wrapped.Reversed())`). Verify peak `max_r(z)` (including wave/ripple amplitudes) fits inside the target XY half-width.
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
- **Mandatory Repair Loop (NEVER Stop on Failure)**: Whenever `pass_preflight` is `false`, **NEVER finish your turn, give up, or ask the user to advise**. Read the exact diagnostics in `actionable_fixes` (`SOLID_COUNT_MISMATCH` solid list, `RIGID_BODY_INTERFERENCE` overlap bbox, `DISCONNECTED_ASSEMBLY` `brep_gap`/`shift_dxyz`, `MISALIGNED_MATING_HOLES` unpaired hole coordinates, `BBOX_DEVIATION` actual bounds, `INVALID_OCCT_SOLID` status, `NON_MANIFOLD` edge bbox), apply the analytical fix (using exact `.cut()` for persistent overlaps), and patch + re-run `check-cq` in **one shell command** in a loop until `pass_preflight: true` and `actionable_fixes: []`.
