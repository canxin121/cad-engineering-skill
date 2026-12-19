---
name: cad-engineering
description: Verification-driven mechanical CAD workflow for CadQuery and FreeCAD covering first-principles functional design, structural load paths, parametric modeling, drawing reconstruction, and deterministic local verification (`scripts/cad_kit.py`).
---

# CAD Engineering Methodology

Core loop: **1. Reason from Physical Function & Load Paths -> 2. Draft Clean Parametric Geometry Fast -> 3. Universal Numeric & Physics Verification (`cad_kit.py`) -> 4. Critical Visual Self-Audit (`--render-views`) -> 5. Fix Root Causes & Re-Verify until Clean**.

Execution discipline:
- **Draft-first, zero exploratory detours**: Keep initial planning concise—do not spend minutes deriving every oblique coordinate mentally before writing code. Your **first** action after reading this file must be writing the complete parameterized CAD script directly in your current working directory and running `cad_kit.py` immediately. Do **not** run `ls`/`pwd`/`find`, do **not** run ad-hoc `python -c` / `dir(...)` API-probing micro-scripts, do **not** write scratch test cubes into `solution.py`, and do **not** read `cad_kit.py` / `cq_probe.py` / `fc_probe.py` source code—treat `cad_kit.py` strictly as a black-box verifier.
- **Standard fast APIs**: Build directly with standard CadQuery `cq.Workplane` operations (`.box()`, `.cylinder()`, `.polyline(...).close().extrude()`, `.loft()`, `.sweep()`, `.cut()`, `.union()`, `.translate()`, `.rotate()`) so your first verified draft lands within 1–2 tool calls, leaving ample budget for targeted fixes and visual self-audit.
- **Autonomous repair**: Never stop, pause for questions, or deliver while `pass_preflight` is `false`. Read `actionable_fixes`, fix the underlying geometric root cause, and re-run `cad_kit.py` until all checks pass.
- **Always invoke `cad_kit.py` with the target kernel's `--python <path>`** rather than running bare scripts without verification.

---

## 1. First-Principles Mechanical & Industrial Design Commonsense

1. **Form Follows Function, Gravity & Ergonomics**:
   - Before writing code, trace how the object operates under gravity and human interaction: where loads enter, how forces flow continuously to the floor or mounting surface, how held or supported objects stay retained, and which working, seating, or mounting channels must remain clear and unobstructed.
   - **Gravity retention, open channels & ergonomic interfaces**: Under gravity, inclined support surfaces need a raised lower-edge stop/lip so resting items cannot slide off, and cantilever hanging hooks/pegs MUST sweep **down along/out from the front face and curve smoothly outward and upward (`+Z`, away from the mounting surface)** into an **open J-hook** whose free tip rises above the lowest bend point and terminates in a distinct rounded/spherical tip (`~1.6–2.2×` rod diameter when end caps are present)—never an inverted `L`/`Γ` pointing straight down `-Z`, and never a hairpin loop folding back toward the wall. Mounting channels that straddle an upper host edge or panel (U/C/L-sections) must keep their mating side visibly open; for wide top-hung fixtures (even when the rail is a single fused solid), build the frame by `.union()`-ing **two narrow end-mounted inverted-U hanging straps** (with a short rear lip rather than a full-height rear wall) into a **horizontal mounting bar anchored at the BOTTOM ends of the two vertical drop straps (flush with the lowest strap elevation, never mounted at the top with useless dangling legs below)**—never extrude a giant full-width solid sheet hood or full-depth box across the entire span. Give hollow enclosures a flat resting base, continuous uniform wall thickness, and an open interior cavity where required.

2. **Load Paths, Static Stability & Honest Proportions**:
   - **2D ground-contact footprint & center-of-mass stability**: Every freestanding part or assembly must sit flat on `Z = 0` with a real 2D ground-contact footprint whose convex hull encloses the assembly's center-of-mass XY (never balancing on a 1D line or point).
   - **Face-to-face bearing & flush framing**: Seat horizontal panels, slats, and beams directly on top of supporting rails (`top.zmin == support.zmax`) rather than relying on 1D line/corner touches. Align coplanar frame members cleanly at their mating faces and terminate cross-members flush inside mating posts without unintended protruding stubs.
   - **Stability & stance**: Keep upper load-bearing structures supported inside their base footprint; when a design uses angled supports, trim them flat to the `Z = 0` datum plane and derive mid-span brace endpoints directly from the actual support centerlines at that elevation.
   - **Structural proportions & material efficiency**: Honor specified sheet, board, rod, and wall cross-sections—never bloat thin frames or straps into solid blocks, never shrink load-bearing rails into fragile wires, and when a specification calls for structural side frames, cradles, or thermal/airflow space, carve generous interior frame cutouts or lightened structural webs of uniform wall thickness rather than leaving solid slabs with token tiny holes.

3. **Clean Joinery & Zero Interference**:
   - **Matched joinery & DFM**: Size and locate every mortise, slot, or socket 1-to-1 with its mating tenon or tab with adequate edge margin from outer boundaries; match the specified assembly orientation and manufacturing process (preferring clean orthogonal mating axes unless angled geometry is specified), and keep blind pockets from breaking through functional top faces unless a continuous post or through-tenon fills the opening flush.
   - **Coaxial fasteners & bores**: Define shared fastener/dowel locations once as a single `(point, axis)` list and cut both mating bodies from that same list so holes stay strictly coaxial with adequate surrounding wall margin.
   - **Zero rigid-body overlap**: Resolve unintended interpenetration between separate solids in one shot using exact boolean `.cut()`—trimming cross-members against both mating posts and any intersecting peer cross-members with 0 mm nominal contact or specified clearance—never distort the part's real silhouette just to silence a check.

---

## 2. Kernel-Specific Modeling Invariants

### CadQuery (Python)
- Put all driving dimensions in top-level named constants; `import math` explicitly with zero GUI calls.
- Export module-level `result` as a `cq.Compound` (multi-part assembly of independent closed solids) or `cq.Workplane`/`cq.Solid` (single part)—never leave `result` as a raw `cq.Assembly`.
- **Boolean hygiene**: Overlap sub-features of the same logical solid by `>= 0.5 mm` before `.union()` so floating-point seams never split one part into extra solids. Extend every through-cut or blind pocket cutter `>= 1.0 mm` past entry/exit faces to avoid coplanar zero-thickness skins or non-watertight edges. When trimming a member against mating angled or tapered solids via `.cut()`, terminate the raw member inside the mating solids and extract the primary body via `max(wp.solids().vals(), key=lambda s: s.Volume())` so tiny detached corner slivers never break single-solid extraction.
- **Symmetric feature arrays**: Never hand-code error-prone piecewise perimeter formulas for arrayed ribs, grooves, slots, or holes around multi-sided profiles. Either place linear arrays symmetrically along each straight face via `offset = (i - (n - 1) / 2) * pitch` centered on the face midpoint, or sample the actual CadQuery `Wire` with `wire.positionAt(u)` / `wire.tangentAt(u)` so every patterned face has balanced, full-span coverage with no shifted or blank half.
- **Curves & thin-walled lofts**: Never duplicate the starting vertex at the end of `.polyline(pts).close()`. Use smooth G1 arcs (`Line + ThreePointArc`) or periodic splines (`Edge.makeSpline(..., periodic=True)`) instead of coarse faceted polygons for curved or organic profiles. For thin-walled multi-section hollow lofts, avoid slow or fragile 3D `.shell()` / `outer.cut(inner)` booleans: loft open outer and inner skins directly with `BRepOffsetAPI_ThruSections(False, True)` (`<= 16` sections), cap the outer bottom, inner floor, and top annulus with `cq.Face.makeFromWires(...)`, and sew with `BRepBuilderAPI_Sewing(1e-3)` -> `BRepBuilderAPI_MakeSolid` -> `ShapeFix_Solid`. Keep the inner loft profile strictly inside the outer profile with a smoother, lower-curvature contour whenever the outer wall has sharp concave ribs or pleats so `wall_thickness` never exceeds local concave curvature radius or causes bleed-through slits.

### FreeCAD (Headless Python 1.x)
- Build editable parts inside a single `PartDesign::Body` whose `Tip` produces one closed solid (no baked `Part::Feature` shells unless explicitly requested).
- Attach sketches to `Origin` planes or `DatumPlane` objects via `sketch.AttachmentSupport = [(plane, '')]` + `AttachmentOffset`—never attach to topological `FaceN` / `EdgeN` names.
- For complex multi-segment/tangent-arc profiles, compute and verify all junction coordinates and tangencies in Python first (asserting closure `< 1e-6`), then populate `Sketcher` (`DOF == 0`, `sketch.solve() == 0`) and call `doc.recompute()` before `saveAs()`.

---

## 3. On-Demand Reference Routing (Load ONLY When Needed)

| Trigger | Reference |
| :--- | :--- |
| Complex kinematic joints, assemblies, or DFM edge cases | `references/01-assembly-and-kinematics.md` |
| FreeCAD PartDesign, sweeps, gears, or parametric editing | `references/02-parametric-feature-modeling.md` |
| 2D engineering drawing reconstruction | `references/03-engineering-drawing-reconstruction.md` |
| CAM, FEM, TechDraw, or specialized workbenches | `references/04-downstream-cam-fem.md` |

---

## 4. Universal Verification & Visual Self-Audit (`scripts/cad_kit.py`)

```bash
python3 <skill_dir>/scripts/cad_kit.py check-cq <script.py> --python <py> --mode {assembly|single} --expected-solids <N> --target-bbox <dx,dy,dz> [--no-stability] [--render-views /tmp/cad_views] [--export-step /tmp/out.step]
python3 <skill_dir>/scripts/cad_kit.py check-fc <target.FCStd|script.py> --expect-mode partdesign [--python <py>] [--base <base.FCStd>]
```

1. **Universal Numeric & Physics Gate**: Run `check-cq` (or `check-fc`) immediately after drafting your script. Pass `--no-stability` only for wall-mounted, hanging, or suspended parts. Iterate until `pass_preflight: true` and `actionable_fixes` has zero errors.
2. **Mandatory Visual Self-Audit (Do NOT skip for multi-part, curved, angled, or ergonomic designs)**:
   - Because `cad_kit.py` checks only universal geometry and physics (not aesthetic or functional design intent), you MUST run with `--render-views /tmp/cad_views`, **actually open and view `/tmp/cad_views/overview.png`**, and critically audit it as an industrial designer:
     - **Silhouette, function & surface quality**: Does the rendered shape actually work under gravity (upward-curving hanging tips, raised lower-edge stops on sloped cradles, visibly open mounting channels, lightened open frames where specified, smooth arcs/splines, and clean shaded surfaces with zero dark bleed-through slits or jagged creases)?
     - **Structural integrity**: Do all mating parts bear cleanly on 2D faces with no floating pieces, accidental stubs, awkward protrusions, or bloated blocks?
     - **Symmetry & full coverage**: Are arrayed grooves, ribs, holes, or hooks symmetrically centered across every face/span (no blank or shifted half-face), are hanging frames slender end-straps joined by a **bottom-mounted** tie-bar (zero dangling legs below the bar) with open outward-and-upward J-hooks rather than bloated solid hoods or backward hairpin loops?
   - Whenever the visual audit reveals a functional or proportional flaw—even if `pass_preflight` is already `true`—fix the root cause in code and re-verify until both numeric checks and visual inspection are spotless.
