"""Fast pure-stdlib FreeCAD (.FCStd) archive XML/member probe and FEM CSV validator.

Zero external dependencies outside the Python standard library.
"""

from __future__ import annotations

import csv
import math
import re
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter
from pathlib import Path
from typing import Any

_JOINT_TYPE_MAP: dict[int, str] = {
    0: "Fixed",
    1: "Revolute",
    2: "Cylindrical",
    3: "Slider",
    4: "Ball",
    5: "Distance",
    6: "Parallel",
    7: "Perpendicular",
    8: "Angle",
    9: "RackPinion",
    10: "Screw",
    11: "Gears",
    12: "Belt",
}

_BUILTIN_VARSET_PROPS: frozenset[str] = frozenset({
    "ExpressionEngine",
    "Label",
    "Label2",
    "Visibility",
    "_GroupTouched",
})

_DIM_PROP_NAMES: frozenset[str] = frozenset({
    "Length",
    "Length2",
    "Width",
    "Height",
    "Radius",
    "Radius1",
    "Radius2",
    "Radius3",
    "Diameter",
    "Angle",
    "Angle1",
    "Angle2",
    "Angle3",
    "Thickness",
    "Size",
    "Depth",
})

_BOILERPLATE_TYPES: frozenset[str] = frozenset({
    "App::Origin",
    "App::Plane",
    "App::Line",
    "App::Point",
})

_FEM_SUPPORT_TYPES: frozenset[str] = frozenset({
    "Fem::ConstraintFixed",
    "Fem::ConstraintDisplacement",
    "Fem::ConstraintBearing",
})

_FEM_LOAD_TYPES: frozenset[str] = frozenset({
    "Fem::ConstraintForce",
    "Fem::ConstraintPressure",
    "Fem::ConstraintSelfWeight",
    "Fem::ConstraintHeatflux",
    "Fem::ConstraintTemperature",
})

_MEASURE_VALUE_PROPS: frozenset[str] = frozenset({
    "Distance",
    "Angle",
    "Length",
    "Area",
    "Radius",
    "Volume",
    "Value",
    "Delta",
    "DistanceX",
    "DistanceY",
    "DistanceZ",
})

SUPPORTED_MODES: frozenset[str] = frozenset({
    "partdesign",
    "part",
    "sketch",
    "assembly",
    "cam",
    "fem",
    "techdraw",
    "mesh",
    "measure",
    "appearance",
    "spreadsheet",
    "cloudpoint",
    "auto",
})

_VALID_MODES: frozenset[str] = SUPPORTED_MODES

_JOB_NC_RE = re.compile(r"^Job\d*\.nc$")


def _issue(sev: str, code: str, targets: list[str], fix: str) -> dict[str, Any]:
    return {"sev": sev, "code": code, "targets": targets, "fix": fix}


def _safe_float(raw: str | None) -> float | None:
    if raw is None:
        return None
    try:
        val = float(raw)
    except (TypeError, ValueError):
        return None
    return val if math.isfinite(val) else None


def _safe_int(raw: str | None) -> int | None:
    if raw is None:
        return None
    try:
        return int(raw)
    except (TypeError, ValueError):
        return None


def check_fem_csv(csv_path: str | Path) -> dict[str, Any]:
    """Validate a FEM results CSV file and summarize numeric column ranges."""
    path = Path(csv_path)
    issues: list[dict[str, Any]] = []

    if not path.is_file():
        issues.append(
            _issue(
                "err",
                "FEM_CSV_MISSING",
                [str(path)],
                "Export the FEM results CSV file before running verification.",
            )
        )
        return {
            "path": str(path),
            "exists": False,
            "row_count": 0,
            "columns": [],
            "numeric_summary": {},
            "issues": issues,
        }

    try:
        with path.open("r", encoding="utf-8-sig", newline="") as fh:
            reader = csv.DictReader(fh)
            columns = [c for c in (reader.fieldnames or []) if c is not None]
            if not columns:
                issues.append(
                    _issue(
                        "err",
                        "FEM_CSV_NO_HEADER",
                        [str(path)],
                        "Write a valid CSV header row with column names.",
                    )
                )
                return {
                    "path": str(path),
                    "exists": True,
                    "row_count": 0,
                    "columns": [],
                    "numeric_summary": {},
                    "issues": issues,
                }

            row_count = 0
            col_mins: dict[str, float] = {}
            col_maxs: dict[str, float] = {}
            col_counts: dict[str, int] = {}
            col_non_numeric: set[str] = set()
            col_non_finite: set[str] = set()

            for row in reader:
                row_count += 1
                for col in columns:
                    raw = row.get(col)
                    if raw is None:
                        continue
                    text = raw.strip()
                    if not text:
                        continue
                    try:
                        val = float(text)
                    except ValueError:
                        col_non_numeric.add(col)
                        continue
                    if not math.isfinite(val):
                        col_non_finite.add(col)
                        continue
                    col_counts[col] = col_counts.get(col, 0) + 1
                    if col not in col_mins or val < col_mins[col]:
                        col_mins[col] = val
                    if col not in col_maxs or val > col_maxs[col]:
                        col_maxs[col] = val
    except (OSError, csv.Error, UnicodeDecodeError) as exc:
        issues.append(
            _issue(
                "err",
                "FEM_CSV_PARSE_ERROR",
                [str(path)],
                f"Fix malformed CSV file ({type(exc).__name__}: {exc}).",
            )
        )
        return {
            "path": str(path),
            "exists": True,
            "row_count": 0,
            "columns": [],
            "numeric_summary": {},
            "issues": issues,
        }

    numeric_summary: dict[str, dict[str, float]] = {}
    for col in columns:
        if col in col_counts and col not in col_non_numeric:
            numeric_summary[col] = {
                "min": round(col_mins[col], 6),
                "max": round(col_maxs[col], 6),
            }

    if row_count == 0:
        issues.append(
            _issue(
                "err",
                "FEM_CSV_EMPTY",
                [str(path)],
                "FEM CSV contains a header but zero data rows; export solved node/element values.",
            )
        )
    if col_non_finite:
        issues.append(
            _issue(
                "err",
                "FEM_CSV_NON_FINITE",
                sorted(col_non_finite),
                "Remove NaN/Inf values by verifying FEM boundary conditions, material properties, and solver convergence.",
            )
        )
    if row_count > 0 and not numeric_summary:
        issues.append(
            _issue(
                "warn",
                "FEM_CSV_NO_NUMERIC_COLUMNS",
                [str(path)],
                "Ensure FEM CSV exports numeric field columns (e.g. displacement, von Mises stress).",
            )
        )

    return {
        "path": str(path),
        "exists": True,
        "row_count": row_count,
        "columns": columns,
        "numeric_summary": numeric_summary,
        "issues": issues,
    }


def _categorize_members(zf: zipfile.ZipFile) -> dict[str, Any]:
    brp: list[str] = []
    removalshape_brp: list[str] = []
    op_nc: list[str] = []
    bms: list[str] = []
    unv: list[str] = []
    vtu: list[str] = []
    fem_result_data: list[str] = []
    points_members: list[str] = []
    normal_members: list[str] = []
    shape_appearance: list[str] = []
    sizes: dict[str, int] = {}

    total_bytes = 0
    for info in zf.infolist():
        if info.is_dir():
            continue
        name = info.filename
        size = info.file_size
        total_bytes += size
        if size <= 0:
            continue
        sizes[name] = size
        base = Path(name).name
        lower = base.lower()

        if lower.endswith(".removalshape.brp"):
            removalshape_brp.append(name)
            brp.append(name)
        elif lower.endswith(".brp"):
            brp.append(name)
        elif lower.endswith(".nc"):
            if not _JOB_NC_RE.match(base) and not base.startswith("TC__"):
                op_nc.append(name)
        elif lower.endswith(".bms"):
            bms.append(name)
        elif lower.endswith(".unv"):
            unv.append(name)
        elif lower.endswith(".vtu"):
            vtu.append(name)
        elif base.startswith(("Stats", "vonMises", "DisplacementLengths")):
            fem_result_data.append(name)
        elif base == "Points" or (base.startswith("Points") and base[6:].isdigit()):
            points_members.append(name)
        elif base == "Normal" or (base.startswith("Normal") and base[6:].isdigit()):
            normal_members.append(name)
        elif base.startswith(("ShapeAppearance", "ShapeMaterial")):
            shape_appearance.append(name)

    def _bucket(names: list[str], *, limit: int = 20) -> dict[str, Any]:
        return {
            "count": len(names),
            "total_bytes": sum(sizes[n] for n in names),
            "files": sorted(names)[:limit],
        }

    return {
        "total_members": len(zf.infolist()),
        "total_bytes": total_bytes,
        "brp": _bucket(brp),
        "removalshape_brp": _bucket(removalshape_brp),
        "nc": _bucket(op_nc),
        "bms": _bucket(bms),
        "unv": _bucket(unv),
        "vtu": _bucket(vtu),
        "fem_result_data": _bucket(fem_result_data),
        "points": _bucket(points_members),
        "normal": _bucket(normal_members),
        "shape_appearance": _bucket(shape_appearance),
    }


def _compact_members(members: dict[str, Any], *, full: bool) -> dict[str, Any]:
    if full:
        return members
    out: dict[str, Any] = {
        "total_members": members["total_members"],
        "total_bytes": members["total_bytes"],
    }
    for key, val in members.items():
        if key in ("total_members", "total_bytes") or not isinstance(val, dict):
            continue
        if val.get("count", 0) > 0:
            out[key] = {
                "count": val["count"],
                "total_bytes": val["total_bytes"],
            }
    return out


def _extract_scalar_prop_value(prop_el: ET.Element) -> Any:
    for child in prop_el:
        tag = child.tag
        if tag in {"Float", "Quantity", "PropertyFloat"}:
            return _safe_float(child.attrib.get("value"))
        if tag in {"Integer", "PropertyInteger"}:
            return _safe_int(child.attrib.get("value"))
        if tag == "String":
            return child.attrib.get("value", "")
        if tag == "Bool":
            return child.attrib.get("value", "").lower() in {"true", "1"}
        if tag == "Link":
            return child.attrib.get("value", "")
    return None


def _extract_joint_type(prop_el: ET.Element) -> str | None:
    val = _extract_scalar_prop_value(prop_el)
    if isinstance(val, str) and val:
        return val
    if not isinstance(val, int):
        return None
    cel = prop_el.find("CustomEnumList")
    if cel is not None:
        enum_vals = [
            el.attrib.get("value", "")
            for el in cel
            if el.tag in {"Enum", "CustomEnum"} and el.attrib.get("value")
        ]
        if 0 <= val < len(enum_vals):
            return enum_vals[val]
    return _JOINT_TYPE_MAP.get(val, f"Unknown({val})")


def _extract_material_signature(prop_el: ET.Element) -> str | None:
    parts: list[str] = []
    for child in prop_el:
        if child.tag == "Map":
            items = sorted(
                (it.attrib.get("key", ""), it.attrib.get("value", ""))
                for it in child.findall("Item")
            )
            if items:
                parts.append("Map:" + ";".join(f"{k}={v}" for k, v in items))
        else:
            attrs = sorted(child.attrib.items())
            if attrs:
                parts.append(child.tag + ":" + ",".join(f"{k}={v}" for k, v in attrs))
    return "|".join(parts) if parts else None


def _parse_placement(prop_el: ET.Element) -> list[float] | None:
    pl = prop_el.find("PropertyPlacement")
    if pl is None:
        return None
    keys = ("Px", "Py", "Pz", "Q0", "Q1", "Q2", "Q3")
    vals: list[float] = []
    for k in keys:
        v = _safe_float(pl.attrib.get(k))
        if v is None:
            return None
        vals.append(round(v, 6))
    return vals


def _is_construction_geometry(geom_el: ET.Element) -> bool:
    c_el = geom_el.find("Construction")
    if c_el is not None and c_el.attrib.get("value", "").lower() in {"1", "true"}:
        return True
    if geom_el.attrib.get("Construction", "").lower() in {"1", "true"}:
        return True
    for ext in geom_el.findall(".//GeoExtension"):
        flags = ext.attrib.get("geometryModeFlags", "")
        if flags and all(ch in "01" for ch in flags):
            try:
                if int(flags, 2) & 2:
                    return True
            except ValueError:
                pass
    return False


def _parse_document_xml(xml_bytes: bytes) -> dict[str, Any]:
    root = ET.fromstring(xml_bytes)

    obj_types: dict[str, str] = {}
    obj_order: list[str] = []
    objects_el = root.find("Objects")
    if objects_el is not None:
        for obj in objects_el.findall("Object"):
            name = obj.attrib.get("name", "")
            otype = obj.attrib.get("type", "unknown")
            if name:
                obj_types[name] = otype
                obj_order.append(name)

    data_by_name: dict[str, ET.Element] = {}
    obj_data_el = root.find("ObjectData")
    if obj_data_el is not None:
        for obj in obj_data_el.findall("Object"):
            name = obj.attrib.get("name", "")
            if name:
                data_by_name[name] = obj
                if name not in obj_types:
                    obj_types[name] = "unknown"
                    obj_order.append(name)

    objects: list[dict[str, Any]] = []
    sketches: list[dict[str, Any]] = []
    grounded_joints: list[str] = []
    joint_counts: Counter[str] = Counter()
    techdraw_pages: list[dict[str, Any]] = []
    techdraw_counts = {"dimensions": 0, "sections": 0, "details": 0}
    measures: list[dict[str, Any]] = []
    meshes: list[dict[str, Any]] = []
    points_objs: list[dict[str, Any]] = []
    spreadsheets: list[dict[str, Any]] = []
    material_signatures: dict[str, dict[str, str]] = {}
    appearance_objects: list[str] = []

    cam_jobs: list[str] = []
    cam_stocks: list[str] = []
    cam_bodies: list[str] = []

    fem_buckets: dict[str, list[str]] = {
        "FemAnalysis": [],
        "Material": [],
        "ConstraintFixed": [],
        "ConstraintForce": [],
        "FemMesh": [],
        "FemSolver": [],
        "FemResult": [],
        "FemPostPipeline": [],
        "FemPostWarpVectorFilter": [],
        "TextDocument": [],
    }

    for name in obj_order:
        otype = obj_types.get(name, "unknown")
        data_el = data_by_name.get(name)
        props_el = data_el.find("Properties") if data_el is not None else None

        label = name
        tip: str | None = None
        placement: list[float] | None = None
        fully_constrained: bool | None = None
        joint_type_label: str | None = None
        views: list[str] = []
        spreadsheet_cells: int | None = None
        varset_props: dict[str, Any] = {}
        dims: dict[str, float] = {}
        obj_materials: dict[str, str] = {}
        measure_value: float | None = None
        has_operations_prop = False
        has_stock_prop = False
        has_object_to_ground = False
        has_appearance_prop = False

        geom_count = 0
        constr_count = 0
        constraint_count = 0
        external_geom: list[str] = []
        root_axis_overconstraints = 0

        if props_el is not None:
            for prop in props_el.findall("Property"):
                pname = prop.attrib.get("name", "")
                ptype = prop.attrib.get("type", "")

                if pname == "Label":
                    val = _extract_scalar_prop_value(prop)
                    if isinstance(val, str) and val:
                        label = val
                elif pname == "Tip":
                    val = _extract_scalar_prop_value(prop)
                    if isinstance(val, str) and val:
                        tip = val
                elif pname == "Placement":
                    placement = _parse_placement(prop)
                elif pname == "FullyConstrained":
                    val = _extract_scalar_prop_value(prop)
                    if isinstance(val, bool):
                        fully_constrained = val
                elif pname == "JointType":
                    joint_type_label = _extract_joint_type(prop)
                elif pname == "ObjectToGround":
                    has_object_to_ground = True
                elif pname == "Views":
                    ll = prop.find("LinkList")
                    if ll is not None:
                        views = [
                            lk.attrib.get("value", "")
                            for lk in ll.findall("Link")
                            if lk.attrib.get("value", "")
                        ]
                elif pname == "cells" and ptype == "Spreadsheet::PropertySheet":
                    cells_el = prop.find("Cells")
                    if cells_el is not None:
                        spreadsheet_cells = sum(
                            1
                            for c in cells_el.findall("Cell")
                            if c.attrib.get("content", "").strip()
                        )
                elif pname == "Geometry" and otype == "Sketcher::SketchObject":
                    gl = prop.find("GeometryList")
                    if gl is not None:
                        geoms = gl.findall("Geometry")
                        geom_count = len(geoms)
                        constr_count = sum(1 for g in geoms if _is_construction_geometry(g))
                elif pname == "Constraints" and otype == "Sketcher::SketchObject":
                    cl = prop.find("ConstraintList")
                    if cl is not None:
                        constraints = cl.findall("Constraint")
                        constraint_count = len(constraints)
                        for c_el in constraints:
                            is_active = c_el.attrib.get("IsActive", "1").strip().lower()
                            is_driving = c_el.attrib.get("IsDriving", "1").strip().lower()
                            if is_active in {"0", "false"} or is_driving in {"0", "false"}:
                                continue
                            ctype = c_el.attrib.get("Type", "")
                            first = _safe_int(c_el.attrib.get("First"))
                            second = _safe_int(c_el.attrib.get("Second"))
                            if ctype == "10" and first in (-1, -2) and second is not None and second >= 0:
                                root_axis_overconstraints += 1
                elif pname == "ExternalGeometry" and otype == "Sketcher::SketchObject":
                    lsl = prop.find("LinkSubList")
                    if lsl is not None:
                        for lk in lsl.findall("Link"):
                            ref_obj = lk.attrib.get("obj", "")
                            ref_sub = lk.attrib.get("sub", "")
                            if ref_obj:
                                external_geom.append(f"{ref_obj}.{ref_sub}" if ref_sub else ref_obj)
                elif pname == "Operations":
                    has_operations_prop = True
                elif pname == "Stock":
                    has_stock_prop = True
                elif pname in {"ShapeMaterial", "ShapeAppearance", "Material"}:
                    sig = _extract_material_signature(prop)
                    if sig is not None:
                        obj_materials[pname] = sig
                    if pname in {"ShapeMaterial", "ShapeAppearance"}:
                        has_appearance_prop = True

                if pname in _DIM_PROP_NAMES:
                    dim_val = _extract_scalar_prop_value(prop)
                    if isinstance(dim_val, (int, float)):
                        dims[pname] = round(float(dim_val), 6)

                if otype.startswith("Measure::") and measure_value is None and pname in _MEASURE_VALUE_PROPS:
                    mval = _extract_scalar_prop_value(prop)
                    if isinstance(mval, (int, float)):
                        measure_value = round(float(mval), 6)

                if otype == "App::VarSet" and pname and pname not in _BUILTIN_VARSET_PROPS:
                    varset_props[pname] = _extract_scalar_prop_value(prop)

        if obj_materials:
            material_signatures[name] = obj_materials
        if has_appearance_prop:
            appearance_objects.append(name)

        entry: dict[str, Any] = {
            "name": name,
            "label": label,
            "type": otype,
        }
        if tip is not None:
            entry["tip"] = tip
        if placement is not None:
            entry["placement"] = placement
        if fully_constrained is not None:
            entry["fully_constrained"] = fully_constrained
        if joint_type_label is not None:
            entry["joint_type"] = joint_type_label
        if views:
            entry["views"] = views
        if spreadsheet_cells is not None:
            entry["populated_cells"] = spreadsheet_cells
        if varset_props:
            entry["varset_props"] = varset_props
        if dims:
            entry["dims"] = dims
        objects.append(entry)

        if otype == "Sketcher::SketchObject":
            sketches.append({
                "name": name,
                "label": label,
                "fully_constrained": fully_constrained,
                "geometry_count": geom_count,
                "construction_count": constr_count,
                "constraint_count": constraint_count,
                "external_geometry": external_geom,
                "root_axis_overconstraint_count": root_axis_overconstraints,
            })

        if (
            name.startswith("GroundedJoint")
            or label.startswith("GroundedJoint")
            or has_object_to_ground
        ):
            grounded_joints.append(name)
        if joint_type_label is not None:
            joint_counts[joint_type_label] += 1

        if otype == "PartDesign::Body":
            cam_bodies.append(name)
        if (
            (otype.startswith("Path::") and (name.startswith("Job") or label.startswith("Job")))
            or (has_operations_prop and has_stock_prop)
        ):
            cam_jobs.append(name)
        if name == "Stock" or label == "Stock" or name.startswith("Stock"):
            cam_stocks.append(name)

        if otype == "Fem::FemAnalysis":
            fem_buckets["FemAnalysis"].append(name)
        elif otype == "App::MaterialObjectPython" or ("Fem" in otype and "Material" in otype):
            fem_buckets["Material"].append(name)
        elif otype in _FEM_SUPPORT_TYPES:
            fem_buckets["ConstraintFixed"].append(name)
        elif otype in _FEM_LOAD_TYPES:
            fem_buckets["ConstraintForce"].append(name)
        elif otype.startswith("Fem::FemMesh"):
            fem_buckets["FemMesh"].append(name)
        elif otype.startswith("Fem::FemSolver"):
            fem_buckets["FemSolver"].append(name)
        elif otype.startswith("Fem::FemResult"):
            fem_buckets["FemResult"].append(name)
        elif otype == "Fem::FemPostWarpVectorFilter" or "FemPostWarpVectorFilter" in otype:
            fem_buckets["FemPostWarpVectorFilter"].append(name)
        elif otype.startswith("Fem::FemPostPipeline"):
            fem_buckets["FemPostPipeline"].append(name)
        elif otype == "App::TextDocument" or "TextDocument" in otype:
            fem_buckets["TextDocument"].append(name)

        if otype == "TechDraw::DrawPage":
            techdraw_pages.append({"name": name, "label": label, "views": views})
        elif otype == "TechDraw::DrawViewDimension":
            techdraw_counts["dimensions"] += 1
        elif otype == "TechDraw::DrawViewSection":
            techdraw_counts["sections"] += 1
        elif otype == "TechDraw::DrawViewDetail":
            techdraw_counts["details"] += 1
        elif otype.startswith("Measure::"):
            m_entry: dict[str, Any] = {"name": name, "label": label, "type": otype}
            if measure_value is not None:
                m_entry["value"] = measure_value
            measures.append(m_entry)
        elif otype == "Mesh::Feature" or otype.startswith("Mesh::"):
            meshes.append({"name": name, "label": label, "type": otype})
        elif otype == "Points::Feature" or otype.startswith("Points::"):
            points_objs.append({"name": name, "label": label, "type": otype})
        elif otype == "Spreadsheet::Sheet":
            spreadsheets.append({
                "name": name,
                "label": label,
                "populated_cells": spreadsheet_cells or 0,
            })

    type_counts = dict(Counter(obj_types.values()))
    return {
        "objects": objects,
        "type_counts": type_counts,
        "material_signatures": material_signatures,
        "sketches": sketches,
        "assembly": {
            "grounded_joints": grounded_joints,
            "joint_counts": dict(joint_counts),
        },
        "cam_objects": {
            "jobs": cam_jobs,
            "stocks": cam_stocks,
            "bodies": cam_bodies,
        },
        "fem_objects": fem_buckets,
        "specialized_objects": {
            "techdraw_pages": techdraw_pages,
            "techdraw_counts": techdraw_counts,
            "measures": measures,
            "meshes": meshes,
            "points": points_objs,
            "spreadsheets": spreadsheets,
            "appearance_objects": appearance_objects,
        },
    }


def _placements_differ(a: list[float] | None, b: list[float] | None, tol: float = 1e-5) -> bool:
    if a is None and b is None:
        return False
    if a is None or b is None or len(a) != len(b):
        return True
    return any(abs(x - y) > tol for x, y in zip(a, b, strict=True))


def _dims_differ(a: dict[str, float], b: dict[str, float], tol: float = 1e-5) -> list[str]:
    changed: list[str] = []
    for key in sorted(set(a) | set(b)):
        va = a.get(key)
        vb = b.get(key)
        if va is None or vb is None or abs(va - vb) > tol:
            changed.append(key)
    return changed


def _materials_differ(a: dict[str, str], b: dict[str, str]) -> list[str]:
    changed: list[str] = []
    for key in ("ShapeMaterial", "Material"):
        if a.get(key) != b.get(key):
            changed.append(key)
    return changed


def _is_reference_precondition_obj(obj: dict[str, Any]) -> bool:
    otype = obj.get("type", "")
    name = obj.get("name", "")
    label = obj.get("label", "")
    if otype == "PartDesign::Body" or otype.startswith("Part::"):
        return True
    return any(tok in (name, label) or name.startswith(tok) for tok in ("Stock", "Body", "Model"))


def _compute_base_diff(
    base_path: Path,
    target_objects: list[dict[str, Any]],
    target_materials: dict[str, dict[str, str]],
) -> tuple[dict[str, Any] | None, list[dict[str, Any]]]:
    issues: list[dict[str, Any]] = []
    if not base_path.is_file():
        issues.append(
            _issue(
                "warn",
                "BASE_ARCHIVE_NOT_FOUND",
                [str(base_path)],
                "Verify `--base` path points to an existing reference .FCStd file.",
            )
        )
        return None, issues

    try:
        with zipfile.ZipFile(base_path, "r") as bzf:
            if "Document.xml" not in bzf.namelist():
                issues.append(
                    _issue(
                        "warn",
                        "BASE_ARCHIVE_INVALID",
                        [str(base_path)],
                        "Base .FCStd archive is missing Document.xml.",
                    )
                )
                return None, issues
            base_parsed = _parse_document_xml(bzf.read("Document.xml"))
    except (zipfile.BadZipFile, ET.ParseError, OSError) as exc:
        issues.append(
            _issue(
                "warn",
                "BASE_ARCHIVE_UNREADABLE",
                [str(base_path)],
                f"Could not read base .FCStd archive ({type(exc).__name__}: {exc}).",
            )
        )
        return None, issues

    base_map = {o["name"]: o for o in base_parsed["objects"]}
    target_map = {o["name"]: o for o in target_objects}
    base_materials = base_parsed.get("material_signatures", {})

    added = [
        {"name": name, "type": target_map[name]["type"]}
        for name in sorted(set(target_map) - set(base_map))
    ]
    removed = [
        {"name": name, "type": base_map[name]["type"]}
        for name in sorted(set(base_map) - set(target_map))
    ]
    modified: list[dict[str, Any]] = []
    for name in sorted(set(base_map) & set(target_map)):
        bo = base_map[name]
        to = target_map[name]
        changes: list[str] = []
        if bo.get("type") != to.get("type"):
            changes.append(f"type:{bo.get('type')}->{to.get('type')}")
        if _placements_differ(bo.get("placement"), to.get("placement")):
            changes.append("placement")
        dim_changes = _dims_differ(bo.get("dims", {}), to.get("dims", {}))
        if dim_changes:
            changes.append(f"dims:{','.join(dim_changes)}")
        mat_changes = _materials_differ(base_materials.get(name, {}), target_materials.get(name, {}))
        if mat_changes:
            changes.append(f"material:{','.join(mat_changes)}")
        if changes:
            modified.append({"name": name, "type": to.get("type", ""), "changes": changes})

    return {
        "base_path": str(base_path),
        "added": added,
        "removed": removed,
        "modified": modified,
        "base_objects_by_name": base_map,
    }, issues


def _infer_mode(
    type_counts: dict[str, int],
    assembly: dict[str, Any],
    cam: dict[str, Any],
    fem: dict[str, Any],
    specialized: dict[str, Any],
) -> str:
    if fem["has_analysis"] or any(t.startswith("Fem::") for t in type_counts):
        return "fem"
    if cam["has_job"] or cam["operation_nc_count"] > 0 or any(t.startswith("Path::") for t in type_counts):
        return "cam"
    if (
        assembly["grounded_joints"]
        or assembly["joint_counts"]
        or any(t.startswith("Assembly::") for t in type_counts)
    ):
        return "assembly"
    if specialized["techdraw_pages"]:
        return "techdraw"
    if specialized["measures"]:
        return "measure"
    if specialized["points"] or "Points::Feature" in type_counts:
        return "cloudpoint"
    if specialized["meshes"] or "Mesh::Feature" in type_counts:
        return "mesh"
    if specialized["spreadsheets"] or "Spreadsheet::Sheet" in type_counts:
        return "spreadsheet"
    if "PartDesign::Body" in type_counts:
        return "partdesign"
    if any(t.startswith("Part::") for t in type_counts):
        return "part"
    if "Sketcher::SketchObject" in type_counts:
        return "sketch"
    return "partdesign"


def _compact_sketches(sketches: list[dict[str, Any]]) -> dict[str, Any]:
    unconstrained = sum(1 for s in sketches if s["fully_constrained"] is False)
    flagged = [
        s
        for s in sketches
        if (
            s["fully_constrained"] is False
            or s["root_axis_overconstraint_count"] > 0
            or s["geometry_count"] == 0
        )
    ]
    return {
        "count": len(sketches),
        "unconstrained": unconstrained,
        "flagged": flagged,
    }


def _compact_objects(objects: list[dict[str, Any]], *, limit: int = 30) -> tuple[list[dict[str, Any]], bool]:
    filtered = [o for o in objects if o.get("type") not in _BOILERPLATE_TYPES]
    truncated = len(filtered) > limit
    slim = [{k: v for k, v in o.items() if k != "placement"} for o in filtered[:limit]]
    return slim, truncated


def _compact_specialized(specialized: dict[str, Any], mode: str) -> dict[str, Any]:
    if mode == "techdraw":
        return {
            "techdraw_pages": specialized["techdraw_pages"],
            "techdraw_dimension_count": specialized["techdraw_dimension_count"],
            "techdraw_section_count": specialized["techdraw_section_count"],
            "techdraw_detail_count": specialized["techdraw_detail_count"],
        }
    if mode == "measure":
        return {"measures": specialized["measures"]}
    if mode == "mesh":
        return {"meshes": specialized["meshes"], "bms_bytes": specialized["bms_bytes"]}
    if mode == "cloudpoint":
        return {
            "points": specialized["points"],
            "points_bytes": specialized["points_bytes"],
            "normal_bytes": specialized["normal_bytes"],
        }
    if mode == "spreadsheet":
        return {"spreadsheets": specialized["spreadsheets"]}
    if mode == "appearance":
        return {
            "has_shape_appearance": specialized["has_shape_appearance"],
            "appearance_objects": specialized["appearance_objects"],
            "shape_appearance_bytes": specialized["shape_appearance_bytes"],
        }
    return specialized


def inspect_fcstd_archive(
    fcstd_path: str | Path,
    *,
    expect_mode: str = "auto",
    base_path: str | None = None,
    has_precondition: bool = False,
    check_csv: str | None = None,
    full: bool = False,
    include_objects: bool = False,
) -> dict[str, Any]:
    """Inspect a FreeCAD .FCStd zip archive purely via stdlib zipfile + XML parsing."""
    path = Path(fcstd_path)
    mode = expect_mode.lower() if expect_mode.lower() in SUPPORTED_MODES else "auto"
    fixes: list[dict[str, Any]] = []

    if not path.is_file():
        fixes.append(
            _issue(
                "err",
                "ARCHIVE_NOT_FOUND",
                [str(path)],
                "Verify the target .FCStd file exists before running archive inspection.",
            )
        )
        return {
            "path": str(path),
            "valid_zip": False,
            "expect_mode": mode,
            "resolved_mode": mode,
            "actionable_fixes": fixes,
        }

    try:
        with zipfile.ZipFile(path, "r") as zf:
            bad_member = zf.testzip()
            if bad_member is not None:
                fixes.append(
                    _issue(
                        "err",
                        "ARCHIVE_CORRUPT_ZIP",
                        [bad_member],
                        f"Re-save the .FCStd archive; member `{bad_member}` failed CRC integrity check.",
                    )
                )
            members = _categorize_members(zf)
            if "Document.xml" not in zf.namelist():
                fixes.append(
                    _issue(
                        "err",
                        "ARCHIVE_MISSING_DOCUMENT_XML",
                        [str(path)],
                        "Archive is missing Document.xml; re-save using FreeCAD `doc.saveAs(...)`.",
                    )
                )
                return {
                    "path": str(path),
                    "valid_zip": bad_member is None,
                    "expect_mode": mode,
                    "resolved_mode": mode,
                    "archive_members": _compact_members(members, full=full),
                    "actionable_fixes": fixes,
                }
            xml_bytes = zf.read("Document.xml")
    except (zipfile.BadZipFile, OSError) as exc:
        fixes.append(
            _issue(
                "err",
                "ARCHIVE_INVALID_ZIP",
                [str(path)],
                f"Target is not a readable .FCStd zip archive ({type(exc).__name__}: {exc}).",
            )
        )
        return {
            "path": str(path),
            "valid_zip": False,
            "expect_mode": mode,
            "resolved_mode": mode,
            "actionable_fixes": fixes,
        }

    try:
        parsed = _parse_document_xml(xml_bytes)
    except ET.ParseError as exc:
        fixes.append(
            _issue(
                "err",
                "ARCHIVE_XML_PARSE_ERROR",
                ["Document.xml"],
                f"Document.xml is malformed ({exc}); re-save from FreeCAD.",
            )
        )
        return {
            "path": str(path),
            "valid_zip": bad_member is None,
            "expect_mode": mode,
            "resolved_mode": mode,
            "archive_members": _compact_members(members, full=full),
            "actionable_fixes": fixes,
        }

    objects = parsed["objects"]
    type_counts = parsed["type_counts"]
    sketches = parsed["sketches"]
    assembly = parsed["assembly"]
    material_signatures = parsed["material_signatures"]

    cam_objs = parsed["cam_objects"]
    cam: dict[str, Any] = {
        "operation_nc_count": members["nc"]["count"],
        "removalshape_brp_count": members["removalshape_brp"]["count"],
        "has_job": bool(cam_objs["jobs"]),
        "has_stock": bool(cam_objs["stocks"]),
        "has_body": bool(cam_objs["bodies"]),
        "jobs": cam_objs["jobs"],
        "stocks": cam_objs["stocks"],
    }
    if full:
        cam["operation_nc_files"] = members["nc"]["files"]
        cam["removalshape_brp_files"] = members["removalshape_brp"]["files"]

    fem_objs = parsed["fem_objects"]
    csv_check_res = check_fem_csv(check_csv) if check_csv else None
    fem: dict[str, Any] = {
        "has_analysis": bool(fem_objs["FemAnalysis"]),
        "has_material": bool(fem_objs["Material"]),
        "has_constraint_fixed": bool(fem_objs["ConstraintFixed"]),
        "has_constraint_force": bool(fem_objs["ConstraintForce"]),
        "has_fem_mesh": bool(fem_objs["FemMesh"]),
        "has_fem_solver": bool(fem_objs["FemSolver"]),
        "has_fem_result": bool(fem_objs["FemResult"]),
        "has_post_pipeline": bool(fem_objs["FemPostPipeline"]),
        "has_warp_filter": bool(fem_objs["FemPostWarpVectorFilter"]),
        "has_text_document": bool(fem_objs["TextDocument"]),
        "unv_count": members["unv"]["count"],
        "vtu_count": members["vtu"]["count"],
        "result_data_count": members["fem_result_data"]["count"],
        "objects": {k: v for k, v in fem_objs.items() if v},
        "csv_check": csv_check_res,
    }

    spec_objs = parsed["specialized_objects"]
    td_counts = spec_objs["techdraw_counts"]
    has_shape_appearance = bool(spec_objs["appearance_objects"]) or members["shape_appearance"]["count"] > 0
    specialized: dict[str, Any] = {
        "techdraw_pages": spec_objs["techdraw_pages"],
        "techdraw_dimension_count": td_counts["dimensions"],
        "techdraw_section_count": td_counts["sections"],
        "techdraw_detail_count": td_counts["details"],
        "measures": spec_objs["measures"],
        "meshes": spec_objs["meshes"],
        "bms_bytes": members["bms"]["total_bytes"],
        "points": spec_objs["points"],
        "points_bytes": members["points"]["total_bytes"],
        "normal_bytes": members["normal"]["total_bytes"],
        "spreadsheets": spec_objs["spreadsheets"],
        "has_shape_appearance": has_shape_appearance,
        "appearance_objects": spec_objs["appearance_objects"],
        "shape_appearance_bytes": members["shape_appearance"]["total_bytes"],
    }

    resolved_mode = (
        _infer_mode(type_counts, assembly, cam, fem, specialized) if mode == "auto" else mode
    )

    base_diff: dict[str, Any] | None = None
    if base_path:
        raw_diff, diff_issues = _compute_base_diff(Path(base_path), objects, material_signatures)
        fixes.extend(diff_issues)
        if raw_diff is not None:
            base_map = raw_diff.pop("base_objects_by_name")
            base_diff = raw_diff
            if has_precondition:
                removed_ref = [
                    r["name"]
                    for r in base_diff["removed"]
                    if _is_reference_precondition_obj(base_map[r["name"]])
                ]
                if removed_ref:
                    fixes.append(
                        _issue(
                            "err",
                            "PRECONDITION_OBJECT_REMOVED",
                            removed_ref,
                            "Preserve all reference Body/Stock/base parts from the supplied precondition .FCStd.",
                        )
                    )
                modified_ref = [
                    m["name"]
                    for m in base_diff["modified"]
                    if _is_reference_precondition_obj(base_map[m["name"]])
                ]
                if modified_ref:
                    fixes.append(
                        _issue(
                            "err",
                            "PRECONDITION_OBJECT_MODIFIED",
                            modified_ref,
                            "Do not alter type, placement, material, or primitive dimensions of precondition reference parts.",
                        )
                    )

    if not objects:
        fixes.append(
            _issue(
                "err",
                "EMPTY_DOCUMENT",
                [str(path)],
                "Document.xml contains zero objects; ensure features are added and saved.",
            )
        )

    # Mode-specific archive checks
    if resolved_mode == "partdesign":
        bodies = [o for o in objects if o["type"] == "PartDesign::Body"]
        if not bodies:
            fixes.append(
                _issue(
                    "err",
                    "MISSING_PARTDESIGN_BODY",
                    [str(path)],
                    "Create a `PartDesign::Body` containing parametric Sketcher and PartDesign features.",
                )
            )
        else:
            no_tip = [b["name"] for b in bodies if not b.get("tip")]
            if no_tip:
                fixes.append(
                    _issue(
                        "err",
                        "PARTDESIGN_BODY_NO_TIP",
                        no_tip,
                        "Ensure every PartDesign::Body has an active Tip feature and call `doc.recompute()`.",
                    )
                )
        if members["brp"]["count"] == 0:
            fixes.append(
                _issue(
                    "err",
                    "MISSING_BREP_SHAPES",
                    [str(path)],
                    "No non-empty .brp shape files found; call `doc.recompute()` before `doc.saveAs(...)`.",
                )
            )
        unconstrained = [s["name"] for s in sketches if s["fully_constrained"] is False]
        if unconstrained:
            fixes.append(
                _issue(
                    "warn",
                    "SKETCH_NOT_FULLY_CONSTRAINED",
                    unconstrained[:10],
                    "Fully constrain all sketches (DOF = 0) so parametric edits remain stable.",
                )
            )
        over_root = [s["name"] for s in sketches if s["root_axis_overconstraint_count"] > 0]
        if over_root:
            fixes.append(
                _issue(
                    "warn",
                    "SKETCH_ROOT_AXIS_CONSTRAINT",
                    over_root[:10],
                    "Inspect Type=10 constraints targeting root axes (-1/-2) for potential over-constraint.",
                )
            )

    elif resolved_mode == "part":
        part_objs = [o for o in objects if o["type"].startswith("Part::") or o["type"] == "PartDesign::Body"]
        if not part_objs:
            fixes.append(
                _issue(
                    "err",
                    "PART_MISSING_FEATURE",
                    [str(path)],
                    "Add at least one `Part::*` solid/shape object to the document.",
                )
            )
        if members["brp"]["count"] == 0:
            fixes.append(
                _issue(
                    "err",
                    "MISSING_BREP_SHAPES",
                    [str(path)],
                    "No non-empty .brp shape files found; call `doc.recompute()` before `doc.saveAs(...)`.",
                )
            )

    elif resolved_mode == "sketch":
        if not sketches:
            fixes.append(
                _issue(
                    "err",
                    "MISSING_SKETCH",
                    [str(path)],
                    "Add at least one `Sketcher::SketchObject` to the document.",
                )
            )
        else:
            empty_sk = [s["name"] for s in sketches if s["geometry_count"] == 0]
            if empty_sk:
                fixes.append(
                    _issue(
                        "err",
                        "EMPTY_SKETCH",
                        empty_sk,
                        "Add sketch geometry curves before constraining and saving.",
                    )
                )
            unconstrained = [s["name"] for s in sketches if s["fully_constrained"] is False]
            if unconstrained:
                fixes.append(
                    _issue(
                        "err",
                        "SKETCH_NOT_FULLY_CONSTRAINED",
                        unconstrained[:10],
                        "Add dimensional/geometric constraints until every sketch is fully constrained.",
                    )
                )
            over_root = [s["name"] for s in sketches if s["root_axis_overconstraint_count"] > 0]
            if over_root:
                fixes.append(
                    _issue(
                        "warn",
                        "SKETCH_ROOT_AXIS_CONSTRAINT",
                        over_root[:10],
                        "Inspect Type=10 constraints targeting root axes (-1/-2) for potential over-constraint.",
                    )
                )

    elif resolved_mode == "assembly":
        if not assembly["grounded_joints"]:
            fixes.append(
                _issue(
                    "err",
                    "ASSEMBLY_MISSING_GROUNDED_JOINT",
                    [str(path)],
                    "Add a `GroundedJoint` to anchor at least one base component in the assembly.",
                )
            )
        if not assembly["joint_counts"] and not assembly["grounded_joints"]:
            fixes.append(
                _issue(
                    "err",
                    "ASSEMBLY_NO_JOINTS",
                    [str(path)],
                    "Define assembly joints (Fixed, Revolute, Slider, etc.) between mating components.",
                )
            )
        if members["brp"]["count"] == 0:
            fixes.append(
                _issue(
                    "err",
                    "MISSING_BREP_SHAPES",
                    [str(path)],
                    "No non-empty .brp shape files found; recompute and save assembly shapes.",
                )
            )

    elif resolved_mode == "cam":
        if not cam["has_job"]:
            fixes.append(
                _issue(
                    "err",
                    "CAM_MISSING_JOB",
                    [str(path)],
                    "Create a CAM `Job` object linked to the target model and stock.",
                )
            )
        if not cam["has_stock"]:
            fixes.append(
                _issue(
                    "warn",
                    "CAM_MISSING_STOCK",
                    [str(path)],
                    "Ensure the CAM Job defines a `Stock` object.",
                )
            )
        if cam["operation_nc_count"] == 0:
            fixes.append(
                _issue(
                    "err",
                    "CAM_NO_OPERATION_NC",
                    [str(path)],
                    "Generate and recompute CAM operations so non-empty operation `.nc` toolpaths are stored.",
                )
            )
        if cam["removalshape_brp_count"] == 0:
            fixes.append(
                _issue(
                    "warn",
                    "CAM_NO_REMOVAL_SHAPE",
                    [str(path)],
                    "Verify CAM operations generated removal shapes (`*.removalshape.brp`).",
                )
            )

    elif resolved_mode == "fem":
        if not fem["has_analysis"]:
            fixes.append(
                _issue(
                    "err",
                    "FEM_MISSING_ANALYSIS",
                    [str(path)],
                    "Create a `Fem::FemAnalysis` container holding material, constraints, mesh, and solver.",
                )
            )
        if not fem["has_material"]:
            fixes.append(
                _issue(
                    "err",
                    "FEM_MISSING_MATERIAL",
                    [str(path)],
                    "Assign a FEM material object (Young's modulus, Poisson's ratio, density).",
                )
            )
        if not fem["has_constraint_fixed"]:
            fixes.append(
                _issue(
                    "err",
                    "FEM_MISSING_FIXED_CONSTRAINT",
                    [str(path)],
                    "Add a support boundary condition (`ConstraintFixed`, `ConstraintDisplacement`, or `ConstraintBearing`).",
                )
            )
        if not fem["has_constraint_force"]:
            fixes.append(
                _issue(
                    "warn",
                    "FEM_MISSING_FORCE_CONSTRAINT",
                    [str(path)],
                    "Verify a load (`ConstraintForce`, `ConstraintPressure`, `ConstraintSelfWeight`, `ConstraintHeatflux`, or `ConstraintTemperature`) is applied.",
                )
            )
        if not fem["has_fem_mesh"]:
            fixes.append(
                _issue(
                    "err",
                    "FEM_MISSING_MESH",
                    [str(path)],
                    "Generate a `Fem::FemMesh` before running the FEM solver.",
                )
            )
        if not fem["has_fem_solver"]:
            fixes.append(
                _issue(
                    "err",
                    "FEM_MISSING_SOLVER",
                    [str(path)],
                    "Add a `Fem::FemSolver` (e.g. CalculiX) to the analysis.",
                )
            )
        if not fem["has_fem_result"] and fem["vtu_count"] == 0 and fem["result_data_count"] == 0:
            fixes.append(
                _issue(
                    "err",
                    "FEM_MISSING_RESULT",
                    [str(path)],
                    "Run the FEM solver and load results into the document before saving.",
                )
            )
        if csv_check_res is not None:
            fixes.extend(csv_check_res["issues"])

    elif resolved_mode == "techdraw":
        if not specialized["techdraw_pages"]:
            fixes.append(
                _issue(
                    "err",
                    "TECHDRAW_MISSING_PAGE",
                    [str(path)],
                    "Create a `TechDraw::DrawPage` with projection views and dimensions.",
                )
            )
        else:
            empty_pages = [p["name"] for p in specialized["techdraw_pages"] if not p["views"]]
            if empty_pages:
                fixes.append(
                    _issue(
                        "err",
                        "TECHDRAW_EMPTY_PAGE",
                        empty_pages,
                        "Add at least one projection view to each TechDraw page.",
                    )
                )

    elif resolved_mode == "mesh":
        if not specialized["meshes"] and not specialized["points"]:
            fixes.append(
                _issue(
                    "err",
                    "MESH_MISSING_FEATURE",
                    [str(path)],
                    "Add a `Mesh::Feature` or `Points::Feature` object to the document.",
                )
            )
        if specialized["meshes"] and specialized["bms_bytes"] == 0:
            fixes.append(
                _issue(
                    "err",
                    "MESH_EMPTY_BMS",
                    [m["name"] for m in specialized["meshes"][:10]],
                    "Mesh feature has no non-empty `.bms` geometry; recompute and save.",
                )
            )
        if specialized["points"] and specialized["points_bytes"] == 0:
            fixes.append(
                _issue(
                    "err",
                    "POINTS_EMPTY_DATA",
                    [p["name"] for p in specialized["points"][:10]],
                    "Points feature has no non-empty `Points` binary member; populate points before saving.",
                )
            )

    elif resolved_mode == "cloudpoint":
        if not specialized["points"]:
            fixes.append(
                _issue(
                    "err",
                    "CLOUDPOINT_MISSING_FEATURE",
                    [str(path)],
                    "Add a `Points::Feature` point cloud object to the document.",
                )
            )
        if specialized["points_bytes"] == 0:
            fixes.append(
                _issue(
                    "err",
                    "POINTS_EMPTY_DATA",
                    [p["name"] for p in specialized["points"][:10]] or [str(path)],
                    "Point cloud has no non-empty `Points` binary member; populate points before saving.",
                )
            )
        if specialized["normal_bytes"] == 0:
            fixes.append(
                _issue(
                    "err",
                    "CLOUDPOINT_MISSING_NORMALS",
                    [p["name"] for p in specialized["points"][:10]] or [str(path)],
                    "Point cloud is missing non-empty `Normal` binary member; compute and store normals.",
                )
            )

    elif resolved_mode == "appearance":
        if not specialized["has_shape_appearance"]:
            fixes.append(
                _issue(
                    "err",
                    "APPEARANCE_MISSING_MATERIAL",
                    [str(path)],
                    "Assign `ShapeMaterial` or `ShapeAppearance` properties and save the document.",
                )
            )

    elif resolved_mode == "spreadsheet":
        if not specialized["spreadsheets"]:
            fixes.append(
                _issue(
                    "err",
                    "SPREADSHEET_MISSING_SHEET",
                    [str(path)],
                    "Add a `Spreadsheet::Sheet` object to the document.",
                )
            )
        elif not any(s.get("populated_cells", 0) > 0 for s in specialized["spreadsheets"]):
            fixes.append(
                _issue(
                    "err",
                    "SPREADSHEET_EMPTY",
                    [s["name"] for s in specialized["spreadsheets"][:10]],
                    "Populate at least one cell in the `Spreadsheet::Sheet` before saving.",
                )
            )

    elif resolved_mode == "measure":
        if not specialized["measures"]:
            fixes.append(
                _issue(
                    "err",
                    "MEASURE_MISSING_OBJECT",
                    [str(path)],
                    "Add a `Measure::*` measurement object to the document.",
                )
            )
        elif not any("value" in m for m in specialized["measures"]):
            fixes.append(
                _issue(
                    "warn",
                    "MEASURE_NO_VALUE",
                    [m["name"] for m in specialized["measures"][:10]],
                    "Recompute the document so `Measure::*` objects persist populated numeric values.",
                )
            )

    result: dict[str, Any] = {
        "path": str(path),
        "valid_zip": bad_member is None,
        "expect_mode": mode,
        "resolved_mode": resolved_mode,
        "archive_members": _compact_members(members, full=full),
        "object_count": len(objects),
        "type_counts": type_counts,
    }

    if full:
        result["objects"] = objects
        result["sketches"] = sketches
        result["assembly"] = assembly
        result["cam"] = cam
        result["fem"] = fem
        result["specialized"] = specialized
        result["base_diff"] = base_diff
    else:
        if include_objects:
            slim_objs, truncated = _compact_objects(objects, limit=30)
            result["objects"] = slim_objs
            if truncated:
                result["objects_truncated"] = True

        if resolved_mode in ("sketch", "partdesign"):
            result["sketches"] = _compact_sketches(sketches)
        elif resolved_mode == "assembly":
            result["assembly"] = assembly
        elif resolved_mode == "cam":
            result["cam"] = cam
        elif resolved_mode == "fem":
            result["fem"] = fem
        elif resolved_mode in ("techdraw", "mesh", "measure", "appearance", "spreadsheet", "cloudpoint"):
            result["specialized"] = _compact_specialized(specialized, resolved_mode)

        if base_diff is not None:
            result["base_diff"] = base_diff

    result["actionable_fixes"] = fixes
    return result
