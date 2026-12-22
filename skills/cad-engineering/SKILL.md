---
name: cad-engineering
description: Fast, verification-driven CAD workflow for CadQuery and FreeCAD covering faithful geometry, legible joinery, robust B-Rep modeling, and `scripts/cad_kit.py` checks.
---

# CAD Engineering Methodology

## Execution Discipline (Fast Path)

1. **Zero detours**: Read once; never run `ls`, `pwd`, `rg`, `find`, or inspect helper scripts before writing `solution.py`.
2. **Batch write + verify**: Lock topology, part count, axes, joints, and dimensions, then write `solution.py` and run `cad_kit.py` in **one** shell call (`cat > solution.py <<'EOF' ... EOF && python3 <skill_dir>/scripts/cad_kit.py ...`).
3. **Verify & stop on pass**: Must run `cad_kit.py` and get `pass_preflight: true` (never skip/duplicate). Once `pass_preflight: true` with zero errors, stop immediately—never edit `solution.py`, re-run `cad_kit.py`, or run `--render-views`.
4. **One-shot repair**: On failure, fix all `actionable_fixes` together in one edit + check call. Use `--render-views ./cad_views` (never `/tmp`) only if persistently ambiguous.

---

## 1. Topology, Proportions & Form

- **Topology, spans & asymmetry**: Match part counts, elevations (shorter front vs. taller rear uprights), roles, and axes (`+X`, `+Z`). Span wide back/upper panels `>= 75–100%` of frame width (never a narrow post). Offset asymmetric bay dividers visibly (widest `>= 1.5×` narrowest, never equal thirds). On centrally joined splits, keep floor supports on the lower frame—never a 4-leg outer apron hiding the center.
- **Sloped cradles & bases**: Rest freestanding parts flat on `Z = 0` with footprint enclosing COM. Extrude sloped cradles as one flat-bottomed wedge on `Z = 0` (body & inserts flush full-length), **always** cutting a large smooth rounded internal opening when airflow/heat dissipation/weight relief is specified, and fusing any front lip **above** the inclined face (never stilts).
- **Channels, shrouds & contours**: Keep mounting U-channels thin-walled and open (shorter rear lip vs. front drop unless equal walls specified; curve hanger tips upward). Protective shrouds/sheaths must enclose **BOTH top and bottom faces** (`top + bottom + closed sides`, open ONLY at sliding entry mouth with clearance—never expose top or seal all sides). Keep curved shell walls (never flatten into boxes), and sweep ergonomic grip curves along the full body edge (not an end spur).
- **Grips, slots & cavities**: Swell lofted grips `~45–60%` of transverse width (`ellipse(rx, ry)` or `makeEllipse` with `major_r >= minor_r`, `x_dir` on wide axis); taper flat handles (`~35–50%` narrower toward tip, never flaring wider) when tapered is specified. Open-top receptacles must enclose **ALL side walls** (open ONLY at `z = height`, never an open U-trough); cut top-edge scoops **downward from rim** (`z_cut = wall_top - notch_depth`, **NEVER from floor**, keeping `>= 60–75%` wall), pivot tilted slots at **`z = H/2`**, and on merged multi-cell hollows **fuse ALL solid outer volumes first, then cut ALL inner cavities together** (`outer_union.cut(inner_union)`—**NEVER union pre-hollowed rings**).
- **Stances & polygonal tops**: Default legs to **vertical** (`foot_xy == top_xy`) unless outward splay/angle is specified—size top to target XY on vertical-leg frames if target exceeds top param, insetting tops inside rounded corners (`|x_top| <= half_x - leg_half - corner_r`). **Only** when an outward-splayed wider-than-top stance is specified (even if `--target-bbox` equals top width), set outer foot span `≈ 1.045 * top_width` (`foot_center ≈ 0.522 * top_width - 0.5 * foot_size`) and inset tops `~12–18%`. On polygonal/circular tops, inset sockets strictly inside inradius (`r_top <= 0.72 * R_circum`, `>= 1.5 * leg_dia` margin—never on/outside a flat edge; splay feet if target XY > flat-to-flat).
- **Vessels**: Crisp flat foot (`base_dia >= 45–55%` of max dia unless narrow-stemmed; no round-bottom bulge at `z = 0`). Match meridian—bulging belly curving inward (`r_max > r_mouth`) for bowl/full forms, or rounded belly peaking near `40–55%` height tapering to a narrower straight neck (`r_neck ≈ 0.65–0.75 * max_radius`) for column/necked forms—**never** a cylinder, cone, or tiny bottom bulb.

---

## 2. Legible Joinery & DFM

- **CNC panel slots & tenons**: Cut **full-depth through-slots** through top AND vertical panels (never blind pockets on flat-pack tops) with **flush stepped through-tenons** (`tenon_top == panel_top`, shoulders flush on underside, `tab_width >= 2 * thickness`, `>= 2` tabs on wide panels)—every vertical panel AND horizontal shelf/stretcher **must** step into narrower end tabs with clear shoulders. Cut specified panel window cutouts (keep `>= 20%` stiles, `r >= 4 mm`) and fillet outer corners.
- **CNC dog-bones**: Cut circular reliefs on **female CNC slots ONLY** (keep male tenons rectangular so reliefs stay open, even if omitted/ideal cuts mentioned): cylinders at `(cx ± sx/2, cy ± sy/2)` (never offset `r/√2`), `r = min(5.2, max(4.5, 0.28 * t), 0.28 * min(sx, sy))`, axis = through-axis (`Z` horiz, `X/Y` vert). Fuse box + 4 cylinders first; cut overlapping slots sequentially (never overlapping solids in `cq.Compound`).
- **Underside mortises & central interlocks**: On post frames and two-part central-joint shells (NOT flat-pack panels), keep top faces smooth (blind underside mortise), clearance `0.15–0.20 mm`/side, and apply specified fillets. For rails entering angled posts, cut each post's mortise with the expanded tenon (`+0.15 mm`, extended outside entry face) rather than bisecting the rail. On central slot-over-tenon splits, extrude both halves as clean planar side profiles (never multi-post leg clusters or 4-leg aprons), converging the lower base into **one narrow central shoulder** (`width ≈ 2–3×` tenon width, `shoulder_top == upper_underside_z` flush—NO outer cheeks touching underside or air gap) with a bold full-span tenon (`span = width - 2 * end_clearance`, `z ∈ [upper_underside_z, upper_underside_z + tenon_h]`, `~60–70%` of shell thickness) entering the blind slot (`0.2 mm`/side).
- **X-braces & modular inserts**: Co-planar X-braces at the **same** Z with opposing half-lap notches past mid-plane (`>= 0.5 mm` overshoot, width `= bar_w + 1.6 mm`)—never stack flush—stepping ends into leg tenons. Size inline modular inserts as substantial extensions (`~20–30%` length, `>= 8–12 mm` thick) with deep tenons (`>= 15–20 mm`) **centered vertically and stepped/tapered to `~45–55%` of local height** inside closed sockets bounded by upper & lower walls (`0.2 mm` seam; never full-height butt slices).
- **Coaxial fasteners**: Drill specified nail/pin/dowel/screw bores at **every** mating joint—never omit or delete them to clear `MISALIGNED_MATING_HOLES`. Build solids first, define each shared bore once from the outer entry face (`>= 1.5 mm` outside) through **both** mating solids, cutting every intersecting solid without piercing unrelated parts.
- **Thin/flat 3D-printed snap-fits**: Build locks **in-plane across full thickness** (never Z-face pins): male tongue with bold lateral bumps (`>= 1.5–2.5 mm` in XY) engaging lateral detents in a forked female socket with continuous `~0.25–0.30 mm` plan clearance.

---

## 3. Kernel-Specific Modeling Invariants

### CadQuery (Python)
- **Exports, curves & sweeps**: Top-level constants; `import math`; no GUI; export `result` as `cq.Compound` (assemblies) or `cq.Workplane`/`cq.Solid` (single)—never `cq.Assembly`. Overlap fused features `>= 0.5 mm`; extend cutters `>= 1.5 mm` outside entry faces. Use monotonic `spline` or smooth `<= 28`-pt non-crossing `polyline` for curved/S-curve profiles (never `100+` vertices; check `SelfIntersectingWire`). For planar swept tubes use lines + tangent `threePointArc` with `isFrenet=False` (never `isFrenet=True` on splines) and place end caps tangentially (`cap_center = end_pt + tangent * r`, zero overlap). Keep `max(solids, key=Volume)` if `.cut()` leaves slivers.
- **Batched patterns & origin**: For dense flat-panel hole/slot arrays (`>= 16` cutouts), **NEVER use 3D `.cutThruAll()` or `.cut()` loops**—subtract in 2D via `cq.Sketch()...push(pts).circle(r, mode="s")` + `.placeSketch(sk).extrude(t)` (or `cq.Face.makeFromWires(outer_wire, hole_wires)` + `extrudeLinear`, `< 1s`!). Batch small patterns in one sketch or disjoint `cq.Compound`. `.faces(...).workplane()` defaults to `CenterOfMass`—pass `centerOption="ProjectedOrigin"` or cut in global `XY`. Filter and `assert` every hole stays inside ALL edges (`min_dist >= hole_r + margin`, `0.4–0.6 * pitch`, all 4/N bounds including top/bottom; CCW dist `((bx-ax)*(py-ay)-(by-ay)*(px-ax))/hypot(bx-ax,by-ay)` + `assert len(pts) >= 4`).
- **Open-top hollow shells & twists**: Open mouth at `z = height`, 1 closed shell (`len(s.Shells()) == 1`), flat base `>= wall_thickness`, uniform wall:
  - *Axisymmetric*: Closed U-meridian on `XZ` -> `revolve(360)` around `Z`.
  - *Modulated/twisted*: **NEVER `cq.Solid.makeLoft` or `ruled=False`** on twisted rings—loft open skins via `BRepOffsetAPI_ThruSections(False, True, 1e-6)` (`CheckCompatibility(False)`, `periodic=True` splines, never `isSolid=True`), cap base/floor/rim (`Face.makeFromWires(outer_top, [inner_top])`), sew -> `MakeSolid` -> `ShapeFix_Solid` (reverse if `Volume() < 0`). With `outer.cut(inner)`, extend cutter `>= 2 mm` above `height`.
  - *Phase-locked twist*: Linear `phi(z) = total_twist * z / height` (`0.01–0.1` = `rad/mm`, **always** clamp `total_twist` to `60°–180°` and `r_max * |total_twist/height| <= 0.95`), **always** `n_layers = max(steps, ceil(abs(total_twist_deg)/6.0))` (`<= 6°/layer`), `u = 2*pi*i/N; r = base(z) + amp*cos(k*u); theta = u + phi(z); pt = (r*cos(theta), r*sin(theta), z)` (never `cos(k*(u-phi))`). High-freq twists: circular cavity `r_in(z) = r_out_min(z) - wall`; fade waves bottom ~5–10%.

### FreeCAD (Headless Python 1.x)
- Single `PartDesign::Body`, closed `Tip`, sketches on `Origin`/datum planes (never `FaceN`/`EdgeN`), `DOF == 0`, `solve() == 0`, `doc.recompute()` before `saveAs()`.

---

## 4. Verification CLI & References

```bash
python3 <skill_dir>/scripts/cad_kit.py check-cq <script.py> --python <py> --mode {assembly|single} --expected-solids <N> --target-bbox <dx,dy,dz> [--no-stability] [--render-views ./cad_views] [--export-step ./out.step]
python3 <skill_dir>/scripts/cad_kit.py check-fc <target.FCStd|script.py> --expect-mode partdesign [--python <py>] [--base <base.FCStd>]
```

References: `references/01-assembly-and-kinematics.md`, `02-parametric-feature-modeling.md`, `03-engineering-drawing-reconstruction.md`, `04-downstream-cam-fem.md`.
