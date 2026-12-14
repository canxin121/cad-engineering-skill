---
name: cad-engineering
description: Verification-driven mechanical CAD workflow for CadQuery and FreeCAD covering first-principles physical design, ergonomics, material efficiency, assemblies, parametric modeling, drawing reconstruction, and CAM/FEM pipelines with zero-dependency local checks (`scripts/cad_kit.py`).
---

# CAD Engineering Methodology

Workflow: **1. Understand Real-World Function, Ergonomics & Load Paths -> 2. Code Parametric Geometry -> 3. Numeric & Physics Verify (`cad_kit.py`) -> 4. Visual Sanity Audit (`--render-views`) -> 5. Fix Root Causes & Re-Verify until clean**.
After reading this file, write `solution.py` and run `cad_kit.py` in the **same shell command**—do **not** run `ls`/`rg`/`pwd`, read `references/`, or inspect `cad_kit.py`/`cq_probe.py`/OCP source files for standard CadQuery parts/assemblies. Always invoke `cad_kit.py` with `--python <cadquery_py>` (never run bare `python3 solution.py`).

## First-Principles Design & Engineering Rules

1. **Real-World Function, Ergonomics & Natural Form First**:
   - Before coding, picture how the finished object works under gravity and human use: where loads enter, how forces flow continuously to the floor or mounting surface, how carried items stay retained, and how a person interacts with it.
   - **Real human & object proportions**: Size every functional surface so it is genuinely usable—a seat must provide a full, deep (`~350–450 mm` front-to-back), flat or gently reclined (`0°–15°`) sitting surface at ergonomic height with the backrest rising behind it (never pinch a seat into a narrow token ledge or steep ramp). Place upper-back backrest rails/slats and top tie bars across the **upper span** of tall vertical posts (starting near the post tops downward) so they support the upper back and brace the frame against racking—never cluster them down near the seat leaving tall unbraced post horns above.
   - Follow the specification's dimensions, stock cross-sections, and planned component count faithfully. Only override an obvious coordinate/sign contradiction in a spec when following it literally would break basic usability (for example, a hanging hook must curve **upward `+Z`** into a J- or U-bend so hung items rest in the bend rather than sliding off; an inclined resting surface needs a perpendicular or acute `<= 90°` upward stop lip at its downhill edge).
   - **Never game a geometric check by distorting the form** (e.g., stretching parts into unnatural shapes or fusing separate planned components just to silence a checker)—fix the underlying physical geometry instead.

2. **Load Paths, Stability & Structural Material Efficiency**:
   - **Bearing & coplanar framing**: Seat flat horizontal load-bearing slats and shelves *on top of* their supporting rails with real 2D XY bearing overlap (`slat.zmin == rail.zmax`) rather than butt-gluing thin end-grain to side walls or relying on 1D knife-edge contacts. Keep frame rails coplanar with their uprights, avoid unbraced protruding stubs, and match stock cross-sections to the spec.
   - **Anti-tipping stability**: On tall or narrow freestanding multi-leg structures (`H >= 400 mm`), ensure the ground-contact footprint is wide enough to resist tipping under off-center loads—when leg tops must inset inward under a circular or polygonal top panel for edge margin, splay the legs naturally outward toward the floor and trim feet flat at `Z = 0`.
   - **Material efficiency (real engineering, never wasteful monoliths)**:
     - *Open frames & discrete straps*: Never extrude a full-span solid sheet wall across empty space when the load path only requires discrete straps, legs, or rails. Whenever a wide hanging or mounting rack defines both a long vertical drop and a much smaller mounting-bar depth/height, build **slender end hanger straps** descending to a **compact horizontal mounting bar** rather than a giant full-height solid sheet.
     - *Lightening cutouts on thick bodies*: Never leave thick structural wedges, brackets, or deep solid blocks as heavy monolithic lumps when a **clean enclosed interior lightening cutout** (strictly inside the closed 2D side profile—never breaching the sloped resting face, base, or outer perimeter, leaving a uniform `>= 8–12 mm` closed load-bearing wall around all edges and joints) removes dead interior mass while keeping full stiffness. Keep any downhill stop lip compact (`~10–25 mm` above the resting face), never a full-height wall.
     - Keep stock thicknesses proportional to real structural need—neither flimsy disconnected stilts nor bloated solid slabs.

3. **Flush Joinery, Axial Constraint & Clean Surfaces**:
   - **Mortise-and-tenon**: For angled or splayed rails/stretchers, run the full rail between exact mating centerlines `P_a(z) -> P_b(z)`, trim shoulders 0 mm flush via `.cut(leg_a).cut(leg_b)`, union concealed tenons, and boolean-cut matching blind mortises—no exposed thin tenon necks, no 1–2 mm gaps, and no tenons poking through functional top or resting surfaces.
   - **Blind sockets vs. through-bores**: Use blind sockets or stepped shoulders when a smooth rod/dowel must axially lock frame spacing (parts slide freely off a smooth rod in open through-holes); use through-bores only when retained by explicit fasteners. Keep every mating bore 360° enclosed with solid wall margin (`>= 5 mm`).
   - **Coaxial fasteners**: Define every dowel, nail, or screw joint once as a shared `(point, axis)` list and cut **both** mating solids from that same list (`0` `MISALIGNED_MATING_HOLES`).

4. **CadQuery Technical Invariants**:
   - Put driving dimensions in top-level constants; export module-level `result` as `cq.Compound` (multi-part) or `cq.Workplane`/`cq.Solid` (single part)—**never raw `cq.Assembly`**. `import math` explicitly with zero GUI calls.
   - Overlap sub-features of the same logical part by `>= 0.2–0.5 mm` before `.union()` so disjoint unions never spawn extra solids. Extend **every** through-cut and blind-hole/pocket cutter `>= 0.5 mm` outside the entry face (coplanar OCCT cuts create `NOT_WATERTIGHT` open edges).
   - Share global datums (`Z = 0` ground, `X = 0` / `Y = 0` symmetry planes). Resolve any `RIGID_BODY_INTERFERENCE` cleanly via exact boolean subtraction (`.cut()`), targeting 0 mm nominal contact (or `<= 0.20 mm` radial clearance for mating fits).
   - **2D wires & curved shells**: Deduplicate coincident polyline points and keep `>= 1 mm` margin between separate pockets. For axisymmetric shapes, revolve one closed 2D `(R, Z)` wall-section on `cq.Workplane("XZ")` around `(0, 1, 0)`. For non-axisymmetric dense/twisted hollow lofts (`>= 12` layers), loft open outer/inner skins with `BRepOffsetAPI_ThruSections(False, True)` (`ruled=True`) and sew all 5 boundary faces into a closed solid.

5. **FreeCAD Hygiene**: Put `PartDesign` features inside a `PartDesign::Body`; keep sketches fully constrained (`DOF == 0`); attach to origin/datum planes + `AttachmentOffset` (never `FaceN`); use `FreeCAD.openDocument(...)` when editing `.FCStd`; call `doc.recompute()` before `save()`/`saveAs()`.

## On-Demand Reference Routing (Load ONLY When Triggered)

| Trigger | Reference |
| :--- | :--- |
| Engineering drawing reconstruction | `references/03-engineering-drawing-reconstruction.md` |
| CAM, FEM, TechDraw, or specialized workbenches | `references/04-downstream-cam-fem.md` |
| Complex freeform/sweeps/gears or advanced FreeCAD | `references/02-parametric-feature-modeling.md` |
| Complex kinematic joints/mechanisms or DFM edge cases | `references/01-assembly-and-kinematics.md` |

## Verification & Visual Self-Audit (`scripts/cad_kit.py`)

```bash
python3 <skill_dir>/scripts/cad_kit.py check-cq <m.py> --python <py> --mode {assembly|single} --expected-solids <N> --target-bbox <dx,dy,dz> [--no-stability] [--render-views /tmp/cad_views] [--export-step /tmp/out.step]
python3 <skill_dir>/scripts/cad_kit.py check-fc <target.FCStd|script.py> --expect-mode <mode> [--python <py>] [--base <pre.FCStd>] [--precondition] [--check-csv result.csv]
```

- **Numeric & Physics Check**: Run `check-cq` with `--expected-solids` and `--target-bbox` (pass `--no-stability` for wall/door-mounted or hanging parts). Fix every error in `actionable_fixes` in a loop until `pass_preflight: true`—never stop on failure.
- **Visual Sanity Check**: For non-trivial shapes (seating, sloped, curved, splayed, or hanging assemblies), pass `--render-views /tmp/cad_views` and inspect `overview.png` as a real product designer: (1) is it genuinely usable and ergonomic (deep flat seat, backrest rails near the top of posts, upward `+Z` hooks)? (2) is material used efficiently (open strap frames or enclosed lightening cutouts instead of wasteful solid walls/blocks)? (3) is it stable and cleanly joined with zero floating or awkward artifacts? Fix root causes and re-verify until clean.
