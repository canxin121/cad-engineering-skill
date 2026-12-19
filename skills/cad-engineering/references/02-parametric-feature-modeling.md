# Layer 2: Parametric Feature Modeling & Robust Editing

Rules for editable history-based modeling (FreeCAD `PartDesign`, `Part` CSG, `Sketcher`).

## 1. Workbench Selection Rule

- **`PartDesign::Body` (`--expect-mode partdesign`)**: Default for editable single-body parametric feature trees (`Body.Tip` -> one closed solid).
  - *Allowed*: `PartDesign::*` (`Pad`, `Pocket`, `Revolution`, `Groove`, `Loft`, `Pipe`, `Hole`, `Additive*`, `Subtractive*`, `Helix`, `Boolean`, `Scaled`, `LinearPattern`, `PolarPattern`, `Mirrored`, `MultiTransform`, `Fillet`, `Chamfer`), `Sketcher::SketchObject`, `PartDesign::SubShapeBinder`, `App::Origin`/`Plane`/`Line`/`Point`, `Part::Datum*`.
  - *Disallowed in Body*: `Part::Box`/`Cylinder`/`Feature`, raw `TopoShape` leaves, legacy `PartDesign::ShapeBinder`.
- **`Part` CSG (`--expect-mode part`)**: ONLY when a task explicitly requires primitive CSG (`Part::Box`/`Torus`/`Scale`/`Fuse`/`Cut`) outside a Body.
- **Standalone `Sketcher::SketchObject` (`--expect-mode sketch`)**: Pure 2D constrained profiles.

## 2. Topology & Feature Order

- Set `Refine = True` on coplanar-merging `Pad`/`Pocket`/`Revolution` features to prevent face splits.
- Prefer analytic curves/features (`Line`, `Circle`, `Arc`, `Revolution`, `Hole`, `Fillet`, `Chamfer`) and native patterns (`Occurrences`) over B-splines or duplicated sketches.
- Align primary axes to world `X`/`Y`/`Z`; order: base -> additive -> subtractive -> patterns/mirrors -> fillets/chamfers.

## 3. Complex Geometry Formula Card

- **Helical gear**: $m_t = m_n / \cos\beta$, $\alpha_t = \arctan(\tan\alpha_n / \cos\beta)$, $d_p = z \cdot m_t$, normal addendum $m_n$ & dedendum $1.25\,m_n$, lead $L = \pi d_p / \tan\beta$; explicitly verify Left- vs. Right-hand twist.
- **Involute spline**: Default $30^\circ$ pressure angle and $1.25\,m$ radial tooth height (vs. $20^\circ$ / $2.25\,m$ for spur gears).
- **Sweeps/Pipes (`AdditivePipe`)**: Profile normal to path start; `Frenet`/`CorrectedFrenet` for 3D helical paths vs. `Fixed` for planar elbows; enforce `bend_radius > pipe_outer_radius`.
- **Springs & Impellers**: Helical springs via `AdditiveHelix` vs. disc (Belleville) springs via revolved conical annulus; impellers via revolved hub + lofted/swept blade + `PolarPattern`.
- **High-curvature multi-section hollow shells (CadQuery)**: Build planar closed spline wires for outer (`z=0..H`) and inner (`z=base..H`, offset inward along local normal); loft open skins via `BRepOffsetAPI_ThruSections(False, True)`, cap outer bottom, inner floor, and top annulus with `cq.Face.makeFromWires(...)`, and sew with `BRepBuilderAPI_Sewing(1e-3)` -> `BRepBuilderAPI_MakeSolid` -> `ShapeFix_Solid` (~3s vs. >60s hang for `makeLoft(ruled=False)` + `.cut()`).

## 4. Sketcher Hygiene & Headless FreeCAD 1.x API

- Confirm `DOF == 0`, `sketch.solve() == 0`, and clean closed wires with no overlapping edges.
- **Constraint traps**: Never combine `Coincident` with endpoint-to-endpoint `Tangent` or `Perpendicular` (redundant/conflicting). Delete Ellipse auto-generated internal alignment construction lines when extra geometry is forbidden.
- Use `Construction` mode for centerlines/foci and `ExternalGeometry` for 3D edges; remove stray helpers.
- Use `sketch.AttachmentSupport = [(plane, '')]` (never `sketch.Support`) on origin/datum planes + `AttachmentOffset` (never `FaceN`). Note `XZ_Plane` default pad extrudes along **`-Y`** (check `Reversed`).
- Store driving dimensions in `App::VarSet` or `Spreadsheet::Sheet`; call `doc.recompute()` before `doc.saveAs(...)`; verify `Body.Tip` and zero `Error`/`Invalid` objects; avoid `FreeCADGui`/`Gui`.

## Verification

```bash
python3 <skill_dir>/scripts/cad_kit.py check-fc <script.py> --expect-mode partdesign|part|sketch [--python <py>]
python3 <skill_dir>/scripts/cad_kit.py check-fc <edited.FCStd> --base <base.FCStd> --expect-mode partdesign [--python <py>]
# CadQuery fast-path default (numeric-only; omit --render-views; never pass --pretty)
python3 <skill_dir>/scripts/cad_kit.py check-cq <part.py> --python <py> --mode single --expected-solids 1 --target-bbox <dx,dy,dz> [--no-stability] [--export-step /tmp/out.step]
```

- **Fast-path visual skip**: For standard orthogonal/prismatic/plate parts, run numeric-only `check-cq` first (no `--render-views`). If `pass_preflight: true`, `actionable_fixes: []`, `overlaps: 0`, zero unpaired coaxial holes, and `step_reimport_ok: true`, **deliver immediately and skip rendering/image inspection**.
- **On-demand visual escalation**: Append `--render-views /tmp/cad_views` and inspect only `/tmp/cad_views/overview.png` ONLY when: (1) numeric checks fail/warn and spatial debugging is needed; (2) complex freeform, twisted lofts, organic shapes, or curved pipes where BBox cannot represent geometry; or (3) the user explicitly requests rendered views. Never run `which convert` or manually convert SVGs.
- **Built-in checks & `/tmp/` hygiene**: Skip `doctor`/`--help` when kernel paths are known; pass `--expected-solids` and `--target-bbox` together on the first run; keep default compact JSON (never `--pretty`), write all temporary views/STEP exports under `/tmp/`, pass `--no-stability` for wall-mounted, over-door, or suspended brackets/hangers, and rely on built-in `export_smoke_test.step_reimport_ok` (and `assembly.coaxial_holes` for multi-solid hole pairs) instead of writing ad-hoc OCP scripts.
