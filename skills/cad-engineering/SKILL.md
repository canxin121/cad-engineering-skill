---
name: cad-engineering
description: Verification-driven mechanical CAD workflow for CadQuery and FreeCAD covering first-principles physical design, assemblies, parametric modeling, drawing reconstruction, and CAM/FEM pipelines with zero-dependency local checks (`scripts/cad_kit.py`).
---

# CAD Engineering Methodology

Workflow: **1. Understand Real-World Form & Load Paths -> 2. Code Parametric Geometry -> 3. Numeric & Physics Verify (`cad_kit.py`) -> 4. Visual Sanity Audit (`--render-views`) -> 5. Fix Root Causes & Re-Verify until clean**.
After reading this file, write `solution.py` and run `cad_kit.py` in the **same shell command**—do **not** run `ls`/`rg`/`pwd`, read `references/`, or inspect `cad_kit.py`/`cq_probe.py`/OCP source files for standard CadQuery parts/assemblies. Always invoke `cad_kit.py` with `--python <cadquery_py>` (never run bare `python3 solution.py`).

## First-Principles Design & Engineering Rules

1. **Real-World Function & Natural Form First**:
   - Before coding, picture how the finished object works under gravity: where loads enter, how forces flow continuously to the floor or mounting surface, how carried items stay retained, and how a human interacts with it.
   - Follow the specification's dimensions, stock cross-sections, and planned component count faithfully. Only override an obvious coordinate/sign contradiction in a spec when following it literally would break basic usability (for example, a hanging hook must curve **upward `+Z`** so hung items rest in the bend rather than sliding off; an inclined resting surface needs a perpendicular or acute `<= 90°` upward stop lip at its downhill edge).
   - **Never game a geometric check by distorting the form** (e.g., stretching parts into unnatural shapes or fusing separate planned components just to silence a checker)—fix the underlying physical geometry instead.

2. **Load Paths, Stability & Proportional Material Efficiency**:
   - **Bearing & coplanar framing**: Seat flat horizontal load-bearing slats and shelves *on top of* their supporting rails with real 2D XY bearing overlap (`slat.zmin == rail.zmax`) rather than butt-gluing thin end-grain to side walls or relying on 1D knife-edge contacts. Keep frame rails coplanar with their uprights, avoid unbraced protruding stubs, and match stock cross-sections to the spec.
   - **Anti-tipping stability**: On tall or narrow freestanding multi-leg structures (`H >= 400 mm`), ensure the ground-contact footprint is wide enough to resist tipping under off-center loads—when leg tops must inset inward under a circular or polygonal top panel for edge margin, splay the legs naturally outward toward the floor and trim feet flat at `Z = 0`.
   - **Sensible material efficiency**: Design structural proportions like a real engineer—neither wasteful solid monoliths where an open frame, slender mounting straps, or a smooth enclosed lightening cutout belongs, nor flimsy disconnected stilts. Whenever lightening a thick body or sloped wedge, keep a clean closed load-bearing perimeter with adequate wall thickness around all edges, cutouts, and joints.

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
- **Visual Sanity Check**: For non-trivial shapes (sloped, curved, splayed, or hanging assemblies), pass `--render-views /tmp/cad_views` and inspect `overview.png` as a real designer: is the silhouette natural, usable, stable, cleanly joined, and free of awkward artifacts? If anything looks unnatural, fix the root cause and re-verify.
