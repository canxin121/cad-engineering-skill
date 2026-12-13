# Layer 3: Engineering Drawing Reconstruction

Workflow for recovering exact 3D parametric geometry from 2D multi-view drawings or visual specs.

## 1. Projection, Spatial Sign & Chirality Rules

- **Projection standard**: Identify **First-Angle (ISO)** vs. **Third-Angle (ANSI/ASME)** from the title-block symbol or view correspondence.
- **Datum origin**: Confirm corner `(0,0,0)` vs. centered origin convention before transcribing coordinates.
- **Extrusion sign**: Remember FreeCAD `XZ_Plane` pads along **`-Y`** by default—check `Reversed`.
- **Chirality & patterns**: Trace every asymmetric cutout, step, boss, and offset hole across Front/Top/Side views. Never substitute `Mirrored` (flips handedness) for `PolarPattern` (preserves handedness) on asymmetric features.

## 2. Callout & Dimension-Chain Closure

Build a Dimension & Feature Table and verify closure before coding:
- **Envelope & units**: Total `X`, `Y`, `Z` extents (mm unless stated).
- **Diameter vs. Radius**: Distinguish `Ø` from `R` on bores, bosses, fillets, and `BCD`.
- **Holes & depths**: Distinguish `THRU` vs. blind, counterbore (`⌴`), countersink (`⌵`), and pattern counts (`4×`, `6× EQ SP`). Prefer `ThroughAll` / `UpToFace` for through-holes.
- **Finishing & internal features**: Record every chamfer (`C`, `45° × d`) and fillet (`R`), plus dashed/section internal steps, ribs, and wall thicknesses.
- **Chain closure**: Confirm `sum(sub-spans) == overall` per axis and derive dependent values explicitly (e.g., wall = `(OD - ID) / 2`).

## 3. Reconstruction & Multi-Metric Verification

1. Start from the richest contour view, then project secondary features in canonical order; set `Refine = True` to prevent coplanar face splits.
2. Check **AABB (`bbox_mm`)** vs. **OBB (`obb_mm`)**: `obb_mm` for rotation-invariant extents, `bbox_mm` for world-axis alignment (`--bbox-tol` defaults to `0.05` for single parts).
3. Verify surface-type distribution and cylinder radius histogram (`Plane`, `Cylinder`, `Cone`, `Torus`) against all bores, bosses, and fillets.
4. Render 4-view orthographic + isometric views and visually compare silhouettes, handedness, holes, and step depths.

## Verification

```bash
python3 <skill_dir>/scripts/cad_kit.py inspect <artifact>
python3 <skill_dir>/scripts/cad_kit.py check-cq <model.py> --mode single --target-bbox <dx,dy,dz> --bbox-tol 0.05 --render-views views/
python3 <skill_dir>/scripts/cad_kit.py check-fc <part.FCStd> --expect-mode partdesign
```
