"""Self-contained FreeCAD parametric, edit-regression, assembly/CAM/FEM, and CAD geometry probe."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

_SCRIPT_DIR = str(Path(__file__).resolve().parent)
if _SCRIPT_DIR not in sys.path:
    sys.path.insert(0, _SCRIPT_DIR)

from fc_archive_probe import inspect_fcstd_archive
from static_checks import check_freecad_static


def _issue(sev: str, code: str, targets: list[str], fix: str) -> dict[str, Any]:
    return {"sev": sev, "code": code, "targets": targets, "fix": fix}


def _dedup_fixes(fixes: list[dict[str, Any]]) -> list[dict[str, Any]]:
    seen: set[tuple[str, str, tuple[str, ...]]] = set()
    out: list[dict[str, Any]] = []
    for item in fixes:
        key = (
            str(item.get("sev", "warn")),
            str(item.get("code", "")),
            tuple(str(t) for t in item.get("targets", [])),
        )
        if key not in seen:
            seen.add(key)
            out.append(item)
    return out


def discover_freecad_lib_paths() -> list[str]:
    """Discover existing FreeCAD Python library directories on this host."""
    candidates: list[str] = []
    env_lib = os.environ.get("FREECAD_LIB", "")
    if env_lib:
        candidates.extend(p for p in env_lib.split(os.pathsep) if p)
    conda_prefix = os.environ.get("CONDA_PREFIX", "")
    if conda_prefix:
        candidates.append(str(Path(conda_prefix) / "lib"))
    candidates.extend([
        "/usr/lib/freecad-python3/lib",
        "/usr/lib/freecad/lib",
        "/usr/lib/freecad-daily/lib",
        "/Applications/FreeCAD.app/Contents/Resources/lib",
    ])
    seen: set[str] = set()
    found: list[str] = []
    for p in candidates:
        if p not in seen and Path(p).is_dir():
            seen.add(p)
            found.append(p)
    return found


_DYNAMIC_FC_SCRIPT = r"""
import json
import math
import os
import re
import sys
from collections import Counter
from pathlib import Path

target = Path(sys.argv[1])
expect_mode = sys.argv[2]
base_path = Path(sys.argv[3]) if sys.argv[3] else None
out_json = Path(sys.argv[4])
lib_paths = json.loads(sys.argv[5]) if len(sys.argv) > 5 and sys.argv[5] else []


def write_out(payload):
    out_json.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


for p in lib_paths:
    if Path(p).is_dir() and p not in sys.path:
        sys.path.insert(0, p)

try:
    import FreeCAD
except Exception as exc:
    write_out({"kernel_available": False, "error": f"{type(exc).__name__}: {exc}"})
    sys.exit(0)


def r4(v):
    return round(float(v), 4)


def issue(sev, code, targets, fix):
    return {"sev": sev, "code": code, "targets": list(targets), "fix": fix}


_JOINT_TYPE_MAP = {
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

_BRITTLE_SUB_RE = re.compile(r"^(Face|Edge)\d+$")
_DISALLOWED_PD_TYPES = {
    "Part::Feature",
    "Part::FeaturePython",
    "PartDesign::FeaturePython",
    "PartDesign::ShapeBinder",
}
_AGGREGATOR_TYPES = {
    "PartDesign::SubShapeBinder",
    "PartDesign::Boolean",
}
_ALLOWED_EXACT_TYPES = {
    "Sketcher::SketchObject",
    "App::Origin",
    "App::Plane",
    "App::Line",
    "App::Point",
    "App::VarSet",
    "Spreadsheet::Sheet",
    "Part::DatumPlane",
    "Part::DatumLine",
    "Part::DatumPoint",
}


def is_allowed_partdesign_leaf(type_id):
    if type_id in _DISALLOWED_PD_TYPES or type_id in _AGGREGATOR_TYPES:
        return False
    if type_id in _ALLOWED_EXACT_TYPES:
        return True
    if type_id.startswith("Part::"):
        return False
    return type_id.startswith("PartDesign::")


def check_partdesign_feature_tree_gate(doc):
    bodies = [o for o in doc.Objects if getattr(o, "TypeId", "") == "PartDesign::Body"]
    if not bodies:
        return {
            "passed": False,
            "reason": "no PartDesign::Body found — parametric model requires an editable PartDesign feature tree",
            "disallowed_leaves": [],
            "body_name": None,
            "tip_name": None,
        }
    nonempty = [
        b for b in bodies
        if getattr(b, "Shape", None) is not None and not b.Shape.isNull() and float(b.Shape.Volume) > 0.0
    ]
    if not nonempty:
        return {
            "passed": False,
            "reason": "all PartDesign::Body objects are empty (null shape or zero volume)",
            "disallowed_leaves": [],
            "body_name": bodies[0].Name,
            "tip_name": None,
        }
    if len(nonempty) > 1:
        return {
            "passed": False,
            "reason": f"found {len(nonempty)} non-empty PartDesign::Body objects — expected exactly 1 solid body",
            "disallowed_leaves": [],
            "body_name": nonempty[0].Name,
            "tip_name": None,
        }

    body = nonempty[0]
    tip = getattr(body, "Tip", None)
    if tip is None:
        return {
            "passed": False,
            "reason": f"PartDesign::Body `{body.Name}` has a null Tip",
            "disallowed_leaves": [],
            "body_name": body.Name,
            "tip_name": None,
        }

    sh = body.Shape
    solids = getattr(sh, "Solids", []) or []
    if len(solids) != 1:
        return {
            "passed": False,
            "reason": f"PartDesign::Body `{body.Name}` has {len(solids)} solids — expected exactly 1 solid",
            "disallowed_leaves": [],
            "body_name": body.Name,
            "tip_name": tip.Name,
        }
    if not sh.isValid():
        return {
            "passed": False,
            "reason": f"PartDesign::Body `{body.Name}` shape failed B-Rep validity check (`isValid() == False`)",
            "disallowed_leaves": [],
            "body_name": body.Name,
            "tip_name": tip.Name,
        }

    tip_sh = getattr(tip, "Shape", None)
    if tip_sh is None or tip_sh.isNull():
        return {
            "passed": False,
            "reason": f"Tip `{tip.Name}` has a null shape",
            "disallowed_leaves": [],
            "body_name": body.Name,
            "tip_name": tip.Name,
        }
    if len(sh.Faces) != len(tip_sh.Faces) or abs(float(sh.Volume) - float(tip_sh.Volume)) > 1e-6:
        return {
            "passed": False,
            "reason": (
                f"Body `{body.Name}` (faces={len(sh.Faces)}, vol={r4(sh.Volume)}) does not match "
                f"Tip `{tip.Name}` (faces={len(tip_sh.Faces)}, vol={r4(tip_sh.Volume)}) within 1e-6"
            ),
            "disallowed_leaves": [],
            "body_name": body.Name,
            "tip_name": tip.Name,
        }

    visited = set()
    stack = [body, tip]
    disallowed = []
    while stack:
        cur = stack.pop()
        if cur is None or cur.Name in visited:
            continue
        visited.add(cur.Name)
        tid = getattr(cur, "TypeId", "")
        if cur is not body and tid not in _AGGREGATOR_TYPES and not is_allowed_partdesign_leaf(tid):
            disallowed.append({"name": cur.Name, "type": tid})
        for child in getattr(cur, "OutList", []) or []:
            if child is not None and child.Name not in visited:
                stack.append(child)

    if disallowed:
        names = [f"{d['name']}({d['type']})" for d in disallowed[:6]]
        return {
            "passed": False,
            "reason": f"disallowed non-PartDesign leaf object(s) in Body OutList: {names}",
            "disallowed_leaves": disallowed,
            "body_name": body.Name,
            "tip_name": tip.Name,
        }

    return {
        "passed": True,
        "reason": None,
        "disallowed_leaves": [],
        "body_name": body.Name,
        "tip_name": tip.Name,
    }


def analyze_shape_geometry(sh):
    bb = sh.BoundBox
    surf_types = Counter()
    surf_areas = Counter()
    cyl_counts = Counter()
    bspline_area = 0.0
    total_face_area = 0.0

    for f in sh.Faces:
        try:
            sname = type(f.Surface).__name__
            area = float(f.Area)
            surf_types[sname] += 1
            surf_areas[sname] += area
            total_face_area += area
            if "BSpline" in sname or "Bezier" in sname:
                bspline_area += area
            if sname == "Cylinder":
                rad = round(float(f.Surface.Radius), 3)
                convex = True
                try:
                    u0, u1, v0, v1 = f.ParameterRange
                    um = 0.5 * (u0 + u1)
                    vm = 0.5 * (v0 + v1)
                    pt = f.valueAt(um, vm)
                    norm = f.normalAt(um, vm)
                    center = f.Surface.Center
                    axis = f.Surface.Axis
                    vec = pt.sub(center)
                    proj = axis.multiply(vec.dot(axis))
                    radial = vec.sub(proj)
                    convex = bool(norm.dot(radial) >= 0.0)
                except Exception:
                    convex = getattr(f, "Orientation", "Forward") == "Forward"
                cyl_counts[(rad, convex)] += 1
        except Exception:
            pass

    redundant_faces = 0
    try:
        refined = sh.removeSplitter()
        redundant_faces = max(0, len(sh.Faces) - len(refined.Faces))
    except Exception:
        redundant_faces = 0

    norm_moments = []
    try:
        sol = sh.Solids[0] if len(sh.Solids) == 1 else sh
        pp = getattr(sol, "PrincipalProperties", None)
        moments = pp.get("Moments") if isinstance(pp, dict) else None
        if moments and len(moments) == 3:
            mvals = [abs(float(m)) for m in moments]
            msum = sum(mvals)
            if msum > 1e-12:
                norm_moments = [round(m / msum, 6) for m in sorted(mvals)]
    except Exception:
        norm_moments = []

    cyl_hist = [
        [rad, cnt, convex]
        for (rad, convex), cnt in sorted(cyl_counts.items(), key=lambda kv: (-kv[1], kv[0][0]))
    ]
    bspline_frac = round(bspline_area / total_face_area, 6) if total_face_area > 1e-12 else 0.0

    return {
        "solids": len(sh.Solids),
        "faces": len(sh.Faces),
        "edges": len(sh.Edges),
        "vertices": len(sh.Vertexes),
        "volume": r4(sh.Volume),
        "area": r4(sh.Area),
        "bbox_mm": [r4(bb.XLength), r4(bb.YLength), r4(bb.ZLength)],
        "surface_types": dict(surf_types),
        "surface_areas": {k: r4(v) for k, v in surf_areas.items()},
        "bspline_area_fraction": bspline_frac,
        "redundant_faces": redundant_faces,
        "normalized_principal_moments": norm_moments,
        "cylinder_radii_histogram": cyl_hist,
    }


def extract_brittle_attachments(obj):
    brittle = []
    for prop_name in ("AttachmentSupport", "Support"):
        sup = getattr(obj, prop_name, None)
        if not sup:
            continue
        items = sup if isinstance(sup, (list, tuple)) else [sup]
        for entry in items:
            if isinstance(entry, tuple) and len(entry) >= 2:
                ref_obj, subs = entry[0], entry[1]
                sub_list = [subs] if isinstance(subs, str) else list(subs or [])
                ref_name = getattr(ref_obj, "Name", str(ref_obj))
                for s in sub_list:
                    if isinstance(s, str) and _BRITTLE_SUB_RE.match(s):
                        brittle.append(f"{ref_name}.{s}")
    return brittle


def collect_assembly_solids(doc):
    linked_targets = set()
    for o in doc.Objects:
        if getattr(o, "TypeId", "") == "App::Link":
            linked = getattr(o, "LinkedObject", None)
            if linked is not None:
                if isinstance(linked, (list, tuple)):
                    for item in linked:
                        lname = getattr(item, "Name", None)
                        if lname:
                            linked_targets.add(lname)
                else:
                    lname = getattr(linked, "Name", None)
                    if lname:
                        linked_targets.add(lname)

    solid_entries = []
    seen_names = set()
    for o in doc.Objects:
        tid = getattr(o, "TypeId", "")
        if not (
            tid == "PartDesign::Body"
            or tid.startswith("Part::")
            or tid == "App::Link"
        ):
            continue
        if o.Name in seen_names or o.Name in linked_targets:
            continue
        if tid.startswith("Part::") and any(
            getattr(p, "TypeId", "").startswith("Part::") for p in (getattr(o, "InList", []) or [])
        ):
            continue

        if tid == "App::Link":
            linked = getattr(o, "LinkedObject", None)
            if linked is None:
                continue
            sh = getattr(linked, "Shape", None)
            if sh is None or sh.isNull():
                continue
            world_sh = sh.copy()
            try:
                linked_pl = getattr(linked, "Placement", None)
                if linked_pl is not None and not linked_pl.isIdentity():
                    world_sh.Placement = linked_pl.inverse().multiply(world_sh.Placement)
                gpl = (
                    o.getGlobalPlacement()
                    if hasattr(o, "getGlobalPlacement")
                    else getattr(o, "Placement", None)
                )
                if gpl is not None:
                    world_sh.Placement = gpl.multiply(world_sh.Placement)
            except Exception:
                pass
        else:
            sh = getattr(o, "Shape", None)
            if sh is None or sh.isNull():
                continue
            world_sh = sh.copy()
            try:
                gpl = o.getGlobalPlacement()
                lpl = getattr(o, "Placement", None)
                if lpl is not None:
                    delta = gpl.multiply(lpl.inverse())
                    if not delta.isIdentity():
                        world_sh.Placement = delta.multiply(world_sh.Placement)
                else:
                    world_sh.Placement = gpl
            except Exception:
                pass

        solids = getattr(world_sh, "Solids", []) or []
        if not solids:
            continue

        seen_names.add(o.Name)
        if len(solids) == 1:
            if float(solids[0].Volume) > 1e-6:
                solid_entries.append((o.Name, o.Name, solids[0]))
        else:
            for idx, sol in enumerate(solids):
                if float(sol.Volume) > 1e-6:
                    solid_entries.append((o.Name, f"{o.Name}[{idx}]", sol))
    return solid_entries[:40]


def inspect_doc(fcstd_path: Path):
    doc = FreeCAD.openDocument(str(fcstd_path))

    pre_touched = []
    pre_null_shapes = []
    pre_errors = []
    for o in doc.Objects:
        state = list(getattr(o, "State", []) or [])
        if "Touched" in state:
            pre_touched.append(o.Name)
        if "Invalid" in state or "Error" in state:
            pre_errors.append(o.Name)
        tid = getattr(o, "TypeId", "")
        if tid == "PartDesign::Body" or tid.startswith(("PartDesign::", "Part::")):
            sh = getattr(o, "Shape", None)
            if sh is not None and sh.isNull():
                pre_null_shapes.append(o.Name)

    doc.recompute()
    objects = list(doc.Objects)
    type_counts = Counter(getattr(o, "TypeId", "unknown") for o in objects)

    invalid_objs = [
        {"name": o.Name, "type": getattr(o, "TypeId", ""), "state": list(getattr(o, "State", []))}
        for o in objects
        if "Invalid" in getattr(o, "State", []) or "Error" in getattr(o, "State", [])
    ]

    sketches = []
    for o in objects:
        if getattr(o, "TypeId", "") == "Sketcher::SketchObject":
            fully_constrained = bool(getattr(o, "FullyConstrained", True))
            try:
                solve_status = int(o.solve())
            except Exception:
                solve_status = -1
            open_verts = getattr(o, "OpenVertices", []) or []
            brittle = extract_brittle_attachments(o)
            sketches.append({
                "name": o.Name,
                "constraints": int(getattr(o, "ConstraintCount", 0)),
                "geometry": int(getattr(o, "GeometryCount", 0)),
                "fully_constrained": fully_constrained,
                "solve_status": solve_status,
                "open_vertices": len(open_verts),
                "brittle_attachments": brittle,
            })

    varsets = {}
    for o in objects:
        if getattr(o, "TypeId", "") == "App::VarSet":
            props = {}
            for pname in getattr(o, "PropertiesList", []) or []:
                if pname in ("ExpressionEngine", "Label", "Label2", "Visibility", "_GroupTouched"):
                    continue
                try:
                    val = getattr(o, pname)
                    if hasattr(val, "Value"):
                        props[pname] = r4(val.Value)
                    elif isinstance(val, (int, float, str, bool)):
                        props[pname] = val
                except Exception:
                    pass
            varsets[o.Name] = props

    gate = check_partdesign_feature_tree_gate(doc)
    nonempty_bodies = [
        o for o in objects
        if getattr(o, "TypeId", "") == "PartDesign::Body"
        and getattr(o, "Shape", None) is not None
        and not o.Shape.isNull()
        and float(o.Shape.Volume) > 0.0
    ]

    geom = {}
    if len(nonempty_bodies) == 1:
        geom = analyze_shape_geometry(nonempty_bodies[0].Shape)
    elif not nonempty_bodies:
        part_solids = [
            o for o in objects
            if getattr(o, "Shape", None) is not None
            and not o.Shape.isNull()
            and float(getattr(o.Shape, "Volume", 0.0)) > 0.0
        ]
        if len(part_solids) == 1:
            geom = analyze_shape_geometry(part_solids[0].Shape)

    grounded_joints = []
    joint_counts = Counter()
    for o in objects:
        lbl = getattr(o, "Label", "")
        if (
            o.Name.startswith("GroundedJoint")
            or lbl.startswith("GroundedJoint")
            or hasattr(o, "ObjectToGround")
        ):
            grounded_joints.append(o.Name)
        jt = getattr(o, "JointType", None)
        if jt is not None:
            if isinstance(jt, int):
                joint_counts[_JOINT_TYPE_MAP.get(jt, f"Unknown({jt})")] += 1
            elif isinstance(jt, str) and jt:
                joint_counts[jt] += 1

    overlaps = []
    if expect_mode == "assembly":
        solid_entries = collect_assembly_solids(doc)
        for i in range(len(solid_entries)):
            parent_a, name_a, sa = solid_entries[i]
            for j in range(i + 1, len(solid_entries)):
                parent_b, name_b, sb = solid_entries[j]
                if parent_a == parent_b:
                    continue
                if not sa.BoundBox.intersect(sb.BoundBox):
                    continue
                try:
                    common = sa.common(sb)
                    cvol = float(common.Volume)
                    min_v = min(float(sa.Volume), float(sb.Volume))
                    ratio = cvol / min_v if min_v > 1e-9 else 0.0
                    if ratio > 0.05:
                        overlaps.append({
                            "pair": [name_a, name_b],
                            "overlap_ratio": round(ratio, 4),
                        })
                except Exception:
                    pass

    obj_names = sorted(o.Name for o in objects)
    FreeCAD.closeDocument(doc.Name)
    return {
        "object_count": len(objects),
        "object_names": obj_names,
        "type_counts": dict(type_counts),
        "pre_recompute": {
            "touched": pre_touched,
            "null_shapes": pre_null_shapes,
            "errors": pre_errors,
        },
        "invalid_objects": invalid_objs,
        "sketches": sketches,
        "varsets": varsets,
        "partdesign_feature_tree_gate": gate,
        "geometry": geom,
        "assembly": {
            "grounded_joints": grounded_joints,
            "joint_counts": dict(joint_counts),
            "overlaps_gt_5pct": overlaps,
        },
    }


info = inspect_doc(target)
fixes = []

if info["invalid_objects"]:
    fixes.append(
        issue(
            "err",
            "INVALID_FREECAD_OBJECTS",
            [o["name"] for o in info["invalid_objects"][:10]],
            "Fix invalid/error FreeCAD objects so `doc.recompute()` succeeds with clean object states.",
        )
    )

if info["pre_recompute"]["null_shapes"]:
    fixes.append(
        issue(
            "warn",
            "PRE_RECOMPUTE_NULL_SHAPES",
            info["pre_recompute"]["null_shapes"][:10],
            "Call `doc.recompute()` before `doc.saveAs(...)` so shapes are persisted non-null.",
        )
    )

if expect_mode == "partdesign" and not info["partdesign_feature_tree_gate"]["passed"]:
    fixes.append(
        issue(
            "err",
            "PARTDESIGN_GATE_FAILED",
            [info["partdesign_feature_tree_gate"].get("body_name") or str(target)],
            f"PartDesign gate failed: {info['partdesign_feature_tree_gate']['reason']}",
        )
    )

geom = info.get("geometry") or {}
if geom.get("redundant_faces", 0) > 0:
    fixes.append(
        issue(
            "warn",
            "REDUNDANT_SEAM_FACES",
            [info["partdesign_feature_tree_gate"].get("body_name") or str(target)],
            f"Detected {geom['redundant_faces']} redundant coplanar/seam face(s); set `Refine = True` on PartDesign features.",
        )
    )
if geom.get("faces", 0) > 5000:
    fixes.append(
        issue(
            "warn",
            "EXCESSIVE_FACE_COUNT",
            [info["partdesign_feature_tree_gate"].get("body_name") or str(target)],
            f"Solid has {geom['faces']} faces (> 5000); simplify faceted/BSpline geometry or reduce pattern count.",
        )
    )

under_constrained = [s["name"] for s in info["sketches"] if not s["fully_constrained"]]
redundant_sk = [s["name"] for s in info["sketches"] if s["solve_status"] == -2]
conflicting_sk = [s["name"] for s in info["sketches"] if s["solve_status"] == -3]
over_constrained = [s["name"] for s in info["sketches"] if s["solve_status"] == -4]
solver_err_sk = [s["name"] for s in info["sketches"] if s["solve_status"] == -1]
open_vert_sk = [s["name"] for s in info["sketches"] if s["open_vertices"] > 0]
brittle_sk = [s["name"] for s in info["sketches"] if s["brittle_attachments"]]

if under_constrained and expect_mode in ("partdesign", "sketch"):
    fixes.append(
        issue(
            "err",
            "SKETCH_UNDER_CONSTRAINED",
            under_constrained[:10],
            "Fully constrain sketch(es) so `FullyConstrained == True`.",
        )
    )
if redundant_sk:
    fixes.append(
        issue(
            "warn",
            "SKETCH_REDUNDANT_CONSTRAINTS",
            redundant_sk[:10],
            "Remove redundant sketch constraints (`solve() == -2`) to prevent solver instability.",
        )
    )
if conflicting_sk:
    fixes.append(
        issue(
            "err",
            "SKETCH_CONFLICTING_CONSTRAINTS",
            conflicting_sk[:10],
            "Resolve conflicting sketch constraints (`solve() == -3`).",
        )
    )
if over_constrained:
    fixes.append(
        issue(
            "err",
            "SKETCH_OVER_CONSTRAINED",
            over_constrained[:10],
            "Resolve over-constrained sketch constraints (`solve() == -4`).",
        )
    )
if solver_err_sk:
    fixes.append(
        issue(
            "err",
            "SKETCH_SOLVER_ERROR",
            solver_err_sk[:10],
            "Fix sketch geometry/constraints causing solver failure (`solve() == -1`).",
        )
    )
if open_vert_sk:
    fixes.append(
        issue(
            "warn",
            "SKETCH_OPEN_VERTICES",
            open_vert_sk[:10],
            "Close open sketch contours with coincident constraints before Pad/Pocket/Revolution.",
        )
    )
if brittle_sk:
    fixes.append(
        issue(
            "warn",
            "SKETCH_BRITTLE_ATTACHMENT",
            brittle_sk[:10],
            "Attach sketches to datum planes or Origin planes instead of topological FaceN/EdgeN references.",
        )
    )

if expect_mode == "assembly":
    overlaps = info["assembly"]["overlaps_gt_5pct"]
    if overlaps:
        pairs = [f"{ov['pair'][0]}<->{ov['pair'][1]}({ov['overlap_ratio']})" for ov in overlaps[:5]]
        fixes.append(
            issue(
                "err",
                "ASSEMBLY_OVERLAP_EXCEEDS_5PCT",
                pairs,
                "Resolve rigid-body interpenetration exceeding 5% overlap threshold.",
            )
        )

diff = None
if base_path and base_path.is_file():
    base_info = inspect_doc(base_path)
    bg = base_info.get("geometry") or {}
    eg = info.get("geometry") or {}

    base_names = set(base_info.get("object_names", []))
    edit_names = set(info.get("object_names", []))
    surf_delta = {}
    b_sa = bg.get("surface_areas") or {}
    e_sa = eg.get("surface_areas") or {}
    for k in sorted(set(b_sa) | set(e_sa)):
        surf_delta[k] = r4(float(e_sa.get(k, 0.0)) - float(b_sa.get(k, 0.0)))

    vol_delta = None
    vol_rel = None
    if bg and eg and bg.get("volume", 0.0) > 0.0:
        vol_delta = r4(eg["volume"] - bg["volume"])
        vol_rel = round((eg["volume"] - bg["volume"]) / bg["volume"], 4)

    bbox_delta = None
    if bg.get("bbox_mm") and eg.get("bbox_mm"):
        bbox_delta = [r4(e - b) for b, e in zip(bg["bbox_mm"], eg["bbox_mm"])]

    face_diff_ratio = None
    if bg.get("faces", 0) > 0 and "faces" in eg:
        face_diff_ratio = round((eg["faces"] - bg["faces"]) / bg["faces"], 4)

    vertex_diff_ratio = None
    if bg.get("vertices", 0) > 0 and "vertices" in eg:
        vertex_diff_ratio = round((eg["vertices"] - bg["vertices"]) / bg["vertices"], 4)

    diff = {
        "base_volume": bg.get("volume"),
        "edit_volume": eg.get("volume"),
        "volume_delta": vol_delta,
        "volume_rel_change": vol_rel,
        "base_bbox_mm": bg.get("bbox_mm"),
        "edit_bbox_mm": eg.get("bbox_mm"),
        "bbox_delta_mm": bbox_delta,
        "base_faces": bg.get("faces"),
        "edit_faces": eg.get("faces"),
        "face_diff_ratio": face_diff_ratio,
        "base_vertices": bg.get("vertices"),
        "edit_vertices": eg.get("vertices"),
        "vertex_diff_ratio": vertex_diff_ratio,
        "surface_area_by_type_delta": surf_delta,
        "added_objects": sorted(edit_names - base_names),
        "removed_objects": sorted(base_names - edit_names),
        "errored_objects": [o["name"] for o in info["invalid_objects"]],
    }

write_out({
    "kernel_available": True,
    "freecad_version": list(FreeCAD.Version()[:3]),
    "expect_mode": expect_mode,
    "summary": info,
    "edit_diff": diff,
    "actionable_fixes": fixes,
})
"""


_INSPECT_CAD_SCRIPT = r"""
import json
import sys
from collections import Counter
from pathlib import Path

target = Path(sys.argv[1])
out_json = Path(sys.argv[2])
lib_paths = json.loads(sys.argv[3]) if len(sys.argv) > 3 and sys.argv[3] else []


def write_out(payload):
    out_json.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


def r4(v):
    return round(float(v), 4)


for p in lib_paths:
    if Path(p).is_dir() and p not in sys.path:
        sys.path.insert(0, p)

suffix = target.suffix.lower()

# Try FreeCAD kernel first
try:
    import FreeCAD
    import Part

    if suffix in (".step", ".stp"):
        sh = Part.read(str(target))
        bb = sh.BoundBox
        surf_types = Counter()
        cyl_counts = Counter()
        for f in sh.Faces:
            try:
                sname = type(f.Surface).__name__
                surf_types[sname] += 1
                if sname == "Cylinder":
                    rad = round(float(f.Surface.Radius), 3)
                    convex = getattr(f, "Orientation", "Forward") == "Forward"
                    try:
                        u0, u1, v0, v1 = f.ParameterRange
                        um = 0.5 * (u0 + u1)
                        vm = 0.5 * (v0 + v1)
                        pt = f.valueAt(um, vm)
                        norm = f.normalAt(um, vm)
                        vec = pt.sub(f.Surface.Center)
                        radial = vec.sub(f.Surface.Axis.multiply(vec.dot(f.Surface.Axis)))
                        convex = bool(norm.dot(radial) >= 0.0)
                    except Exception:
                        pass
                    cyl_counts[(rad, convex)] += 1
            except Exception:
                pass
        cyl_hist = [
            [rad, cnt, convex]
            for (rad, convex), cnt in sorted(cyl_counts.items(), key=lambda kv: (-kv[1], kv[0][0]))
        ]
        write_out({
            "kernel_available": True,
            "kernel": "freecad",
            "freecad_version": list(FreeCAD.Version()[:3]),
            "solids": len(sh.Solids),
            "faces": len(sh.Faces),
            "edges": len(sh.Edges),
            "vertices": len(sh.Vertexes),
            "volume": r4(sh.Volume),
            "area": r4(sh.Area),
            "bbox_mm": [r4(bb.XLength), r4(bb.YLength), r4(bb.ZLength)],
            "surface_types": dict(surf_types),
            "cylinder_radii_histogram": cyl_hist,
        })
        sys.exit(0)

    if suffix == ".stl":
        import Mesh

        mesh = Mesh.Mesh(str(target))
        bb = mesh.BoundBox
        write_out({
            "kernel_available": True,
            "kernel": "freecad",
            "freecad_version": list(FreeCAD.Version()[:3]),
            "solids": 1 if mesh.isSolid() else 0,
            "facets": int(mesh.CountFacets),
            "points": int(mesh.CountPoints),
            "volume": r4(mesh.Volume),
            "area": r4(mesh.Area),
            "bbox_mm": [r4(bb.XLength), r4(bb.YLength), r4(bb.ZLength)],
            "surface_types": {"TriangleMesh": int(mesh.CountFacets)},
            "cylinder_radii_histogram": [],
        })
        sys.exit(0)
except Exception:
    pass

# Fallback to CadQuery / OCP
if suffix in (".step", ".stp"):
    try:
        import cadquery as cq

        wp = cq.importers.importStep(str(target))
        shape = wp.val()
        bb = shape.BoundingBox()
        solids = shape.Solids()
        faces = shape.Faces()
        surf_types = Counter()
        cyl_counts = Counter()
        for f in faces:
            gt = f.geomType()
            surf_types[gt] += 1
            if gt == "CYLINDER":
                try:
                    from OCP.BRepAdaptor import BRepAdaptor_Surface

                    surf = BRepAdaptor_Surface(f.wrapped)
                    rad = round(float(surf.Cylinder().Radius()), 3)
                    convex = f.Orientation() == "Forward"
                    cyl_counts[(rad, convex)] += 1
                except Exception:
                    pass
        cyl_hist = [
            [rad, cnt, convex]
            for (rad, convex), cnt in sorted(cyl_counts.items(), key=lambda kv: (-kv[1], kv[0][0]))
        ]
        write_out({
            "kernel_available": True,
            "kernel": "cadquery",
            "solids": len(solids),
            "faces": len(faces),
            "volume": r4(shape.Volume()),
            "area": r4(shape.Area()),
            "bbox_mm": [r4(bb.xlen), r4(bb.ylen), r4(bb.zlen)],
            "surface_types": dict(surf_types),
            "cylinder_radii_histogram": cyl_hist,
        })
        sys.exit(0)
    except Exception:
        pass

if suffix == ".stl":
    try:
        from OCP.Bnd import Bnd_Box
        from OCP.BRepBndLib import BRepBndLib
        from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace
        from OCP.RWStl import RWStl

        tri = RWStl.ReadFile_s(str(target))
        n_nodes = tri.NbNodes() if tri else 0
        n_tris = tri.NbTriangles() if tri else 0
        bbox_mm = [0.0, 0.0, 0.0]
        if tri and n_nodes > 0:
            xs, ys, zs = [], [], []
            for idx in range(1, n_nodes + 1):
                pt = tri.Node(idx)
                xs.append(pt.X())
                ys.append(pt.Y())
                zs.append(pt.Z())
            bbox_mm = [r4(max(xs) - min(xs)), r4(max(ys) - min(ys)), r4(max(zs) - min(zs))]
        _ = (Bnd_Box, BRepBndLib, BRepBuilderAPI_MakeFace)
        write_out({
            "kernel_available": True,
            "kernel": "ocp",
            "solids": 0,
            "facets": int(n_tris),
            "points": int(n_nodes),
            "volume": None,
            "bbox_mm": bbox_mm,
            "surface_types": {"TriangleMesh": int(n_tris)},
            "cylinder_radii_histogram": [],
        })
        sys.exit(0)
    except Exception:
        pass

write_out({"kernel_available": False, "kernel": None})
"""


def _run_subprocess_json(
    script_source: str,
    args: list[str],
    *,
    python_bin: str | None,
    timeout: int,
) -> tuple[dict[str, Any] | None, str | None]:
    py_bin = python_bin or sys.executable
    runner_path: Path | None = None
    out_json_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False, encoding="utf-8") as tmp_py:
            tmp_py.write(script_source)
            runner_path = Path(tmp_py.name)
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as tmp_out:
            out_json_path = Path(tmp_out.name)

        cmd = [py_bin, str(runner_path), *args, str(out_json_path), json.dumps(discover_freecad_lib_paths())]
        completed = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )

        if out_json_path.is_file():
            raw = out_json_path.read_text(encoding="utf-8").strip()
            if raw:
                return json.loads(raw), None

        err_msg = (completed.stderr or completed.stdout or f"exit code {completed.returncode}").strip()[:800]
        return None, err_msg
    except FileNotFoundError as exc:
        return None, f"Python executable not found: {exc}"
    except subprocess.TimeoutExpired:
        return None, f"Probe subprocess timed out after {timeout}s"
    except json.JSONDecodeError as exc:
        return None, f"Malformed JSON from probe subprocess: {exc}"
    except OSError as exc:
        return None, f"Subprocess OS error: {exc}"
    finally:
        if runner_path is not None:
            runner_path.unlink(missing_ok=True)
        if out_json_path is not None:
            out_json_path.unlink(missing_ok=True)


def probe_freecad(
    target_path: str | Path,
    *,
    expect_mode: str = "partdesign",
    base_path: str | None = None,
    has_precondition: bool = False,
    check_csv: str | None = None,
    full: bool = False,
    python_bin: str | None = None,
    timeout: int = 60,
) -> dict[str, Any]:
    """Run static audit (.py) or archive + dynamic FreeCAD probe (.FCStd)."""
    path = Path(target_path)
    if not path.is_file():
        fixes = [
            _issue(
                "err",
                "TARGET_NOT_FOUND",
                [str(path)],
                f"Target file not found: {path}",
            )
        ]
        return {
            "target": str(path),
            "expect_mode": expect_mode,
            "static": None,
            "archive": None,
            "dynamic": None,
            "actionable_fixes": fixes,
            "pass_preflight": False,
        }

    out: dict[str, Any] = {
        "target": str(path),
        "expect_mode": expect_mode,
        "static": None,
        "archive": None,
        "dynamic": None,
    }

    if path.suffix.lower() == ".py":
        try:
            code = path.read_text(encoding="utf-8")
        except OSError as exc:
            fixes = [_issue("err", "TARGET_READ_ERROR", [str(path)], f"Could not read script: {exc}")]
            out["actionable_fixes"] = fixes
            out["pass_preflight"] = False
            return out

        static = check_freecad_static(
            code,
            expect_mode=expect_mode,
            has_precondition=has_precondition,
        )
        static_issues = static.get("issues") or []
        if static_issues:
            fixes = [
                _issue(
                    str(it.get("sev", "warn")),
                    str(it.get("code", "STATIC_ISSUE")),
                    [str(path)],
                    str(it.get("fix", "")),
                )
                for it in static_issues
            ]
        else:
            fixes = [
                _issue("err", "STATIC_ERROR", [str(path)], msg) for msg in static.get("errors", [])
            ]
            fixes.extend(
                _issue("warn", "STATIC_WARNING", [str(path)], msg) for msg in static.get("warnings", [])
            )
        if not full:
            static = {k: v for k, v in static.items() if k not in ("errors", "warnings", "issues")}
        out["static"] = static
        out["actionable_fixes"] = fixes
        out["pass_preflight"] = not any(f["sev"] == "err" for f in fixes)
        return out

    # Step 1: Always run fast pure-stdlib archive/XML probe first
    archive_raw = inspect_fcstd_archive(
        path,
        expect_mode=expect_mode,
        base_path=base_path,
        has_precondition=has_precondition,
        check_csv=check_csv,
        full=full,
    )
    archive_fixes: list[dict[str, Any]] = list(archive_raw.pop("actionable_fixes", []))
    archive_raw.pop("pass_preflight", None)
    out["archive"] = archive_raw

    resolved_mode = archive_raw.get("resolved_mode", expect_mode)

    # Step 2: Run dynamic FreeCAD probe using temp JSON output file
    dyn_raw, sub_err = _run_subprocess_json(
        _DYNAMIC_FC_SCRIPT,
        [str(path), resolved_mode, str(base_path or "")],
        python_bin=python_bin,
        timeout=timeout,
    )

    if sub_err is not None or dyn_raw is None:
        out["dynamic"] = {
            "kernel_available": False,
            "error": sub_err or "Unknown probe subprocess failure.",
        }
        has_archive_err = any(f["sev"] == "err" for f in archive_fixes)
        combined = _dedup_fixes(
            archive_fixes
            + [
                _issue(
                    "warn",
                    "DYNAMIC_PROBE_ERROR",
                    [str(path)],
                    f"Dynamic FreeCAD probe failed ({sub_err}); inspect `dynamic.error`.",
                )
            ]
        )
        out["actionable_fixes"] = combined
        out["pass_preflight"] = False if has_archive_err else None
        return out

    dyn_fixes: list[dict[str, Any]] = list(dyn_raw.pop("actionable_fixes", []))
    dyn_raw.pop("pass_preflight", None)
    out["dynamic"] = dyn_raw

    if not dyn_raw.get("kernel_available"):
        has_archive_err = any(f["sev"] == "err" for f in archive_fixes)
        combined = _dedup_fixes(
            archive_fixes
            + [
                _issue(
                    "warn",
                    "KERNEL_UNAVAILABLE",
                    [str(path)],
                    "FreeCAD Python binding not found. Install FreeCAD or set `FREECAD_LIB` / pass `--python`.",
                )
            ]
        )
        out["actionable_fixes"] = combined
        out["pass_preflight"] = False if has_archive_err else None
        return out

    if not full:
        for key in ("objects", "type_counts", "sketches", "assembly"):
            archive_raw.pop(key, None)
        summary = dyn_raw.get("summary")
        if isinstance(summary, dict):
            summary.pop("object_names", None)

    combined = _dedup_fixes(archive_fixes + dyn_fixes)
    out["actionable_fixes"] = combined
    out["pass_preflight"] = not any(f["sev"] == "err" for f in combined)
    return out


def inspect_cad_file(
    target_path: str | Path,
    *,
    full: bool = False,
    python_bin: str | None = None,
    timeout: int = 60,
) -> dict[str, Any]:
    """Inspect .FCStd, .step/.stp, or .stl CAD files with archive + optional kernel enrichment."""
    path = Path(target_path)
    if not path.is_file():
        return {
            "target": str(path),
            "exists": False,
            "kernel_available": False,
            "error": f"CAD file not found: {path}",
        }

    suffix = path.suffix.lower()
    meta: dict[str, Any] = {
        "target": str(path),
        "exists": True,
        "suffix": suffix,
        "size_bytes": path.stat().st_size,
    }

    if suffix == ".fcstd":
        archive_raw = inspect_fcstd_archive(
            path,
            expect_mode="auto",
            full=full,
            include_objects=True,
        )
        archive_raw.pop("actionable_fixes", None)
        archive_raw.pop("pass_preflight", None)
        meta["archive"] = archive_raw

        dyn_raw, sub_err = _run_subprocess_json(
            _DYNAMIC_FC_SCRIPT,
            [str(path), archive_raw.get("resolved_mode", "partdesign"), ""],
            python_bin=python_bin,
            timeout=timeout,
        )
        if dyn_raw and dyn_raw.get("kernel_available"):
            summary = dyn_raw.get("summary") or {}
            geom = summary.get("geometry") or {}
            meta["kernel_available"] = True
            meta["kernel"] = "freecad"
            meta["freecad_version"] = dyn_raw.get("freecad_version")
            meta["geometry"] = geom
            meta["varsets"] = summary.get("varsets", {})
        else:
            meta["kernel_available"] = False
            meta["kernel"] = None
            if sub_err:
                meta["kernel_error"] = sub_err
        return meta

    if suffix in (".step", ".stp", ".stl"):
        res, sub_err = _run_subprocess_json(
            _INSPECT_CAD_SCRIPT,
            [str(path)],
            python_bin=python_bin,
            timeout=timeout,
        )
        if res is not None:
            meta.update(res)
        else:
            meta["kernel_available"] = False
            meta["kernel"] = None
            if sub_err:
                meta["kernel_error"] = sub_err
        return meta

    meta["kernel_available"] = False
    meta["error"] = f"Unsupported CAD file extension: {suffix}"
    return meta
