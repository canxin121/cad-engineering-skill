---
name: cad-engineering
description: Verification-driven mechanical CAD workflow for CadQuery and FreeCAD covering first-principles functional design, structural load paths, parametric modeling, drawing reconstruction, and deterministic local verification (`scripts/cad_kit.py`).
---

# CAD Engineering Methodology

Core loop: **1. Reason from Physical Function & Load Paths -> 2. Draft Clean Parametric Geometry Fast -> 3. Universal Numeric & Physics Verification (`cad_kit.py`) -> 4. Critical Visual Self-Audit (`--render-views`) -> 5. Fix Root Causes & Re-Verify until Clean**.

Execution discipline:
- **Architecture-first, zero exploratory detours**: Before writing `solution.py`, spend 10 seconds locking in the core physical architecture from first principles: (1) trace the complete primary load path and closed structural frame tiers from every load-bearing member to the floor or mounting surface; (2) preserve open working/mounting spaces using material-efficient slender framing rather than bloated solid slabs; and (3) enforce gravity retention on every resting, sloped, or hanging interface (raised lower stop lips on sloped cradles; upward-curving J-profile tips on cantilever hooks).
- Then write the complete parameterized `solution.py` immediately as your first tool action and run `cad_kit.py`. Do **not** run `ls`/`pwd`/`find`, do **not** run ad-hoc `python -c` / `dir(...)` / `PIL` crop micro-scripts, and do **not** read `cad_kit.py` / `cq_probe.py` / `fc_probe.py` source code (1–2 `cad_kit.py` + `overview.png` visual checks are sufficient).
- **Standard fast APIs**: Build directly with standard CadQuery `cq.Workplane` operations (`.box()`, `.cylinder()`, `.polyline(...).close().extrude()`, `.loft()`, `.sweep()`, `.cut()`, `.union()`, `.translate()`, `.rotate()`) so your first verified draft lands within 1–2 tool calls, leaving ample budget for targeted fixes and visual self-audit.
- **Autonomous repair**: Never stop, pause for questions, or deliver while `pass_preflight` is `false`. Read `actionable_fixes`, fix the underlying geometric root cause, and re-run `cad_kit.py` until all checks pass.
- **Always invoke `cad_kit.py` with the target kernel's `--python <path>`** rather than running bare scripts without verification.

---

## 1. First-Principles Mechanical & Industrial Design Commonsense

1. **Form Follows Function, Gravity & Universal Hardware Ergonomics**:
   - Before writing code, trace how the object operates under gravity and human interaction: where loads enter, how forces flow continuously to the floor or mounting surface, how held objects stay retained, and which working, seating, or mounting channels must stay unobstructed.
   - **Inclined cradles & resting surfaces**: Sloped supports require a raised lower-edge stop/lip so resting items cannot slide off under gravity, plus open frame cutouts or thermal/airflow passages where specified rather than solid slabs.
   - **Top-hung fixtures, brackets & hooks**: Keep mounting channels visibly open on their mating side and **never extrude a wide top-hung span as a full-width solid sheet hood or curtain wall**—instead build an open lightweight frame of discrete narrow end hangers/straps unioned with a slender load-bearing crossbar/rail at their lower working end into one rigid open-frame solid so the central span stays completely open and material-efficient. Gravity-retaining cantilever hooks must extend outward from the rail, dip down (`-Z`), and curve **outward** and upward (`+Z`) into an open J-hook with a rounded anti-slip tip rather than curling back inward toward the rail or ending in a downward-pointing `Γ` tip.
   - **Closed perimeter frames & multi-tier rails**: When a framed structure specifies three distinct vertical rail tiers—a base tie, an intermediate load-bearing rail (e.g., seat or shelf support), and an upper perimeter/armrest rail—extend supporting uprights on both sides of the perimeter up to the upper rail so every specified frame tier closes cleanly, rather than cutting front/perimeter uprights short at the intermediate tier or redundantly doubling the upper rail at mid-height.
   - **Cantilever arms, shelves & structural webs**: Transfer bending loads cleanly into vertical supports with continuous face-to-face roots, gussets, or ribs where stressed, maintaining uniform structural wall/sheet thickness.
   - **Enclosures, vessels & trays**: Provide a flat, stable resting base, continuous uniform wall thickness, and an unobstructed interior cavity with clean rim transitions. When a single-body enclosure or holder requires an enclosed hollow cavity with functional cutouts or drainage holes, model a genuinely closed perimeter shell rather than substituting an open-sided U-bracket or flat plate with walls.
   - **Handles, grips & human-contact edges**: Leave usable hand/finger clearance through grab handles or slots, and keep exposed gripping or load-contact ends smoothly rounded.

2. **Load Paths, Static Stability & Honest Proportions**:
   - **2D ground-contact footprint & center-of-mass stability**: Every freestanding part or assembly must sit flat on `Z = 0` with a real 2D ground-contact footprint whose convex hull encloses the assembly's center-of-mass XY (never balancing on a 1D line or point).
   - **Face-to-face bearing & flush framing**: Seat horizontal panels, slats, and beams directly on top of supporting rails (`top.zmin == support.zmax`) rather than relying on 1D line/corner touches. Align coplanar frame members cleanly at their mating faces and terminate cross-members flush inside mating posts without unintended protruding stubs.
   - **Stability & stance**: Keep upper load-bearing structures supported inside their base footprint; when a design uses angled supports, trim them flat to the `Z = 0` datum plane and derive mid-span brace endpoints directly from the actual support centerlines at that elevation.
   - **Joint axis & posture fidelity**: Honor the specified joint insertion axis and member posture—when a specification calls for vertical (`+Z`) tenon-in-socket insertion without explicitly requesting splayed or angled legs, keep legs and tenons strictly vertical along `+Z` (size the top/seat panel to match the target footprint rather than shrinking the panel and splaying the legs).
   - **Panel socket & perforation edge margins**: Any leg socket, mortise, dowel bore, or perforated hole array cut into a panel or seat MUST sit strictly inset inside the panel perimeter with a continuous solid outer rim—never center leg sockets on polygon vertices or outer edges where sockets break through the perimeter, and keep perforated-sheet hole grids inset from the outer boundary by at least `max(0.5 * pitch, 2 * hole_radius)` on a strictly flat constant-thickness plate (no raised collars or 3D relief on 2D laser-cut sheet parts).
   - **Structural proportions & material efficiency**: Honor specified sheet, board, rod, and wall cross-sections—never bloat thin frames or straps into solid blocks, never shrink load-bearing rails into fragile wires, and when a specification calls for structural side frames, cradles, or thermal/airflow space, carve generous interior frame cutouts or lightened structural webs of uniform wall thickness rather than leaving solid slabs with token tiny holes.

3. **Clean Joinery & Zero Interference**:
   - **Matched joinery & DFM**: Size and locate every mortise, slot, or socket 1-to-1 with its mating tenon or tab with adequate edge margin from outer boundaries; match the specified assembly orientation and manufacturing process (preferring clean orthogonal mating axes unless angled geometry is specified), and keep blind pockets from breaking through functional top faces unless a continuous post or through-tenon fills the opening flush.
   - **Snap-fit & interlocking profile joints**: For snap-fit connections, model explicit, functional retention detents/bumps (or cantilever snap tabs) with modest, elastically deflectable undercut height (`~0.3–1.0 mm`, captured inside the mating housing/envelope rather than protruding through outer faces like oversized pins), matching locking recesses, lead-in chamfers, and mating clearance rather than featureless rectangular pegs. For planar/CNC interlocking assemblies, extrude each mating profile cleanly across its full structural width so the interlocking tenon-and-slot joint bears continuously across the mating thickness.
   - **Coaxial fasteners & bores**: Define shared fastener/dowel locations once as a single `(point, axis)` list and cut both mating bodies from that same list so holes stay strictly coaxial with adequate surrounding wall margin.
   - **Zero rigid-body overlap**: Resolve unintended interpenetration between separate solids in one shot using exact boolean `.cut()`—trimming cross-members against both mating posts and any intersecting peer cross-members with 0 mm nominal contact or specified clearance—never distort the part's real silhouette just to silence a check.

---

## 2. Kernel-Specific Modeling Invariants

### CadQuery (Python)
- Put all driving dimensions in top-level named constants; `import math` explicitly with zero GUI calls.
- Export module-level `result` as a `cq.Compound` (multi-part assembly of independent closed solids) or `cq.Workplane`/`cq.Solid` (single part)—never leave `result` as a raw `cq.Assembly`.
- **Boolean hygiene**: Overlap sub-features of the same logical solid by `>= 0.5 mm` before `.union()` so floating-point seams never split one part into extra solids. Extend every through-cut or blind pocket cutter `>= 1.0 mm` past entry/exit faces to avoid coplanar zero-thickness skins or non-watertight edges. When trimming a member against mating angled or tapered solids via `.cut()`, terminate the raw member inside the mating solids and extract the primary body via `max(wp.solids().vals(), key=lambda s: s.Volume())` so tiny detached corner slivers never break single-solid extraction.
- **Symmetric feature arrays**: Never hand-code error-prone piecewise perimeter formulas for arrayed ribs, grooves, slots, or holes around multi-sided profiles. Either place linear arrays symmetrically along each straight face via `offset = (i - (n - 1) / 2) * pitch` centered on the face midpoint, or sample the actual CadQuery `Wire` with `wire.positionAt(u)` / `wire.tangentAt(u)` so every patterned face has balanced, full-span coverage with no shifted or blank half.
- **Curves, revolved vessels & thin-walled lofts**: Never duplicate the starting vertex at the end of `.polyline(pts).close()`. Use smooth G1 arcs (`Line + ThreePointArc`) or periodic splines (`Edge.makeSpline(..., periodic=True)`) instead of coarse faceted polygons for curved or organic profiles.
  - **Axisymmetric hollow shells** (purely circular cross-sections at every Z, no azimuthal flutes/waves/twist): ALWAYS draw the closed meridian cross-section (outer curve -> top rim -> inner curve -> inner floor -> Z-axis) on `XZ` and `revolve(360)` around `Z`—never loft circular wires with `BRepOffsetAPI_ThruSections`, whose BSpline surface loses analytical HLR silhouettes in engineering drawings.
  - **Non-axisymmetric thin-walled lofts** (azimuthal waves, flutes, ribs, or twist): Avoid slow or fragile 3D `.shell()` / `outer.cut(inner)` booleans; ALWAYS loft open outer and inner skins with **ruled** `BRepOffsetAPI_ThruSections(False, True, 1e-6)` (`isRuled=True`, `CheckCompatibility(False)`, `64–96` points/layer)—never smooth `isRuled=False`, which produces high-degree BSpline folds and dark tessellation slits. **Phase-locked twist parameterization (CRITICAL)**: When a profile twists by `phi(z)` along `Z`, sample a material angle `u = 2*pi*i/N`, evaluate `r(u, z)` in the untwisted frame, and rotate coordinates by `theta = u + phi(z)` (`x = r*cos(u + phi(z))`, `y = r*sin(u + phi(z))`) so vertex index `i` stays **phase-locked to the exact same ridge/valley crest across all Z layers**—NEVER evaluate `r(theta + phi(z))` at fixed `theta` (which connects crests to valleys between layers and causes jagged diagonal folds and black cracks!). Apply helical twist (`phi(z) != 0`) ONLY when twist/spiral is specified (for vertical flutes/undulations, keep `phi(z) = 0`), and **always enforce** `n_layers = max(nominal_steps, ceil(abs(total_twist) / dphi_max) + 1)` with `dphi_max = min(8 deg, 360 deg / (4 * max_wave_count))` (NEVER pass a coarse nominal step count directly into a twisted ruled loft when per-step twist exceeds `dphi_max`, or straight ruled chords will tear dark slits across ridges/troughs). Taper exterior waves/flutes smoothly to `0` at the base (`z = 0`) so the vessel rests on a clean, flat circular contact foot rather than a scalloped/ragged bottom rim. Cap the outer bottom, inner floor, and top annulus with `cq.Face.makeFromWires(...)`, sew with `BRepBuilderAPI_Sewing(1e-3)` -> `BRepBuilderAPI_MakeSolid` -> `ShapeFix_Solid`. **Smooth inner cavity (zero bleed-through)**: NEVER copy high-frequency exterior ripples at full amplitude onto the inner wall (`r_in = r_out - t` causes ruled-loft chords of the inner skin to poke through twisted outer grooves as black cracks); instead make the inner cavity smooth/circular (`r_in(z) = r_out_min(z) - wall_thickness`, strictly inside the outer trough radius at every Z) so wall thickness stays uniform and tear-free everywhere.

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
     - **Symmetry, proportion & hardware ergonomics**: Are arrayed features symmetrically centered across every face/span (no blank or shifted half-face), are load-bearing crossbars placed at the working ends of supporting straps/legs (no dangling dead legs or bloated solid hoods), and do ergonomic interfaces (hooks, stops, handles, channels) work cleanly under gravity?
   - **Zero-tolerance visual rejection**: Even if `pass_preflight` is `true`, reject and fix your script immediately if `/tmp/cad_views/overview.png` reveals any physical, structural, or surface defect (such as hooks that cannot retain loads under gravity, bloated solid slabs where open structural framing belongs, unclosed or redundantly doubled frame tiers, unintended leg splay or socket edge breakthroughs, dark tessellation slits or self-intersections on lofted shells, or asymmetric/shifted feature arrays).
