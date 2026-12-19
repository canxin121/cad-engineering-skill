# Layer 1: Multi-Part Assembly, Joints & Kinematics

Rules for multi-component products, structural frames, and articulated mechanisms.

## 1. Part & Joint Contract

Enumerate before coding:
- **Inventory & mating**: Exact solid count, part names, hub-to-child tree, joint types (butt, dado, mortise-tenon, bore-pin, snap-fit, kinematic), and insertion axes.
- **Boolean subtraction**: Every male tenon, tab, dowel, or rod entering a mating solid MUST have a paired `.cut()` on the receiving solid—never rely on visual overlap.
- **Splayed/angled joints**: Subtract the actual angled tenon solid (not an axis-aligned pocket) and verify `tenon_depth < panel_thickness` so tenons never pierce the opposite surface.
- **Snap-fit cantilevers**: Require explicit elastic deflection clearance and retention-bump undercut geometry.

## 2. Independence, Shells & CadQuery Export

- **Separate solids**: Model each distinct physical part as its own closed solid; use `.union()`/`.fuse()` only for monolithic features of one part.
- **High-curvature hollow shells**: If `.shell(-t)` fails on high-curvature multi-section lofts, build dual outer/inner lofted skins with an explicit bottom floor and sew/boolean into a closed solid.
- **CadQuery `result` contract**: Export multi-part assemblies as **`cq.Compound`** (`cq.Compound.makeCompound(solids)` or `assy.toCompound()`)—never raw `cq.Assembly`. Single parts export `cq.Workplane` or `cq.Solid`. Always `import math` explicitly.

## 3. Clearances, Interference & Stability

- **Thresholds**: Flush contact `<= 0.001 mm` gap; process clearance (sliding/press/CNC) `0.05–0.15 mm`; interference ceiling **`<= 1%`** of smaller solid volume (B-Rep assemblies) or **`<= 5%`** (kinematic assemblies).
- **Coaxiality & stability**: Derive mating bores/pins/slots from shared constants (verified via built-in `assembly.coaxial_holes`). Zero floating solids; for floor-standing assemblies, feet coplanar on `Z = 0` with center of mass `(cx, cy)` inside support polygon and closed load path; for wall-mounted, over-door, or suspended brackets/hangers, pass `--no-stability`.

## 4. Process-Material DFM Gate

- **CNC (3-axis)**: Tool access from primary setup axes, safe hole-to-edge margins, no unreachable dead cavities.
- **Thin sheet-metal vs. FDM**: Laser-cut sheet metal (`1.0–1.2 mm`) is valid with planar uniform-thickness plates, kerf-safe cutouts, and corner fillets; FDM/3D-printed structural walls stay **`>= 1.5 mm`** with watertight manifold shells (`0` open edges, `<= 2` faces/edge).

## 5. Kinematic Joints & DOF Table

Ground fixed base (`Grounded`) first, match exact joint count, and verify mechanism DOF:

| Joint Type | DOF | Typical Role |
| :--- | :---: | :--- |
| Grounded / Fixed | 0 | Anchor base frame or rigidly lock sub-parts |
| Revolute / Slider / Screw / Rack&Pinion / Gear / Belt | 1 | Hinges, linear rails, leadscrews, geared/belted drives |
| Cylindrical | 2 | Simultaneous axial slide + coaxial rotation |
| Ball | 3 | Spherical swivel / gimbal articulation |

## Verification

```bash
# Fast-path default (numeric-only; omit --render-views; never pass --pretty)
python3 <skill_dir>/scripts/cad_kit.py check-cq <assembly.py> --python <py> --mode assembly --expected-solids <N> --target-bbox <dx,dy,dz> [--no-stability] [--export-step /tmp/out.step]
python3 <skill_dir>/scripts/cad_kit.py check-fc <assembly.FCStd> --expect-mode assembly [--python <py>]
```

- **Fast-path visual skip**: For standard orthogonal/prismatic/plate assemblies, run numeric-only `check-cq` first (no `--render-views`). If `pass_preflight: true`, `actionable_fixes: []`, `overlaps: 0`, zero unpaired coaxial holes, and `step_reimport_ok: true`, **deliver immediately and skip rendering/image inspection**.
- **On-demand visual escalation**: Append `--render-views /tmp/cad_views` and inspect only `/tmp/cad_views/overview.png` ONLY when: (1) numeric checks fail/warn and spatial debugging is needed; (2) complex freeform, twisted lofts, organic shapes, or curved pipes where BBox cannot represent geometry; or (3) the user explicitly requests rendered views. Never run `which convert` or manually convert SVGs.
- **Built-in checks & `/tmp/` hygiene**: Skip `doctor`/`--help` when kernel paths are known; pass `--expected-solids` and `--target-bbox` together on the first run; keep default compact JSON (never `--pretty`), write all temporary views/STEP exports under `/tmp/`, pass `--no-stability` for wall-mounted, over-door, or suspended brackets/hangers, and rely on built-in `export_smoke_test.step_reimport_ok` and `assembly.coaxial_holes` instead of writing ad-hoc OCP scripts.
