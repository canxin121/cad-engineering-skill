# Layer 4: Downstream Engineering Workflows (CAM, FEM & Specialized)

Rules for stateful documents with preconditions, CAM toolpaths, FEM simulations, and specialized artifacts.

## 1. Precondition Integrity

- Open supplied `.FCStd` files directly; never discard fixtures or rebuild from scratch.
- Do not modify geometry, placement, dimensions, or material of immutable `Body`/`Stock` objects unless requested.
- Call `doc.recompute()` before saving every contracted output (`.FCStd`, `.csv`, `.nc`, `.step`) to its exact path.

## 2. CAM / Machining Discipline

- **Multi-setup & Stock**: Keep reference `Body` and `Stock` (including `Stock` material) untouched; for multi-sided setups, orient each job's cloned `Model`—never move reference `Body`/`Stock`.
- **Tooling & cut parameters**: Tool diameter `< min_internal_fillet` / slot width; verify `FinalDepth` and cut-side (`Outside` vs. `Inside`).
- **Toolpath & removal accuracy**: Persist non-empty toolpath commands inside the document; keep **undercut** and **overcut** vs. `Stock - Target` **`<= 5%`**.

## 3. FEM 6-Step Completion Gate

Persist the complete simulation chain in the saved document:
1. **Analysis**: `Fem::FemAnalysis` container holding all simulation objects.
2. **Material & Units**: Assign Young's modulus, Poisson's ratio, density/yield in **CalculiX units (`mm / N / MPa / tonne`, e.g., `20 kN = 20000 N`)**.
3. **Boundary Conditions**: Exact Fixed constraints and Load vectors (magnitude, units, faces/edges, direction).
4. **3D Mesh**: Valid Gmsh mesh with explicit `CharacteristicLengthMax`/`Min` and zero degenerate elements.
5. **Solver**: Run CalculiX so `CCX_Results` (`Stats`, `vonMises`, `DisplacementLengths`) are populated and saved.
6. **Post-Processing & CSV**: Persist `FemPostWarpVectorFilter` / `PostPipeline` and `TextDocument` objects as requested, export `result.csv`, and verify finite non-zero stress/displacement values.

## 4. Specialized Workflows

- **`appearance`**: Persist native `ShapeMaterial` + `ShapeAppearance` properties on target solids.
- **`cloudpoint`**: Persist `Points::Feature` with requested `Points` + `Normal` vectors; keep or delete source mesh as contracted.
- **`spreadsheet`**: Keep live `Spreadsheet::Sheet` (`Body_Spreadsheet`) formulas, aliases, and recomputed cell values.
- **`measure`**: Persist non-zero native `Measure::*` objects in the document.
- **`mesh`**: Generate `Mesh::Feature` using requested mesher (`Standard` vs. `Gmsh`) and clean up temporary helper solids.
- **`techdraw`**: Persist `TechDraw::DrawPage` with `ProjGroup`, Section/Detail views, scales, and linked Dimensions.

## Verification

```bash
python3 <skill_dir>/scripts/cad_kit.py check-fc <out.FCStd> --expect-mode cam|fem|techdraw|mesh|measure|appearance|spreadsheet|cloudpoint --precondition --base <pre.FCStd> --check-csv result.csv
```
