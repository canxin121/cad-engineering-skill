"""Self-contained CadQuery assembly & single-part geometric probe."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

from static_checks import check_cadquery_static

_DYNAMIC_PROBE_SCRIPT = r"""
import json
import math
import shutil
import subprocess
import sys
import tempfile
import time
import traceback
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

cfg = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
code_path = Path(cfg["script_path"])
mode = cfg["mode"]
export_step = cfg.get("export_step") or ""
render_svg = cfg.get("render_svg") or ""
render_views = cfg.get("render_views") or ""
expected_solids = cfg.get("expected_solids")
target_bbox = cfg.get("target_bbox")
bbox_tol = float(cfg.get("bbox_tol", 0.05 if mode == "single" else 0.15))
max_overlap = float(cfg.get("max_overlap", 0.01))
no_stability = bool(cfg.get("no_stability", False))
full = bool(cfg.get("full", False))
out_json = Path(cfg["out_json"])
phase_file = Path(cfg["phase_file"]) if cfg.get("phase_file") else None


def set_phase(name):
    if phase_file is not None:
        try:
            phase_file.write_text(name, encoding="utf-8")
        except Exception:
            pass


def write_out(payload):
    out_json.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


set_phase("import")
try:
    import cadquery as cq
    from OCP.Bnd import Bnd_Box
    from OCP.BRep import BRep_Tool
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.BRepBndLib import BRepBndLib
    from OCP.BRepCheck import BRepCheck_Analyzer, BRepCheck_NoError
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape
    from OCP.TopAbs import (
        TopAbs_EDGE,
        TopAbs_FACE,
        TopAbs_SHELL,
        TopAbs_SOLID,
        TopAbs_WIRE,
    )
    from OCP.TopExp import TopExp, TopExp_Explorer
    from OCP.TopoDS import TopoDS
    from OCP.TopTools import TopTools_IndexedDataMapOfShapeListOfShape
except Exception as exc:
    write_out({"kernel_available": False, "error": f"{type(exc).__name__}: {exc}"})
    sys.exit(0)


def r4(v):
    return round(float(v), 4)


def extract_named_solids(obj):
    if isinstance(obj, cq.Assembly):
        named = []

        def _walk(node, parent_loc, prefix=""):
            loc = node.loc
            if parent_loc is not None and loc is not None:
                eff_loc = parent_loc * loc
            else:
                eff_loc = loc if loc is not None else parent_loc
            node_name = getattr(node, "name", "") or prefix or "part"
            sub_obj = getattr(node, "obj", None)
            if sub_obj is not None:
                shapes = []
                if isinstance(sub_obj, cq.Workplane):
                    shapes = [v for v in sub_obj.vals() if isinstance(v, cq.Shape) and not v.isNull()]
                elif isinstance(sub_obj, cq.Shape) and not sub_obj.isNull():
                    shapes = [sub_obj]
                node_solids = []
                for sh in shapes:
                    moved = sh.moved(eff_loc) if eff_loc is not None else sh
                    node_solids.extend(moved.Solids())
                if len(node_solids) == 1:
                    named.append((node_name, node_solids[0]))
                else:
                    idx = 0
                    for s in node_solids:
                        named.append((f"{node_name}_{idx}", s))
                        idx += 1
            for child in getattr(node, "children", []) or []:
                _walk(child, eff_loc, node_name)

        _walk(obj, None)
        comp = obj.toCompound()
        if not named and comp is not None:
            named = [(f"solid_{i}", s) for i, s in enumerate(comp.Solids())]
        elif comp is None and named:
            comp = cq.Compound.makeCompound([s for _, s in named])
        return comp, named

    if isinstance(obj, cq.Workplane):
        vals = [v for v in obj.vals() if isinstance(v, cq.Shape) and not v.isNull()]
        if not vals:
            return None, []
        comp = vals[0] if len(vals) == 1 else cq.Compound.makeCompound(vals)
        return comp, [(f"solid_{i}", s) for i, s in enumerate(comp.Solids())]

    if isinstance(obj, cq.Shape):
        return obj, [(f"solid_{i}", s) for i, s in enumerate(obj.Solids())]

    return None, []


def solid_edge_topology(solid):
    em = TopTools_IndexedDataMapOfShapeListOfShape()
    TopExp.MapShapesAndAncestors_s(solid.wrapped, TopAbs_EDGE, TopAbs_FACE, em)
    open_edges = 0
    non_manifold_edges = 0
    nm_bounds = None
    for idx in range(1, em.Extent() + 1):
        edge = TopoDS.Edge_s(em.FindKey(idx))
        if BRep_Tool.Degenerated_s(edge):
            continue
        n_faces = em.FindFromIndex(idx).Extent()
        if n_faces < 2:
            open_edges += 1
        elif n_faces > 2:
            non_manifold_edges += 1
            try:
                eb = Bnd_Box()
                BRepBndLib.Add_s(edge, eb)
                if not eb.IsVoid():
                    ex0, ey0, ez0, ex1, ey1, ez1 = eb.Get()
                    if nm_bounds is None:
                        nm_bounds = [ex0, ex1, ey0, ey1, ez0, ez1]
                    else:
                        nm_bounds[0] = min(nm_bounds[0], ex0)
                        nm_bounds[1] = max(nm_bounds[1], ex1)
                        nm_bounds[2] = min(nm_bounds[2], ey0)
                        nm_bounds[3] = max(nm_bounds[3], ey1)
                        nm_bounds[4] = min(nm_bounds[4], ez0)
                        nm_bounds[5] = max(nm_bounds[5], ez1)
            except Exception:
                pass
    return open_edges, non_manifold_edges, nm_bounds


def diagnose_invalid_solid(solid, max_codes=4):
    codes = []
    try:
        analyzer = BRepCheck_Analyzer(solid.wrapped, True)
        if analyzer.IsValid():
            return codes
        seen = set()
        for stype in (TopAbs_SOLID, TopAbs_SHELL, TopAbs_FACE, TopAbs_WIRE, TopAbs_EDGE):
            exp = TopExp_Explorer(solid.wrapped, stype)
            while exp.More() and len(codes) < max_codes:
                sub = exp.Current()
                res = analyzer.Result(sub)
                if res is not None:
                    try:
                        status_list = res.Status()
                        for st in status_list:
                            if st != BRepCheck_NoError:
                                sname = str(st).split(".")[-1].replace("BRepCheck_", "")
                                if sname and sname not in seen:
                                    seen.add(sname)
                                    codes.append(sname)
                                    if len(codes) >= max_codes:
                                        break
                    except Exception:
                        pass
                exp.Next()
            if len(codes) >= max_codes:
                break
    except Exception:
        pass
    return codes


def bbox_overlaps(a, b, tol=1e-4):
    return not (
        a.xmax + tol < b.xmin
        or b.xmax + tol < a.xmin
        or a.ymax + tol < b.ymin
        or b.ymax + tol < a.ymin
        or a.zmax + tol < b.zmin
        or b.zmax + tol < a.zmin
    )


def convex_hull_2d(points):
    pts = sorted({(round(p[0], 6), round(p[1], 6)) for p in points})
    if len(pts) <= 2:
        return pts

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    lower = []
    for p in pts:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= 0:
            lower.pop()
        lower.append(p)
    upper = []
    for p in reversed(pts):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= 0:
            upper.pop()
        upper.append(p)
    return lower[:-1] + upper[:-1]


def point_in_convex_hull(pt, hull, eps=1e-6):
    if not hull:
        return True
    x, y = pt
    if len(hull) == 1:
        return math.hypot(x - hull[0][0], y - hull[0][1]) <= 1e-3
    if len(hull) == 2:
        (x1, y1), (x2, y2) = hull
        dx, dy = x2 - x1, y2 - y1
        seg_len2 = dx * dx + dy * dy
        if seg_len2 <= 1e-12:
            return math.hypot(x - x1, y - y1) <= 1e-3
        t = max(0.0, min(1.0, ((x - x1) * dx + (y - y1) * dy) / seg_len2))
        return math.hypot(x - (x1 + t * dx), y - (y1 + t * dy)) <= 1e-3
    n = len(hull)
    for idx in range(n):
        ax, ay = hull[idx]
        bx, by = hull[(idx + 1) % n]
        if (bx - ax) * (y - ay) - (by - ay) * (x - ax) < -eps:
            return False
    return True


parent_dir = str(code_path.resolve().parent)
if parent_dir not in sys.path:
    sys.path.insert(0, parent_dir)

code = code_path.read_text(encoding="utf-8")
code_lines = code.splitlines()
ns = {
    "__name__": "__main__",
    "__file__": str(code_path),
    "cq": cq,
    "cadquery": cq,
    "math": math,
    "show_object": lambda *a, **kw: None,
}
set_phase("exec")
try:
    exec(compile(code, str(code_path), "exec"), ns, ns)
except Exception as exc:
    tb_frames = traceback.extract_tb(exc.__traceback__) if exc.__traceback__ else []
    target_frame = None
    for fr in reversed(tb_frames):
        if Path(fr.filename).name == code_path.name or fr.filename == str(code_path):
            target_frame = fr
            break
    loc_str = ""
    if target_frame is not None and target_frame.lineno:
        src_line = (
            code_lines[target_frame.lineno - 1].strip()
            if 1 <= target_frame.lineno <= len(code_lines)
            else (target_frame.line or "").strip()
        )
        loc_str = f" at line {target_frame.lineno}: `{src_line[:120]}`"
    tb_tail = [
        f"{Path(fr.filename).name}:{fr.lineno} in {fr.name}"
        for fr in tb_frames[-3:]
    ]
    tb_note = f" (trace: {' -> '.join(tb_tail)})" if tb_tail else ""
    write_out({
        "kernel_available": True,
        "exec_ok": False,
        "error": f"{type(exc).__name__}: {exc}{loc_str}{tb_note}",
    })
    sys.exit(0)

raw = ns.get("result")
var_name = "result"
if raw is None and "final_result" in ns:
    raw = ns["final_result"]
    var_name = "final_result"
if raw is None:
    write_out({
        "kernel_available": True,
        "exec_ok": False,
        "error": "Missing module-level `result` (or `final_result`).",
    })
    sys.exit(0)

issues = []
if var_name != "result":
    issues.append({
        "sev": "err",
        "code": "WRONG_EXPORT_VAR",
        "targets": [var_name],
        "fix": "Rename export variable to module-level `result` for standard CadQuery export.",
    })

if isinstance(raw, cq.Assembly):
    issues.append({
        "sev": "err",
        "code": "EXPORT_ASSEMBLY_TYPE",
        "targets": [var_name],
        "fix": "Convert Assembly to Compound before exporting: result = assy.toCompound()",
    })

set_phase("occt_check")
compound, named_solids = extract_named_solids(raw)
solids = [s for _, s in named_solids]
names = [nm for nm, _ in named_solids]

if compound is None or not solids:
    write_out({
        "kernel_available": True,
        "exec_ok": False,
        "error": f"`{var_name}` produced 0 valid solids (type={type(raw).__name__}).",
    })
    sys.exit(0)

bb = compound.BoundingBox()
occt_valid = bool(BRepCheck_Analyzer(compound.wrapped, True).IsValid())

solid_summaries = []
raw_vols = []
total_vol = 0.0
weighted_com = [0.0, 0.0, 0.0]
invalid_solids = []
invalid_reasons = {}
inverted_solids = []
unclosed_solids = []
sliver_solids = []
non_manifold_locs = []
flagged_indices = set()
total_open_edges = 0
total_non_manifold_edges = 0

for idx, (sname, s) in enumerate(named_solids):
    sbb = s.BoundingBox()
    vol = float(s.Volume())
    raw_vols.append(vol)
    s_valid = bool(BRepCheck_Analyzer(s.wrapped, True).IsValid()) and bool(s.isValid())
    try:
        s_closed = bool(s.isClosed())
    except Exception:
        s_closed = True
    s_open, s_nm, s_nm_bounds = solid_edge_topology(s)
    total_open_edges += s_open
    total_non_manifold_edges += s_nm

    is_flagged = False
    if not s_valid or vol <= 1e-9:
        invalid_solids.append(sname)
        reasons = diagnose_invalid_solid(s)
        if reasons:
            invalid_reasons[sname] = reasons
        is_flagged = True
    if vol <= 0.0:
        inverted_solids.append(sname)
        is_flagged = True
    if not s_closed or s_open > 0:
        unclosed_solids.append(sname)
        is_flagged = True
    if s_nm > 0:
        is_flagged = True
        if s_nm_bounds is not None:
            non_manifold_locs.append(
                f"{sname}[x:{round(s_nm_bounds[0],1)}..{round(s_nm_bounds[1],1)},"
                f"y:{round(s_nm_bounds[2],1)}..{round(s_nm_bounds[3],1)},"
                f"z:{round(s_nm_bounds[4],1)}..{round(s_nm_bounds[5],1)}]({s_nm} edges)"
            )
        else:
            non_manifold_locs.append(f"{sname}({s_nm} edges)")

    dims = sorted([sbb.xlen, sbb.ylen, sbb.zlen])
    min_dim = dims[0]
    if min_dim < 0.5 or vol < 1e-3:
        sliver_solids.append(sname)
        is_flagged = True

    if is_flagged:
        flagged_indices.add(idx)

    pos_vol = max(vol, 0.0)
    total_vol += pos_vol
    try:
        c = s.CenterOfMass()
        weighted_com[0] += c.x * pos_vol
        weighted_com[1] += c.y * pos_vol
        weighted_com[2] += c.z * pos_vol
    except Exception:
        pass

    solid_summaries.append({
        "i": idx,
        "name": sname,
        "vol": r4(vol),
        "dims": [r4(sbb.xlen), r4(sbb.ylen), r4(sbb.zlen)],
        "min_thickness": r4(min_dim),
        "zmin": r4(sbb.zmin),
        "zmax": r4(sbb.zmax),
        "valid": s_valid and vol > 1e-9,
        "closed": s_closed,
        "open_edges": s_open,
        "non_manifold_edges": s_nm,
        "_bb": sbb,
    })

com = [r4(v / total_vol) for v in weighted_com] if total_vol > 1e-12 else [0.0, 0.0, 0.0]

# Pairwise interference & connectivity with AABB sweep-and-prune across all solids
set_phase("assembly_pairs")
EPS = 1e-6
MAX_BOOL_PAIRS = 200
MAX_EXTREMA_PAIRS = 2000

adj = defaultdict(set)
overlaps = []
clearances = []
near_gaps = []
flush_contacts = 0
clearance_pairs = 0
contact_pairs = 0
pair_check_capped = False
dist_cache = {}


def cached_brep_dist(i, j):
    key = (i, j) if i < j else (j, i)
    if key in dist_cache:
        gap, pa, pb = dist_cache[key]
        return (gap, pa, pb) if i < j else (gap, pb, pa)
    try:
        dist_algo = BRepExtrema_DistShapeShape(solids[key[0]].wrapped, solids[key[1]].wrapped)
        if dist_algo.IsDone() and dist_algo.NbSolution() > 0:
            gap = float(dist_algo.Value())
            p1 = dist_algo.PointOnShape1(1)
            p2 = dist_algo.PointOnShape2(1)
            pa = (float(p1.X()), float(p1.Y()), float(p1.Z()))
            pb = (float(p2.X()), float(p2.Y()), float(p2.Z()))
        else:
            gap, pa, pb = 999.0, None, None
    except Exception:
        gap, pa, pb = 999.0, None, None
    dist_cache[key] = (gap, pa, pb)
    return (gap, pa, pb) if i < j else (gap, pb, pa)


n_solids = len(solids)
near_candidates = []
if n_solids > 1:
    bbs = [s["_bb"] for s in solid_summaries]
    order = sorted(range(n_solids), key=lambda idx: bbs[idx].xmin)
    contact_candidates = []
    overlap_candidates = []

    for a_pos in range(n_solids):
        i = order[a_pos]
        bba = bbs[i]
        for b_pos in range(a_pos + 1, n_solids):
            j = order[b_pos]
            bbb = bbs[j]
            if bbb.xmin > bba.xmax + 2.0:
                break
            if not bbox_overlaps(bba, bbb, tol=2.0):
                continue
            pair = (i, j) if i < j else (j, i)
            if bbox_overlaps(bba, bbb, tol=-EPS):
                overlap_candidates.append(pair)
            if bbox_overlaps(bba, bbb, tol=0.25):
                contact_candidates.append(pair)
            else:
                near_candidates.append(pair)

    if len(contact_candidates) > MAX_EXTREMA_PAIRS:
        pair_check_capped = True
        contact_candidates = contact_candidates[:MAX_EXTREMA_PAIRS]

    for i, j in contact_candidates:
        gap, _, _ = cached_brep_dist(i, j)
        _bi_c, _bj_c = bbs[i], bbs[j]
        _ov_axes = (
            (min(_bi_c.xmax, _bj_c.xmax) - max(_bi_c.xmin, _bj_c.xmin) > 0.5)
            + (min(_bi_c.ymax, _bj_c.ymax) - max(_bi_c.ymin, _bj_c.ymin) > 0.5)
            + (min(_bi_c.zmax, _bj_c.zmax) - max(_bi_c.zmin, _bj_c.zmin) > 0.5)
        )
        if gap <= 1e-3 and _ov_axes >= 2:
            adj[i].add(j)
            adj[j].add(i)
            flush_contacts += 1
            contact_pairs += 1
        elif gap <= 0.25 and _ov_axes >= 2:
            adj[i].add(j)
            adj[j].add(i)
            clearance_pairs += 1
            contact_pairs += 1
            clearances.append({"pair": [names[i], names[j]], "gap_mm": r4(gap)})
        elif gap <= 2.0:
            near_gaps.append({"pair": [names[i], names[j]], "gap_mm": r4(gap)})

    if len(overlap_candidates) > MAX_BOOL_PAIRS:
        pair_check_capped = True
        overlap_candidates = overlap_candidates[:MAX_BOOL_PAIRS]

    for i, j in overlap_candidates:
        try:
            inter = solids[i].intersect(solids[j])
            inter_solids = inter.Solids()
            ivol = sum(float(x.Volume()) for x in inter_solids)
            min_v = min(abs(raw_vols[i]), abs(raw_vols[j]))
            ratio = ivol / min_v if min_v > 1e-9 else 0.0
            if ratio > max_overlap:
                adj[i].add(j)
                adj[j].add(i)
                ov_entry = {
                    "pair": [names[i], names[j]],
                    "indices": [i, j],
                    "overlap_vol": r4(ivol),
                    "overlap_ratio": round(ratio, 4),
                }
                try:
                    ibb = inter.BoundingBox()
                    ov_entry["overlap_bbox"] = [
                        round(float(ibb.xmin), 1),
                        round(float(ibb.xmax), 1),
                        round(float(ibb.ymin), 1),
                        round(float(ibb.ymax), 1),
                        round(float(ibb.zmin), 1),
                        round(float(ibb.zmax), 1),
                    ]
                except Exception:
                    pass
                overlaps.append(ov_entry)
        except Exception:
            pass

visited = set()
components = []
for i in range(n_solids):
    if i in visited:
        continue
    stack = [i]
    comp_nodes = []
    while stack:
        u = stack.pop()
        if u in visited:
            continue
        visited.add(u)
        comp_nodes.append(u)
        for v in adj[u]:
            if v not in visited:
                stack.append(v)
    components.append(sorted(comp_nodes))

# Only probe near_candidates (0.25..2.0 mm AABB band) when full report requested or assembly is disconnected
if n_solids > 1 and near_candidates and (full or len(components) > 1):
    for i, j in near_candidates[:200]:
        gap, _, _ = cached_brep_dist(i, j)
        if gap <= 2.0:
            near_gaps.append({"pair": [names[i], names[j]], "gap_mm": r4(gap)})

# Anti-tipping / stability (only when mode == "assembly" and len(solids) >= 2 and not no_stability)
stability = None
if mode == "assembly" and n_solids >= 2 and not no_stability:
    z_floor = bb.zmin
    bottom_pts = []
    for s in solids:
        sbb = s.BoundingBox()
        if sbb.zmin > z_floor + 0.1:
            continue
        for f in s.Faces():
            fbb = f.BoundingBox()
            if fbb.zmin <= z_floor + 0.1:
                for v in f.Vertices():
                    if v.Z <= z_floor + 0.1:
                        bottom_pts.append((float(v.X), float(v.Y)))
    ground_solids = [s for s in solid_summaries if abs(s["zmin"] - z_floor) <= 0.5]
    hull = convex_hull_2d(bottom_pts)
    # Compute 2D polygon area of ground hull to reject 1D knife-edge / line contacts
    _hull_area = 0.0
    if len(hull) >= 3:
        for _hi in range(len(hull)):
            _x1, _y1 = hull[_hi]
            _x2, _y2 = hull[(_hi + 1) % len(hull)]
            _hull_area += _x1 * _y2 - _x2 * _y1
        _hull_area = abs(_hull_area) * 0.5
    stable_com = (_hull_area > 1.0) and point_in_convex_hull((com[0], com[1]), hull)
    ground_zmin_spread = (
        r4(max(s["zmin"] for s in ground_solids) - min(s["zmin"] for s in ground_solids))
        if len(ground_solids) >= 2
        else 0.0
    )
    stability = {
        "ground_solid_count": len(ground_solids),
        "hull_vertex_count": len(hull),
        "com_within_footprint": stable_com,
        "ground_zmin_spread": ground_zmin_spread,
    }
    # Hanging/over-edge racks live below Z=0 (zmax <= 1.0 and zmin < -50.0); only enforce hard error on freestanding objects
    _is_hanging_below_zero = (bb.zmax <= 1.0 and bb.zmin < -50.0)
    if not stable_com:
        issues.append({
            "sev": "warn" if _is_hanging_below_zero else "err",
            "code": "COM_OUTSIDE_FOOTPRINT",
            "targets": [var_name],
            "fix": (
                f"Center of mass XY {com[:2]} falls outside the 2D ground-contact convex hull (hull area={_hull_area:.1f} mm^2); "
                "a freestanding structure or sloped stand must rest on a real 2D base footprint (front + rear support at Z=zmin) that contains its center of mass so it does not tip over under gravity."
            ),
        })
    if ground_zmin_spread > 0.1:
        issues.append({
            "sev": "warn",
            "code": "GROUND_ZMIN_SPREAD",
            "targets": [s["name"] for s in ground_solids[:6]],
            "fix": f"Ground-contact solids vary in zmin by {ground_zmin_spread} mm (>0.1 mm); align bottom contact plane.",
        })

# Assembly coaxial cylindrical hole/pin pairing & mating-hole alignment check (mode == "assembly" and len(solids) >= 2)
coaxial_holes = None
coax_fastener_adj = defaultdict(set)
unpaired_mating_hole_details = []
if mode == "assembly" and n_solids >= 2:
    try:
        from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
        from OCP.GeomAbs import GeomAbs_Cylinder
        from OCP.gp import gp_Pnt, gp_Vec
        from OCP.TopAbs import TopAbs_REVERSED

        cyl_faces = []  # (s_idx, is_concave, is_full, rad, origin, adir, tmin, tmax, m1, m2)
        for s_idx, s in enumerate(solids):
            for f in s.Faces():
                try:
                    surf = BRepAdaptor_Surface(f.wrapped)
                    if surf.GetType() != GeomAbs_Cylinder:
                        continue
                    u0, u1 = float(surf.FirstUParameter()), float(surf.LastUParameter())
                    v0, v1 = float(surf.FirstVParameter()), float(surf.LastVParameter())
                    is_full = abs(u1 - u0) >= 5.5
                    cyl = surf.Cylinder()
                    rad = float(cyl.Radius())
                    ax = cyl.Axis()
                    loc = ax.Location()
                    d = ax.Direction()
                    origin = (float(loc.X()), float(loc.Y()), float(loc.Z()))
                    adir = (float(d.X()), float(d.Y()), float(d.Z()))

                    is_concave = False
                    if is_full and rad <= 20.0:
                        um, vm = 0.5 * (u0 + u1), 0.5 * (v0 + v1)
                        p = gp_Pnt()
                        du, dv = gp_Vec(), gp_Vec()
                        surf.D1(um, vm, p, du, dv)
                        nrm = du.Crossed(dv)
                        if nrm.Magnitude() >= 1e-12:
                            if f.wrapped.Orientation() == TopAbs_REVERSED:
                                nrm.Reverse()
                            rx = p.X() - origin[0]
                            ry = p.Y() - origin[1]
                            rz = p.Z() - origin[2]
                            pr = rx * adir[0] + ry * adir[1] + rz * adir[2]
                            rvx, rvy, rvz = rx - pr * adir[0], ry - pr * adir[1], rz - pr * adir[2]
                            is_concave = (rvx * nrm.X() + rvy * nrm.Y() + rvz * nrm.Z()) < 0.0

                    t_a, t_b = min(v0, v1), max(v0, v1)
                    m1 = (origin[0] + t_a * adir[0], origin[1] + t_a * adir[1], origin[2] + t_a * adir[2])
                    m2 = (origin[0] + t_b * adir[0], origin[1] + t_b * adir[1], origin[2] + t_b * adir[2])
                    fbb = f.BoundingBox()
                    xs = (float(fbb.xmin), float(fbb.xmax))
                    ys = (float(fbb.ymin), float(fbb.ymax))
                    zs = (float(fbb.zmin), float(fbb.zmax))
                    projs = [
                        x * adir[0] + y * adir[1] + z * adir[2]
                        for x in xs
                        for y in ys
                        for z in zs
                    ]
                    tmin = min(projs)
                    tmax = max(projs)
                    cyl_faces.append((s_idx, is_concave, is_full, rad, origin, adir, tmin, tmax, m1, m2))
                except Exception:
                    continue

        n_cyl = len(cyl_faces)
        if n_cyl > 0:
            buckets = defaultdict(list)
            for c_idx, entry in enumerate(cyl_faces):
                b_key = int(math.floor(entry[3] / 0.1))
                buckets[b_key].append(c_idx)

            coaxial_pairs = 0
            matched_cyls = set()
            for a_idx, (s1, _c1, _f1, r1, o1, d1, t1_min, t1_max, _m1a, _m1b) in enumerate(cyl_faces):
                b_key = int(math.floor(r1 / 0.1))
                len1 = max(0.0, t1_max - t1_min)
                for nb_key in (b_key - 1, b_key, b_key + 1):
                    for b_idx in buckets.get(nb_key, ()):
                        if b_idx <= a_idx:
                            continue
                        s2, _c2, _f2, r2, o2, d2, t2_min, t2_max, _m2a, _m2b = cyl_faces[b_idx]
                        if s1 == s2:
                            continue
                        if abs(r1 - r2) > 0.05:
                            continue
                        dot = d1[0] * d2[0] + d1[1] * d2[1] + d1[2] * d2[2]
                        if abs(dot) < 0.999:
                            continue
                        vx = o2[0] - o1[0]
                        vy = o2[1] - o1[1]
                        vz = o2[2] - o1[2]
                        proj = vx * d1[0] + vy * d1[1] + vz * d1[2]
                        px = vx - proj * d1[0]
                        py = vy - proj * d1[1]
                        pz = vz - proj * d1[2]
                        if (px * px + py * py + pz * pz) > (0.05 * 0.05):
                            continue
                        if dot < 0.0:
                            t2_a, t2_b = -t2_max, -t2_min
                        else:
                            t2_a, t2_b = t2_min, t2_max
                        axial_gap = max(0.0, t1_min - t2_b, t2_a - t1_max)
                        len2 = max(0.0, t2_b - t2_a)
                        max_axial_gap = max(25.0, 2.0 * max(len1, len2))
                        if axial_gap <= max_axial_gap:
                            coaxial_pairs += 1
                            matched_cyls.add(a_idx)
                            matched_cyls.add(b_idx)
                            coax_fastener_adj[s1].add(s2)
                            coax_fastener_adj[s2].add(s1)

            # Check concave mating holes (r <= 12mm) whose mouth directly faces another solid
            # without a coaxial hole or coaxial pin/tenon in that facing solid.
            full_cyls_by_solid = defaultdict(list)
            for entry in cyl_faces:
                if entry[2] and entry[3] <= 20.0:
                    full_cyls_by_solid[entry[0]].append(entry)

            mating_hole_count = 0
            for s1, is_c1, is_f1, r1, o1, d1, _t1a, _t1b, m1, m2 in cyl_faces:
                if not (is_c1 and is_f1 and r1 <= 12.0):
                    continue
                p_neg = (m1[0] - 0.25 * d1[0], m1[1] - 0.25 * d1[1], m1[2] - 0.25 * d1[2])
                p_pos = (m2[0] + 0.25 * d1[0], m2[1] + 0.25 * d1[1], m2[2] + 0.25 * d1[2])
                facing_solids = set()
                for pt in (p_neg, p_pos):
                    vtx = BRepBuilderAPI_MakeVertex(gp_Pnt(*pt)).Vertex()
                    for s2, bb2 in enumerate(bbs):
                        if s2 == s1:
                            continue
                        if (
                            bb2.xmin - 1.0 <= pt[0] <= bb2.xmax + 1.0
                            and bb2.ymin - 1.0 <= pt[1] <= bb2.ymax + 1.0
                            and bb2.zmin - 1.0 <= pt[2] <= bb2.zmax + 1.0
                        ):
                            if BRepExtrema_DistShapeShape(vtx, solids[s2].wrapped).Value() <= 0.6:
                                facing_solids.add(s2)
                if not facing_solids:
                    continue
                mating_hole_count += 1
                partner_found = False
                for s2 in facing_solids:
                    for _s2, _c2, _f2, r2, o2, d2, _ta2, _tb2, _m2a, _m2b in full_cyls_by_solid.get(s2, ()):
                        if abs(r1 - r2) > 0.5:
                            continue
                        dot = d1[0] * d2[0] + d1[1] * d2[1] + d1[2] * d2[2]
                        if abs(dot) < 0.995:
                            continue
                        vx = o2[0] - o1[0]
                        vy = o2[1] - o1[1]
                        vz = o2[2] - o1[2]
                        pr = vx * d1[0] + vy * d1[1] + vz * d1[2]
                        px = vx - pr * d1[0]
                        py = vy - pr * d1[1]
                        pz = vz - pr * d1[2]
                        if (px * px + py * py + pz * pz) <= (0.30 * 0.30):
                            partner_found = True
                            coax_fastener_adj[s1].add(s2)
                            coax_fastener_adj[s2].add(s1)
                            break
                    if partner_found:
                        break
                if not partner_found:
                    mc = (
                        r4(0.5 * (m1[0] + m2[0])),
                        r4(0.5 * (m1[1] + m2[1])),
                        r4(0.5 * (m1[2] + m2[2])),
                    )
                    unpaired_mating_hole_details.append({
                        "solid": solid_summaries[s1]["name"],
                        "facing": [solid_summaries[s2]["name"] for s2 in sorted(facing_solids)],
                        "r_mm": r4(r1),
                        "center_mm": list(mc),
                        "axis": [r4(d1[0]), r4(d1[1]), r4(d1[2])],
                    })

            coaxial_holes = {
                "cylinder_faces": n_cyl,
                "coaxial_pairs": coaxial_pairs,
                "unmatched_cylinders": n_cyl - len(matched_cyls),
                "mating_holes": mating_hole_count,
                "unpaired_mating_holes": len(unpaired_mating_hole_details),
            }
    except Exception:
        coaxial_holes = None

# OCCT OBB, surface counts, and cylinder radius histogram
obb_mm = None
try:
    from OCP.Bnd import Bnd_OBB

    obb = Bnd_OBB()
    BRepBndLib.AddOBB_s(compound.wrapped, obb, False, False, False)
    if not obb.IsVoid():
        obb_mm = [r4(2.0 * obb.XHSize()), r4(2.0 * obb.YHSize()), r4(2.0 * obb.ZHSize())]
except Exception:
    obb_mm = None

surfaces = Counter()
cyl_radii = Counter()
all_faces = compound.Faces()
total_faces = len(all_faces)
for f in all_faces:
    gtype = f.geomType()
    surfaces[gtype] += 1
    if gtype == "CYLINDER":
        try:
            rad = float(BRepAdaptor_Surface(f.wrapped).Cylinder().Radius())
            cyl_radii[round(rad, 2)] += 1
        except Exception:
            pass
cylinder_radius_histogram = [[r, c] for r, c in sorted(cyl_radii.items())]


def _fmt_bb(idx):
    b = solid_summaries[idx]["_bb"]
    return f"[x:{round(b.xmin,1)}..{round(b.xmax,1)},y:{round(b.ymin,1)}..{round(b.ymax,1)},z:{round(b.zmin,1)}..{round(b.zmax,1)}]"


# Diagnostics -> structured issues (evaluated before export smoke test so broken geometry skips slow STEP/STL)
if not occt_valid or invalid_solids:
    if invalid_reasons:
        detail_parts = [f"{nm}({','.join(codes)})" for nm, codes in list(invalid_reasons.items())[:6]]
        detail_str = f" [OCCT status: {'; '.join(detail_parts)}]"
    else:
        detail_str = ""
    issues.append({
        "sev": "err",
        "code": "INVALID_OCCT_SOLID",
        "targets": invalid_solids[:8] or [var_name],
        "fix": (
            f"Fix invalid OCCT solid(s): {invalid_solids[:8] or [var_name]}{detail_str}; "
            "check self-intersecting 2D wires, duplicate polyline points, or degenerate booleans/lofts."
        ),
    })
if inverted_solids:
    issues.append({
        "sev": "err",
        "code": "INVERTED_NORMALS",
        "targets": inverted_solids[:8],
        "fix": (
            f"Solid(s) have non-positive volume (inverted normals): {inverted_solids[:8]}; "
            "if built via BRepBuilderAPI_Sewing/MakeSolid, reverse orientation when Volume() < 0 "
            "(s = cq.Solid(s.wrapped.Reversed()))."
        ),
    })
if total_open_edges > 0 or unclosed_solids:
    issues.append({
        "sev": "err",
        "code": "NOT_WATERTIGHT",
        "targets": unclosed_solids[:8] or [var_name],
        "fix": f"Watertightness failed: {total_open_edges} open edge(s) across {len(unclosed_solids)} unclosed solid(s); extend blind-hole/pocket cutters >=0.5 mm outside entry faces (avoid coplanar cuts) and verify all 5 caps/skins in sewn hollow shells.",
    })
if total_non_manifold_edges > 0:
    loc_hint = f" at {'; '.join(non_manifold_locs[:4])}" if non_manifold_locs else ""
    issues.append({
        "sev": "err",
        "code": "NON_MANIFOLD",
        "targets": [s["name"] for s in solid_summaries if s["non_manifold_edges"] > 0][:8],
        "fix": (
            f"Manifold check failed: {total_non_manifold_edges} non-manifold edge(s){loc_hint}; "
            "avoid tangent-only overlaps or co-edge pockets (keep >=1 mm wall between separate cuts or union cutters first)."
        ),
    })
if sliver_solids:
    issues.append({
        "sev": "warn",
        "code": "THIN_OR_SLIVER_SOLID",
        "targets": sliver_solids[:8],
        "fix": f"Thin/sliver solid(s) detected (min_dim < 0.5 mm or vol < 1e-3 mm^3): {sliver_solids[:8]}.",
    })
if mode == "assembly" and n_solids == 1:
    issues.append({
        "sev": "err",
        "code": "SINGLE_SOLID_ASSEMBLY",
        "targets": [names[0]],
        "fix": "Only 1 solid produced in assembly mode; do NOT union separate components into a monolith.",
    })
if mode == "assembly" and len(components) > 1 and not pair_check_capped:
    sorted_comps = sorted(components, key=lambda c: (-len(c), c[0]))
    main_comp = sorted_comps[0]
    detached_comps = sorted_comps[1:]
    detached_info = []
    detached_targets = []
    t_disc_start = time.monotonic()
    max_brep_per_comp = 3 if len(detached_comps) > 2 else 6
    for dc in detached_comps[:8]:
        rep_i = dc[0]
        detached_targets.append(names[rep_i])
        dc_xmin = min(solid_summaries[u]["_bb"].xmin for u in dc)
        dc_xmax = max(solid_summaries[u]["_bb"].xmax for u in dc)
        dc_ymin = min(solid_summaries[u]["_bb"].ymin for u in dc)
        dc_ymax = max(solid_summaries[u]["_bb"].ymax for u in dc)
        dc_zmin = min(solid_summaries[u]["_bb"].zmin for u in dc)
        dc_zmax = max(solid_summaries[u]["_bb"].zmax for u in dc)
        aabb_ranked = []
        for u in dc[:12]:
            dbb = solid_summaries[u]["_bb"]
            for j in main_comp:
                mbb = solid_summaries[j]["_bb"]
                dx = max(0.0, dbb.xmin - mbb.xmax, mbb.xmin - dbb.xmax)
                dy = max(0.0, dbb.ymin - mbb.ymax, mbb.ymin - dbb.ymax)
                dz = max(0.0, dbb.zmin - mbb.zmax, mbb.zmin - dbb.zmax)
                aabb_ranked.append((math.sqrt(dx * dx + dy * dy + dz * dz), u, j, dx, dy, dz))
        aabb_ranked.sort(key=lambda t: t[0])
        best_gap = aabb_ranked[0][0]
        best_u = aabb_ranked[0][1]
        best_j = aabb_ranked[0][2]
        best_dxyz = (round(aabb_ranked[0][3], 2), round(aabb_ranked[0][4], 2), round(aabb_ranked[0][5], 2))
        best_brep_gap = float("inf")
        if time.monotonic() - t_disc_start <= 5.0:
            for _ag, u, j, _dx, _dy, _dz in aabb_ranked[:max_brep_per_comp]:
                if _ag >= best_brep_gap or (time.monotonic() - t_disc_start > 5.0):
                    break
                bg, pa, pb = cached_brep_dist(u, j)
                if bg < best_brep_gap:
                    best_brep_gap = bg
                    best_gap = bg
                    best_u = u
                    best_j = j
                    if pa is not None and pb is not None:
                        best_dxyz = (round(pb[0] - pa[0], 2), round(pb[1] - pa[1], 2), round(pb[2] - pa[2], 2))
        label = names[rep_i] if len(dc) == 1 else f"{names[rep_i]}(+{len(dc) - 1},nearest={names[best_u]})"
        clearance_hint = " (small clearance >0.25mm; tighten fit to <=0.20mm)" if 0.25 < best_gap <= 1.0 else ""
        detached_info.append(
            f"{label} bbox=[x:{round(dc_xmin,1)}..{round(dc_xmax,1)},y:{round(dc_ymin,1)}..{round(dc_ymax,1)},z:{round(dc_zmin,1)}..{round(dc_zmax,1)}] "
            f"brep_gap={round(best_gap,2)}mm to {names[best_j]} shift_dxyz={best_dxyz}{clearance_hint}"
        )
    issues.append({
        "sev": "err",
        "code": "DISCONNECTED_ASSEMBLY",
        "targets": detached_targets,
        "fix": (
            f"Disconnected assembly: {len(sorted_comps)} components (main has {len(main_comp)} solids); "
            f"detached: {'; '.join(detached_info)}; shift/extend detached parts to make flush contact (or tighten pin/bore/slot radial clearance to <=0.20 mm)."
        ),
    })
if mode == "assembly" and n_solids >= 2 and not no_stability and not pair_check_capped:
    z_floor_chk = bb.zmin
    hanging_solids = []
    downward_tips = []
    for i in range(n_solids):
        bi = bbs[i]
        nbrs = adj[i]
        if not nbrs:
            continue
        # Small terminal cap/tip seated at the bottom (-Z) extreme of a floating cantilevered arm
        if (
            bi.zlen <= 30.0
            and max(bi.xlen, bi.ylen) <= 30.0
            and len(nbrs) == 1
        ):
            bj = bbs[next(iter(nbrs))]
            if (
                bj.zmin > z_floor_chk + 5.0
                and bj.zlen >= 15.0
                and bj.zlen < 0.5 * bb.zlen
                and bi.zmin <= bj.zmin + 5.0
                and bi.zmax <= bj.zmin + 0.45 * bj.zlen
            ):
                downward_tips.append(i)
                continue
        if bi.zmin <= z_floor_chk + 1.0:
            continue
        if all(bbs[j].zmin >= bi.zmax - 1.0 for j in nbrs):
            hanging_solids.append(i)
    if hanging_solids:
        h_desc = [f"{names[i]}{_fmt_bb(i)}" for i in hanging_solids[:6]]
        issues.append({
            "sev": "err",
            "code": "HANGING_UNSUPPORTED_SOLID",
            "targets": [names[i] for i in hanging_solids[:8]],
            "fix": (
                f"Gravity-unsupported hanging solid(s): {'; '.join(h_desc)} only contact neighbors above their top face "
                "with zero side/end or underside support; extend beam/rail ends flush into mating uprights/supports, or—for hanging hooks/pegs—curve the hook UPWARD (+Z) so items and end caps rest above the bend rather than hanging downward (-Z)."
            ),
        })
    if downward_tips:
        d_desc = [f"{names[i]}{_fmt_bb(i)}" for i in downward_tips[:6]]
        issues.append({
            "sev": "err",
            "code": "DOWNWARD_CANTILEVER_TIP",
            "targets": [names[i] for i in downward_tips[:8]],
            "fix": (
                f"Downward-pointing cantilever tip(s): {'; '.join(d_desc)} sit at the bottom (-Z) extreme of floating cantilevered arms "
                "where gravity slides carried items off the tip; curve each hook/arm UPWARD (+Z) into a J- or U-bend so the distal free tip and end cap terminate at the upper (+Z) end and retain loads under gravity."
            ),
        })
    # Detect tall parallel vertical posts whose top section sticks up unbraced far above the highest connecting rail/slat
    _top_posts = [
        i for i in range(n_solids)
        if bbs[i].zlen >= 500.0
        and max(bbs[i].xlen, bbs[i].ylen) <= 120.0
        and bbs[i].zmax >= bb.zmax - 5.0
    ]
    if len(_top_posts) >= 2:
        _top_post_set = set(_top_posts)
        _connecting_zmax = None
        for i in range(n_solids):
            if i in _top_post_set:
                continue
            if len(adj[i] & _top_post_set) >= 2:
                _connecting_zmax = bbs[i].zmax if _connecting_zmax is None else max(_connecting_zmax, bbs[i].zmax)
        if _connecting_zmax is not None:
            _horn_h = bb.zmax - _connecting_zmax
            if _horn_h > 120.0 and _horn_h > 0.18 * bb.zlen:
                issues.append({
                    "sev": "err",
                    "code": "UNBRACED_TOP_POST_HORNS",
                    "targets": [names[i] for i in _top_posts[:6]],
                    "fix": (
                        f"Tall vertical posts {[names[i] for i in _top_posts[:4]]} extend {_horn_h:.1f} mm above the highest connecting rail "
                        f"(zmax={_connecting_zmax:.1f} vs post top {bb.zmax:.1f}), leaving tall unbraced horns and poor upper-frame support; "
                        "position the upper backrest slats / top tie rails across the upper span of the posts starting near the top downward."
                    ),
                })
    # Detect wasteful full-height solid sheet walls on wide multi-hook / multi-arm mounting rails
    for i in range(n_solids):
        bi = bbs[i]
        _span = max(bi.xlen, bi.ylen)
        _depth = min(bi.xlen, bi.ylen)
        if _span < 400.0 or bi.zlen < 200.0 or _depth > 180.0:
            continue
        _small_arms = [j for j in adj[i] if bbs[j].zlen < 0.5 * bi.zlen and max(bbs[j].xlen, bbs[j].ylen) < 0.35 * _span]
        if len(_small_arms) < 4:
            continue
        _max_v_area = 0.0
        for _f in solids[i].Faces():
            if _f.geomType() == "PLANE":
                _fn = _f.normalAt()
                if abs(_fn.z) < 0.2:
                    _fa = float(_f.Area())
                    if _fa > _max_v_area:
                        _max_v_area = _fa
        _fill_ratio = _max_v_area / max(_span * bi.zlen, 1.0)
        if _fill_ratio > 0.65:
            issues.append({
                "sev": "err",
                "code": "EXCESSIVE_SOLID_SHEET_WALL",
                "targets": [names[i]],
                "fix": (
                    f"Wide mounting rail {names[i]} has an uncut solid vertical sheet covering {_fill_ratio:.0%} of its {_span:.0f}x{bi.zlen:.0f} mm elevation "
                    f"while supporting {len(_small_arms)} small cantilevered arms/hooks; replace the wasteful full-height solid wall with slender end hanger straps "
                    "descending to a compact horizontal mounting bar along the hook line to save material while preserving stiffness."
                ),
            })
    unsupported_slats = []
    for i in range(n_solids):
        if i in hanging_solids:
            continue
        bi = bbs[i]
        if bi.zmin <= z_floor_chk + 1.0 or bi.zlen < 0.5:
            continue
        if not (bi.xlen >= 1.5 * bi.zlen and bi.ylen >= 1.5 * bi.zlen and min(bi.xlen, bi.ylen) < 100.0 and max(bi.xlen, bi.ylen) >= 80.0):
            continue
        has_bearing = False
        for j in adj[i]:
            bj = bbs[j]
            if bj.zmin >= bi.zmin - 1.0 or bj.zmax < bi.zmin - 0.5:
                continue
            ox = min(bi.xmax, bj.xmax) - max(bi.xmin, bj.xmin)
            oy = min(bi.ymax, bj.ymax) - max(bi.ymin, bj.ymin)
            if ox > 1.0 and oy > 1.0:
                has_bearing = True
                break
        if not has_bearing:
            _tall_fastened = sum(1 for j in coax_fastener_adj[i] if bbs[j].zlen > 2.5 * bi.zlen)
            _tall_nbrs = sum(1 for j in adj[i] if bbs[j].zlen > 3.0 * bi.zlen)
            _bears_above = any(
                bbs[j].zmin >= bi.zmax - 0.5
                and (min(bi.xmax, bbs[j].xmax) - max(bi.xmin, bbs[j].xmin)) > 1.0
                and (min(bi.ymax, bbs[j].ymax) - max(bi.ymin, bbs[j].ymin)) > 1.0
                for j in adj[i]
            )
            if _tall_fastened >= 2 or (_bears_above and _tall_nbrs >= 2):
                has_bearing = True
        if not has_bearing:
            unsupported_slats.append(i)
    if unsupported_slats:
        u_desc = [f"{names[i]}{_fmt_bb(i)}" for i in unsupported_slats[:6]]
        issues.append({
            "sev": "err",
            "code": "UNSUPPORTED_HORIZONTAL_SLAT",
            "targets": [names[i] for i in unsupported_slats[:8]],
            "fix": (
                f"Flat horizontal slat(s)/bearer(s) with zero underside bearing support: {'; '.join(u_desc)} "
                "(only butt-touching vertical side walls); seat flat horizontal slats ON TOP of supporting rails/legs "
                "(slat.zmin == rail.zmax with >=10 mm XY bearing overlap) or mortise/tenon bearers into posts."
            ),
        })
    try:
        from OCP.BRepAdaptor import BRepAdaptor_Surface as _BRepAdaptor_Surface
        from OCP.GeomAbs import GeomAbs_Cylinder as _GeomAbs_Cylinder
        from OCP.TopAbs import TopAbs_REVERSED as _TopAbs_REVERSED

        _pins, _bores = [], []
        for _si, _s in enumerate(solids):
            for _f in _s.Faces():
                _ad = _BRepAdaptor_Surface(_f.wrapped)
                if _ad.GetType() != _GeomAbs_Cylinder:
                    continue
                _cyl = _ad.Cylinder()
                _r = _cyl.Radius()
                _ax = _cyl.Axis()
                _loc = _ax.Location()
                _d = _ax.Direction()
                _span = abs(math.degrees(_ad.LastUParameter() - _ad.FirstUParameter()))
                _rec = (_si, _r, (_loc.X(), _loc.Y(), _loc.Z()), (_d.X(), _d.Y(), _d.Z()), _span)
                if _f.wrapped.Orientation() == _TopAbs_REVERSED:
                    _bores.append(_rec)
                else:
                    _pins.append(_rec)

        def _coax(_r1, _l1, _d1, _r2, _l2, _d2, _rtol=1.5):
            if abs(_r1 - _r2) > _rtol:
                return False
            if abs(_d1[0] * _d2[0] + _d1[1] * _d2[1] + _d1[2] * _d2[2]) < 0.995:
                return False
            _vx, _vy, _vz = _l1[0] - _l2[0], _l1[1] - _l2[1], _l1[2] - _l2[2]
            _pr = _vx * _d2[0] + _vy * _d2[1] + _vz * _d2[2]
            _px, _py, _pz = _vx - _pr * _d2[0], _vy - _pr * _d2[1], _vz - _pr * _d2[2]
            return math.sqrt(_px * _px + _py * _py + _pz * _pz) < 1.0

        _bgroups = []
        for _si, _r, _loc, _d, _span in _bores:
            _placed = False
            for _g in _bgroups:
                if _g[0] == _si and _coax(_r, _loc, _d, _g[1], _g[2], _g[3], _rtol=0.5):
                    _g[4].append(_span)
                    _placed = True
                    break
            if not _placed:
                _bgroups.append([_si, _r, _loc, _d, [_span]])

        _broken_bores = []
        for _si, _r, _loc, _d, _spans in _bgroups:
            _tot = sum(_spans)
            if _tot < 350.0 and any(
                _psi != _si and _coax(_r, _loc, _d, _pr, _ploc, _pd, _rtol=1.5)
                for _psi, _pr, _ploc, _pd, _ in _pins
            ):
                _broken_bores.append((_si, round(_r, 1), round(_tot, 1), tuple(round(v, 1) for v in _loc)))
        if _broken_bores:
            _bdesc = [
                f"{names[b[0]]}(R={b[1]}mm at {b[3]}, enclosed={b[2]}deg<350deg)"
                for b in _broken_bores[:6]
            ]
            issues.append({
                "sev": "err",
                "code": "BROKEN_MATING_BORE",
                "targets": sorted({names[b[0]] for b in _broken_bores[:8]}),
                "fix": (
                    f"Mating dowel/rod bore breaks out through an outer profile edge or cutout: {'; '.join(_bdesc)}; "
                    "reposition the bore or thicken the surrounding wall so every mating bore is 100% enclosed (360 deg) "
                    "with >=5 mm solid wall margin to all outer edges and internal cutouts."
                ),
            })
    except Exception:
        pass
    try:
        from OCP.BRep import BRep_Tool as _BRep_Tool
        from OCP.BRepAdaptor import BRepAdaptor_Surface as _BRepAdaptor_Surf2
        from OCP.GeomAbs import GeomAbs_Plane as _GeomAbs_Plane
        from OCP.TopAbs import TopAbs_REVERSED as _TopAbs_REV2, TopAbs_VERTEX as _TopAbs_VTX
        from OCP.TopExp import TopExp_Explorer as _TopExp_Exp
        from OCP.TopoDS import TopoDS as _TopoDS

        _all_verts = []
        _all_planes = []
        _solid_planes = []
        for _si, _s in enumerate(solids):
            _exp = _TopExp_Exp(_s.wrapped, _TopAbs_VTX)
            while _exp.More():
                _pt = _BRep_Tool.Pnt_s(_TopoDS.Vertex_s(_exp.Current()))
                _all_verts.append((_pt.X(), _pt.Y(), _pt.Z()))
                _exp.Next()
            _planes = []
            for _f in _s.Faces():
                _ad = _BRepAdaptor_Surf2(_f.wrapped)
                if _ad.GetType() != _GeomAbs_Plane:
                    continue
                _ax = _ad.Plane().Axis().Direction()
                _nx, _ny, _nz = _ax.X(), _ax.Y(), _ax.Z()
                if _f.wrapped.Orientation() == _TopAbs_REV2:
                    _nx, _ny, _nz = -_nx, -_ny, -_nz
                _fverts = []
                _fexp = _TopExp_Exp(_f.wrapped, _TopAbs_VTX)
                while _fexp.More():
                    _pt = _BRep_Tool.Pnt_s(_TopoDS.Vertex_s(_fexp.Current()))
                    _fverts.append((_pt.X(), _pt.Y(), _pt.Z()))
                    _fexp.Next()
                if len(_fverts) >= 3:
                    _planes.append(((_nx, _ny, _nz), _fverts))
            _all_planes.extend(_planes)
            _solid_planes.append((_si, _planes))

        _sloped_hits = []
        for _si, _planes in _solid_planes:
            if not _planes:
                continue
            _sfaces = []
            for (_nx, _ny, _nz), _fv in _planes:
                if not (0.25 <= _nz <= 0.965):
                    continue
                _hn = math.hypot(_nx, _ny)
                if _hn < 1e-6:
                    continue
                _ux, _uy = _nx / _hn, _ny / _hn
                _svals = [_vx * _ux + _vy * _uy for _vx, _vy, _ in _fv]
                _run = max(_svals) - min(_svals)
                if _run < 150.0:
                    continue
                _send = max(_svals)
                _zend = min(_vz for (_, _, _vz), _sv in zip(_fv, _svals) if _sv >= _send - 5.0)
                _sfaces.append(((_nx, _ny, _nz), _ux, _uy, _run, _send, _zend))
            for _nslope, _ux, _uy, _run, _send, _zend in _sfaces:
                if any(_ux * _oux + _uy * _ouy < -0.7 for _, _oux, _ouy, _, _, _ in _sfaces):
                    continue
                _max_lip_z = max((_vz for _vx, _vy, _vz in _all_verts if _vx * _ux + _vy * _uy >= _send - 25.0), default=_zend)
                _lip_h = _max_lip_z - _zend
                if _lip_h < 12.0:
                    _sloped_hits.append((_si, f"slope_run={_run:.1f}mm, front_lip={_lip_h:.1f}mm<12mm"))
                    break
                _best_ang = None
                for (_hnx, _hny, _hnz), _hfv in _all_planes:
                    if _hnx * _ux + _hny * _uy >= -0.1:
                        continue
                    _hs = [_vx * _ux + _vy * _uy for _vx, _vy, _ in _hfv]
                    _hz = [_vz for _, _, _vz in _hfv]
                    if max(_hs) < _send - 2.0 or max(_hz) < _zend + 10.0 or min(_hz) > _zend + 5.0:
                        continue
                    _dot = max(-1.0, min(1.0, _nslope[0] * _hnx + _nslope[1] * _hny + _nslope[2] * _hnz))
                    _ang = 180.0 - math.degrees(math.acos(_dot))
                    if _best_ang is None or _ang < _best_ang:
                        _best_ang = _ang
                if _best_ang is not None and _best_ang > 95.0:
                    _sloped_hits.append((_si, f"obtuse_lip_angle={_best_ang:.1f}deg>95deg"))
                    break
        if _sloped_hits:
            _sdesc = [f"{names[h[0]]}({h[1]})" for h in _sloped_hits[:4]]
            issues.append({
                "sev": "err",
                "code": "SLOPED_REST_NO_RETENTION_LIP",
                "targets": [names[h[0]] for h in _sloped_hits[:6]],
                "fix": (
                    f"Sloped resting surface has missing or obtuse-angle front retention lip at its downhill end: "
                    f"{'; '.join(_sdesc)}; make the inner catching wall rise >=25-35 mm at a PERPENDICULAR (90 deg) "
                    "or ACUTE/VERTICAL (<=90 deg) interior angle to the sloped plane (NEVER an obtuse >95 deg outward ramp)."
                ),
            })
    except Exception:
        pass
    try:
        from OCP.BRep import BRep_Tool as _BRep_Tool_Base
        from OCP.TopAbs import TopAbs_VERTEX as _TopAbs_VTX_Base
        from OCP.TopExp import TopExp_Explorer as _TopExp_Base
        from OCP.TopoDS import TopoDS as _TopoDS_Base

        if bb.zlen >= 400.0 and n_solids >= 3:
            _g_solids = [i for i in range(n_solids) if bbs[i].zmin <= z_floor_chk + 2.0]
            if len(_g_solids) >= 3:
                _g_xy = []
                for _gi in _g_solids:
                    _gexp = _TopExp_Base(solids[_gi].wrapped, _TopAbs_VTX_Base)
                    while _gexp.More():
                        _gp = _BRep_Tool_Base.Pnt_s(_TopoDS_Base.Vertex_s(_gexp.Current()))
                        if _gp.Z() <= z_floor_chk + 5.0:
                            _g_xy.append((_gp.X(), _gp.Y()))
                        _gexp.Next()
                _top_cut = bb.zmax - min(60.0, 0.15 * bb.zlen)
                _t_xy = []
                for _si in range(n_solids):
                    if bbs[_si].zmax < _top_cut:
                        continue
                    _texp = _TopExp_Base(solids[_si].wrapped, _TopAbs_VTX_Base)
                    while _texp.More():
                        _tp = _BRep_Tool_Base.Pnt_s(_TopoDS_Base.Vertex_s(_texp.Current()))
                        if _tp.Z() >= _top_cut:
                            _t_xy.append((_tp.X(), _tp.Y()))
                        _texp.Next()
                if len(_g_xy) >= 3 and len(_t_xy) >= 3:
                    _bx = max(p[0] for p in _g_xy) - min(p[0] for p in _g_xy)
                    _by = max(p[1] for p in _g_xy) - min(p[1] for p in _g_xy)
                    _cx = 0.5 * (max(p[0] for p in _t_xy) + min(p[0] for p in _t_xy))
                    _cy = 0.5 * (max(p[1] for p in _t_xy) + min(p[1] for p in _t_xy))
                    _r_base = max(math.hypot(p[0] - _cx, p[1] - _cy) for p in _g_xy)
                    _r_top = max(math.hypot(p[0] - _cx, p[1] - _cy) for p in _t_xy)
                    _slender = bb.zlen / max(1.0, min(_bx, _by))
                    if _slender >= 1.5 and _r_top > 50.0 and _r_base < 0.78 * _r_top:
                        issues.append({
                            "sev": "err",
                            "code": "NARROW_UNSTABLE_BASE",
                            "targets": [names[i] for i in _g_solids[:6]],
                            "fix": (
                                f"Tall freestanding multi-leg assembly (H={bb.zlen:.1f}mm, base_span={_bx:.1f}x{_by:.1f}mm, "
                                f"ground_radius={_r_base:.1f}mm vs top_radius={_r_top:.1f}mm, ratio={_r_base/_r_top:.2f}<0.78) "
                                "is tip-prone under off-center loading; splay the legs outward (~4-10 deg) from inset top "
                                "sockets so ground feet expand to >=82-95% of top-deck outer radius (within target overall bbox) "
                                "and trim leg bottoms flat at z=0."
                            ),
                        })
    except Exception:
        pass
if overlaps:
    worst = sorted(overlaps, key=lambda x: -x["overlap_ratio"])[:3]
    worst_desc = []
    for o in worst:
        ob = o.get("overlap_bbox")
        ob_str = f" overlap_bbox=[x:{ob[0]}..{ob[1]},y:{ob[2]}..{ob[3]},z:{ob[4]}..{ob[5]}]" if ob else ""
        worst_desc.append(
            f"{o['pair'][0]}{_fmt_bb(o['indices'][0])}<->{o['pair'][1]}{_fmt_bb(o['indices'][1])}"
            f"({o['overlap_ratio'] * 100:.1f}%){ob_str}"
        )
    issues.append({
        "sev": "err",
        "code": "RIGID_BODY_INTERFERENCE",
        "targets": [f"{o['pair'][0]}<->{o['pair'][1]}" for o in worst],
        "fix": (
            f"Rigid-body interpenetration (> {max_overlap * 100:.1f}%) on {len(overlaps)} pair(s): "
            f"{'; '.join(worst_desc)}; resolve in one shot via exact .cut() (trim cross-members against both mating posts and peer cross-members, 0 mm nominal clearance) instead of nudging coordinates."
        ),
    })

if expected_solids is not None and n_solids != int(expected_solids):
    by_vol = sorted(solid_summaries, key=lambda s: s["vol"])
    solid_list_str = "; ".join(
        f"{s['name']}{_fmt_bb(s['i'])}(vol={round(s['vol'], 1)})"
        for s in by_vol[:12]
    )
    if len(by_vol) > 12:
        solid_list_str += f"; ... (+{len(by_vol) - 12} more)"
    issues.append({
        "sev": "err",
        "code": "SOLID_COUNT_MISMATCH",
        "targets": [var_name],
        "fix": (
            f"Expected {expected_solids} solid(s), got {n_solids}. "
            f"Smallest solids: {solid_list_str}. Check for disjoint .union() sub-features or cuts bisecting a solid."
        ),
    })

if target_bbox is not None and len(target_bbox) == 3:
    act_xyz = [float(bb.xlen), float(bb.ylen), float(bb.zlen)]
    act_sorted = sorted(act_xyz)
    tgt_sorted = sorted([float(x) for x in target_bbox])
    deviations = []
    for a, t in zip(act_sorted, tgt_sorted):
        rel = abs(a - t) / t if t > 1e-9 else abs(a - t)
        if rel > bbox_tol:
            deviations.append(round(rel * 100.0, 1))
    if deviations:
        issues.append({
            "sev": "err",
            "code": "BBOX_DEVIATION",
            "targets": [var_name],
            "fix": (
                f"Sorted bbox {[r4(x) for x in act_sorted]} deviates >{round(bbox_tol * 100.0, 1):g}% "
                f"from target {[r4(x) for x in tgt_sorted]} (max_dev={max(deviations)}%); "
                f"actual_xyz={[r4(x) for x in act_xyz]} "
                f"bounds=[x:{round(float(bb.xmin),1)}..{round(float(bb.xmax),1)},"
                f"y:{round(float(bb.ymin),1)}..{round(float(bb.ymax),1)},"
                f"z:{round(float(bb.zmin),1)}..{round(float(bb.zmax),1)}]; rescale driving dimensions or use ruled=True on multi-section lofts to avoid spline overshoot."
            ),
        })

# STEP & STL export smoke test + STEP round-trip reimport + optional user exports
set_phase("export_smoke")
has_blocking_geom_err = any(item["sev"] == "err" for item in issues)
exported = {}
export_smoke = {"step_ok": False, "stl_ok": False}

if has_blocking_geom_err and not export_step and not full:
    export_smoke = {"skipped": True, "reason": "blocking_geometry_errors"}
else:
    with tempfile.TemporaryDirectory() as smoke_dir:
        step_target = export_step if export_step else str(Path(smoke_dir) / "smoke.step")
        stl_target = str(Path(smoke_dir) / "smoke.stl")
        try:
            if export_step:
                Path(export_step).parent.mkdir(parents=True, exist_ok=True)
            cq.exporters.export(compound, step_target, exportType="STEP")
            export_smoke["step_ok"] = Path(step_target).is_file() and Path(step_target).stat().st_size > 0
            if export_step:
                exported["step"] = export_step
        except Exception as exc:
            export_smoke["step_error"] = f"{type(exc).__name__}: {exc}"

        run_reimport = export_smoke["step_ok"] and (full or bool(export_step) or total_faces <= 500)
        if run_reimport:
            try:
                reimported = cq.importers.importStep(step_target)
                re_comp, re_named = extract_named_solids(reimported)
                re_solids = len(re_named)
                export_smoke["step_reimport_solids"] = re_solids
                if re_comp is not None and re_solids > 0:
                    re_bb = re_comp.BoundingBox()
                    drift = max(
                        abs(float(re_bb.xlen) - float(bb.xlen)),
                        abs(float(re_bb.ylen) - float(bb.ylen)),
                        abs(float(re_bb.zlen) - float(bb.zlen)),
                    )
                    export_smoke["step_bbox_drift_mm"] = r4(drift)
                    export_smoke["step_reimport_ok"] = True
                else:
                    export_smoke["step_bbox_drift_mm"] = None
                    export_smoke["step_reimport_ok"] = False
                    export_smoke["step_reimport_error"] = "Reimported STEP produced 0 solids"
            except Exception as exc:
                export_smoke["step_reimport_ok"] = False
                export_smoke["step_reimport_solids"] = 0
                export_smoke["step_bbox_drift_mm"] = None
                export_smoke["step_reimport_error"] = f"{type(exc).__name__}: {exc}"
        elif export_smoke["step_ok"]:
            export_smoke["step_reimport_skipped"] = f"high_face_count({total_faces})"
            export_smoke["step_reimport_ok"] = True

        if full:
            try:
                cq.exporters.export(compound, stl_target, exportType="STL", tolerance=0.5, angularTolerance=0.5)
                export_smoke["stl_ok"] = Path(stl_target).is_file() and Path(stl_target).stat().st_size > 0
            except Exception as exc:
                export_smoke["stl_error"] = f"{type(exc).__name__}: {exc}"
        else:
            export_smoke["stl_skipped"] = True

    if not export_smoke["step_ok"]:
        issues.append({
            "sev": "err",
            "code": "EXPORT_STEP_FAILED",
            "targets": [var_name],
            "fix": f"STEP export smoke test failed: {export_smoke.get('step_error', 'empty file')}.",
        })
    elif not export_smoke.get("step_reimport_skipped"):
        if not export_smoke.get("step_reimport_ok"):
            issues.append({
                "sev": "err",
                "code": "STEP_REIMPORT_FAILED",
                "targets": [var_name],
                "fix": f"STEP round-trip reimport failed: {export_smoke.get('step_reimport_error', 'unknown error')}.",
            })
        else:
            re_solids = export_smoke.get("step_reimport_solids")
            if re_solids != n_solids:
                issues.append({
                    "sev": "err",
                    "code": "STEP_REIMPORT_SOLID_MISMATCH",
                    "targets": [var_name],
                    "fix": (
                        f"STEP round-trip solid count mismatch: exported {n_solids} solid(s), "
                        f"reimported {re_solids}."
                    ),
                })
            re_drift = export_smoke.get("step_bbox_drift_mm")
            if re_drift is not None and re_drift > 0.5:
                issues.append({
                    "sev": "err",
                    "code": "STEP_REIMPORT_BBOX_DRIFT",
                    "targets": [var_name],
                    "fix": (
                        f"STEP round-trip bbox drift {re_drift} mm (> 0.5 mm); "
                        "check geometry validity or degenerate shapes."
                    ),
                })
    if full and not export_smoke.get("stl_ok"):
        issues.append({
            "sev": "err",
            "code": "EXPORT_STL_FAILED",
            "targets": [var_name],
            "fix": f"STL export smoke test failed: {export_smoke.get('stl_error', 'empty file')}.",
        })

if unpaired_mating_hole_details:
    samples = []
    for item in unpaired_mating_hole_details[:4]:
        samples.append(
            f"{item['solid']} hole r={item['r_mm']} at {item['center_mm']} axis {item['axis']} faces {item['facing']}"
        )
    issues.append({
        "sev": "err",
        "code": "MISALIGNED_MATING_HOLES",
        "targets": sorted({item["solid"] for item in unpaired_mating_hole_details[:6]}),
        "fix": (
            f"{len(unpaired_mating_hole_details)} mating hole(s) open onto an adjacent solid with no coaxial "
            f"hole or pin (e.g., {'; '.join(samples)}). Define each joint once as a shared (point, axis) list "
            "and cut both mating solids from the same coordinates, and verify rail/member alignment."
        ),
    })

set_phase("render")
if render_svg:
    try:
        Path(render_svg).parent.mkdir(parents=True, exist_ok=True)
        cq.exporters.export(compound, render_svg, exportType="SVG")
        exported["svg"] = render_svg
    except Exception as exc:
        issues.append({
            "sev": "warn",
            "code": "RENDER_SVG_FAILED",
            "targets": [render_svg],
            "fix": f"SVG export failed: {type(exc).__name__}: {exc}.",
        })

if render_views:
    views_dir = Path(render_views)
    views_dir.mkdir(parents=True, exist_ok=True)
    view_specs = [
        ("front", (0, -1, 0)),
        ("top", (0, 0, 1)),
        ("right", (1, 0, 0)),
        ("iso", (1, -1, 1)),
    ]
    exported_views = {}
    for vname, proj_dir in view_specs:
        vpath = str(views_dir / f"{vname}.svg")
        try:
            cq.exporters.export(
                compound,
                vpath,
                exportType="SVG",
                opt={"projectionDir": proj_dir, "showAxes": False},
            )
            exported_views[vname] = vpath
        except Exception as exc:
            issues.append({
                "sev": "warn",
                "code": "RENDER_VIEW_FAILED",
                "targets": [vname],
                "fix": f"Failed to render {vname}.svg: {type(exc).__name__}: {exc}.",
            })
    exported["views"] = exported_views

    rsvg_bin = shutil.which("rsvg-convert")
    magick_bin = shutil.which("magick")
    convert_bin = shutil.which("convert")
    cairosvg_mod = None
    if not (rsvg_bin or magick_bin or convert_bin):
        try:
            import cairosvg as _cairosvg

            cairosvg_mod = _cairosvg
        except Exception:
            cairosvg_mod = None

    def _svg_to_png(svg_file, png_file):
        if rsvg_bin:
            try:
                proc = subprocess.run(
                    [rsvg_bin, "-b", "white", "-w", "480", str(svg_file), "-o", str(png_file)],
                    capture_output=True,
                    timeout=30,
                    check=False,
                )
                if proc.returncode == 0 and Path(png_file).is_file() and Path(png_file).stat().st_size > 0:
                    return True
            except Exception:
                pass
        if magick_bin:
            try:
                proc = subprocess.run(
                    [
                        magick_bin,
                        "-density",
                        "96",
                        "-background",
                        "white",
                        str(svg_file),
                        "-resize",
                        "480x480>",
                        "-flatten",
                        str(png_file),
                    ],
                    capture_output=True,
                    timeout=30,
                    check=False,
                )
                if proc.returncode == 0 and Path(png_file).is_file() and Path(png_file).stat().st_size > 0:
                    return True
            except Exception:
                pass
        if convert_bin:
            try:
                proc = subprocess.run(
                    [
                        convert_bin,
                        "-density",
                        "96",
                        "-background",
                        "white",
                        str(svg_file),
                        "-resize",
                        "480x480>",
                        "-flatten",
                        str(png_file),
                    ],
                    capture_output=True,
                    timeout=30,
                    check=False,
                )
                if proc.returncode == 0 and Path(png_file).is_file() and Path(png_file).stat().st_size > 0:
                    return True
            except Exception:
                pass
        mod = cairosvg_mod
        if mod is None:
            try:
                import cairosvg as _cairosvg_fb

                mod = _cairosvg_fb
            except Exception:
                mod = None
        if mod is not None:
            try:
                mod.svg2png(url=str(svg_file), write_to=str(png_file), background_color="white", output_width=480)
                if Path(png_file).is_file() and Path(png_file).stat().st_size > 0:
                    return True
            except Exception:
                pass
        return False

    exported_views_png = {}
    if exported_views:
        def _transcode_view(item):
            vname, svg_path = item
            png_path = str(views_dir / f"{vname}.png")
            return vname, png_path, _svg_to_png(svg_path, png_path)

        with ThreadPoolExecutor(max_workers=4) as pool:
            for vname, png_path, ok in pool.map(_transcode_view, exported_views.items()):
                if ok:
                    exported_views_png[vname] = png_path
    if exported_views_png:
        exported["views_png"] = exported_views_png

    overview_order = [("ISO", "iso"), ("FRONT", "front"), ("RIGHT", "right"), ("TOP", "top")]
    if all(k in exported_views_png for _, k in overview_order):
        overview_path = views_dir / "overview.png"
        composed = False

        if not composed:
            try:
                from PIL import Image, ImageDraw, ImageFont

                max_img_w = 468
                max_img_h = 266
                resample_lanczos = getattr(getattr(Image, "Resampling", Image), "LANCZOS", Image.LANCZOS)
                imgs = {}
                for _, key in overview_order:
                    im = Image.open(exported_views_png[key])
                    if im.mode in ("RGBA", "LA"):
                        bg = Image.new("RGB", im.size, (255, 255, 255))
                        bg.paste(im, mask=im.split()[-1])
                        im = bg
                    else:
                        im = im.convert("RGB")
                    if im.width > max_img_w or im.height > max_img_h:
                        im.thumbnail((max_img_w, max_img_h), resample_lanczos)
                    imgs[key] = im

                cell_w = min(max_img_w, max(im.width for im in imgs.values()))
                cell_h = min(max_img_h, max(im.height for im in imgs.values()))
                label_h = 22
                pad = 6
                tile_w = cell_w + 2 * pad
                tile_h = cell_h + label_h + 2 * pad
                canvas = Image.new("RGB", (tile_w * 2 + 2, tile_h * 2 + 2), (255, 255, 255))
                draw = ImageDraw.Draw(canvas)
                try:
                    font = ImageFont.load_default(size=15)
                except TypeError:
                    font = ImageFont.load_default()

                draw.line([(tile_w, 0), (tile_w, tile_h * 2 + 2)], fill=(210, 210, 210), width=2)
                draw.line([(0, tile_h), (tile_w * 2 + 2, tile_h)], fill=(210, 210, 210), width=2)

                for idx_q, (label, key) in enumerate(overview_order):
                    row, col = divmod(idx_q, 2)
                    ox = col * (tile_w + 2)
                    oy = row * (tile_h + 2)
                    draw.text((ox + pad, oy + 4), label, fill=(30, 30, 30), font=font)
                    im = imgs[key]
                    px = ox + pad + (cell_w - im.width) // 2
                    py = oy + label_h + pad + (cell_h - im.height) // 2
                    canvas.paste(im, (px, py))

                adaptive_palette = getattr(getattr(Image, "Palette", Image), "ADAPTIVE", Image.ADAPTIVE)
                quantized = canvas.convert("P", palette=adaptive_palette, colors=32)
                quantized.save(str(overview_path), format="PNG", optimize=True)
                composed = overview_path.is_file() and overview_path.stat().st_size > 0
            except Exception:
                composed = False

        if not composed:
            try:
                import matplotlib

                matplotlib.use("Agg")
                import matplotlib.image as mpimg
                import matplotlib.pyplot as plt

                fig, axes = plt.subplots(2, 2, figsize=(10, 10), facecolor="white")
                for ax, (label, key) in zip(axes.flat, overview_order):
                    ax.imshow(mpimg.imread(exported_views_png[key]))
                    ax.set_title(label, fontsize=14, fontweight="bold")
                    ax.axis("off")
                fig.tight_layout()
                fig.savefig(str(overview_path), dpi=150, facecolor="white")
                plt.close(fig)
                composed = overview_path.is_file() and overview_path.stat().st_size > 0
            except Exception:
                composed = False

        if not composed:
            montage_bin = shutil.which("montage")
            if montage_bin:
                try:
                    cmd = [
                        montage_bin,
                        "-background", "white",
                        "-fill", "black",
                        "-pointsize", "20",
                        "-tile", "2x2",
                        "-geometry", "+8+8",
                    ]
                    for label, key in overview_order:
                        cmd.extend(["-label", label, exported_views_png[key]])
                    cmd.append(str(overview_path))
                    proc = subprocess.run(cmd, capture_output=True, timeout=30, check=False)
                    composed = proc.returncode == 0 and overview_path.is_file() and overview_path.stat().st_size > 0
                except Exception:
                    composed = False

        if composed:
            exported["overview_png"] = str(overview_path)

for s in solid_summaries:
    s.pop("_bb", None)

occt_out = {
    "valid": occt_valid and not invalid_solids,
    "watertight": total_open_edges == 0 and not unclosed_solids,
    "manifold": total_non_manifold_edges == 0,
    "open_edges": total_open_edges,
    "non_manifold_edges": total_non_manifold_edges,
}
for key, vals in (
    ("invalid_solids", invalid_solids),
    ("inverted_solids", inverted_solids),
    ("unclosed_solids", unclosed_solids),
    ("sliver_solids", sliver_solids),
):
    if full or vals:
        occt_out[key] = vals if full else vals[:10]

if full:
    solids_preview = solid_summaries
elif flagged_indices:
    solids_preview = [s for s in solid_summaries if s["i"] in flagged_indices]
else:
    solids_preview = solid_summaries[:5]

out = {
    "kernel_available": True,
    "exec_ok": True,
    "export_var": var_name,
    "result_type": type(raw).__name__,
    "solid_count": n_solids,
    "bbox_mm": [r4(bb.xlen), r4(bb.ylen), r4(bb.zlen)],
    "obb_mm": obb_mm,
    "total_volume": r4(total_vol),
    "com_mm": com,
    "occt": occt_out,
}

if mode != "single" or full:
    assy_out = {
        "connected_components": len(components),
        "contact_pairs": contact_pairs,
        "flush_contacts": flush_contacts,
        "clearance_pairs": clearance_pairs,
        "pair_check_capped": pair_check_capped,
    }
    for key, vals in (
        ("overlaps", overlaps),
        ("clearances", clearances),
        ("near_gaps", near_gaps),
    ):
        if full or vals:
            assy_out[key] = vals if full else vals[:10]
    if stability is not None or full:
        assy_out["stability"] = stability
    if coaxial_holes is not None:
        assy_out["coaxial_holes"] = coaxial_holes
    elif full:
        assy_out["coaxial_holes"] = None
    out["assembly"] = assy_out

out["surfaces"] = dict(surfaces)
out["cylinder_radius_histogram"] = cylinder_radius_histogram
out["export_smoke_test"] = export_smoke
out["solids_preview"] = solids_preview
if exported or full:
    out["exported"] = exported
out["_issues"] = issues

write_out(out)
"""


def _static_issues_to_fixes(static: dict[str, Any], target: str) -> list[dict[str, Any]]:
    fixes: list[dict[str, Any]] = []
    for item in static.get("issues", []):
        fixes.append(
            {
                "sev": item.get("sev", "err"),
                "code": item.get("code", "STATIC_ISSUE"),
                "targets": [target],
                "fix": item.get("fix", ""),
            }
        )
    return fixes


def _dedupe_fixes(fixes: list[dict[str, Any]]) -> list[dict[str, Any]]:
    seen: set[tuple[str, str, tuple[str, ...], str]] = set()
    out: list[dict[str, Any]] = []
    for item in fixes:
        targets = tuple(str(t) for t in item.get("targets", []))
        key = (str(item.get("sev", "")), str(item.get("code", "")), targets, str(item.get("fix", "")))
        if key not in seen:
            seen.add(key)
            out.append(
                {
                    "sev": item.get("sev", "err"),
                    "code": item.get("code", "ISSUE"),
                    "targets": list(targets),
                    "fix": item.get("fix", ""),
                }
            )
    return out


def probe_cadquery(
    script_path: str | Path,
    *,
    mode: str = "assembly",
    export_step: str | None = None,
    render_svg: str | None = None,
    render_views: str | None = None,
    expected_solids: int | None = None,
    target_bbox: list[float] | None = None,
    bbox_tol: float | None = None,
    max_overlap: float = 0.01,
    no_stability: bool = False,
    full: bool = False,
    python_bin: str | None = None,
    timeout: int = 45,
) -> dict[str, Any]:
    """Run static AST audit + dynamic CadQuery/OCCT probe on a script."""
    path = Path(script_path)
    eff_bbox_tol = (0.05 if mode == "single" else 0.15) if bbox_tol is None else float(bbox_tol)
    result: dict[str, Any] = {
        "script": str(path),
        "mode": mode,
        "static": None,
        "dynamic": None,
    }

    try:
        code = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        result["pass_preflight"] = False
        result["actionable_fixes"] = [
            {
                "sev": "err",
                "code": "SCRIPT_NOT_FOUND",
                "targets": [str(path)],
                "fix": f"CadQuery script not found: {path}",
            }
        ]
        return result
    except OSError as exc:
        result["pass_preflight"] = False
        result["actionable_fixes"] = [
            {
                "sev": "err",
                "code": "SCRIPT_READ_ERROR",
                "targets": [str(path)],
                "fix": f"Failed to read script: {type(exc).__name__}: {exc}",
            }
        ]
        return result

    static = check_cadquery_static(code, mode=mode)
    static_fixes = _static_issues_to_fixes(static, str(path))
    result["static"] = static if full else {"ok": static["ok"], "metrics": static["metrics"]}

    if not static["ok"]:
        result["pass_preflight"] = False
        result["actionable_fixes"] = _dedupe_fixes(static_fixes)
        return result

    py_bin = python_bin or sys.executable
    runner: Path | None = None
    cfg_path: Path | None = None
    out_json: Path | None = None
    phase_file: Path | None = None

    try:
        with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False, encoding="utf-8") as tmp_py:
            tmp_py.write(_DYNAMIC_PROBE_SCRIPT)
            runner = Path(tmp_py.name)

        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as tmp_out:
            out_json = Path(tmp_out.name)

        with tempfile.NamedTemporaryFile("w", suffix=".phase", delete=False, encoding="utf-8") as tmp_phase:
            phase_file = Path(tmp_phase.name)

        cfg_payload = {
            "script_path": str(path),
            "mode": mode,
            "export_step": export_step or "",
            "render_svg": render_svg or "",
            "render_views": render_views or "",
            "expected_solids": expected_solids,
            "target_bbox": target_bbox,
            "bbox_tol": eff_bbox_tol,
            "max_overlap": max_overlap,
            "no_stability": bool(no_stability),
            "full": bool(full),
            "out_json": str(out_json),
            "phase_file": str(phase_file),
        }
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as tmp_cfg:
            tmp_cfg.write(json.dumps(cfg_payload))
            cfg_path = Path(tmp_cfg.name)

        try:
            completed = subprocess.run(
                [py_bin, str(runner), str(cfg_path)],
                capture_output=True,
                text=True,
                timeout=timeout,
                check=False,
            )
        except FileNotFoundError:
            result["dynamic"] = {"kernel_available": False, "error": f"Python executable not found: {py_bin}"}
            result["pass_preflight"] = False
            result["actionable_fixes"] = _dedupe_fixes(
                static_fixes
                + [
                    {
                        "sev": "err",
                        "code": "PYTHON_NOT_FOUND",
                        "targets": [py_bin],
                        "fix": f"Python executable not found: {py_bin}",
                    }
                ]
            )
            return result
        except subprocess.TimeoutExpired:
            last_phase = ""
            if phase_file is not None and phase_file.is_file():
                try:
                    last_phase = phase_file.read_text(encoding="utf-8").strip()
                except OSError:
                    last_phase = ""
            phase_note = f" during `{last_phase}` phase" if last_phase else ""
            if last_phase in ("assembly_pairs", "export_smoke", "occt_check", "render"):
                timeout_hint = (
                    f"Probe timed out after {timeout}s{phase_note} (script geometry built, but OCCT analysis/export was too slow); "
                    "reduce spline/polyline segment counts or simplify complex boolean face counts."
                )
            else:
                timeout_hint = (
                    f"CadQuery script execution timed out after {timeout}s{phase_note}; "
                    "simplify heavy booleans, reduce spline/loft discretization, or use open-shell "
                    "BRepOffsetAPI_ThruSections(False, True) + planar caps + BRepBuilderAPI_Sewing for dense hollow lofts."
                )
            result["dynamic"] = {
                "kernel_available": True,
                "exec_ok": False,
                "error": f"Timed out after {timeout}s{phase_note}",
            }
            result["pass_preflight"] = False
            result["actionable_fixes"] = _dedupe_fixes(
                static_fixes
                + [
                    {
                        "sev": "err",
                        "code": "EXEC_TIMEOUT",
                        "targets": [str(path)],
                        "fix": timeout_hint,
                    }
                ]
            )
            return result

        raw_out = out_json.read_text(encoding="utf-8").strip() if out_json.is_file() else ""
        if completed.returncode != 0 or not raw_out:
            err_detail = (completed.stderr or completed.stdout).strip()[:800] or f"Exit code {completed.returncode}"
            result["dynamic"] = {"kernel_available": False, "error": err_detail}
            result["pass_preflight"] = False
            result["actionable_fixes"] = _dedupe_fixes(
                static_fixes
                + [
                    {
                        "sev": "err",
                        "code": "KERNEL_EXEC_FAILED",
                        "targets": [str(path)],
                        "fix": f"CadQuery kernel execution failed: {err_detail[:200]}",
                    }
                ]
            )
            return result

        try:
            dyn = json.loads(raw_out)
        except json.JSONDecodeError as exc:
            result["dynamic"] = {
                "kernel_available": False,
                "error": f"JSONDecodeError: {exc}",
            }
            result["pass_preflight"] = False
            result["actionable_fixes"] = _dedupe_fixes(
                static_fixes
                + [
                    {
                        "sev": "err",
                        "code": "PROBE_PARSE_ERROR",
                        "targets": [str(path)],
                        "fix": f"Failed to parse probe JSON output: {exc}",
                    }
                ]
            )
            return result
    finally:
        for tmp_file in (runner, cfg_path, out_json, phase_file):
            if tmp_file is not None:
                tmp_file.unlink(missing_ok=True)

    dyn_issues = dyn.pop("_issues", []) if isinstance(dyn, dict) else []
    dyn.pop("actionable_fixes", None)
    dyn.pop("pass_preflight", None)
    result["dynamic"] = dyn

    if not dyn.get("kernel_available"):
        all_fixes = _dedupe_fixes(
            static_fixes
            + [
                {
                    "sev": "warn",
                    "code": "KERNEL_UNAVAILABLE",
                    "targets": [py_bin],
                    "fix": (
                        "Static checks passed, but `cadquery` is not installed in the selected Python environment. "
                        "Pass `--python <cadquery_python>` to run full 3D OCCT + assembly interference checks."
                    ),
                }
            ]
        )
        result["actionable_fixes"] = all_fixes
        has_err = any(item["sev"] == "err" for item in all_fixes)
        result["pass_preflight"] = False if has_err else None
        return result

    if not dyn.get("exec_ok"):
        err_msg = str(dyn.get("error", "Unknown execution error"))
        all_fixes = _dedupe_fixes(
            static_fixes
            + [
                {
                    "sev": "err",
                    "code": "SCRIPT_EXEC_ERROR",
                    "targets": [str(path)],
                    "fix": f"CadQuery script failed during execution: {err_msg}",
                }
            ]
        )
        result["actionable_fixes"] = all_fixes
        result["pass_preflight"] = False
        return result

    all_fixes = _dedupe_fixes(static_fixes + dyn_issues)
    result["actionable_fixes"] = all_fixes
    result["pass_preflight"] = not any(item["sev"] == "err" for item in all_fixes)

    if not full:
        occt = dyn.get("occt") or {}
        export_smoke = dyn.get("export_smoke_test") or {}
        min_dyn: dict[str, Any] = {
            "exec_ok": True,
            "solid_count": dyn.get("solid_count"),
            "bbox_mm": dyn.get("bbox_mm"),
            "valid": bool(occt.get("valid", True)),
            "watertight": bool(occt.get("watertight", True)),
            "manifold": bool(occt.get("manifold", True)),
            "step_reimport_ok": bool(
                True if export_smoke.get("skipped") else export_smoke.get("step_reimport_ok", True)
            ),
        }
        if mode == "assembly":
            assy = dyn.get("assembly") or {}
            min_dyn["connected_components"] = assy.get("connected_components")
            min_dyn["overlaps"] = len(assy.get("overlaps") or [])
            if assy.get("coaxial_holes") is not None:
                min_dyn["coaxial_holes"] = assy["coaxial_holes"]
        exp = dyn.get("exported") or {}
        if exp:
            min_exp: dict[str, Any] = {}
            for key in ("overview_png", "step", "svg"):
                if key in exp:
                    min_exp[key] = exp[key]
            if "overview_png" not in exp:
                for key in ("views_png", "views"):
                    if key in exp:
                        min_exp[key] = exp[key]
            if min_exp:
                min_dyn["exported"] = min_exp
        return {
            "script": str(path),
            "mode": mode,
            "pass_preflight": bool(result["pass_preflight"]),
            "static": {"ok": bool(static.get("ok", True))},
            "dynamic": min_dyn,
            "actionable_fixes": all_fixes,
        }

    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Self-contained CadQuery static + dynamic geometric probe.")
    parser.add_argument("script", help="Path to CadQuery .py script.")
    parser.add_argument("--mode", choices=("assembly", "single"), default="assembly")
    parser.add_argument("--export-step", default=None, help="Optional STEP output path.")
    parser.add_argument("--render-svg", default=None, help="Optional SVG output path.")
    parser.add_argument("--render-views", default=None, help="Optional directory for front/top/right/iso SVGs.")
    parser.add_argument("--expected-solids", type=int, default=None, help="Expected number of solids.")
    parser.add_argument("--target-bbox", nargs=3, type=float, default=None, help="Target bbox dims (X Y Z in mm).")
    parser.add_argument(
        "--bbox-tol",
        type=float,
        default=None,
        help="Relative bbox tolerance (default: 0.05 for single, 0.15 for assembly).",
    )
    parser.add_argument("--max-overlap", type=float, default=0.01, help="Max allowed overlap ratio (default: 0.01).")
    parser.add_argument(
        "--no-stability",
        action="store_true",
        help="Skip ground-contact convex hull stability check (for wall/door-mounted or hanging parts).",
    )
    parser.add_argument("--full", action="store_true", help="Emit full verbose report without token compaction.")
    parser.add_argument("--python", dest="python_bin", default=None, help="Optional Python executable with cadquery.")
    parser.add_argument("--timeout", type=int, default=45, help="Subprocess timeout in seconds.")
    parser.add_argument("--compact", action="store_true", help="Emit minified JSON.")
    args = parser.parse_args(argv)

    res = probe_cadquery(
        args.script,
        mode=args.mode,
        export_step=args.export_step,
        render_svg=args.render_svg,
        render_views=args.render_views,
        expected_solids=args.expected_solids,
        target_bbox=args.target_bbox,
        bbox_tol=args.bbox_tol,
        max_overlap=args.max_overlap,
        no_stability=args.no_stability,
        full=args.full,
        python_bin=args.python_bin,
        timeout=args.timeout,
    )
    if args.compact:
        print(json.dumps(res, ensure_ascii=False, separators=(",", ":")))
    else:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    pf = res.get("pass_preflight")
    if pf is True:
        return 0
    if pf is None:
        return 2
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
