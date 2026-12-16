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
bbox_tol = float(cfg.get("bbox_tol", 0.058 if mode == "single" else 0.15))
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


def hull_area_2d(hull):
    if len(hull) < 3:
        return 0.0
    return 0.5 * abs(sum(hull[i][0] * hull[(i + 1) % len(hull)][1] - hull[(i + 1) % len(hull)][0] * hull[i][1] for i in range(len(hull))))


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


def point_in_convex_hull_mm(pt, hull, tol_mm=1.0):
    if not hull:
        return True
    x, y = pt
    if len(hull) <= 2:
        return point_in_convex_hull(pt, hull, eps=max(1e-6, tol_mm))
    n = len(hull)
    for idx in range(n):
        ax, ay = hull[idx]
        bx, by = hull[(idx + 1) % n]
        elen = math.hypot(bx - ax, by - ay)
        if (bx - ax) * (y - ay) - (by - ay) * (x - ax) < -tol_mm * max(elen, 1e-6):
            return False
    return True


def sample_solid_xy_points(solid_obj, z_low=None, z_high=None, samples_per_edge=20):
    pts = []
    for v in solid_obj.Vertices():
        vz = float(v.Z)
        if (z_low is None or vz >= z_low) and (z_high is None or vz <= z_high):
            pts.append((float(v.X), float(v.Y)))
    try:
        from OCP.BRepAdaptor import BRepAdaptor_Curve as _BAC

        for e in solid_obj.Edges():
            ebb = e.BoundingBox()
            if z_low is not None and ebb.zmax < z_low:
                continue
            if z_high is not None and ebb.zmin > z_high:
                continue
            cur = _BAC(e.wrapped)
            u0, u1 = float(cur.FirstParameter()), float(cur.LastParameter())
            if not (math.isfinite(u0) and math.isfinite(u1)):
                continue
            n_samp = samples_per_edge
            if z_low is not None and z_high is not None and z_high > z_low:
                n_samp = max(samples_per_edge, min(200, int(math.ceil((ebb.zmax - ebb.zmin) / max(3.0, 0.35 * (z_high - z_low))))))
            for k in range(n_samp + 1):
                p = cur.Value(u0 + (u1 - u0) * k / n_samp)
                pz = float(p.Z())
                if (z_low is None or pz >= z_low) and (z_high is None or pz <= z_high):
                    pts.append((float(p.X()), float(p.Y())))
    except Exception:
        pass
    return pts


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
_saved_argv = sys.argv[:]
try:
    try:
        sys.argv = [str(code_path)]
        exec(compile(code, str(code_path), "exec"), ns, ns)
    except SystemExit as _se:
        if _se.code not in (0, None) or "result" not in ns:
            raise RuntimeError(f"SystemExit({_se.code})") from _se
    finally:
        sys.argv = _saved_argv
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
        c = cq.Shape.centerOfMass(s)
        weighted_com[0] += float(c.x) * pos_vol
        weighted_com[1] += float(c.y) * pos_vol
        weighted_com[2] += float(c.z) * pos_vol
    except Exception:
        try:
            c = s.Center()
            weighted_com[0] += float(c.x) * pos_vol
            weighted_com[1] += float(c.y) * pos_vol
            weighted_com[2] += float(c.z) * pos_vol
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
        if sbb.zmin > z_floor + 0.5:
            continue
        bottom_pts.extend(sample_solid_xy_points(s, z_low=None, z_high=z_floor + 2.5, samples_per_edge=16))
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
    stable_com = (_hull_area > 1.0) and point_in_convex_hull_mm((com[0], com[1]), hull, tol_mm=1.0)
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
    # Hanging/over-edge racks either live below Z=0 or consist of 1 wide mounting rail with cantilevered hooks
    _elev_children = (
        sum(1 for _k in range(n_solids) if names[_k] != ground_solids[0]["name"] and bbs[_k].zlen < 0.45 * bb.zlen)
        if len(ground_solids) == 1
        else 0
    )
    _is_hanging_below_zero = (bb.zmax <= 5.0 and bb.zmin < -50.0) or (
        len(ground_solids) == 1 and n_solids >= 6 and _elev_children >= n_solids - 1 and max(bb.xlen, bb.ylen) >= 400.0
    )
    if not stable_com and not _is_hanging_below_zero:
        issues.append({
            "sev": "err",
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
        if best_gap <= 0.05:
            clearance_hint = (
                f" (1D knife-edge/corner-only touch with {names[best_j]}{_fmt_bb(best_j)} — 0D/1D edge contact is NOT a structural joint; "
                "align X or Y coplanar with the mating post/rail or overlap >=2-10 mm across >=2 axes for real 2D face-to-face contact)"
            )
        elif 0.25 < best_gap <= 1.0:
            clearance_hint = " (small clearance >0.25mm; tighten fit to <=0.20mm)"
        else:
            clearance_hint = ""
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
# Single-part open-top hollow shell check (catches ThruSections(isSolid=True) sealing hollow vessels into solid plugs)
if mode == "single" and n_solids == 1:
    _has_hollow_intent = (
        ("BRepOffsetAPI_ThruSections" in code and "BRepBuilderAPI_Sewing" in code)
        or ("wall_thickness" in code and ("inner_" in code or "inner_wires" in code or "inner_skin" in code))
    )
    if _has_hollow_intent:
        _bvol = max(1.0, float(bb.xlen) * float(bb.ylen) * float(bb.zlen))
        _vfill = abs(raw_vols[0]) / _bvol
        _has_annular_rim = any(
            len(_f.Wires()) >= 2
            and (_f.BoundingBox().zmin >= bb.zmax - 2.0 or _f.BoundingBox().zmax <= bb.zmin + 2.0)
            for _f in solids[0].Faces()
        )
        if _vfill > 0.36 and not _has_annular_rim:
            issues.append({
                "sev": "err",
                "code": "SEALED_HOLLOW_SHELL_LOFT",
                "targets": [names[0]],
                "fix": (
                    f"Hollow shell {names[0]} resolved to a solid plug (volume fill={_vfill:.0%} of bbox, zero open annular rim); "
                    "pass isSolid=False to BRepOffsetAPI_ThruSections(False, True) so outer and inner lofts stay open tubular skins, "
                    "then sew (outer_skin, inner_skin, outer_bottom_face, inner_floor_face, 2-wire annular_top_rim_face) into one closed hollow solid."
                ),
            })

# Material efficiency check for thick sloped/triangular wedge & side-frame brackets (applies to single & assembly)
for _bi_idx in range(n_solids):
    _bs = solid_summaries[_bi_idx]["_bb"]
    _d_min, _d_mid, _d_max = sorted((float(_bs.xlen), float(_bs.ylen), float(_bs.zlen)))
    if not (20.0 <= _d_min <= 120.0 and _d_mid >= 48.0 and _d_max >= 115.0):
        continue
    try:
        from OCP.BRepAdaptor import BRepAdaptor_Surface as _BAS_Brk
        from OCP.GeomAbs import GeomAbs_Plane as _GAP_Brk
        from OCP.TopAbs import TopAbs_REVERSED as _TAR_Brk

        _has_ramp = False
        _best_lat_face = None
        _best_lat_outer = 0.0
        _thin_axis = 0 if float(_bs.xlen) <= _d_min + 0.5 else (1 if float(_bs.ylen) <= _d_min + 0.5 else 2)
        if _thin_axis == 2:
            continue
        for _f in solids[_bi_idx].Faces():
            _ad = _BAS_Brk(_f.wrapped)
            if _ad.GetType() != _GAP_Brk:
                continue
            _axd = _ad.Plane().Axis().Direction()
            _nx, _ny, _nz = float(_axd.X()), float(_axd.Y()), float(_axd.Z())
            if _f.wrapped.Orientation() == _TAR_Brk:
                _nx, _ny, _nz = -_nx, -_ny, -_nz
            if 0.32 <= _nz <= 0.990:
                _hn = math.hypot(_nx, _ny)
                if _hn > 1e-6:
                    _ux, _uy = _nx / _hn, _ny / _hn
                    _sv = [float(_v.X) * _ux + float(_v.Y) * _uy for _v in _f.Vertices()]
                    if _sv and (max(_sv) - min(_sv)) >= 25.0:
                        _has_ramp = True
            _n_thin = abs(_nx) if _thin_axis == 0 else (abs(_ny) if _thin_axis == 1 else abs(_nz))
            if _n_thin > 0.92:
                _oa = float(cq.Face.makeFromWires(_f.outerWire()).Area()) if len(_f.Wires()) >= 2 else float(_f.Area())
                if _oa > _best_lat_outer:
                    _best_lat_outer = _oa
                    _best_lat_face = _f
        if (_has_ramp or (_d_mid >= 180.0 and _d_max >= 300.0)) and _best_lat_face is not None:
            _rect_area = _d_mid * _d_max
            _max_area_mult = 1.02 if float(bb.zlen) <= 450.0 else 0.85
            if (0.25 * _rect_area <= _best_lat_outer <= _max_area_mult * _rect_area) or (not _has_ramp and _best_lat_outer < 0.35 * _rect_area):
                _net_a = float(_best_lat_face.Area())
                _win_ratio = max(0.0, _best_lat_outer - _net_a) / max(_best_lat_outer, 1.0)
                _v_fill = abs(raw_vols[_bi_idx]) / max(_d_min * _best_lat_outer, 1.0)
                if (_v_fill > 0.82 and (_win_ratio < 0.18 or (_has_ramp and float(bb.zlen) <= 450.0))) or (_has_ramp and float(bb.zlen) <= 450.0 and _d_min >= 12.0 and _win_ratio < 0.16):
                    issues.append({
                        "sev": "err",
                        "code": "UNLIGHTENED_TRIANGULAR_BRACKET",
                        "targets": [names[_bi_idx]],
                        "fix": (
                            f"Thick sloped/triangular structural bracket {names[_bi_idx]} ({_d_max:.0f}x{_d_mid:.0f}x{_d_min:.0f} mm, "
                            f"face_cutout={_win_ratio:.0%}, solid_volume_fill={_v_fill:.0%} [need <=78% through-cut!]) lacks a full-thickness lateral side-to-side through-cut lightening window across full width W+2mm (check extrusion sign on Workplane('XZ') which extrudes along -Y so BOTH parallel frames are cut 100% through, and NEVER cut vertical waffle pockets through the top sloped deck!); "
                            "cut a smooth filleted offset-triangle/trapezoid interior window (>=22-38% of side profile area, inset >=10-15 mm parallel "
                            "to the sloped, rear, and base edges so it NEVER breaches the top sloped ramp, and extend the cutter >=1.0 mm outside BOTH lateral faces so no coplanar skin remains)."
                        ),
                    })
    except Exception:
        pass

# Detect multi-turn horizontal screw-thread/accordion corrugations, faceted polygon lofts, or pinpoint bases on single-part hollow vessels
if n_solids == 1 and bb.zlen >= 120.0 and min(bb.xlen, bb.ylen) >= 50.0:
    try:
        from OCP.BRep import BRep_Tool as _BT_Ves
        from OCP.BRepMesh import BRepMesh_IncrementalMesh as _BM_Ves
        from OCP.TopLoc import TopLoc_Location as _TL_Ves

        _rcx, _rcy = 0.5 * (bb.xmin + bb.xmax), 0.5 * (bb.ymin + bb.ymax)
        _BM_Ves(solids[0].wrapped, 0.18, False, 0.15, True)
        _v_tris = []
        for _vf in solids[0].Faces():
            _vloc = _TL_Ves()
            _vtri = _BT_Ves.Triangulation_s(_vf.wrapped, _vloc)
            if _vtri is None:
                continue
            _vtrsf = _vloc.Transformation()
            _vpts = [
                (float(_p.X()), float(_p.Y()), float(_p.Z()))
                for _p in (_vtri.Node(_ni).Transformed(_vtrsf) for _ni in range(1, _vtri.NbNodes() + 1))
            ]
            for _ti_k in range(1, _vtri.NbTriangles() + 1):
                _i1, _i2, _i3 = _vtri.Triangle(_ti_k).Get()
                _v_tris.append((_vpts[_i1 - 1], _vpts[_i2 - 1], _vpts[_i3 - 1]))

        # 1. Vertical meridian slice (Y = _rcy, X > _rcx) for horizontal screw-thread ripples
        _bins = {}
        for _p1, _p2, _p3 in _v_tris:
            _m_hits = []
            for _qa, _qb in ((_p1, _p2), (_p2, _p3), (_p3, _p1)):
                if (_qa[1] - _rcy) * (_qb[1] - _rcy) <= 0.0 and _qa[1] != _qb[1]:
                    _t_m = (_rcy - _qa[1]) / (_qb[1] - _qa[1])
                    _sx = _qa[0] + _t_m * (_qb[0] - _qa[0]) - _rcx
                    _sz = _qa[2] + _t_m * (_qb[2] - _qa[2])
                    _m_hits.append((_sx, _sz))
            if len(_m_hits) >= 2:
                (_sx0, _sz0), (_sx1, _sz1) = _m_hits[0], _m_hits[-1]
                for _ui in range(9):
                    _uf = _ui / 8.0
                    _sx = _sx0 + _uf * (_sx1 - _sx0)
                    _sz = _sz0 + _uf * (_sz1 - _sz0)
                    if _sx > 0.0 and bb.zmin + 10.0 <= _sz <= bb.zmax - 10.0:
                        _bi_k = min(27, max(0, int((_sz - (bb.zmin + 10.0)) / max(1.0, (bb.zlen - 20.0)) * 28)))
                        _bins[_bi_k] = max(_bins.get(_bi_k, 0.0), _sx)
        _r_prof = [_bins[_k] for _k in sorted(_bins)]
        if len(_r_prof) >= 20:
            _revs = 0
            _prev_dir = 0
            _anchor_r = _r_prof[0]
            for _rv in _r_prof[1:]:
                _d = _rv - _anchor_r
                if abs(_d) >= 0.75:
                    _cur_dir = 1 if _d > 0 else -1
                    if _prev_dir != 0 and _cur_dir != _prev_dir:
                        _revs += 1
                    _prev_dir = _cur_dir
                    _anchor_r = _rv
            if _revs >= 6:
                issues.append({
                    "sev": "err",
                    "code": "CORRUGATED_LOFT_RIPPLES",
                    "targets": [names[0]],
                    "fix": (
                        f"Twisted/waved vessel {names[0]} has {_revs} tight horizontal screw-thread/accordion ripples along a single vertical meridian "
                        "(caused by overly high twist rate such as multiplying radian twist_per_mm * z by wave_count); "
                        "keep total bottom-to-top helical twist gentle (~0.8-1.8 rad = 45-105 deg across full height H: theta_z = theta + total_twist_rad * (z / H))."
                    ),
                })

        # 2. Horizontal Z slices for faceted polygon lofts, standing base footprint, and lower flute perforation
        _v_fill = abs(raw_vols[0]) / max(1.0, float(bb.xlen) * float(bb.ylen) * float(bb.zlen))
        if _v_fill < 0.35 and _v_tris:
            def _z_slice_segs(_z_val: float):
                _segs_z = []
                for _p1, _p2, _p3 in _v_tris:
                    _zh = []
                    for _qa, _qb in ((_p1, _p2), (_p2, _p3), (_p3, _p1)):
                        if (_qa[2] - _z_val) * (_qb[2] - _z_val) <= 0.0 and _qa[2] != _qb[2]:
                            _tz = (_z_val - _qa[2]) / (_qb[2] - _qa[2])
                            _zh.append((_qa[0] + _tz * (_qb[0] - _qa[0]), _qa[1] + _tz * (_qb[1] - _qa[1])))
                    if len(_zh) >= 2:
                        _segs_z.append((_zh[0], _zh[-1]))
                return _segs_z

            def _ray_radial_spans(_segs, _ox: float, _oy: float, _nrays: int = 24):
                _spans = []
                for _rk in range(_nrays):
                    _ang = 2.0 * math.pi * _rk / _nrays
                    _dx, _dy = math.cos(_ang), math.sin(_ang)
                    _rs = []
                    for (_ax, _ay), (_bx, _by) in _segs:
                        _ux0, _uy0 = _ax - _ox, _ay - _oy
                        _ux1, _uy1 = _bx - _ox, _by - _oy
                        _cr0 = _ux0 * _dy - _uy0 * _dx
                        _cr1 = _ux1 * _dy - _uy1 * _dx
                        if _cr0 * _cr1 <= 0.0 and (_cr0 != 0.0 or _cr1 != 0.0):
                            _t_r = 0.5 if _cr0 == _cr1 else _cr0 / (_cr0 - _cr1)
                            _rr = (_ux0 + _t_r * (_ux1 - _ux0)) * _dx + (_uy0 + _t_r * (_uy1 - _uy0)) * _dy
                            if _rr > 0.0:
                                _rs.append(_rr)
                    if _rs:
                        _spans.append(max(_rs) - min(_rs))
                return _spans

            _mid_segs = _z_slice_segs(bb.zmin + 0.45 * bb.zlen)
            _mid_spans = _ray_radial_spans(_mid_segs, _rcx, _rcy, 24)
            _is_hollow_vessel = len(_mid_spans) >= 18 and sum(1 for _sp in _mid_spans if _sp >= 0.8) >= 16
            if _is_hollow_vessel:
                _n_vfaces = len(solids[0].Faces())
                if _n_vfaces > 90:
                    issues.append({
                        "sev": "err",
                        "code": "FACETED_POLYGON_LOFT",
                        "targets": [names[0]],
                        "fix": (
                            f"Hollow organic lofted vessel {names[0]} has {_n_vfaces} faceted vertical strip faces "
                            "(caused by lofting piecewise-linear Wire.makePolygon wires instead of smooth periodic BSplines); "
                            "build each horizontal layer wire from one smooth periodic spline cq.Wire.assembleEdges([cq.Edge.makeSpline(pts, periodic=True)]) "
                            "(with len(pts) == pts_per_layer and no duplicate closing point) so outer and inner skins are smooth C2 surfaces (~3-6 total faces) with zero vertical facet lines."
                        ),
                    })
                _b_segs = _z_slice_segs(bb.zmin + 0.8)
                _c_segs = _z_slice_segs(bb.zmin + 8.0)
                _b_pts = [_pt for _sg in _b_segs for _pt in _sg]
                if _b_pts:
                    _b_span = max(
                        max(p[0] for p in _b_pts) - min(p[0] for p in _b_pts),
                        max(p[1] for p in _b_pts) - min(p[1] for p in _b_pts),
                    )
                    _bx0 = 0.5 * (max(p[0] for p in _b_pts) + min(p[0] for p in _b_pts))
                    _by0 = 0.5 * (max(p[1] for p in _b_pts) + min(p[1] for p in _b_pts))
                    _r_trough = min(math.hypot(p[0] - _bx0, p[1] - _by0) for p in _b_pts)
                    _c_spans = _ray_radial_spans(_c_segs, _bx0, _by0, 36)
                    _min_w_low = min(_c_spans, default=0.0) if len(_c_spans) >= 24 else 0.0
                    _min_w_body = _min_w_low
                    if float(bb.zlen) >= 40.0:
                        for _fz in (0.28, 0.44, 0.62, 0.80):
                            _m_segs = _z_slice_segs(bb.zmin + _fz * float(bb.zlen))
                            _m_pts = [_pt for _sg in _m_segs for _pt in _sg]
                            if _m_pts:
                                _mx0 = 0.5 * (max(p[0] for p in _m_pts) + min(p[0] for p in _m_pts))
                                _my0 = 0.5 * (max(p[1] for p in _m_pts) + min(p[1] for p in _m_pts))
                                _m_spans = _ray_radial_spans(_m_segs, _mx0, _my0, 48)
                                if len(_m_spans) >= 32:
                                    _min_w_body = min(_min_w_body, min(_m_spans))
                    _b_spans = _ray_radial_spans(_b_segs, _bx0, _by0, 24)
                    _hollow_at_floor = sum(1 for _bsp in _b_spans if _bsp >= 1.2) >= 10
                    _max_d = max(float(bb.xlen), float(bb.ylen))
                    if _b_span < 0.38 * _max_d or _r_trough < 0.14 * _max_d or _min_w_body < 1.5 or _hollow_at_floor:
                        issues.append({
                            "sev": "err",
                            "code": "THIN_OR_UNSTABLE_VESSEL_BASE",
                            "targets": [names[0]],
                            "fix": (
                                f"Standing hollow vessel {names[0]} has an unstable pinpoint base or pinched/crossed wall flutes "
                                f"(base_span={_b_span:.1f}mm [need >={0.38 * _max_d:.0f}mm], min_base_radius={_r_trough:.1f}mm [need >={0.14 * _max_d:.0f}mm], "
                                f"min_wall_thickness={_min_w_body:.2f}mm [need >=1.8mm uniform wall across full height! Keep total_twist_rad in 0.8..1.6 rad total end-to-end—NEVER 2*pi*twist*H >> 2 rad, which aliases flutes and crosses inner/outer skins!—and sample inner_wires at the SAME Z-elevations as outer_wires above z=wall_thickness], "
                                f"missing_solid_floor={_hollow_at_floor} [need False: inner_wires must start at z=wall_thickness, NOT z=0!]); "
                                "start inner_wires at z = wall_thickness (so z = 0..wall_thickness is a solid bottom floor!), use a stable standing base radius (~22-28% of max width) "
                                "with smooth wave attenuation near the foot, and loft periodic spline wires with BRepOffsetAPI_ThruSections(False, True)."
                            ),
                        })
    except Exception:
        pass

# Universal assembly functional, joinery & material checks (run even when --no-stability is set)
if mode == "assembly" and n_solids >= 2 and not pair_check_capped:
    z_floor_chk = bb.zmin
    downward_tips = []
    for i in range(n_solids):
        bi = bbs[i]
        nbrs = adj[i]
        if not nbrs:
            continue
        if bi.zlen <= 30.0 and max(bi.xlen, bi.ylen) <= 30.0 and len(nbrs) == 1:
            bj = bbs[next(iter(nbrs))]
            if (
                bj.zmin > z_floor_chk + 5.0
                and bj.zlen >= 15.0
                and bj.zlen < 0.5 * bb.zlen
                and bi.zmin <= bj.zmin + 5.0
                and bi.zmax <= bj.zmin + 0.45 * bj.zlen
            ):
                downward_tips.append(i)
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
    # Detect wasteful full-height solid sheet walls, blocked U-channels, or flimsy wire cages on multi-hook mounting rails
    for i in range(n_solids):
        bi = bbs[i]
        _span = max(bi.xlen, bi.ylen)
        _depth = min(bi.xlen, bi.ylen)
        if _span < 400.0 or bi.zlen < 180.0 or _depth > 180.0:
            continue
        _small_arms = [j for j in adj[i] if max(bbs[j].xlen, bbs[j].ylen) < 0.35 * _span]
        if len(_small_arms) < 4:
            continue
        _spear_hooks = [_hj for _hj in _small_arms if bbs[_hj].zlen > min(95.0, 0.38 * bi.zlen)]
        if _spear_hooks:
            issues.append({
                "sev": "err",
                "code": "OVERSIZED_HOOK_SPEAR",
                "targets": [names[_hj] for _hj in _spear_hooks[:6]],
                "fix": (
                    f"Cantilevered hook solid(s) {[names[_hj] for _hj in _spear_hooks[:4]]} extend {max(bbs[_hj].zlen for _hj in _spear_hooks):.1f} mm vertically "
                    "like tall vertical spears instead of compact J-hooks; compute each hook's upward distal tip relative to its crossbar mounting height "
                    "(tip_z = z_mount + 18..32 mm, NEVER tip_z near Z=0 at the top of the door drop!) so each hook is a compact ~20-45 mm tall upward J-bend."
                ),
            })
        _max_v_area = 0.0
        _blocked_z = None
        _full_roof = False
        for _f in solids[i].Faces():
            if _f.geomType() == "PLANE":
                _fn = _f.normalAt()
                _fa = float(_f.Area())
                if abs(_fn.z) < 0.2:
                    if _fa > _max_v_area:
                        _max_v_area = _fa
                elif _depth >= 25.0 and abs(_fn.z) > 0.9:
                    _fbb = _f.BoundingBox()
                    if _fbb.zmax < bi.zmax - 15.0 and _fa > 0.18 * _span * _depth:
                        _blocked_z = _fbb.zmax
                    elif _fa > 0.45 * _span * _depth:
                        _full_roof = True
        _fill_ratio = _max_v_area / max(_span * bi.zlen, 1.0)
        if _fill_ratio > 0.65:
            issues.append({
                "sev": "err",
                "code": "EXCESSIVE_SOLID_SHEET_WALL",
                "targets": [names[i]],
                "fix": (
                    f"Wide mounting rail {names[i]} has an uncut solid vertical sheet covering {_fill_ratio:.0%} of its {_span:.0f}x{bi.zlen:.0f} mm elevation "
                    f"while supporting {len(_small_arms)} small cantilevered arms/hooks; form two flat structural U-hook end hanger straps (width ~30-60 mm) "
                    "descending down the front face to ONE compact horizontal front cross-bar (~35-60 mm tall <= 22% of drop x wall_thickness, NEVER a full-height sheet!), keeping the inner U-channel slot 100% open."
                ),
            })
        if _blocked_z is not None or _full_roof:
            _why = f"an interior horizontal plate at z={_blocked_z:.1f} mm" if _blocked_z is not None else "a full-span horizontal top roof plate"
            issues.append({
                "sev": "err",
                "code": "BLOCKED_MOUNTING_CAVITY",
                "targets": [names[i]],
                "fix": (
                    f"Over-edge U-channel rail {names[i]} has {_why} bridging across the {_depth:.0f} mm mounting slot; "
                    "keep the inner U-channel cavity 100% unobstructed with two discrete flat U-hook end hanger straps (~30-60 mm wide, short rear hook lip over the top edge, full front vertical drop) "
                    "joined ONLY across the bottom of the outer front face by one compact horizontal front cross-bar (~35-60 mm tall)."
                ),
            })
        elif _depth >= 25.0:
            # Verify the U-channel uses flat structural straps (not thin square needle wires or a 4-legged full-depth cage)
            _d_is_x = bi.xlen <= bi.ylen
            _arm_c = sum((0.5 * (bbs[j].xmin + bbs[j].xmax) if _d_is_x else 0.5 * (bbs[j].ymin + bbs[j].ymax)) for j in _small_arms) / len(_small_arms)
            _rail_mid = 0.5 * ((bi.xmin + bi.xmax) if _d_is_x else (bi.ymin + bi.ymax))
            _rear_near_min = _arm_c >= _rail_mid
            _rear_zmin = bi.zmax
            for _v in solids[i].Vertices():
                _vc = float(_v.X) if _d_is_x else float(_v.Y)
                if (_rear_near_min and _vc <= (bi.xmin if _d_is_x else bi.ymin) + 0.25 * _depth) or (
                    not _rear_near_min and _vc >= (bi.xmax if _d_is_x else bi.ymax) - 0.25 * _depth
                ):
                    _rear_zmin = min(_rear_zmin, float(_v.Z))
            _rear_drop = bi.zmax - _rear_zmin
            _flat_hooks = []
            _droop_hooks = []
            _r_dmin = bi.xmin if _d_is_x else bi.ymin
            _r_dmax = bi.xmax if _d_is_x else bi.ymax
            for _hj in _small_arms:
                if max(bbs[_hj].xlen, bbs[_hj].ylen) < 20.0:
                    continue
                if bbs[_hj].zlen < 1.55 * min(bbs[_hj].xlen, bbs[_hj].ylen, 14.0):
                    _flat_hooks.append(_hj)
                    continue
                _m_zs = [
                    float(_hv.Z) for _hv in solids[_hj].Vertices()
                    if (_r_dmin - 3.0) <= (float(_hv.X) if _d_is_x else float(_hv.Y)) <= (_r_dmax + 3.0)
                ]
                if _m_zs:
                    _zm_mid = 0.5 * (min(_m_zs) + max(_m_zs))
                    _h_caps = [_cj for _cj in adj[_hj] if _cj != i and len(adj[_cj]) == 1]
                    _cap_ok = True
                    if _h_caps:
                        _cb = bbs[_h_caps[0]]
                        _ccz = 0.5 * (_cb.zmin + _cb.zmax)
                        if _ccz < _zm_mid + 18.0 or _cb.zmax < bbs[_hj].zmax + 1.5 or _cb.zmin > bbs[_hj].zmax + 0.25:
                            _cap_ok = False
                    if _zm_mid > bi.zmin + 28.0 or bbs[_hj].zmin < _zm_mid - 12.0 or bbs[_hj].zmax < _zm_mid + 22.0 or not _cap_ok:
                        _droop_hooks.append(_hj)
            if _flat_hooks or _droop_hooks:
                _bad_hk = (_flat_hooks + _droop_hooks)[:6]
                issues.append({
                    "sev": "err",
                    "code": "FLAT_UNCURVED_HOOK_PEGS",
                    "targets": [names[_hj] for _hj in _bad_hk],
                    "fix": (
                        f"Cantilevered hook solid(s) {[names[_hj] for _hj in _bad_hk[:4]]} either mount too high on the crossbar's top edge (need z_mount <= rail_bottom + 28 mm in the lower half of the front crossbar!), droop downward (-Z), fail to rise >=22 mm upward (+Z) above z_mount, or have a misplaced tip cap; "
                        "mount each circular hook stem in the LOWER half of the front crossbar (z_mount = -drop + 14..20 mm), sweep along an exact G1 Line(horizontal) + ThreePointArc(90 deg upward) + Line(vertical +Z) J-wire rising to p_tip.z = z_mount + 28..38 mm (above the crossbar top edge, with hook.zmin >= z_mount - pipe_radius), "
                        "and cap p_tip with a flush upper (+Z) hemisphere (makeSphere(r, p_tip) intersected with z >= p_tip.z so cap and stem share a full 2D disk at p_tip.z with 0 overlap)."
                    ),
                })
            _bot_face_area = sum(
                float(_bf.Area()) for _bf in solids[i].Faces()
                if _bf.geomType() == "PLANE" and _bf.normalAt().z < -0.9 and _bf.BoundingBox().zmax <= bi.zmin + 2.5
            )
            _wall_est = max(1.5, min(12.0, abs(raw_vols[i]) / max(1.0, 2.0 * bi.zlen * 40.0 + _span * 45.0)))
            _dangling_stilts = _bot_face_area < 0.55 * _span * min(2.5, _wall_est)
            if _rear_drop > 0.55 * bi.zlen or abs(raw_vols[i]) < 60000.0 or _dangling_stilts:
                issues.append({
                    "sev": "err",
                    "code": "MALFORMED_HANGER_CHANNEL",
                    "targets": [names[i]],
                    "fix": (
                        f"Over-edge U-channel rail {names[i]} has rear drop={_rear_drop:.0f} mm [need ~45-80 mm on the REAR x=[0,wall] face opposite the front drop x=[outer_x-wall,outer_x]—NEVER place rear_lip on the front face and NEVER drop rear_lip to -drop!], "
                        f"dangling strap legs below a mid-height crossbar (bottom_area={_bot_face_area:.0f}mm^2), or flimsy wire straps; "
                        "build two flat U-hook end straps (~40-50 mm wide x wall_thickness: rear lip x=[0,wall] z=[-60..-wall], top bridge x=[0,outer_x] z=[-wall..0], full front leg x=[outer_x-wall,outer_x] z=[-drop..0]) "
                        "joined FLUSH at the very bottom z=[-drop, -drop + bar_height] (bar_height ~40-48 mm, ZERO dangling strap legs below the bar!) by ONE full-span horizontal front crossbar (spanning the full rail length so .fuse() yields 1 single connected rail solid supporting every hook)."
                    ),
                })
    # Detect top-heavy bloated solid slabs, pierced seats, or rigid T-pedestals on 2-piece extruded seating/frames
    if n_solids == 2 and bb.zlen >= 500.0 and min(bb.xlen, bb.ylen) >= 300.0:
        _i_low = 0 if bbs[0].zmin <= bbs[1].zmin else 1
        _i_up = 1 - _i_low
        if bbs[_i_up].zmin > bbs[_i_low].zmin + 100.0 and bbs[_i_up].zmax >= bb.zmax - 2.0:
            _v_low = max(1.0, abs(raw_vols[_i_low]))
            _v_up = abs(raw_vols[_i_up])
            _up_fill = _v_up / max(1.0, float(bbs[_i_up].xlen) * float(bbs[_i_up].ylen) * float(bbs[_i_up].zlen))
            if _v_up > 2.3 * _v_low or _up_fill > 0.17:
                issues.append({
                    "sev": "err",
                    "code": "BLOATED_TOP_HEAVY_SHELL",
                    "targets": [names[_i_up], names[_i_low]],
                    "fix": (
                        f"Two-piece structure has top-heavy/bloated upper body {names[_i_up]} ({_v_up/_v_low:.1f}x volume of base {names[_i_low]}, "
                        f"bbox fill={_up_fill:.2f}); extrude both the upper seat-back shell and the lower Z-cantilever/rocker base across the width "
                        "from clean 2D side-elevation profiles with uniform structural wall thickness (~24-32 mm) rather than placing a thick solid seat block on narrow stick rails."
                    ),
                })
            if bb.zlen >= 650.0:
                try:
                    _pierced_seat = False
                    _has_reclined_back = False
                    _seat_cx = 0.5 * (bbs[_i_up].xmin + bbs[_i_up].xmax)
                    _seat_cy = 0.5 * (bbs[_i_up].ymin + bbs[_i_up].ymax)
                    _seat_under_z = bbs[_i_up].zmin
                    for _uf in solids[_i_up].Faces():
                        if _uf.geomType() != "PLANE":
                            continue
                        _un = _uf.normalAt()
                        _ufbb = _uf.BoundingBox()
                        _ufa = float(_uf.Area())
                        if _un.z >= 0.85 and _ufa >= 25000.0 and _ufbb.zmax <= bbs[_i_up].zmin + 185.0:
                            _seat_cx = 0.5 * (_ufbb.xmin + _ufbb.xmax)
                            _seat_cy = 0.5 * (_ufbb.ymin + _ufbb.ymax)
                            if len(_uf.Wires()) >= 2 or bbs[_i_low].zmax >= _ufbb.zmax - 3.0:
                                _pierced_seat = True
                        if _un.z <= -0.85 and _ufa >= 15000.0 and _ufbb.zmax <= bbs[_i_up].zmin + 140.0:
                            _seat_under_z = max(_seat_under_z, _ufbb.zmin)
                    _back_axis_is_x = None
                    for _uf in solids[_i_up].Faces():
                        if _uf.geomType() != "PLANE":
                            continue
                        _un = _uf.normalAt()
                        _ufbb = _uf.BoundingBox()
                        _ufa = float(_uf.Area())
                        if _ufbb.zmax >= bbs[_i_up].zmin + 220.0 and _ufa >= 35000.0:
                            _fcx = 0.5 * (_ufbb.xmin + _ufbb.xmax)
                            _fcy = 0.5 * (_ufbb.ymin + _ufbb.ymax)
                            _toward_seat = _un.x * (_seat_cx - _fcx) + _un.y * (_seat_cy - _fcy)
                            if _toward_seat > 2.0 and 0.14 <= _un.z <= 0.55:
                                _has_reclined_back = True
                                _back_axis_is_x = abs(_un.x) >= abs(_un.y)
                    if _pierced_seat:
                        issues.append({
                            "sev": "err",
                            "code": "PIERCED_SEATING_SURFACE",
                            "targets": [names[_i_up], names[_i_low]],
                            "fix": (
                                f"Joint tenon/mortise pierces right through the top sitting surface of {names[_i_up]}; "
                                "keep the underside mortise strictly BLIND (depth <= 55% of the ~24-30 mm seat wall thickness) "
                                "so the upper sitting surface remains 100% smooth and unbroken."
                            ),
                        })
                    _low_win_ratio = 0.0
                    _sole_thick = 0.0
                    _win_span_ratio = 1.0
                    _hover_neck_gap = 0.0
                    _wide_anvil_shelf = 0.0
                    _l_long_is_x = _back_axis_is_x if _back_axis_is_x is not None else (bbs[_i_low].xlen >= bbs[_i_low].ylen)
                    for _lf in solids[_i_low].Faces():
                        if _lf.geomType() != "PLANE":
                            continue
                        _ln = _lf.normalAt()
                        _lfbb = _lf.BoundingBox()
                        _lfa = float(_lf.Area())
                        if abs(_ln.z) < 0.15 and len(_lf.Wires()) >= 2 and _lfa >= 5000.0:
                            _ow_r = _lf.outerWire()
                            _loa = float(cq.Face.makeFromWires(_ow_r).Area())
                            _low_win_ratio = max(_low_win_ratio, max(0.0, _loa - _lfa) / max(_loa, 1.0))
                            _iws_r = [_w for _w in _lf.Wires() if not _w.isSame(_ow_r)]
                            if _iws_r:
                                _obb_r, _ibb_r = _ow_r.BoundingBox(), _iws_r[0].BoundingBox()
                                _sole_thick = max(_sole_thick, float(_ibb_r.zmin - _obb_r.zmin))
                                _osp_r = float(_obb_r.xlen if _l_long_is_x else _obb_r.ylen)
                                _isp_r = float(_ibb_r.xlen if _l_long_is_x else _ibb_r.ylen)
                                _win_span_ratio = min(_win_span_ratio, _isp_r / max(_osp_r, 1.0))
                        elif _ln.z >= 0.85 and _lfa >= 12000.0 and _lfbb.zmin >= bbs[_i_low].zmin + 0.55 * bbs[_i_low].zlen and _lfbb.zmax < bbs[_i_low].zmax - 3.0:
                            _sh_gap = bbs[_i_up].zmin - _lfbb.zmax
                            if _sh_gap > 3.0:
                                _hover_neck_gap = max(_hover_neck_gap, _sh_gap)
                            _sh_span = float(_lfbb.xlen if _l_long_is_x else _lfbb.ylen)
                            if _sh_span > 165.0:
                                _wide_anvil_shelf = max(_wide_anvil_shelf, _sh_span)
                    _low_fill = _v_low / max(1.0, float(bbs[_i_low].xlen) * float(bbs[_i_low].ylen) * float(bbs[_i_low].zlen))
                    _l_min = bbs[_i_low].xmin if _l_long_is_x else bbs[_i_low].ymin
                    _l_max = bbs[_i_low].xmax if _l_long_is_x else bbs[_i_low].ymax
                    _l_mid = 0.5 * (_l_min + _l_max)
                    _l_span = _l_max - _l_min
                    _w_span = float(bbs[_i_low].ylen if _l_long_is_x else bbs[_i_low].xlen)
                    _g_pts = sample_solid_xy_points(solids[_i_low], z_low=None, z_high=bbs[_i_low].zmin + 4.0, samples_per_edge=20)
                    _g_coords = [(p[0] if _l_long_is_x else p[1]) for p in _g_pts]
                    _touches_both_tips = bool(_g_coords) and (min(_g_coords) <= _l_min + 0.10 * _l_span) and (max(_g_coords) >= _l_max - 0.10 * _l_span)
                    _touches_middle = any(abs(c - _l_mid) <= 0.22 * _l_span for c in _g_coords)
                    _upside_down_arch = _touches_both_tips and not _touches_middle
                    _bot_chocks = [
                        _bf for _bf in solids[_i_low].Faces()
                        if _bf.geomType() == "PLANE" and _bf.normalAt().z < -0.98 and _bf.BoundingBox().zmax <= bbs[_i_low].zmin + 1.5
                    ]
                    _has_rocker_chocks = len(_bot_chocks) >= 2 or (bool(_g_coords) and (max(_g_coords) - min(_g_coords)) > 0.36 * _l_span)
                    _has_rocker_end_kink = False
                    _mid_arch_clear = 0.0
                    try:
                        from OCP.BRepAdaptor import BRepAdaptor_Curve as _BAC_Rk
                        _rk_zmin = {}
                        _all_zmin = {}
                        for _re in solids[_i_low].Edges():
                            _rcur = _BAC_Rk(_re.wrapped)
                            _ru0, _ru1 = float(_rcur.FirstParameter()), float(_rcur.LastParameter())
                            if not (math.isfinite(_ru0) and math.isfinite(_ru1)):
                                continue
                            _is_low_edge = _re.BoundingBox().zmin <= bbs[_i_low].zmin + 120.0
                            for _rk_i in range(41):
                                _rp = _rcur.Value(_ru0 + (_ru1 - _ru0) * _rk_i / 40.0)
                                _rc_v = float(_rp.X() if _l_long_is_x else _rp.Y())
                                _rb = min(23, max(0, int((_rc_v - _l_min) / max(1.0, _l_span) * 24)))
                                _all_zmin[_rb] = min(_all_zmin.get(_rb, 1e9), float(_rp.Z()))
                                if _is_low_edge:
                                    _rk_zmin[_rb] = min(_rk_zmin.get(_rb, 1e9), float(_rp.Z()))
                        _mid_bins = [_all_zmin[_b] for _b in range(9, 15) if _b in _all_zmin]
                        if _mid_bins:
                            _mid_arch_clear = (min(_mid_bins) - bbs[_i_low].zmin) / max(1.0, float(bbs[_i_low].zlen))
                        _rk_vals = [_rk_zmin[_k] for _k in sorted(_rk_zmin)]
                        if len(_rk_vals) >= 16:
                            _b0 = min(range(len(_rk_vals)), key=lambda _idx: _rk_vals[_idx])
                            _has_rocker_end_kink = any(_rk_vals[_j] < _rk_vals[_j + 1] - 2.5 for _j in range(_b0)) or any(_rk_vals[_j + 1] < _rk_vals[_j] - 2.5 for _j in range(_b0, len(_rk_vals) - 1))
                    except Exception:
                        pass
                    _cradle_cs = []
                    for _cf in solids[_i_low].Faces():
                        if _cf.geomType() == "PLANE" and _cf.normalAt().z >= 0.85 and float(_cf.Area()) >= 8000.0 and abs(_cf.BoundingBox().zmax - bbs[_i_up].zmin) <= 3.5:
                            _cfbb = _cf.BoundingBox()
                            _cradle_cs.extend([_cfbb.xmin, _cfbb.xmax] if _l_long_is_x else [_cfbb.ymin, _cfbb.ymax])
                    _exposed_tenon = False
                    if _cradle_cs:
                        _c_lo, _c_hi = min(_cradle_cs), max(_cradle_cs)
                        _tv_cs = [
                            (float(_tv.X) if _l_long_is_x else float(_tv.Y))
                            for _tv in solids[_i_low].Vertices()
                            if float(_tv.Z) > bbs[_i_up].zmin + 1.5
                        ]
                        if _tv_cs and (min(_tv_cs) < _c_lo - 1.5 or max(_tv_cs) > _c_hi + 1.5):
                            _exposed_tenon = True
                    _up_planar_cnt = sum(1 for _uf in solids[_i_up].Faces() if _uf.geomType() == "PLANE")
                    _is_valid_closed_rocker = (
                        not _has_rocker_chocks
                        and not _has_rocker_end_kink
                        and not _upside_down_arch
                        and _low_win_ratio >= 0.28
                        and _sole_thick <= 36.0
                        and _win_span_ratio >= 0.66
                        and 0.065 <= _low_fill <= 0.32
                    )
                    _aframe_feet_ok = (not _bot_chocks) or (
                        len(_bot_chocks) == 2
                        and all(
                            float(_bf.BoundingBox().ylen if _l_long_is_x else _bf.BoundingBox().xlen) >= 0.80 * _w_span
                            and float(_bf.BoundingBox().xlen if _l_long_is_x else _bf.BoundingBox().ylen) <= 0.20 * _l_span
                            for _bf in _bot_chocks
                        )
                    )
                    _is_valid_open_aframe = (
                        _low_win_ratio == 0.0
                        and _touches_both_tips
                        and not _touches_middle
                        and _aframe_feet_ok
                        and _mid_arch_clear >= 0.65
                        and 0.065 <= _low_fill <= 0.24
                    )
                    if (
                        not _has_reclined_back
                        or _exposed_tenon
                        or _up_planar_cnt > 22
                        or _hover_neck_gap > 3.0
                        or _wide_anvil_shelf > 165.0
                        or not (_is_valid_closed_rocker or _is_valid_open_aframe)
                    ):
                        issues.append({
                            "sev": "err",
                            "code": "RIGID_T_PEDESTAL_OR_VERTICAL_BACK",
                            "targets": [names[_i_up], names[_i_low]],
                            "fix": (
                                f"Two-piece extruded seating assembly ({names[_i_up]}, {names[_i_low]}) violates full-width thin-walled extruded chair geometry "
                                f"(obtuse_backward_recline={_has_reclined_back} [need True: build upper as a 6-vertex open L-profile extruded across full seat_width with ~360-410 mm seat + 102-110 deg backward-reclined backrest], "
                                f"base_bbox_fill={_low_fill:.3f} [need 0.07..0.30 via extrude(seat_width) across ENTIRE chair width—NEVER 4 stick legs or 2 narrow left/right side rails!], "
                                f"closed_rocker_ok={_is_valid_closed_rocker} [window_ratio={_low_win_ratio:.0%}, sole_thick={_sole_thick:.1f}mm, win_span={_win_span_ratio:.0%}, upside_down_arch={_upside_down_arch}, rocker_chocks={_has_rocker_chocks}, end_kink={_has_rocker_end_kink}], "
                                f"open_aframe_ok={_is_valid_open_aframe} [mid_arch_clear={_mid_arch_clear:.0%} need >=65%, foot_strips={len(_bot_chocks)} need 2 full-width strip feet at Z=0], "
                                f"exposed_tenon_horn={_exposed_tenon} [need False: keep top tenon strictly inside top cradle [xc0+12..xc1-12]], neck_gap={_hover_neck_gap:.1f}mm [need 0mm], cradle_depth={_wide_anvil_shelf:.0f}mm [need <=150mm]): "
                                "extrude BOTH upper AND lower CONTINUOUSLY across the ENTIRE chair width W (extrude(seat_width) on XZ/YZ): "
                                "(A) for a ROCKING chair, build lower as ONE closed thin-walled (~24-30 mm) loop with a smooth .spline() downward-convex U bottom rocker arc + straight angled walls to a ~100-130 mm top cradle minus a large .spline()+.lineTo() triangular window (>=30%); "
                                "(B) for a STATIONARY (non-rocking) chair, build lower as ONE open thin-walled (~26-30 mm) inverted-V / trapezoidal A-frame arch extruded across full seat_width resting flat on Z=0 on TWO full-width front & rear strip feet (open unobstructed arch underneath with NO bottom crossbar or side aprons, converging upward to a ~100-130 mm horizontal top cradle at z=seat_height + central blind-mated tenon inset by joint_end_clearance from both lateral ends)."
                            ),
                        })
                except Exception:
                    pass
    # Detect oversized/unfilled through-mortise gashes piercing horizontal tabletops or mid-height seat panels
    _deck_panels = [
        _pi for _pi in range(n_solids)
        if bbs[_pi].zmin >= bb.zmin + 0.25 * bb.zlen and bbs[_pi].zlen <= 65.0 and min(bbs[_pi].xlen, bbs[_pi].ylen) >= 240.0
    ]
    for _cpi in _deck_panels:
        try:
            from OCP.BRepAlgoAPI import BRepAlgoAPI_Common as _BRepAlgoAPI_Common
            from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism as _BRepPrimAPI_MakePrism
            from OCP.gp import gp_Vec as _gp_Vec

            _unfilled_holes = []
            for _f in solids[_cpi].Faces():
                if _f.geomType() == "PLANE" and _f.normalAt().z > 0.95 and _f.BoundingBox().zmax >= bbs[_cpi].zmax - 1.0 and len(_f.Wires()) >= 2:
                    _ow = _f.outerWire()
                    for _w in _f.Wires():
                        if _w.isSame(_ow):
                            continue
                        _wf = cq.Face.makeFromWires(_w)
                        _wa = float(_wf.Area())
                        if not (220.0 <= _wa <= 9000.0):
                            continue
                        _plug_h = min(2.0, 0.25 * bbs[_cpi].zlen)
                        _plug = _BRepPrimAPI_MakePrism(_wf.wrapped, _gp_Vec(0.0, 0.0, -_plug_h)).Shape()
                        _plug_vol = _wa * _plug_h
                        _filled_vol = 0.0
                        for _oj in range(n_solids):
                            if _oj == _cpi or bbs[_oj].zmax < bbs[_cpi].zmax - 2.0 or bbs[_oj].zmin > bbs[_cpi].zmax:
                                continue
                            _cmn = _BRepAlgoAPI_Common(_plug, solids[_oj].wrapped)
                            if _cmn.IsDone():
                                _filled_vol += abs(cq.Shape.cast(_cmn.Shape()).Volume())
                        if _filled_vol < 0.72 * _plug_vol:
                            _unfilled_holes.append((_wa, _filled_vol / max(_plug_vol, 1e-6)))
            if _unfilled_holes:
                issues.append({
                    "sev": "err",
                    "code": "UNFILLED_TOP_MORTISE_GASH",
                    "targets": [names[_cpi]],
                    "fix": (
                        f"Horizontal seat/top panel {names[_cpi]} has {len(_unfilled_holes)} unfilled open mortise hole(s) piercing its top surface "
                        f"(fill={min(h[1] for h in _unfilled_holes):.0%}<72%); NEVER cut a through-hole across a seat or tabletop for a blind tenon—"
                        "cut a BLIND underside socket (depth <= 60% of panel thickness so the top surface remains unbroken) or fill 100% of any through-mortise flush to the top face."
                    ),
                })
        except Exception:
            pass
    # Detect chair backrest posts inset far onto the seat (stealing sitting depth and leaving seat overhang behind the backrest)
    if bb.zlen >= 650.0 and n_solids >= 5:
        _seat_cands = [
            _si for _si in range(n_solids)
            if 0.32 * bb.zlen <= (bbs[_si].zmax - bb.zmin) <= 0.72 * bb.zlen
            and bbs[_si].zlen <= 60.0
            and min(bbs[_si].xlen, bbs[_si].ylen) >= 280.0
        ]
        _rear_posts = [
            _pi for _pi in range(n_solids)
            if bbs[_pi].zmin <= z_floor_chk + 2.0
            and bbs[_pi].zmax >= bb.zmax - 5.0
            and max(bbs[_pi].xlen, bbs[_pi].ylen) <= 100.0
        ]
        if len(_seat_cands) == 1 and len(_rear_posts) == 2:
            _sb = bbs[_seat_cands[0]]
            _p0, _p1 = bbs[_rear_posts[0]], bbs[_rear_posts[1]]
            _dx_p = abs(0.5 * (_p0.xmin + _p0.xmax) - 0.5 * (_p1.xmin + _p1.xmax))
            _dy_p = abs(0.5 * (_p0.ymin + _p0.ymax) - 0.5 * (_p1.ymin + _p1.ymax))
            if _dx_p >= _dy_p:
                _lat_span = max(_p0.xmax, _p1.xmax) - min(_p0.xmin, _p1.xmin)
                _seat_lat = _sb.xlen
                _pc_y = 0.5 * (0.5 * (_p0.ymin + _p0.ymax) + 0.5 * (_p1.ymin + _p1.ymax))
                _rear_overhang = (min(_p0.ymin, _p1.ymin) - _sb.ymin) if (_pc_y - _sb.ymin) <= (_sb.ymax - _pc_y) else (_sb.ymax - max(_p0.ymax, _p1.ymax))
            else:
                _lat_span = max(_p0.ymax, _p1.ymax) - min(_p0.ymin, _p1.ymin)
                _seat_lat = _sb.ylen
                _pc_x = 0.5 * (0.5 * (_p0.xmin + _p0.xmax) + 0.5 * (_p1.xmin + _p1.xmax))
                _rear_overhang = (min(_p0.xmin, _p1.xmin) - _sb.xmin) if (_pc_x - _sb.xmin) <= (_sb.xmax - _pc_x) else (_sb.xmax - max(_p0.xmax, _p1.xmax))
            _s_hull_chk = convex_hull_2d(sample_solid_xy_points(solids[_seat_cands[0]], samples_per_edge=16))
            _s_is_rect = hull_area_2d(_s_hull_chk) >= 0.88 * max(_sb.xlen * _sb.ylen, 1e-6)
            _max_rear_oh = 2.0 if _s_is_rect else 10.0
            _min_lat_sp = (_seat_lat - 4.0) if _s_is_rect else (0.90 * _seat_lat)
            if _rear_overhang > _max_rear_oh or _lat_span < _min_lat_sp:
                issues.append({
                    "sev": "err",
                    "code": "INSET_BACKREST_POSTS_ON_SEAT",
                    "targets": [names[_seat_cands[0]], names[_rear_posts[0]], names[_rear_posts[1]]],
                    "fix": (
                        f"Rear backrest posts {[names[_p] for _p in _rear_posts]} are inset inside the seat boundary "
                        f"(rear overhang={_rear_overhang:.1f}mm, backrest outer span={_lat_span:.1f}mm vs seat width={_seat_lat:.1f}mm), "
                        "leaving an unnatural seat lip sticking out behind/outside the posts; "
                        "place both continuous rear posts 0 mm flush with the outer rear and lateral corners of the seat (L-notching the seat's two rear corners)."
                    ),
                })
            if _s_is_rect:
                _front_legs_chk = [
                    _fi for _fi in range(n_solids)
                    if _fi != _seat_cands[0] and _fi not in _rear_posts
                    and bbs[_fi].zmin <= z_floor_chk + 2.0
                    and _sb.zmin - 2.0 <= bbs[_fi].zmax <= _sb.zmax + 2.0
                    and max(bbs[_fi].xlen, bbs[_fi].ylen) <= 100.0
                ]
                if len(_front_legs_chk) == 2:
                    _f0, _f1 = bbs[_front_legs_chk[0]], bbs[_front_legs_chk[1]]
                    if _dx_p >= _dy_p:
                        _f_lat = max(_f0.xmax, _f1.xmax) - min(_f0.xmin, _f1.xmin)
                        _f_oh = (min(_f0.ymin, _f1.ymin) - _sb.ymin) if (_pc_y - _sb.ymin) > (_sb.ymax - _pc_y) else (_sb.ymax - max(_f0.ymax, _f1.ymax))
                    else:
                        _f_lat = max(_f0.ymax, _f1.ymax) - min(_f0.ymin, _f1.ymin)
                        _f_oh = (min(_f0.xmin, _f1.xmin) - _sb.xmin) if (_pc_x - _sb.xmin) > (_sb.xmax - _pc_x) else (_sb.xmax - max(_f0.xmax, _f1.xmax))
                    if _f_oh > 5.0 or _f_lat < _seat_lat - 4.0:
                        issues.append({
                            "sev": "err",
                            "code": "INSET_CHAIR_CORNER_LEGS",
                            "targets": [names[_seat_cands[0]], names[_front_legs_chk[0]], names[_front_legs_chk[1]]],
                            "fix": (
                                f"Front chair legs {[names[_f] for _f in _front_legs_chk]} are inset from the seat's front/side corners "
                                f"(front overhang={_f_oh:.1f}mm, front leg outer span={_f_lat:.1f}mm vs seat width={_seat_lat:.1f}mm); "
                                "align the front legs 0 mm flush with the seat's outer front and lateral corners (using tenon_offset setback on the blind top tenons so the underside mortises stay enclosed)."
                            ),
                        })
                    _seat_top_a = sum(
                        float(_sf.Area()) for _sf in solids[_seat_cands[0]].Faces()
                        if _sf.geomType() == "PLANE" and _sf.normalAt().z > 0.95 and _sf.BoundingBox().zmax >= _sb.zmax - 1.0
                    )
                    _fl_top_a = sum(
                        float(_lf.Area()) for _fli in _front_legs_chk for _lf in solids[_fli].Faces()
                        if _lf.geomType() == "PLANE" and _lf.normalAt().z > 0.95 and abs(_lf.BoundingBox().zmax - _sb.zmax) <= 1.0
                    )
                    _rp_xy_a = (_p0.xlen * _p0.ylen) + (_p1.xlen * _p1.ylen)
                    _missing_seat_corner_a = (_sb.xlen * _sb.ylen) - (_seat_top_a + _fl_top_a + _rp_xy_a)
                    if _missing_seat_corner_a > 350.0:
                        issues.append({
                            "sev": "err",
                            "code": "UNFILLED_TOP_MORTISE_GASH",
                            "targets": [names[_seat_cands[0]], names[_front_legs_chk[0]], names[_front_legs_chk[1]]],
                            "fix": (
                                f"Rectangular chair seat {names[_seat_cands[0]]} has unfilled missing front corner notch(es) ({_missing_seat_corner_a:.0f} mm^2 missing at z={_sb.zmax:.1f}mm); "
                                "L-notch ONLY the 2 rear seat corners around the continuous rear posts—NEVER through-notch the 2 front seat corners! "
                                "Keep the seat's 2 front corners 100% intact across full thickness and cut BLIND underside sockets (z = seat_bottom - 1 .. seat_bottom + tenon_length, inset by tenon_offset) for the front legs' blind tenons."
                            ),
                        })
    # Detect open-front multi-tier slatted shelving racks that place top cap rails across the long front/rear access openings instead of capping the left/right side frames
    if n_solids >= 16 and max(bb.xlen, bb.ylen) >= 1.35 * min(bb.xlen, bb.ylen):
        _long_is_x = bb.xlen >= bb.ylen
        _long_span = bb.xlen if _long_is_x else bb.ylen
        _short_span = bb.ylen if _long_is_x else bb.xlen
        _span_slats = [
            _si for _si in range(n_solids)
            if bbs[_si].zlen <= 35.0
            and ((bbs[_si].xlen >= 0.70 * _long_span and bbs[_si].ylen <= 90.0) if _long_is_x else (bbs[_si].ylen >= 0.70 * _long_span and bbs[_si].xlen <= 90.0))
        ]
        _tier_counts = {}
        for _si in _span_slats:
            _tz = round(bbs[_si].zmax / 5.0) * 5.0
            _tier_counts[_tz] = _tier_counts.get(_tz, 0) + 1
        _valid_tier_zs = [_tz for _tz, _cnt in _tier_counts.items() if _cnt >= 4]
        if len(_valid_tier_zs) >= 2:
            _max_slat_z = max(_valid_tier_zs)
            if _max_slat_z < bb.zmax - 30.0:
                _top_long_bars = [
                    _ri for _ri in range(n_solids)
                    if bbs[_ri].zmin >= bb.zmax - 65.0
                    and bbs[_ri].zmax >= bb.zmax - 5.0
                    and bbs[_ri].zlen <= 65.0
                    and ((bbs[_ri].xlen >= 0.70 * _long_span and bbs[_ri].ylen <= 80.0) if _long_is_x else (bbs[_ri].ylen >= 0.70 * _long_span and bbs[_ri].xlen <= 80.0))
                ]
                _top_short_caps = [
                    _ri for _ri in range(n_solids)
                    if bbs[_ri].zmin >= bb.zmax - 65.0
                    and bbs[_ri].zmax >= bb.zmax - 5.0
                    and bbs[_ri].zlen <= 65.0
                    and ((bbs[_ri].ylen >= 0.55 * _short_span and bbs[_ri].xlen <= 80.0) if _long_is_x else (bbs[_ri].xlen >= 0.55 * _short_span and bbs[_ri].ylen <= 80.0))
                ]
                if len(_top_long_bars) >= 2 and len(_top_short_caps) == 0:
                    issues.append({
                        "sev": "err",
                        "code": "MISORIENTED_TOP_FRAME_RAILS",
                        "targets": [names[_ri] for _ri in _top_long_bars[:4]],
                        "fix": (
                            f"Multi-tier open-front slatted rack places top rails {[names[_ri] for _ri in _top_long_bars[:4]]} across the long front/rear span "
                            "above the top shelf (blocking front access to the top shelf and leaving the left and right side frames uncapped); "
                            "orient the left and right top cap rails along the narrow depth axis to cap each left/right upright pair "
                            "(reducing upright height by top_rail_height when top-mounted so overall height matches target rack_height) while keeping the front opening 100% unobstructed."
                        ),
                    })
            _r_posts = [
                _pi for _pi in range(n_solids)
                if bbs[_pi].zmin <= z_floor_chk + 2.0
                and bbs[_pi].zlen >= 0.70 * bb.zlen
                and max(bbs[_pi].xlen, bbs[_pi].ylen) <= 85.0
            ]
            if len(_r_posts) == 4:
                _mis_rails = []
                for _ri in range(n_solids):
                    if _ri in _r_posts or _ri in _span_slats:
                        continue
                    _rb = bbs[_ri]
                    _r_along = _rb.ylen if _long_is_x else _rb.xlen
                    _r_lat_w = _rb.xlen if _long_is_x else _rb.ylen
                    if _r_along < 0.50 * _short_span or _r_lat_w > 85.0 or _rb.zlen > 85.0:
                        continue
                    _m_posts = [_pi for _pi in _r_posts if _pi in adj[_ri]]
                    if len(_m_posts) == 2:
                        _p0b, _p1b = bbs[_m_posts[0]], bbs[_m_posts[1]]
                        _p_lmin = min(_p0b.xmin, _p1b.xmin) if _long_is_x else min(_p0b.ymin, _p1b.ymin)
                        _p_lmax = max(_p0b.xmax, _p1b.xmax) if _long_is_x else max(_p0b.ymax, _p1b.ymax)
                        _r_lmin = _rb.xmin if _long_is_x else _rb.ymin
                        _r_lmax = _rb.xmax if _long_is_x else _rb.ymax
                        _p_lat_w = _p_lmax - _p_lmin
                        _protrudes_post = (_r_lmin < _p_lmin - 1.5) or (_r_lmax > _p_lmax + 1.5)
                        _same_t_misaligned = abs(_r_lat_w - _p_lat_w) <= 3.0 and (abs(_r_lmin - _p_lmin) > 1.5 or abs(_r_lmax - _p_lmax) > 1.5)
                        _off_face_and_center = (
                            abs(_r_lmin - _p_lmin) > 1.5
                            and abs(_r_lmax - _p_lmax) > 1.5
                            and abs(0.5 * (_r_lmin + _r_lmax) - 0.5 * (_p_lmin + _p_lmax)) > 2.0
                        )
                        if _protrudes_post or _same_t_misaligned or _off_face_and_center:
                            _mis_rails.append(_ri)
                if _mis_rails:
                    issues.append({
                        "sev": "err",
                        "code": "MISALIGNED_SIDE_FRAME_RAIL",
                        "targets": [names[_ri] for _ri in _mis_rails[:6]],
                        "fix": (
                            f"End-butted side/bottom frame rail(s) {[names[_ri] for _ri in _mis_rails[:4]]} are shifted laterally out of alignment with their mating corner uprights, "
                            "leaving an awkward protruding step/ledge; align each left/right side frame's uprights, bottom rails, and tier side rails 0 mm flush in the same lateral plane "
                            "(e.g., x in [0, board_thickness] on the left and [W - board_thickness, W] on the right—or when corner posts are thicker than the rails, seat end-butted longitudinal rails BETWEEN the front and rear posts y in [post_depth, D - post_depth] outer-flush, centered, or inner-flush WITHIN [post_xmin, post_xmax], never overhanging outside [post_xmin, post_xmax]!)."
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

        _pgroups = []
        for _psi, _pr, _ploc, _pd, _pspan in _pins:
            _pplaced = False
            for _pg in _pgroups:
                if _pg[0] == _psi and _coax(_pr, _ploc, _pd, _pg[1], _pg[2], _pg[3], _rtol=0.5):
                    _pg[4].append(_pspan)
                    _pplaced = True
                    break
            if not _pplaced:
                _pgroups.append([_psi, _pr, _ploc, _pd, [_pspan]])
        _full_cyl_pins = [_pg for _pg in _pgroups if sum(_pg[4]) >= 350.0]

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
                for _psi, _pr, _ploc, _pd, _ in _full_cyl_pins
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
        if n_solids >= 3:
            for _lat_x_cr in (True, False):
                _sframes = [
                    _fi for _fi in range(n_solids)
                    if bbs[_fi].zlen >= 120.0
                    and ((bbs[_fi].xlen <= 85.0 and bbs[_fi].ylen >= 150.0) if _lat_x_cr else (bbs[_fi].ylen <= 85.0 and bbs[_fi].xlen >= 150.0))
                ]
                if len(_sframes) == 2:
                    _f0b, _f1b = bbs[_sframes[0]], bbs[_sframes[1]]
                    _fmin = min(_f0b.xmin, _f1b.xmin) if _lat_x_cr else min(_f0b.ymin, _f1b.ymin)
                    _fmax = max(_f0b.xmax, _f1b.xmax) if _lat_x_cr else max(_f0b.ymax, _f1b.ymax)
                    _asm_sp = bb.xlen if _lat_x_cr else bb.ylen
                    if (_fmax - _fmin) >= 180.0 and (_fmax - _fmin) >= 0.80 * _asm_sp:
                        _prot_rods = []
                        for _cri in range(n_solids):
                            if _cri in _sframes or not ({_sframes[0], _sframes[1]} <= adj[_cri]):
                                continue
                            _cbb = bbs[_cri]
                            _c_perp = _cbb.ylen if _lat_x_cr else _cbb.xlen
                            if _cbb.zlen <= 85.0 and _c_perp <= 85.0:
                                _cmin = _cbb.xmin if _lat_x_cr else _cbb.ymin
                                _cmax = _cbb.xmax if _lat_x_cr else _cbb.ymax
                                if _cmin < _fmin - 1.5 or _cmax > _fmax + 1.5:
                                    _prot_rods.append((_cri, round(max(_fmin - _cmin, _cmax - _fmax), 1)))
                        if _prot_rods:
                            issues.append({
                                "sev": "err",
                                "code": "PROTRUDING_CROSS_ROD",
                                "targets": [names[r[0]] for r in _prot_rods[:6]],
                                "fix": (
                                    f"Horizontal connecting rod(s)/bar(s) {[f'{names[r[0]]}(+{r[1]}mm)' for r in _prot_rods[:4]]} protrude past the outer lateral faces "
                                    f"[{_fmin:.1f}, {_fmax:.1f}] of parallel side frames {[names[f] for f in _sframes]}; "
                                    "terminate cross-rods 0 mm flush with (or inside blind sockets within) the outer lateral faces of both side frames, "
                                    "and position the two side frames so their outer-to-outer span matches the target assembly width."
                                ),
                            })
                        if bb.zlen <= 450.0 and all(
                            (bbs[_oi].zlen <= 85.0 and (bbs[_oi].ylen if _lat_x_cr else bbs[_oi].xlen) <= 85.0)
                            for _oi in range(n_solids) if _oi not in _sframes
                        ):
                            _unsloped_f = []
                            for _sfi in _sframes:
                                _flen_sf = bbs[_sfi].ylen if _lat_x_cr else bbs[_sfi].xlen
                                _has_f_slope = any(
                                    _ff.geomType() == "PLANE"
                                    and 0.35 <= _ff.normalAt().z <= 0.968
                                    and ((_ff.BoundingBox().ylen if _lat_x_cr else _ff.BoundingBox().xlen) >= 0.62 * _flen_sf)
                                    for _ff in solids[_sfi].Faces()
                                )
                                if not _has_f_slope:
                                    _unsloped_f.append(_sfi)
                            if _unsloped_f:
                                issues.append({
                                    "sev": "err",
                                    "code": "FLAT_UNSLOPED_STAND_FRAME",
                                    "targets": [names[_sfi] for _sfi in _unsloped_f],
                                    "fix": (
                                        f"Dual-frame equipment stand side frame(s) {[names[_sfi] for _sfi in _unsloped_f]} lack a full-span (~15-25 deg) inclined equipment-resting ramp (>=65% of frame length) or break the top into an L-step/flat shelf; "
                                        "shape each side frame with ONE continuous straight diagonal ramp spanning >=75% of frame length directly from the high rear crest (Z = H) down to an upward-projecting perpendicular/acute front retaining lip (>=15-22 mm above the ramp) at the downhill leading nose, plus one enclosed triangular lightening window."
                                    ),
                                })
                        break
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
        _pedestal_hits = []
        _mid_slope_hits = []
        for _si, _planes in (_solid_planes if bb.zlen <= 450.0 else []):
            if not _planes:
                continue
            _sfaces = []
            for (_nx, _ny, _nz), _fv in _planes:
                if not (0.25 <= _nz <= 0.990):
                    continue
                _hn = math.hypot(_nx, _ny)
                if _hn < 1e-6:
                    continue
                _ux, _uy = _nx / _hn, _ny / _hn
                _svals = [_vx * _ux + _vy * _uy for _vx, _vy, _ in _fv]
                _seg_run = max(_svals) - min(_svals)
                if _seg_run < 20.0:
                    continue
                _sstart = min(_svals)
                _send = max(_svals)
                _zend = min(_vz for (_, _, _vz), _sv in zip(_fv, _svals) if _sv >= _send - 5.0)
                _d0 = _fv[0][0] * _nx + _fv[0][1] * _ny + _fv[0][2] * _nz
                # Aggregate full coplanar ramp span across segmented/multi-part ramps before length threshold
                for (_onx, _ony, _onz), _ofv in _all_planes:
                    if (_nx * _onx + _ny * _ony + _nz * _onz) < 0.995:
                        continue
                    _od0 = _ofv[0][0] * _nx + _ofv[0][1] * _ny + _ofv[0][2] * _nz
                    if abs(_od0 - _d0) > 2.5:
                        continue
                    _osv = [_vx * _ux + _vy * _uy for _vx, _vy, _ in _ofv]
                    _sstart = min(_sstart, min(_osv))
                    _osend = max(_osv)
                    if _osend > _send + 2.0:
                        _send = _osend
                        _zend = min(_vz for (_, _, _vz), _sv in zip(_ofv, _osv) if _sv >= _osend - 5.0)
                _run = _send - _sstart
                if _run < 80.0:
                    continue
                _sfaces.append(((_nx, _ny, _nz), _ux, _uy, _run, _send, _zend, _d0))
            _outer_sfaces = []
            for _sf in _sfaces:
                _ns_i, _, _, _, _, _, _d0_i = _sf
                if any(
                    (_ns_i[0] * _ns_j[0] + _ns_i[1] * _ns_j[1] + _ns_i[2] * _ns_j[2]) > 0.995 and _d0_j > _d0_i + 2.5
                    for _ns_j, _, _, _run_j, _, _, _d0_j in _sfaces
                ):
                    continue
                _outer_sfaces.append(_sf)
            for _nslope, _ux, _uy, _run, _send, _zend, _d0 in _outer_sfaces:
                if any(_ux * _oux + _uy * _ouy < -0.7 for _, _oux, _ouy, *_ in _sfaces):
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
                if bb.zlen <= 400.0 and not _mid_slope_hits:
                    for _vx, _vy, _vz in _all_verts:
                        _vs = _vx * _ux + _vy * _uy
                        if _vs < _send - 16.0:
                            _h_above = (_vx * _nslope[0] + _vy * _nslope[1] + _vz * _nslope[2]) - _d0
                            if _h_above > 2.5:
                                _mid_slope_hits.append((_si, f"+{round(_h_above, 1)}mm_above_slope_at_xyz=({round(_vx,0):.0f},{round(_vy,0):.0f},{round(_vz,0):.0f})"))
                                break
                    if not _mid_slope_hits:
                        _co_spans = []
                        for (_onx, _ony, _onz), _ofv in _all_planes:
                            if (_nslope[0] * _onx + _nslope[1] * _ony + _nslope[2] * _onz) < 0.995:
                                continue
                            _od0 = _ofv[0][0] * _nslope[0] + _ofv[0][1] * _nslope[1] + _ofv[0][2] * _nslope[2]
                            if abs(_od0 - _d0) <= 2.5:
                                _osv = [_vx * _ux + _vy * _uy for _vx, _vy, _ in _ofv]
                                if max(_osv) - min(_osv) >= 4.0:
                                    _co_spans.append((min(_osv), max(_osv)))
                        if len(_co_spans) >= 2:
                            _co_spans.sort()
                            _cur_end = _co_spans[0][1]
                            for _sp_a, _sp_b in _co_spans[1:]:
                                if _sp_a > _cur_end + 8.0:
                                    _mid_slope_hits.append((_si, f"ramp_gap={round(_sp_a - _cur_end, 1)}mm"))
                                    break
                                _cur_end = max(_cur_end, _sp_b)
                if bb.zlen <= 400.0 and not _pedestal_hits:
                    _u_all = [_vx * _ux + _vy * _uy for _vx, _vy, _ in _all_verts]
                    _smin_a, _smax_a = min(_u_all), max(_u_all)
                    _lip_top_s = max((_vx * _ux + _vy * _uy for _vx, _vy, _vz in _all_verts if _vz >= _zend + 10.0), default=_send)
                    if _smax_a - _lip_top_s > 3.5:
                        _pedestal_hits.append((_si, f"front_beak={round(_smax_a - _lip_top_s, 1)}mm_ahead_of_lip"))
                    _g_ivs = []
                    for (_gnx, _gny, _gnz), _gfv in _all_planes:
                        if _gnz <= -0.95 and max(_vz for _, _, _vz in _gfv) <= bb.zmin + 1.5:
                            _gsv = [_vx * _ux + _vy * _uy for _vx, _vy, _ in _gfv]
                            if max(_gsv) - min(_gsv) >= 8.0:
                                _g_ivs.append((min(_gsv), max(_gsv)))
                    _g_run = 0.0
                    if _g_ivs:
                        _g_ivs.sort()
                        _ca, _cb = _g_ivs[0]
                        for _na, _nb in _g_ivs[1:]:
                            if _na <= _cb + 2.0:
                                _cb = max(_cb, _nb)
                            else:
                                _g_run += _cb - _ca
                                _ca, _cb = _na, _nb
                        _g_run += _cb - _ca
                    if (_smax_a - _smin_a) >= 100.0 and _g_run < 0.65 * (_smax_a - _smin_a):
                        _pedestal_hits.append((_si, f"missing_flat_ground_base={round(_g_run, 1)}mm<{round(0.65 * (_smax_a - _smin_a), 1)}mm"))
                    elif (_smax_a - _smin_a) >= 100.0 and _g_ivs:
                        _rear_oh = _g_ivs[0][0] - _smin_a
                        if _rear_oh > max(8.0, 0.05 * (_smax_a - _smin_a)):
                            _pedestal_hits.append((_si, f"rear_cantilever_flap_overhang={round(_rear_oh, 1)}mm_past_ground_base_drop_rear_vertical_wall_all_the_way_to_Z=0_at_rear_edge"))
                    _z_ped_cap = min(_zend - 1.0, bb.zmin + 0.40 * bb.zlen)
                    for _psi, _pplanes in _solid_planes:
                        for (_hnx, _hny, _hnz), _hfv in _pplanes:
                            if _hnz <= 0.95:
                                continue
                            _hz = [_vz for _, _, _vz in _hfv]
                            _zf = 0.5 * (min(_hz) + max(_hz))
                            _hs = [_vx * _ux + _vy * _uy for _vx, _vy, _ in _hfv]
                            _hspan = max(_hs) - min(_hs)
                            if _zf >= bb.zmax - 2.5 and (_smax_a - _smin_a) >= 120.0 and _hspan > 0.22 * (_smax_a - _smin_a):
                                _pedestal_hits.append((_psi, f"top_plateau={round(_hspan,1)}mm"))
                                break
                            if not (bb.zmin + 1.5 < _zf < _z_ped_cap):
                                continue
                            if _hspan >= 6.0 and (min(_hs) <= _smin_a + 5.0 or max(_hs) >= _smax_a - 5.0):
                                _hs_a, _hs_b = min(_hs), max(_hs)
                                _mated_cover = False
                                for _osi, _oplanes in _solid_planes:
                                    if _osi == _psi:
                                        continue
                                    for (_onx, _ony, _onz), _ofv in _oplanes:
                                        if _onz >= -0.95:
                                            continue
                                        _ozf = 0.5 * (min(_vz for _, _, _vz in _ofv) + max(_vz for _, _, _vz in _ofv))
                                        if abs(_ozf - _zf) <= 0.6:
                                            _ohs = [_vx * _ux + _vy * _uy for _vx, _vy, _ in _ofv]
                                            if max(0.0, min(_hs_b, max(_ohs)) - max(_hs_a, min(_ohs))) >= 0.75 * _hspan:
                                                _mated_cover = True
                                                break
                                    if _mated_cover:
                                        break
                                if _mated_cover:
                                    continue
                                _pedestal_hits.append((_psi, round(_zf, 1)))
                                break
                    _w_ext_x = bb.xlen < bb.ylen
                    _w_ext_v = bb.xlen if _w_ext_x else bb.ylen
                    if not _pedestal_hits and _w_ext_v <= 80.0 and n_solids in (2, 3, 4):
                        _tot_u_span = _smax_a - _smin_a
                        _max_part_u = max(
                            (bbs[_kpi].ylen if _w_ext_x else bbs[_kpi].xlen)
                            for _kpi in range(n_solids)
                        )
                        if _tot_u_span >= 120.0 and _max_part_u < 0.72 * _tot_u_span:
                            _pedestal_hits.append((_si, f"undersized_main_cradle_span={round(_max_part_u, 1)}mm<{round(0.72 * _tot_u_span, 1)}mm_span_main_cradle_across_central_76_to_100_pct_of_length"))
                        for _isi in range(n_solids):
                            if _pedestal_hits:
                                break
                            _iw_v = bbs[_isi].xlen if _w_ext_x else bbs[_isi].ylen
                            if _iw_v < 0.85 * _w_ext_v:
                                _pedestal_hits.append((_isi, f"partial_width_window_key={round(_iw_v, 1)}mm<{round(0.85 * _w_ext_v, 1)}mm_need_full_width_ramp_insert"))
                                break
                            _isi_on_ramp = any(
                                (float(_iv.X) * _nslope[0] + float(_iv.Y) * _nslope[1] + float(_iv.Z) * _nslope[2]) >= _d0 - 2.5
                                for _iv in solids[_isi].Vertices()
                            )
                            if not _isi_on_ramp:
                                _pedestal_hits.append((_isi, "insert_buried_inside_window_below_ramp"))
                                break
        if _sloped_hits:
            _sdesc = [f"{names[h[0]]}({h[1]})" for h in _sloped_hits[:4]]
            issues.append({
                "sev": "err",
                "code": "SLOPED_REST_NO_RETENTION_LIP",
                "targets": [names[h[0]] for h in _sloped_hits[:6]],
                "fix": (
                    f"Sloped resting surface has missing or obtuse-angle front retention lip at its downhill end: "
                    f"{'; '.join(_sdesc)}; make the inner catching wall rise >=14-25 mm at a PERPENDICULAR (90 deg) "
                    "or ACUTE/VERTICAL (<=90 deg) interior angle to the sloped plane as a real 4-corner finite-thickness lug (~8-12 mm wide x >=14-16 mm above the ramp—NEVER an obtuse >95 deg outward ramp and NEVER 3 collinear 0-thickness vertices on the front edge!)."
                ),
            })
        if _mid_slope_hits:
            _mdesc = [
                f"{names[h[0]]}({h[1] if isinstance(h[1], str) else f'+{h[1]}mm_above_slope'})"
                for h in _mid_slope_hits[:4]
            ]
            issues.append({
                "sev": "err",
                "code": "MID_SLOPE_OBSTRUCTION",
                "targets": sorted({names[h[0]] for h in _mid_slope_hits[:6]}),
                "fix": (
                    f"Sloped resting plane is interrupted mid-span by a protruding step or an interior cutout breaching through the sloped surface ({'; '.join(_mdesc)}); "
                    "start the diagonal ramp DIRECTLY from the top rear crest elevation Z = H (e.g. (0, H) -> (x_crest, H) -> (x_lip_inner, z_ramp_front) with ZERO vertical drop step at the rear before starting the slope!), "
                    "keep ONE single continuous coplanar sloped plane down to ONE front retaining lip at the downhill nose, keep any interior lightening window >=10-15 mm strictly below the sloped plane, and inlay any modular inserts 0 mm flush."
                ),
            })
        if _pedestal_hits:
            _pdesc = [f"{names[h[0]]}(step_z={h[1]}mm)" for h in _pedestal_hits[:4]]
            issues.append({
                "sev": "err",
                "code": "PROTRUDING_WEDGE_PEDESTAL",
                "targets": sorted({names[h[0]] for h in _pedestal_hits[:6]}),
                "fix": (
                    f"Sloped wedge/stand has awkward protruding foot/ledge pedestal(s), wide top plateau, or sharp front beak ahead of the retaining lip: {'; '.join(_pdesc)}; "
                    "extrude one clean continuous outer wedge silhouette with a full-length flat bottom base face resting continuously on Z=0 across >=80-100% of the fore-aft footprint (never an elevated diving-board arch on thin knife-edges!), a vertical front nose face rising directly into the front retaining lip right at the downhill leading edge (zero protruding beak ahead of the lip!), an enclosed interior triangular lightening window, and full target height at the rear crest."
                ),
            })
    except Exception:
        pass

if mode == "assembly" and n_solids >= 2 and not no_stability and not pair_check_capped:
    z_floor_chk = bb.zmin
    hanging_solids = []
    for i in range(n_solids):
        bi = bbs[i]
        nbrs = adj[i]
        if not nbrs:
            continue
        if bi.zlen <= 30.0 and max(bi.xlen, bi.ylen) <= 30.0 and len(nbrs) == 1:
            bj = bbs[next(iter(nbrs))]
            if (
                bj.zmin > z_floor_chk + 5.0
                and bj.zlen >= 15.0
                and bj.zlen < 0.5 * bb.zlen
                and bi.zmin <= bj.zmin + 5.0
                and bi.zmax <= bj.zmin + 0.45 * bj.zlen
            ):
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
            if _horn_h > 65.0 and _horn_h > 0.08 * bb.zlen:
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
    # Detect legs whose upper ends/shoulders protrude outside the exact 2D XY boundary of the top seat/table panel
    _top_panels = [
        i for i in range(n_solids)
        if bbs[i].zmin >= bb.zmin + 0.65 * bb.zlen
        and bbs[i].zmax >= bb.zmax - 1.0
        and bbs[i].zlen <= 60.0
        and min(bbs[i].xlen, bbs[i].ylen) >= 180.0
    ]
    if len(_top_panels) == 1:
        _ti = _top_panels[0]
        _t_pts = sample_solid_xy_points(solids[_ti], samples_per_edge=24)
        _t_hull = convex_hull_2d(_t_pts)
        if len(_t_hull) >= 3:
            _protruding_legs = []
            for j in range(n_solids):
                if j == _ti:
                    continue
                bj = bbs[j]
                if bj.zmin <= z_floor_chk + 1.5 and bj.zmax >= bbs[_ti].zmin - 2.0 and bj.zmax <= bbs[_ti].zmax + 2.0 and max(bj.xlen, bj.ylen) <= 150.0:
                    _top_v = sample_solid_xy_points(solids[j], z_low=bbs[_ti].zmin - 10.0, z_high=bj.zmax + 1.0, samples_per_edge=12)
                    if _top_v and any(not point_in_convex_hull_mm(pt, _t_hull, tol_mm=1.2) for pt in _top_v):
                        _protruding_legs.append(j)
            if _protruding_legs:
                issues.append({
                    "sev": "err",
                    "code": "LEG_TOP_OUTSIDE_SEAT_HULL",
                    "targets": [names[j] for j in _protruding_legs[:6]],
                    "fix": (
                        f"Leg solid(s) {[names[j] for j in _protruding_legs[:6]]} have upper ends/shoulders protruding outside the XY boundary of top panel {names[_ti]}; "
                        "inset the leg tops cleanly underneath the top panel's XY outline and splay the legs outward toward the floor for anti-tipping stability."
                    ),
                })
    # Detect horizontal stretchers/rails that overshoot past upright legs into empty space or only anchor to 1 upright
    _uprights = {
        _u for _u in range(n_solids)
        if bbs[_u].zmin <= z_floor_chk + 2.0
        and bbs[_u].zlen >= 0.45 * bb.zlen
        and max(bbs[_u].xlen, bbs[_u].ylen) <= 0.45 * max(bb.xlen, bb.ylen)
    }
    if len(_uprights) >= 3 and bb.zlen >= 350.0:
        _protruding_stretchers = []
        for _ri in range(n_solids):
            if _ri in _uprights:
                continue
            _rbb = bbs[_ri]
            if not (
                _rbb.zmin > z_floor_chk + 25.0
                and _rbb.zmax < bb.zmax - 35.0
                and _rbb.zlen <= 90.0
                and math.hypot(_rbb.xlen, _rbb.ylen) >= 2.5 * _rbb.zlen
                and abs(raw_vols[_ri]) <= 2.5 * (max(_rbb.zlen, 8.0) ** 2) * math.hypot(_rbb.xlen, _rbb.ylen)
            ):
                continue
            if not (adj[_ri] & _uprights):
                continue
            _rests_on_bearer = any(
                _nj not in _uprights and bbs[_nj].zmax <= _rbb.zmin + 1.0 and bbs[_nj].zmin < _rbb.zmin - 1.0
                for _nj in adj[_ri]
            )
            if _rests_on_bearer:
                continue
            _up_pts = []
            _sec_pts = []
            _z_rmid = 0.5 * (_rbb.zmin + _rbb.zmax)
            for _u in _uprights:
                _up_pts.extend(sample_solid_xy_points(solids[_u], z_low=_rbb.zmin - 8.0, z_high=_rbb.zmax + 8.0, samples_per_edge=12))
                try:
                    from OCP.BRepAdaptor import BRepAdaptor_Curve as _BAC_U
                    from OCP.BRepAlgoAPI import BRepAlgoAPI_Section as _BAS_U
                    from OCP.gp import gp_Dir as _gp_DU, gp_Pln as _gp_PlU, gp_Pnt as _gp_PnU
                    _usec = _BAS_U(solids[_u].wrapped, _gp_PlU(_gp_PnU(0.0, 0.0, _z_rmid), _gp_DU(0.0, 0.0, 1.0)), False)
                    _usec.Build()
                    if _usec.IsDone():
                        for _ue in cq.Shape.cast(_usec.Shape()).Edges():
                            _uc = _BAC_U(_ue.wrapped)
                            _uu0, _uu1 = float(_uc.FirstParameter()), float(_uc.LastParameter())
                            if math.isfinite(_uu0) and math.isfinite(_uu1):
                                for _uk in range(16):
                                    _up = _uc.Value(_uu0 + (_uu1 - _uu0) * _uk / 15.0)
                                    _sec_pts.append((float(_up.X()), float(_up.Y())))
                except Exception:
                    pass
            _use_exact_sec = len(_sec_pts) >= 9
            _up_hull = convex_hull_2d(_sec_pts if _use_exact_sec else (_up_pts + _sec_pts))
            _st_tol = 1.2 if _use_exact_sec else 3.5
            _r_pts = sample_solid_xy_points(solids[_ri], samples_per_edge=8)
            _st_touched = sorted(adj[_ri] & _uprights)
            _st_outside = len(_up_hull) >= 3 and any(not point_in_convex_hull_mm(pt, _up_hull, tol_mm=_st_tol) for pt in _r_pts)
            if len(_st_touched) < 2 or _st_outside:
                _protruding_stretchers.append((_ri, _st_touched, _st_outside))
        if _protruding_stretchers:
            _st_msgs = []
            _up_spans_desc = [
                f"{names[_u]}[x:{bbs[_u].xmin:.1f}..{bbs[_u].xmax:.1f},y:{bbs[_u].ymin:.1f}..{bbs[_u].ymax:.1f}]"
                for _u in sorted(_uprights)[:4]
            ]
            for _ri, _st_touched, _st_outside in _protruding_stretchers[:4]:
                if len(_st_touched) < 2 and not _st_outside:
                    _st_msgs.append(
                        f"{names[_ri]}{_fmt_bb(_ri)} touches only {len(_st_touched)} upright(s) {[names[_u] for _u in _st_touched]} "
                        f"(shortfall gap to opposite upright among {_up_spans_desc}; check clear inner-span arithmetic—between uprights at [0..w] and [W..W+w], clear inner span is W - w, NOT W - 2*w!)"
                    )
                else:
                    _st_msgs.append(f"{names[_ri]}{_fmt_bb(_ri)} protrudes outside upright perimeter at z={0.5 * (bbs[_ri].zmin + bbs[_ri].zmax):.1f}mm")
            issues.append({
                "sev": "err",
                "code": "PROTRUDING_STRETCHER_STUB",
                "targets": [names[_t[0]] for _t in _protruding_stretchers[:6]],
                "fix": (
                    f"Horizontal stretcher/rail joinery defect: {'; '.join(_st_msgs)}. "
                    "Every horizontal cross-rail/stretcher must butt 0 mm flush against TWO distinct upright legs without falling short or protruding past outer leg faces "
                    "(on splayed legs, interpolate leg centerlines P_a(stretcher_z) and P_b(stretcher_z) AT z = stretcher_z—NEVER use z = 0 foot radius leg_spread!—center at midpoint 0.5*(P_a(z)+P_b(z)), and trim rail ends 0 mm flush via .cut(leg_a).cut(leg_b))."
                ),
            })
        if len(_uprights) >= 4:
            _up_xmin = min(bbs[_u].xmin for _u in _uprights)
            _up_xmax = max(bbs[_u].xmax for _u in _uprights)
            _up_ymin = min(bbs[_u].ymin for _u in _uprights)
            _up_ymax = max(bbs[_u].ymax for _u in _uprights)
            _overhang_slats = []
            for _si_b in range(n_solids):
                if _si_b in _uprights:
                    continue
                _sbb = bbs[_si_b]
                if _sbb.zlen > 40.0 or max(_sbb.xlen, _sbb.ylen) < 0.60 * min(bb.xlen, bb.ylen):
                    continue
                _on_bearer = any(
                    _nj not in _uprights and bbs[_nj].zmax <= _sbb.zmin + 1.0 and bbs[_nj].zmin < _sbb.zmin - 1.0
                    for _nj in adj[_si_b]
                )
                if not _on_bearer:
                    continue
                _oxl, _oxr = max(0.0, _up_xmin - _sbb.xmin), max(0.0, _sbb.xmax - _up_xmax)
                _oyl, _oyr = max(0.0, _up_ymin - _sbb.ymin), max(0.0, _sbb.ymax - _up_ymax)
                if abs(_oxl - _oxr) > 2.5 or abs(_oyl - _oyr) > 2.5 or (_sbb.zmax < bb.zmax - 15.0 and max(_oxl, _oxr, _oyl, _oyr) > 1.5):
                    _overhang_slats.append((_si_b, _oxl, _oxr, _oyl, _oyr))
            if _overhang_slats:
                _s0, _oxl0, _oxr0, _oyl0, _oyr0 = _overhang_slats[0]
                issues.append({
                    "sev": "err",
                    "code": "OVERHANGING_TIER_SLATS",
                    "targets": [names[_t[0]] for _t in _overhang_slats[:6]],
                    "fix": (
                        f"Horizontal tier/shelf slat(s) (e.g. {names[_s0]}{_fmt_bb(_s0)}) protrude outside or asymmetrically overhang the upright side frames "
                        f"[x:{_up_xmin:.1f}..{_up_xmax:.1f}, y:{_up_ymin:.1f}..{_up_ymax:.1f}] (overhang_x={_oxl0:.1f}/{_oxr0:.1f}mm, overhang_y={_oyl0:.1f}/{_oyr0:.1f}mm); "
                        "set left and right side frames' outer-to-outer span to match the full assembly width (e.g. left frame at x=0..t and right frame at x=outer_width-t..outer_width) "
                        "so all transverse slats sit symmetrically centered and terminate 0 mm flush inside/with the side frames."
                    ),
                })
            if bb.zlen >= 1000.0:
                _peer_mids = [
                    sorted([bbs[_k].xlen, bbs[_k].ylen, bbs[_k].zlen])[1]
                    for _k in range(n_solids)
                    if _k not in _uprights
                    and max(bbs[_k].xlen, bbs[_k].ylen) >= 150.0
                    and sorted([bbs[_k].xlen, bbs[_k].ylen, bbs[_k].zlen])[1] <= 80.0
                ]
                _ref_bw = max(_peer_mids, default=0.0)
                if _ref_bw >= 22.0:
                    _thin_xrails = []
                    for _xr in range(n_solids):
                        if _xr in _uprights or not (adj[_xr] & _uprights):
                            continue
                        _xdims = sorted([bbs[_xr].xlen, bbs[_xr].ylen, bbs[_xr].zlen])
                        if _xdims[2] >= 300.0 and _xdims[1] <= 15.0 and _xdims[1] <= 1.25 * _xdims[0] and _xdims[1] <= 0.55 * _ref_bw:
                            _thin_xrails.append((_xr, _xdims[0], _xdims[1]))
                    if _thin_xrails:
                        issues.append({
                            "sev": "err",
                            "code": "UNDERSIZED_CROSS_RAIL_SECTION",
                            "targets": [names[_t[0]] for _t in _thin_xrails[:6]],
                            "fix": (
                                f"Horizontal cross-rail(s) {[names[_t[0]] for _t in _thin_xrails[:4]]} use an undersized {_thin_xrails[0][1]:.0f}x{_thin_xrails[0][2]:.0f}mm square rod section "
                                f"while peer timber boards use {_ref_bw:.0f}mm board width; build all uprights, side rails, and horizontal cross-rails from the full rectangular board stock "
                                f"(board_thickness x board_width, orienting horizontal cross-rails vertically on-edge with dz = board_width)."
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
        _s0 = unsupported_slats[0]
        _cand_rails = [
            f"{names[_rj]}{_fmt_bb(_rj)}"
            for _rj in range(n_solids)
            if _rj != _s0 and abs(bbs[_rj].zmax - bbs[_s0].zmin) <= 2.5 and bbs[_rj].zlen >= 8.0
        ][:4]
        _rail_hint = f" Nearby rails ending near z={bbs[_s0].zmin:.1f}mm: {', '.join(_cand_rails)} — span slats across full outer width [0..W] ON TOP of both side rails (never trim rail-bearing ends off interior slats; if notching around corner uprights, cut ONLY the 4 corner upright solids via .cut(upright)!)." if _cand_rails else ""
        issues.append({
            "sev": "err",
            "code": "UNSUPPORTED_HORIZONTAL_SLAT",
            "targets": [names[i] for i in unsupported_slats[:8]],
            "fix": (
                f"Flat horizontal slat(s)/bearer(s) with zero underside bearing support: {'; '.join(u_desc)} "
                "(only butt-touching vertical side walls); seat flat horizontal slats ON TOP of supporting rails/legs "
                f"(slat.zmin == rail.zmax with >=10 mm XY bearing overlap) or mortise/tenon bearers into posts.{_rail_hint}"
            ),
        })
    try:
        if bb.zlen >= 400.0 and n_solids >= 3:
            _g_solids = [i for i in range(n_solids) if bbs[i].zmin <= z_floor_chk + 2.0]
            if len(_g_solids) >= 3:
                _g_xy = []
                for _gi in _g_solids:
                    _g_xy.extend(sample_solid_xy_points(solids[_gi], z_low=None, z_high=z_floor_chk + 5.0, samples_per_edge=16))
                _top_cut = bb.zmax - min(60.0, 0.15 * bb.zlen)
                _t_xy = []
                for _si in range(n_solids):
                    if bbs[_si].zmax < _top_cut:
                        continue
                    _t_xy.extend(sample_solid_xy_points(solids[_si], z_low=_top_cut, z_high=None, samples_per_edge=16))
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
    # Detect single-deck slatted frame seating with 3 fore-aft rails per side where front uprights were truncated or bearer rails shifted out of the side-frame plane
    try:
        if n_solids >= 16 and bb.zlen >= 550.0:
            _up4 = [
                _ui for _ui in range(n_solids)
                if bbs[_ui].zmin <= z_floor_chk + 2.0
                and bbs[_ui].zlen >= 0.45 * bb.zlen
                and max(bbs[_ui].xlen, bbs[_ui].ylen) <= 80.0
            ]
            if len(_up4) == 4:
                for _lat_is_x in (True, False):
                    _u_lat = [0.5 * (bbs[_u].xmin + bbs[_u].xmax) if _lat_is_x else 0.5 * (bbs[_u].ymin + bbs[_u].ymax) for _u in _up4]
                    _lat_min, _lat_max = min(_u_lat), max(_u_lat)
                    if _lat_max - _lat_min < 240.0:
                        continue
                    _left_ups = [_u for _u, _c in zip(_up4, _u_lat) if abs(_c - _lat_min) <= 35.0]
                    _right_ups = [_u for _u, _c in zip(_up4, _u_lat) if abs(_c - _lat_max) <= 35.0]
                    if len(_left_ups) != 2 or len(_right_ups) != 2:
                        continue
                    _deck_slats = [
                        _si for _si in range(n_solids)
                        if _si not in _up4 and bbs[_si].zlen <= 35.0
                        and ((bbs[_si].xlen >= 0.70 * (_lat_max - _lat_min) and bbs[_si].ylen <= 80.0) if _lat_is_x else (bbs[_si].ylen >= 0.70 * (_lat_max - _lat_min) and bbs[_si].xlen <= 80.0))
                        and 0.30 * bb.zlen <= (bbs[_si].zmax - bb.zmin) <= 0.70 * bb.zlen
                    ]
                    _deck_zs = {round(bbs[_si].zmax / 10.0) * 10.0 for _si in _deck_slats}
                    if len(_deck_slats) >= 6 and len(_deck_zs) == 1:
                        _z_seat = max(bbs[_si].zmax for _si in _deck_slats)
                        _fore_aft_rails = [
                            _ri for _ri in range(n_solids)
                            if _ri not in _up4 and _ri not in _deck_slats
                            and bbs[_ri].zlen <= 60.0
                            and ((bbs[_ri].ylen >= 0.65 * (bb.ylen if _lat_is_x else bb.xlen) and bbs[_ri].xlen <= 60.0) if _lat_is_x else (bbs[_ri].xlen >= 0.65 * bb.xlen and bbs[_ri].ylen <= 60.0))
                        ]
                        if len(_fore_aft_rails) >= 6:
                            _rails_above_seat = [_ri for _ri in _fore_aft_rails if bbs[_ri].zmax >= bb.zmax - 25.0]
                            _rails_at_floor = [_ri for _ri in _fore_aft_rails if bbs[_ri].zmin <= z_floor_chk + 15.0]
                            _short_ups = [_u for _u in _up4 if bbs[_u].zmax < bb.zmax - 20.0]
                            if len(_rails_above_seat) < 2 or len(_rails_at_floor) < 2 or _short_ups:
                                issues.append({
                                    "sev": "err",
                                    "code": "COLLAPSED_SIDE_FRAME_LOOP",
                                    "targets": [names[_i] for _i in (_short_ups + _fore_aft_rails)[:6]],
                                    "fix": (
                                        "Single-seat slatted chair has 3 fore-aft rails per side (lower, under-seat, upper) yet truncates front uprights or crams all side rails at/below seat height; "
                                        "build each left/right side frame as a full-height closed rectangular loop using rectangular strip stock (board_thickness x board_width): "
                                        "all 4 uprights rise to full height (0..board_length), lower_side_rail closes the bottom at z=0, under_seat_rail spans coplanar between front & back uprights below the seat slats, and upper_side_rail caps the top between front & back uprights."
                                    ),
                                })
                            _offset_rails = []
                            for _ri in _fore_aft_rails:
                                _rb = bbs[_ri]
                                _touch_2d_up = 0
                                for _ui in _up4:
                                    _ub = bbs[_ui]
                                    _ox = min(_rb.xmax, _ub.xmax) - max(_rb.xmin, _ub.xmin)
                                    _oy = min(_rb.ymax, _ub.ymax) - max(_rb.ymin, _ub.ymin)
                                    _oz = min(_rb.zmax, _ub.zmax) - max(_rb.zmin, _ub.zmin)
                                    if _oz > 2.0 and ((abs(_ox) <= 0.6 and _oy > 3.0) or (abs(_oy) <= 0.6 and _ox > 3.0)):
                                        _touch_2d_up += 1
                                if _touch_2d_up < 2:
                                    _offset_rails.append(_ri)
                            if _offset_rails:
                                issues.append({
                                    "sev": "err",
                                    "code": "OFFSET_SIDE_FRAME_BEARER",
                                    "targets": [names[_ri] for _ri in _offset_rails[:4]],
                                    "fix": (
                                        f"Fore-aft side/bearer rail(s) {[names[_ri] for _ri in _offset_rails[:4]]} fail to form 2D face contact with both front and back uprights (meeting only along a 1D corner line or detached); "
                                        "either place the rail coplanar between the front and back uprights (sharing X range and mating at Y end faces) or lap it flush against the uprights' inner X faces while extending its Y length across the uprights for 2D cheek overlap."
                                    ),
                                })
                            break
    except Exception:
        pass
    # Detect interior cabinet shelves with vertical end ears inside the bay, or vertical cabinet panels with unfilled mortise slots
    try:
        from OCP.BRepAlgoAPI import BRepAlgoAPI_Common as _BAC_Common
        from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox as _BPM_Box
        from OCP.gp import gp_Pnt as _gp_Pnt2

        if n_solids >= 4:
            _v_panels = [
                _pi for _pi in range(n_solids)
                if bbs[_pi].zlen >= 150.0
                and min(bbs[_pi].xlen, bbs[_pi].ylen) <= 45.0
                and max(bbs[_pi].xlen, bbs[_pi].ylen) >= 150.0
            ]
            _h_shelves = [
                _si for _si in range(n_solids)
                if _si not in _v_panels
                and bbs[_si].zmin > z_floor_chk + 25.0
                and bbs[_si].zmax < bb.zmax - 25.0
                and bbs[_si].zlen <= 85.0
                and max(bbs[_si].xlen, bbs[_si].ylen) >= 120.0
                and min(bbs[_si].xlen, bbs[_si].ylen) >= 40.0
            ]
            for _si in _h_shelves:
                _sb2 = bbs[_si]
                if min(_sb2.xlen, _sb2.ylen) < 120.0:
                    continue
                _mx, _my = 0.5 * (_sb2.xmin + _sb2.xmax), 0.5 * (_sb2.ymin + _sb2.ymax)
                _probe_box = _BPM_Box(_gp_Pnt2(_mx - 5.0, _my - 0.25 * _sb2.ylen, _sb2.zmin - 1.0), _gp_Pnt2(_mx + 5.0, _my + 0.25 * _sb2.ylen, _sb2.zmax + 1.0)).Shape()
                _cm = _BAC_Common(_probe_box, solids[_si].wrapped)
                if _cm.IsDone():
                    _cm_shape = cq.Shape.cast(_cm.Shape())
                    if abs(_cm_shape.Volume()) > 1.0:
                        _mid_t = _cm_shape.BoundingBox().zlen
                        if _mid_t > 2.0 and _sb2.zlen > 1.30 * _mid_t:
                            issues.append({
                                "sev": "err",
                                "code": "PROTRUDING_SHELF_END_EARS",
                                "targets": [names[_si]],
                                "fix": (
                                    f"Horizontal interior shelf {names[_si]} has vertical bump/ear protrusions (overall zlen={_sb2.zlen:.1f}mm vs mid-span thickness {_mid_t:.1f}mm); "
                                    "keep the shelf top and bottom surfaces completely flat (zlen == shelf_thickness) across the storage bay and extend flat horizontal tenons outward from its ends into matching mortises in the bordering vertical panels."
                                ),
                            })
            if _v_panels and _h_shelves:
                _unfilled_panels = []
                for _pi in _v_panels:
                    _pb = bbs[_pi]
                    for _si in _h_shelves:
                        if _si not in adj[_pi]:
                            continue
                        _sb2 = bbs[_si]
                        _zlo = max(_pb.zmin + 5.0, _sb2.zmin - 20.0)
                        _zhi = min(_pb.zmax - 5.0, _sb2.zmax + 20.0)
                        if _zhi - _zlo < 8.0:
                            continue
                        _band = _BPM_Box(_gp_Pnt2(_pb.xmin, _pb.ymin, _zlo), _gp_Pnt2(_pb.xmax, _pb.ymax, _zhi)).Shape()
                        _full_v = _pb.xlen * _pb.ylen * (_zhi - _zlo)
                        _p_cm = _BAC_Common(_band, solids[_pi].wrapped)
                        if not _p_cm.IsDone():
                            continue
                        _p_vol = abs(cq.Shape.cast(_p_cm.Shape()).Volume())
                        _miss_v = _full_v - _p_vol
                        if _miss_v >= 1200.0:
                            _ten_v = 0.0
                            for _oj in range(n_solids):
                                if _oj == _pi or bbs[_oj].zmax < _zlo or bbs[_oj].zmin > _zhi:
                                    continue
                                if bbs[_oj].xmax <= _pb.xmin + 0.05 or bbs[_oj].xmin >= _pb.xmax - 0.05 or bbs[_oj].ymax <= _pb.ymin + 0.05 or bbs[_oj].ymin >= _pb.ymax - 0.05:
                                    continue
                                _o_cm = _BAC_Common(_band, solids[_oj].wrapped)
                                if _o_cm.IsDone():
                                    _ten_v += abs(cq.Shape.cast(_o_cm.Shape()).Volume())
                            if _ten_v < 0.60 * _miss_v:
                                _unfilled_panels.append((_pi, _ten_v / max(_miss_v, 1e-6)))
                                break
                if _unfilled_panels:
                    issues.append({
                        "sev": "err",
                        "code": "UNFILLED_PANEL_MORTISE_SLOT",
                        "targets": [names[_p[0]] for _p in _unfilled_panels[:6]],
                        "fix": (
                            f"Vertical cabinet panel(s) {[names[_p[0]] for _p in _unfilled_panels[:4]]} have unfilled mortise slots/notches near shelf height "
                            f"(tenon fill={min(_p[1] for _p in _unfilled_panels):.0%}<60%); "
                            "extend shelf tenons outward into the vertical panel's [x, x+thickness] domain (x0 - tenon_depth and x1, NEVER inward inside the bay!), and use blind mortises on outer exterior side walls unless filled 100% flush by through-tenons."
                        ),
                    })
    except Exception:
        pass
    # Detect circular/polygonal stools with dead-vertical legs (<2.2 deg outward splay) or oversized centered mortises breaking out leg walls
    try:
        from OCP.BRepAlgoAPI import BRepAlgoAPI_Common as _BAC_Leg
        from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox as _BPM_Leg
        from OCP.gp import gp_Pnt as _gp_PntL

        if len(_top_panels) == 1 and bb.zlen >= 350.0:
            _ti2 = _top_panels[0]
            _tb2 = bbs[_ti2]
            _thull2 = convex_hull_2d(sample_solid_xy_points(solids[_ti2], samples_per_edge=24))
            if 0.45 * (_tb2.xlen * _tb2.ylen) <= hull_area_2d(_thull2) < 0.86 * (_tb2.xlen * _tb2.ylen):
                _slegs = [
                    _li for _li in range(n_solids)
                    if _li != _ti2 and bbs[_li].zmin <= z_floor_chk + 2.0
                    and bbs[_li].zmax >= _tb2.zmin - 2.0
                    and max(bbs[_li].xlen, bbs[_li].ylen) <= 130.0
                ]
                if 3 <= len(_slegs) <= 6:
                    _scx, _scy = 0.5 * (_tb2.xmin + _tb2.xmax), 0.5 * (_tb2.ymin + _tb2.ymax)
                    _under_splayed = []
                    for _li in _slegs:
                        _pts_hi = sample_solid_xy_points(solids[_li], z_low=_tb2.zmin - 22.0, z_high=_tb2.zmin - 4.0, samples_per_edge=12)
                        _pts_lo = sample_solid_xy_points(solids[_li], z_low=z_floor_chk, z_high=z_floor_chk + 18.0, samples_per_edge=12)
                        if _pts_hi and _pts_lo:
                            _cx_hi = 0.5 * (min(p[0] for p in _pts_hi) + max(p[0] for p in _pts_hi))
                            _cy_hi = 0.5 * (min(p[1] for p in _pts_hi) + max(p[1] for p in _pts_hi))
                            _cx_lo = 0.5 * (min(p[0] for p in _pts_lo) + max(p[0] for p in _pts_lo))
                            _cy_lo = 0.5 * (min(p[1] for p in _pts_lo) + max(p[1] for p in _pts_lo))
                            _dr = math.hypot(_cx_lo - _scx, _cy_lo - _scy) - math.hypot(_cx_hi - _scx, _cy_hi - _scy)
                            if _dr < 0.038 * (_tb2.zmin - z_floor_chk):
                                _under_splayed.append((_li, _dr))
                    if _under_splayed:
                        issues.append({
                            "sev": "err",
                            "code": "INSUFFICIENT_STOOL_LEG_SPLAY",
                            "targets": [names[_p[0]] for _p in _under_splayed],
                            "fix": (
                                f"Circular/polygonal stool legs {[names[_p[0]] for _p in _under_splayed]} are nearly vertical "
                                f"(outward radial foot expansion={min(_p[1] for _p in _under_splayed):.1f}mm < {0.038*(_tb2.zmin-z_floor_chk):.1f}mm); "
                                "inset top leg sockets to ~62-72% of seat radius and splay legs visibly outward (~4-7 deg) toward ~85-92% of seat radius at z=0 (keeping overall XY bbox within target seat width)."
                            ),
                        })
        if len(_uprights) >= 3 and bb.zlen >= 350.0:
            _gouged_legs = []
            for _li in sorted(_uprights):
                _lb = bbs[_li]
                if max(_lb.xlen, _lb.ylen) > 120.0:
                    continue
                _mid_rails = [
                    _ri for _ri in adj[_li]
                    if _ri not in _uprights
                    and bbs[_ri].zmin > _lb.zmin + 35.0
                    and bbs[_ri].zmax < _lb.zmax - 35.0
                    and bbs[_ri].zlen <= 70.0
                ]
                for _ri in _mid_rails:
                    _zlo, _zhi = bbs[_ri].zmin, bbs[_ri].zmax
                    _bh = _zhi - _zlo
                    if _bh < 4.0:
                        continue
                    _b_lo = _BPM_Leg(_gp_PntL(_lb.xmin - 1.0, _lb.ymin - 1.0, _zlo - 7.0), _gp_PntL(_lb.xmax + 1.0, _lb.ymax + 1.0, _zlo - 5.0)).Shape()
                    _b_hi = _BPM_Leg(_gp_PntL(_lb.xmin - 1.0, _lb.ymin - 1.0, _zhi + 5.0), _gp_PntL(_lb.xmax + 1.0, _lb.ymax + 1.0, _zhi + 7.0)).Shape()
                    _b_mid = _BPM_Leg(_gp_PntL(_lb.xmin - 1.0, _lb.ymin - 1.0, _zlo), _gp_PntL(_lb.xmax + 1.0, _lb.ymax + 1.0, _zhi)).Shape()
                    _c_lo, _c_hi, _c_mid = _BAC_Leg(_b_lo, solids[_li].wrapped), _BAC_Leg(_b_hi, solids[_li].wrapped), _BAC_Leg(_b_mid, solids[_li].wrapped)
                    if _c_lo.IsDone() and _c_hi.IsDone() and _c_mid.IsDone():
                        _a_lo = abs(cq.Shape.cast(_c_lo.Shape()).Volume()) / 2.0
                        _a_hi = abs(cq.Shape.cast(_c_hi.Shape()).Volume()) / 2.0
                        _uncut_v = 0.5 * (_a_lo + _a_hi) * _bh
                        _act_v = abs(cq.Shape.cast(_c_mid.Shape()).Volume())
                        if _uncut_v > 500.0 and _act_v < 0.65 * _uncut_v:
                            _gouged_legs.append((_li, _act_v / _uncut_v))
                            break
            if _gouged_legs:
                issues.append({
                    "sev": "err",
                    "code": "OVERSIZED_OR_THROUGH_LEG_MORTISE",
                    "targets": [names[_p[0]] for _p in _gouged_legs[:6]],
                    "fix": (
                        f"Leg solid(s) {[names[_p[0]] for _p in _gouged_legs[:4]]} have >35% of their cross-section gouged out at stretcher height "
                        f"(remaining={min(_p[1] for _p in _gouged_legs):.0%}<65%), causing mortise slots to break out the outer leg surface; "
                        "never center a wide .rect() mortise cutter on the leg axis—offset blind mortises strictly onto the inward stretcher-facing side (depth <= 45% of leg width/diameter) and trim stretcher shoulders against the leg outer surface."
                    ),
                })
    except Exception:
        pass
    # Detect vertical chair/table/stool legs whose full-width shoulder stops below the seat/top underside leaving an exposed narrow tenon neck
    try:
        from OCP.BRepAlgoAPI import BRepAlgoAPI_Common as _BAC_Neck
        from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox as _BPM_Neck
        from OCP.gp import gp_Pnt as _gp_PntN

        if bb.zlen >= 350.0 and n_solids >= 4:
            _deck_panels = [
                _di for _di in range(n_solids)
                if 0.32 * bb.zlen <= (bbs[_di].zmax - bb.zmin) <= 1.01 * bb.zlen
                and bbs[_di].zlen <= 65.0
                and min(bbs[_di].xlen, bbs[_di].ylen) >= 180.0
            ]
            for _di in _deck_panels:
                _db = bbs[_di]
                if _db.zmin < z_floor_chk + 150.0:
                    continue
                _hover_legs = []
                for _li in range(n_solids):
                    if _li == _di:
                        continue
                    _lb = bbs[_li]
                    if not (_lb.zmin <= z_floor_chk + 2.0 and _db.zmin - 2.0 <= _lb.zmax <= _db.zmax + 2.0 and min(_lb.xlen, _lb.ylen) <= 140.0):
                        continue
                    _b_neck = _BPM_Neck(_gp_PntN(_lb.xmin - 1.0, _lb.ymin - 1.0, _db.zmin - 5.0), _gp_PntN(_lb.xmax + 1.0, _lb.ymax + 1.0, _db.zmin - 3.0)).Shape()
                    _b_shaft = _BPM_Neck(_gp_PntN(_lb.xmin - 1.0, _lb.ymin - 1.0, _db.zmin - 32.0), _gp_PntN(_lb.xmax + 1.0, _lb.ymax + 1.0, _db.zmin - 30.0)).Shape()
                    _cn, _cs = _BAC_Neck(_b_neck, solids[_li].wrapped), _BAC_Neck(_b_shaft, solids[_li].wrapped)
                    if _cn.IsDone() and _cs.IsDone():
                        _an = abs(cq.Shape.cast(_cn.Shape()).Volume()) / 2.0
                        _as = abs(cq.Shape.cast(_cs.Shape()).Volume()) / 2.0
                        if _as > 100.0 and _an < 0.80 * _as:
                            _hover_legs.append((_li, _an / _as))
                if _hover_legs:
                    issues.append({
                        "sev": "err",
                        "code": "HOVERING_LEG_TENON_NECK",
                        "targets": [names[_p[0]] for _p in _hover_legs[:6]],
                        "fix": (
                            f"Leg solid(s) {[names[_p[0]] for _p in _hover_legs[:4]]} step down to a narrower tenon neck below the underside (z={_db.zmin:.1f}mm) of panel {names[_di]} "
                            f"(neck/shaft area={min(_p[1] for _p in _hover_legs):.0%}<80%); "
                            "extend the full-width leg shaft all the way up to z == panel.zmin (0 mm flush shoulder bearing!) and project the tenon upward from panel.zmin to panel.zmin + tenon_length inside the blind underside socket."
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
    timeout: int = 120,
) -> dict[str, Any]:
    """Run static AST audit + dynamic CadQuery/OCCT probe on a script."""
    path = Path(script_path)
    eff_bbox_tol = 0.058 if bbox_tol is None else float(bbox_tol)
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
    parser.add_argument("--timeout", type=int, default=120, help="Subprocess timeout in seconds.")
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
