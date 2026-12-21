---
name: cad-engineering
description: Fast, verification-driven CAD workflow for CadQuery and FreeCAD covering specification-faithful design, legible joinery, robust B-Rep modeling, and deterministic local verification (`scripts/cad_kit.py`).
---

# CAD Engineering Methodology

## Execution Discipline (Fast Path)

1. **Zero shell detours**: Read this file once; never run `ls`, `pwd`, `rg`, `find`, inspect helper scripts, or run ad-hoc probes before writing `solution.py`.
2. **Batch write + verify**: Lock topology, part count, axes, joints, and dimensions, then write `solution.py` and run `cad_kit.py` together in **one** shell call (`cat > solution.py <<'EOF' ... EOF && python3 <skill_dir>/scripts/cad_kit.py ...`).
3. **Mandatory verification, stop on pass**: You **must** run `cad_kit.py` and obtain `pass_preflight: true` before delivering—never finish without passing it, and never run duplicate parallel checks. Once `pass_preflight` is `true` with zero errors, stop immediately—do **not** edit `solution.py`, re-run `cad_kit.py`, or run `--render-views`.
4. **One-shot repair**: On `pass_preflight: false`, fix all `actionable_fixes` together in one edit + check call. Use `--render-views ./cad_views` (local relative dir, never `/tmp`) only for persistent ambiguity.

---

## 1. Topology, Proportions & Form

- **Exact topology & axes**: Match every part count, elevation (e.g., shorter front vs. taller rear uprights), role, and insertion axis (`+X`, `+Z`). On centrally joined lower-frame/upper-shell splits, keep floor supports on the lower frame—never add a 4-leg perimeter apron hiding the central joint, and never omit/miscount slats or panels.
- **Sloped cradles & bases**: Rest freestanding parts flat on `Z = 0`. Extrude sloped cradles as one continuous flat-bottomed wedge on `Z = 0`, always cutting a smooth rounded internal airflow/lightening cutout when specified and fusing any front retaining lip rising **above** the inclined top face; align modular end inserts along the sloped profile (never stilts under an elevated rail).
- **Handles & open frames**: Keep channels/frames open; taper ergonomic handles `~35–50%` narrower toward the tip.
- **Splayed stances**: When a broader-than-top ground footprint is specified (even if `--target-bbox` equals top width), **never set `foot_span <= top_width`**—make outer foot-to-foot span `≈ 1.045 * top_width` (`foot_center ≈ 0.522 * top_width - 0.5 * foot_size`, inside `±5.8%` tol) and inset leg tops `~12–18%` from top edges.
- **Vessels**: Flat resting foot (`base_dia >= 40–50%` of max dia unless narrow-stemmed). For bowl/full silhouettes, bulge belly widest near mid-height (`r_max > r_mouth`) curving gently inward to the mouth—never a straight-flaring cone or tumbler.

---

## 2. Legible Joinery & DFM

- **CNC panel slots & tenons**: Always cut **full-depth through-slots** through top AND vertical panels (never blind underside pockets on CNC flat-pack tops) with **flush stepped through-tenons** (`tenon_top == panel_top`, `tab_width >= 2 * thickness`, `>= 2` tabs on wide panels) on **both** vertical panels AND horizontal shelves/rails (never full-width shelves through full-width slots). Fillet internal cutouts (`r >= 4 mm`) and apply outer corner radii.
- **CNC dog-bones**: Always cut circular corner reliefs on every internal slot corner (even if a spec mentions ideal boolean cuts): center cylinders **at** `(cx ± sx/2, cy ± sy/2)` with matching box/cylinder centering so cylinders never detach (never offset outward by `r/√2`, which causes tangent non-manifold pinches), `r = min(4.5 mm, max(4.0 mm, 0.24 * thickness), 0.26 * min(sx, sy))`, axis = slot through-axis (`Z` horizontal, `X/Y` vertical). Fuse box + 4 cylinders first; cut overlapping divider slots sequentially (never overlapping solids in raw `cq.Compound`).
- **Underside mortises & central interlocks**: Keep top bearing faces smooth on underside-socketed assemblies, with tight radial clearance (`0.15–0.20 mm`/side). For rails entering angled/splayed posts, cut each post's mortise directly with the mating tenon solid (expanded `0.15 mm`, extended outside the entry face) instead of trimming the rail. On central underside slot-over-tenon splits, span the tenon along the main extrusion axis (`length = span - 2 * end_clearance`) and converge the lower frame into a **broader central neck/shoulder stopping `~20–30 mm` below the upper underside** so ONLY the narrower tenon bridges the gap.
- **X-braces & modular inserts**: On X-braces, cut **both** bars' opposing half-lap notches past mid-plane (`[z_mid - 0.2, z_top + 1]` and `[z_bot - 1, z_mid + 0.2]`, width `= bar_w + 0.4 mm`), stepping ends into leg tenons. Give modular inserts a solid bearing body (`>= 8–12 mm` thick) fused to a deep tenon (`>= 12–15 mm` or `20–30%` length) tapered visibly in the primary side elevation inside a matching socket (`0.2 mm` clearance seam, flush outer transition).
- **Coaxial fasteners**: Always drill specified nail/pin/dowel/screw bores at **every** mating joint—never delete them to clear `MISALIGNED_MATING_HOLES`. Build all solids first, define each shared bore once spanning into **both** mating solids (extending `>= 1.5 mm` outside the entry face), and cut every intersecting solid from that list without piercing unrelated parts.
- **Thin/flat 3D-printed snap-fits**: Build the lock **in-plane across full thickness** (never Z-face pins): male tongue with bold lateral retention bumps (`>= 1.5–2.5 mm` side protrusion in XY plan) engaging matching lateral detent recesses inside a forked female socket with continuous visible `~0.25–0.30 mm` clearance in the plan view.

---

## 3. Kernel-Specific Modeling Invariants

### CadQuery (Python)
- **Exports & booleans**: Top-level constants; `import math` when used; no GUI; export `result` as `cq.Compound` (assemblies) or `cq.Workplane`/`cq.Solid` (single)—never `cq.Assembly`. Overlap fused same-solid features `>= 0.5 mm`; extend through/blind-entry cutters `>= 1.5 mm` outside entry faces. For curved 2D profiles use smooth splines (`cq.Workplane.spline`, monotonic points without backtracking kinks) or `<= 24` total contour segments (never `50–100+` polyline edges, which crosshatch stacked panels); verify non-crossing contours (`SelfIntersectingWire`). Keep `max(solids, key=Volume)` if `.cut()` leaves slivers.
- **Batched patterns & origin**: Batch disjoint hole/slot grids in one sketch (`.pushPoints(pts).circle(r).cutThruAll()`) or disjoint `cq.Compound`—never `.cut()` in a loop. `.faces(...).workplane()` defaults to `CenterOfMass` (NOT `(0, 0)`)—always pass `centerOption="ProjectedOrigin"` or cut from global `cq.Workplane("XY")`. Enforce `min_dist >= hole_radius + border_margin` (`0.4–0.6 * pitch`) from **every** outer edge (CCW polygon edge dist `((bx-ax)*(py-ay)-(by-ay)*(px-ax))/hypot(bx-ax,by-ay)` + `assert len(pts) >= 4`).
- **Open-top hollow shells & twists**: Open mouth at `z = height`, 1 closed shell (`len(s.Shells()) == 1`), flat base `>= wall_thickness`, uniform wall:
  - *Axisymmetric*: Closed U-meridian on `XZ` -> `revolve(360)` around `Z`.
  - *Modulated/twisted*: Always ruled (`isRuled=True`, **never `ruled=False`**): loft open outer & inner skins via `BRepOffsetAPI_ThruSections(False, True, 1e-6)` (`CheckCompatibility(False)`, never `isSolid=True`), cap base, floor, and annular rim (`Face.makeFromWires(outer_top, [inner_top])`), sew -> `MakeSolid` -> `ShapeFix_Solid` (reverse if `Volume() < 0`). If using `outer.cut(inner)`, extend cutter `>= 2 mm` above `height`.
  - *Phase-locked twist*: Linear `phi(z) = total_twist * z / height` (treat `0.01–0.1` as `rad/mm`, clamp `total_twist` to `60°–180°` and `r_max * |total_twist/height| <= 0.95`, no mid-height kink), **always** use `n_layers = max(steps, ceil(abs(total_twist_deg)/6.0))` (`<= 6°/layer`), `u = 2*pi*i/N; r = base(z) + amp*cos(k*u); theta = u + phi(z); pt = (r*cos(theta), r*sin(theta), z)` (never `cos(k*(u-phi))`). On high-frequency twists keep inner cavity circular `r_in(z) = r_out_min(z) - wall`; fade waves at bottom ~5–10% so modulation reaches `z = height`.

### FreeCAD (Headless Python 1.x)
- Single `PartDesign::Body`, closed `Tip`, sketches on `Origin`/datum planes (never `FaceN`/`EdgeN`), `DOF == 0`, `solve() == 0`, `doc.recompute()` before `saveAs()`.

---

## 4. Verification CLI & References

```bash
python3 <skill_dir>/scripts/cad_kit.py check-cq <script.py> --python <py> --mode {assembly|single} --expected-solids <N> --target-bbox <dx,dy,dz> [--no-stability] [--render-views ./cad_views] [--export-step ./out.step]
python3 <skill_dir>/scripts/cad_kit.py check-fc <target.FCStd|script.py> --expect-mode partdesign [--python <py>] [--base <base.FCStd>]
```

References (load only if needed): `references/01-assembly-and-kinematics.md` (kinematics/DFM), `02-parametric-feature-modeling.md` (FreeCAD sweeps/gears), `03-engineering-drawing-reconstruction.md` (2D drawings), `04-downstream-cam-fem.md` (CAM/FEM/TechDraw).
