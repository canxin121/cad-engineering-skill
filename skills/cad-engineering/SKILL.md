---
name: cad-engineering
description: Verification-driven mechanical CAD workflow for CadQuery and FreeCAD covering physical/functional design fidelity, assemblies, parametric modeling, drawing reconstruction, and CAM/FEM pipelines with zero-dependency local checks (`scripts/cad_kit.py`).
---

# CAD Engineering Methodology

Workflow: **1. Decompose Functional & Physical Form -> 2. Code Parametric Geometry -> 3. Numeric Verify (`cad_kit.py`) -> 4. Targeted Visual Audit (`--render-views`) -> 5. Patch & Re-Verify until both geometric checks (`pass_preflight: true`) AND physical/functional fidelity pass (NEVER stop on failure)**.
After reading this file, write `solution.py` and run `cad_kit.py` in the **same shell command**—do **not** run `ls`/`rg`/`pwd`, read `references/`, or inspect `cad_kit.py`/`cq_probe.py`/OCP source files for standard CadQuery parts/assemblies. Always invoke `cad_kit.py` with `--python <cadquery_py>` (never run bare `python3 solution.py`). If a text patch fails once, overwrite `solution.py` cleanly instead of retrying edits.

## Core Rules

- **Physical, Functional & Common-Sense Design Fidelity (CRITICAL)**:
  - **Decompose before coding**: Extract every functional, physical, and geometric requirement up front—overall silhouette, load paths, axial/kinematic constraints, structural cutouts, joinery, and explicit dimensions—before writing code. Never substitute simplified solid blocks or vertical bars for contoured, sloped, splayed, tapered, or lightened structures.
  - **Gravity, Underside Bearing & Coplanar Framing (`0` `HANGING_UNSUPPORTED_SOLID`, `0` `UNSUPPORTED_HORIZONTAL_SLAT`)**: Every flat horizontal load-bearing slat, deck, or bearer (`width > thickness`) MUST rest directly **ON TOP OF** its supporting rails/legs (`slat.zmin == rail.zmax`, with `>= 10–15 mm` XY bearing overlap at both ends—never butt-glued purely on thin end-grain to a vertical side wall or hung solely from above). Frame rails connecting uprights MUST stay **coplanar** with those uprights and make **full 2D face-to-face contact** (never 1D knife-edge corner contacts or unrequested stepped ledges). Keep corner upright outer faces at `±W/2, ±D/2`, keep deck slats cleanly inside the clear upright span, and inset legs under polygonal/rounded tops strictly inside the underside footprint (`r_leg + leg_top_size / sqrt(2) <= R_in - 5 mm`, terminating flush at `z_underside`).
  - **Flush Joinery & Axial Constraint (Blind Sockets vs. Through-Bores)**:
    - *Splayed/angled mortise-and-tenon*: Compute exact leg centerline at rail elevation `P(z) = lerp(P_bot, P_top, z / H)`, extend the full-section rail body into `P_a(z)` and `P_b(z)`, trim rail shoulders **0 mm flush** via `rail_body = full_rail.cut(leg_a).cut(leg_b)`, then union concealed tenons entering each leg and cut matching blind mortises—zero exposed thin tenon necks in open air.
    - *Blind sockets vs. through-bores*: A smooth cylindrical rod/dowel/spacer passing through open through-holes cannot axially constrain or fix the spacing between two side frames (parts can slide freely off the rod). Use **blind pockets/sockets** (`depth ≈ 50–75%` of wall thickness, closed on the outer face) or **stepped shoulders** to positively lock axial spacing and keep outer faces clean; use **through-bores** ONLY when axially retained by a bolt+nut/washer, cross-pin, or explicitly specified through-fastener.
  - **Functional Retention & Full-360° Enclosed Bores (`0` `BROKEN_MATING_BORE`, `0` `SLOPED_REST_NO_RETENTION_LIP`)**: Any inclined resting surface intended to hold objects under gravity MUST terminate at its **low/downhill end** in an upward-protruding retention lip (`>= 25–35 mm` tall) whose inner catching face meets the sloped plane at a **perpendicular (`90°`) or acute/vertical (`<= 90°`) interior angle**—NEVER an obtuse (`> 95°`) outward ramp that sliding items can ride over—while keeping the high end cleanly contoured. Every mating bore MUST be **100% enclosed (360° full cylinder wall)** with `>= 5 mm` (or `>= 0.5*R`) solid wall margin to every outer edge and internal lightening cutout—if a bore encroaches on a cutout, adjust the cutout boundary inward rather than deleting the cutout.
- **CadQuery — Parts & Single-Solid Invariant**: Put driving dimensions in top-level constants; export module-level `result` as `cq.Compound` (multi-part) or `cq.Workplane`/`cq.Solid` (single part)—**never raw `cq.Assembly`**. Sub-features of one logical part (e.g., body + tenon/tab/lip) MUST overlap by `>= 0.2–0.5 mm` before `.union()` (never leave assembly clearance between a part and its own protrusion—disjoint `.union()` silently creates extra solids). Verify pocket/slot/mortise cuts never bisect a solid into fragments. Extend **every** through-cut AND blind-hole/pocket cutter `>= 0.5 mm` **outside** the entry face (never start a cutter coplanar with a face—coplanar OCCT cuts cause open edges/`NOT_WATERTIGHT`); `import math` explicitly with zero GUI calls.
- **CadQuery — Mating Assemblies**: Share global datums (`Z = 0` ground, `X = 0` / `Y = 0` symmetry planes) and center symmetric frames using `centered=(True, True, False)` or explicit `±(span/2 - t/2)` offsets (never place mirrored left/right members at `±L/2` with `centered=False`, which shifts one side by `+thickness` and breaks symmetry). Define every dowel/screw/pin joint once as a shared `(point, axis)` list and cut **both** mating solids from that same list so every mating hole is coaxial and paired (`0` `MISALIGNED_MATING_HOLES`). For crossing/coplanar braces, stagger in Z or carve complementary half-lap joints; for **any** persistent `RIGID_BODY_INTERFERENCE` between two mating solids `A` and `B`, resolve it in one shot via exact boolean subtraction (`B = B.cut(A)`; if that splits `B` into >1 solids, cut `A = A.cut(B)` instead) rather than nudging coordinates across turns. Never glue zero-overlap bosses onto curved faces with `.fuse().clean()`; model nominal mating contact at **0 mm** (or `<= 0.20 mm` radial clearance for pin/bore or slot/tab fits).
- **CadQuery — 2D Wires, Manifoldness & Lofts**:
  - **2D profiles & pockets**: Deduplicate consecutive coincident points before `.polyline().close()`; keep perimeter vertices in consistent non-crossing order. Keep `>= 1 mm` wall margin between separate pockets or `.union()` overlapping cutters into one tool before `.cut()` to avoid 4-face non-manifold edges. Keep spline/polyline discretization moderate (`<= 60` segments).
  - **Axisymmetric revolves (circular profile, no twist/ripple)**: Build one closed 2D wall-section on `cq.Workplane("XZ")` with 2D points `(R, Z)` (radius first, height second) and `.revolve(360, (0, 0, 0), (0, 1, 0))` (`<0.2s`, 1-shot watertight—**never loft/sew axisymmetric shapes**).
  - **Non-axisymmetric dense/twisted/rippled hollow lofts (`>= 12` layers)**: Never use `makeLoft(ruled=False)` + `outer.cut(inner)` (hangs OCCT `>60s`); loft open `outer_skin` (`z=0..H`) and `inner_skin` (`z=t_base..H`) via `BRepOffsetAPI_ThruSections(False, True)` (**always `ruled=True`**) and sew **all 5** faces/shells—`outer_skin`, `inner_skin`, `outer_bottom` (`z=0`), `inner_bottom` (`z=t_base`), and annular `rim` (`z=H`, outer wire + inner hole wire)—reusing exact boundary wires (`BRepBuilderAPI_Sewing(1e-3)` -> `BRepBuilderAPI_MakeSolid`), reversing orientation if `Volume() < 0` (`cq.Solid(s.wrapped.Reversed())`). Verify peak `max_r(z)` fits inside the target XY half-width.
- **FreeCAD**: Put `PartDesign` features in a `PartDesign::Body`; keep sketches fully constrained (`DOF == 0`); attach to origin/datum planes + `AttachmentOffset` (never `FaceN`); use `FreeCAD.openDocument(...)` when editing `.FCStd`; call `doc.recompute()` before `save()`/`saveAs()` with zero `Error`/`Invalid` objects.

## On-Demand Reference Routing (Load ONLY When Triggered)

| Trigger | Reference |
| :--- | :--- |
| Engineering drawing reconstruction | `references/03-engineering-drawing-reconstruction.md` |
| CAM, FEM, TechDraw, or specialized workbenches | `references/04-downstream-cam-fem.md` |
| Complex freeform/sweeps/gears or advanced FreeCAD | `references/02-parametric-feature-modeling.md` |
| Complex kinematic joints/mechanisms or DFM edge cases | `references/01-assembly-and-kinematics.md` |
| First `check-cq` / `check-fc` fails with non-obvious errors | Matching reference above |

## Verification & Visual Self-Audit (`scripts/cad_kit.py`)

Skip `doctor` and `--help` when Python/FreeCAD paths are known. Keep default compact JSON (never `--pretty`).

```bash
python3 <skill_dir>/scripts/cad_kit.py check-cq <m.py> --python <py> --mode {assembly|single} --expected-solids <N> --target-bbox <dx,dy,dz> [--no-stability] [--render-views /tmp/cad_views] [--export-step /tmp/out.step]
python3 <skill_dir>/scripts/cad_kit.py check-fc <target.FCStd|script.py> --expect-mode <mode> [--python <py>] [--base <pre.FCStd>] [--precondition] [--check-csv result.csv]
```

- **Step 1 — Numeric & Physics Verification**: Run `check-cq` with `--expected-solids` + `--target-bbox` (add `--no-stability` for wall/door-mounted/hanging parts). Fix all `actionable_fixes` (`SOLID_COUNT_MISMATCH`, `RIGID_BODY_INTERFERENCE`, `DISCONNECTED_ASSEMBLY`, `HANGING_UNSUPPORTED_SOLID`, `MISALIGNED_MATING_HOLES`, `BBOX_DEVIATION`, `INVALID_OCCT_SOLID`, `NON_MANIFOLD`) in a loop until `pass_preflight: true`.
- **Step 2 — Targeted Visual & Functional Audit (`--render-views /tmp/cad_views`)**: Once numeric checks pass, for designs with **sloped/ergonomic profiles, splayed/tapered/mortise-tenon joints, contoured handles, or organic shells** (or when debugging spatial issues—skip on simple orthogonal slatted racks >20 solids to avoid slow SVG rendering), inspect `/tmp/cad_views/overview.png` against this 4-point physical/functional checklist:
  1. **Functional Usability**: Does a sloped stand have an upward front retention lip/hook? Does a chair/shelf seat every load-bearing rail into its uprights?
  2. **Flush Joinery**: Are all mortise-and-tenon shoulders seated 0 mm flush against legs with **zero exposed thin tenon necks**?
  3. **Clean Framing & Proportions**: Are corner uprights within the exact target envelope with zero slat corners poking outside uprights?
  4. **Visual Cleanliness**: Zero floating ends, stray slivers, or boxy shortcuts.
  Refine `solution.py` and re-verify if any physical or functional flaw is visible.
- **Mandatory Repair Loop (NEVER Stop on Failure)**: Whenever `pass_preflight` is `false`, **NEVER finish your turn, give up, or ask the user to advise**. Read `actionable_fixes`, apply the analytical fix, and patch + re-run `check-cq` in **one shell command** until clean.
