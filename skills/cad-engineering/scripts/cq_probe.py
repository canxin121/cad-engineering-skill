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


def write_out(payload):
    out_json.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


try:
    import cadquery as cq
    from OCP.BRep import BRep_Tool
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.BRepCheck import BRepCheck_Analyzer
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape
    from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE
    from OCP.TopExp import TopExp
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
    for idx in range(1, em.Extent() + 1):
        edge = TopoDS.Edge_s(em.FindKey(idx))
        if BRep_Tool.Degenerated_s(edge):
            continue
        n_faces = em.FindFromIndex(idx).Extent()
        if n_faces < 2:
            open_edges += 1
        elif n_faces > 2:
            non_manifold_edges += 1
    return open_edges, non_manifold_edges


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
ns = {
    "__name__": "__main__",
    "__file__": str(code_path),
    "cq": cq,
    "cadquery": cq,
    "math": math,
    "show_object": lambda *a, **kw: None,
}
try:
    exec(compile(code, str(code_path), "exec"), ns, ns)
except Exception as exc:
    write_out({"kernel_available": True, "exec_ok": False, "error": f"{type(exc).__name__}: {exc}"})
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
inverted_solids = []
unclosed_solids = []
sliver_solids = []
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
    s_open, s_nm = solid_edge_topology(s)
    total_open_edges += s_open
    total_non_manifold_edges += s_nm

    is_flagged = False
    if not s_valid or vol <= 1e-9:
        invalid_solids.append(sname)
        is_flagged = True
    if vol <= 0.0:
        inverted_solids.append(sname)
        is_flagged = True
    if not s_closed or s_open > 0:
        unclosed_solids.append(sname)
        is_flagged = True
    if s_nm > 0:
        is_flagged = True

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

n_solids = len(solids)
if n_solids > 1:
    bbs = [s["_bb"] for s in solid_summaries]
    order = sorted(range(n_solids), key=lambda idx: bbs[idx].xmin)
    contact_candidates = []
    near_candidates = []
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
        try:
            dist_algo = BRepExtrema_DistShapeShape(solids[i].wrapped, solids[j].wrapped)
            gap = float(dist_algo.Value()) if dist_algo.IsDone() and dist_algo.NbSolution() > 0 else 999.0
        except Exception:
            gap = 999.0
        if gap <= 1e-3:
            adj[i].add(j)
            adj[j].add(i)
            flush_contacts += 1
            contact_pairs += 1
        elif gap <= 0.25:
            adj[i].add(j)
            adj[j].add(i)
            clearance_pairs += 1
            contact_pairs += 1
            clearances.append({"pair": [names[i], names[j]], "gap_mm": r4(gap)})
        elif gap <= 2.0:
            near_gaps.append({"pair": [names[i], names[j]], "gap_mm": r4(gap)})

    for i, j in near_candidates[:200]:
        try:
            dist_algo = BRepExtrema_DistShapeShape(solids[i].wrapped, solids[j].wrapped)
            gap = float(dist_algo.Value()) if dist_algo.IsDone() and dist_algo.NbSolution() > 0 else 999.0
        except Exception:
            gap = 999.0
        if gap <= 2.0:
            near_gaps.append({"pair": [names[i], names[j]], "gap_mm": r4(gap)})

    if len(overlap_candidates) > MAX_BOOL_PAIRS:
        pair_check_capped = True
        overlap_candidates = overlap_candidates[:MAX_BOOL_PAIRS]

    for i, j in overlap_candidates:
        try:
            inter = solids[i].intersect(solids[j])
            ivol = sum(float(x.Volume()) for x in inter.Solids())
            min_v = min(abs(raw_vols[i]), abs(raw_vols[j]))
            ratio = ivol / min_v if min_v > 1e-9 else 0.0
            if ratio > max_overlap:
                adj[i].add(j)
                adj[j].add(i)
                overlaps.append({
                    "pair": [names[i], names[j]],
                    "indices": [i, j],
                    "overlap_vol": r4(ivol),
                    "overlap_ratio": round(ratio, 4),
                })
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
    if len(bottom_pts) < 3 and ground_solids:
        for gs in ground_solids:
            gbb = gs["_bb"]
            bottom_pts.extend([
                (gbb.xmin, gbb.ymin),
                (gbb.xmin, gbb.ymax),
                (gbb.xmax, gbb.ymin),
                (gbb.xmax, gbb.ymax),
            ])
    hull = convex_hull_2d(bottom_pts)
    stable_com = point_in_convex_hull((com[0], com[1]), hull)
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
    if not stable_com:
        issues.append({
            "sev": "warn",
            "code": "COM_OUTSIDE_FOOTPRINT",
            "targets": [var_name],
            "fix": (
                f"Center of mass XY {com[:2]} falls outside ground-contact convex hull; "
                "check anti-tipping stability (ignore or pass --no-stability for wall/door-mounted or hanging parts)."
            ),
        })
    if ground_zmin_spread > 0.1:
        issues.append({
            "sev": "warn",
            "code": "GROUND_ZMIN_SPREAD",
            "targets": [s["name"] for s in ground_solids[:6]],
            "fix": f"Ground-contact solids vary in zmin by {ground_zmin_spread} mm (>0.1 mm); align bottom contact plane.",
        })

# Assembly coaxial cylindrical hole/pin pairing statistics (mode == "assembly" and len(solids) >= 2)
coaxial_holes = None
if mode == "assembly" and n_solids >= 2:
    try:
        from OCP.GeomAbs import GeomAbs_Cylinder

        cyl_faces = []
        for s_idx, s in enumerate(solids):
            for f in s.Faces():
                try:
                    surf = BRepAdaptor_Surface(f.wrapped)
                    if surf.GetType() != GeomAbs_Cylinder:
                        continue
                    cyl = surf.Cylinder()
                    rad = float(cyl.Radius())
                    ax = cyl.Axis()
                    loc = ax.Location()
                    d = ax.Direction()
                    origin = (float(loc.X()), float(loc.Y()), float(loc.Z()))
                    adir = (float(d.X()), float(d.Y()), float(d.Z()))
                    fbb = f.BoundingBox()
                    # Project face bbox corners onto axis direction to get axial extent [tmin, tmax]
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
                    cyl_faces.append((s_idx, rad, origin, adir, tmin, tmax))
                except Exception:
                    continue

        n_cyl = len(cyl_faces)
        if n_cyl > 0:
            # Bucket by 0.1 mm radius so abs(r1 - r2) <= 0.05 only compares same or adjacent buckets
            buckets = defaultdict(list)
            for c_idx, entry in enumerate(cyl_faces):
                b_key = int(math.floor(entry[1] / 0.1))
                buckets[b_key].append(c_idx)

            coaxial_pairs = 0
            matched_cyls = set()
            for a_idx, (s1, r1, o1, d1, t1_min, t1_max) in enumerate(cyl_faces):
                b_key = int(math.floor(r1 / 0.1))
                len1 = max(0.0, t1_max - t1_min)
                for nb_key in (b_key - 1, b_key, b_key + 1):
                    for b_idx in buckets.get(nb_key, ()):
                        if b_idx <= a_idx:
                            continue
                        s2, r2, o2, d2, t2_min, t2_max = cyl_faces[b_idx]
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
                        # Align t2 interval to d1's sign if d2 is anti-parallel to d1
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

            coaxial_holes = {
                "cylinder_faces": n_cyl,
                "coaxial_pairs": coaxial_pairs,
                "unmatched_cylinders": n_cyl - len(matched_cyls),
            }
    except Exception:
        coaxial_holes = None

# OCCT OBB, surface counts, and cylinder radius histogram
obb_mm = None
try:
    from OCP.Bnd import Bnd_OBB
    from OCP.BRepBndLib import BRepBndLib
    from OCP.BRepMesh import BRepMesh_IncrementalMesh

    mesh_deflection = max(1e-3, (abs(total_vol) ** (1.0 / 3.0)) * 1e-3)
    BRepMesh_IncrementalMesh(compound.wrapped, mesh_deflection, False, 0.1, True)
    obb = Bnd_OBB()
    BRepBndLib.AddOBB_s(compound.wrapped, obb, True, True, False)
    if not obb.IsVoid():
        obb_mm = [r4(2.0 * obb.XHSize()), r4(2.0 * obb.YHSize()), r4(2.0 * obb.ZHSize())]
except Exception:
    obb_mm = None

surfaces = Counter()
cyl_radii = Counter()
for f in compound.Faces():
    gtype = f.geomType()
    surfaces[gtype] += 1
    if gtype == "CYLINDER":
        try:
            rad = float(BRepAdaptor_Surface(f.wrapped).Cylinder().Radius())
            cyl_radii[round(rad, 2)] += 1
        except Exception:
            pass
cylinder_radius_histogram = [[r, c] for r, c in sorted(cyl_radii.items())]

# STEP & STL export smoke test + STEP round-trip reimport + optional user exports
exported = {}
export_smoke = {"step_ok": False, "stl_ok": False}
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

    if export_smoke["step_ok"]:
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

    try:
        cq.exporters.export(compound, stl_target, exportType="STL")
        export_smoke["stl_ok"] = Path(stl_target).is_file() and Path(stl_target).stat().st_size > 0
    except Exception as exc:
        export_smoke["stl_error"] = f"{type(exc).__name__}: {exc}"

if not export_smoke["step_ok"]:
    issues.append({
        "sev": "err",
        "code": "EXPORT_STEP_FAILED",
        "targets": [var_name],
        "fix": f"STEP export smoke test failed: {export_smoke.get('step_error', 'empty file')}.",
    })
else:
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
if not export_smoke["stl_ok"]:
    issues.append({
        "sev": "err",
        "code": "EXPORT_STL_FAILED",
        "targets": [var_name],
        "fix": f"STL export smoke test failed: {export_smoke.get('stl_error', 'empty file')}.",
    })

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

    # Convert exported SVGs to white-background PNGs using available transcoder
    # Priority: rsvg-convert -> magick -> convert -> cairosvg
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
        # Try in strict priority order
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

    # Compose 2x2 labeled overview.png (ISO / FRONT / RIGHT / TOP) if all 4 PNGs exist
    overview_order = [("ISO", "iso"), ("FRONT", "front"), ("RIGHT", "right"), ("TOP", "top")]
    if all(k in exported_views_png for _, k in overview_order):
        overview_path = views_dir / "overview.png"
        composed = False

        # Priority 1: PIL.Image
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

                # Subtle divider lines between quadrants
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

        # Priority 2: matplotlib.pyplot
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

        # Priority 3: ImageMagick montage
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

# Diagnostics -> structured issues
if not occt_valid or invalid_solids:
    issues.append({
        "sev": "err",
        "code": "INVALID_OCCT_SOLID",
        "targets": invalid_solids[:8] or [var_name],
        "fix": f"Fix invalid OCCT solid(s): {invalid_solids[:8] or [var_name]}.",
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
        "fix": f"Watertightness failed: {total_open_edges} open edge(s) across {len(unclosed_solids)} unclosed solid(s).",
    })
if total_non_manifold_edges > 0:
    issues.append({
        "sev": "err",
        "code": "NON_MANIFOLD",
        "targets": [s["name"] for s in solid_summaries if s["non_manifold_edges"] > 0][:8],
        "fix": f"Manifold check failed: {total_non_manifold_edges} non-manifold edge(s); avoid tangent-only overlaps.",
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
    for dc in detached_comps[:8]:
        rep_i = dc[0]
        detached_targets.append(names[rep_i])
        dbb = solid_summaries[rep_i]["_bb"]
        aabb_ranked = []
        for j in main_comp:
            mbb = solid_summaries[j]["_bb"]
            dx = max(0.0, dbb.xmin - mbb.xmax, mbb.xmin - dbb.xmax)
            dy = max(0.0, dbb.ymin - mbb.ymax, mbb.ymin - dbb.ymax)
            dz = max(0.0, dbb.zmin - mbb.zmax, mbb.zmin - dbb.zmax)
            aabb_ranked.append((math.sqrt(dx * dx + dy * dy + dz * dz), j, dx, dy, dz))
        aabb_ranked.sort(key=lambda t: t[0])
        best_gap = aabb_ranked[0][0]
        best_j = aabb_ranked[0][1]
        best_dxyz = (round(aabb_ranked[0][2], 2), round(aabb_ranked[0][3], 2), round(aabb_ranked[0][4], 2))
        best_brep_gap = float("inf")
        for _ag, j, _dx, _dy, _dz in aabb_ranked[:6]:
            try:
                dist_algo = BRepExtrema_DistShapeShape(solids[rep_i].wrapped, solids[j].wrapped)
                if dist_algo.IsDone() and dist_algo.NbSolution() > 0:
                    bg = float(dist_algo.Value())
                    if bg < best_brep_gap:
                        best_brep_gap = bg
                        best_gap = bg
                        best_j = j
                        p1 = dist_algo.PointOnShape1(1)
                        p2 = dist_algo.PointOnShape2(1)
                        best_dxyz = (round(p2.X() - p1.X(), 2), round(p2.Y() - p1.Y(), 2), round(p2.Z() - p1.Z(), 2))
            except Exception:
                pass
        label = names[rep_i] if len(dc) == 1 else f"{names[rep_i]}(+{len(dc) - 1})"
        detached_info.append(
            f"{label} bbox=[x:{round(dbb.xmin,1)}..{round(dbb.xmax,1)},y:{round(dbb.ymin,1)}..{round(dbb.ymax,1)},z:{round(dbb.zmin,1)}..{round(dbb.zmax,1)}] "
            f"brep_gap={round(best_gap,2)}mm to {names[best_j]} shift_dxyz={best_dxyz}"
        )
    issues.append({
        "sev": "err",
        "code": "DISCONNECTED_ASSEMBLY",
        "targets": detached_targets,
        "fix": (
            f"Disconnected assembly: {len(sorted_comps)} components (main has {len(main_comp)} solids); "
            f"detached: {'; '.join(detached_info)}; shift/extend detached parts to make flush contact."
        ),
    })
if overlaps:
    worst = sorted(overlaps, key=lambda x: -x["overlap_ratio"])[:3]
    def _fmt_bb(idx):
        b = solid_summaries[idx]["_bb"]
        return f"[x:{round(b.xmin,1)}..{round(b.xmax,1)},y:{round(b.ymin,1)}..{round(b.ymax,1)},z:{round(b.zmin,1)}..{round(b.zmax,1)}]"
    worst_desc = [
        f"{o['pair'][0]}{_fmt_bb(o['indices'][0])}<->{o['pair'][1]}{_fmt_bb(o['indices'][1])}({o['overlap_ratio'] * 100:.1f}%)"
        for o in worst
    ]
    issues.append({
        "sev": "err",
        "code": "RIGID_BODY_INTERFERENCE",
        "targets": [f"{o['pair'][0]}<->{o['pair'][1]}" for o in worst],
        "fix": (
            f"Rigid-body interpenetration (> {max_overlap * 100:.1f}%) on {len(overlaps)} pair(s): "
            f"{'; '.join(worst_desc)}; subtract entering tenons/pins via exact .cut() (0 mm nominal clearance) or shorten/offset colliding parts."
        ),
    })

if expected_solids is not None and n_solids != int(expected_solids):
    issues.append({
        "sev": "err",
        "code": "SOLID_COUNT_MISMATCH",
        "targets": [var_name],
        "fix": f"Expected {expected_solids} solid(s), got {n_solids}.",
    })

if target_bbox is not None and len(target_bbox) == 3:
    act_sorted = sorted([float(bb.xlen), float(bb.ylen), float(bb.zlen)])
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
                f"from target {[r4(x) for x in tgt_sorted]} (max_dev={max(deviations)}%)."
            ),
        })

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

    try:
        with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False, encoding="utf-8") as tmp_py:
            tmp_py.write(_DYNAMIC_PROBE_SCRIPT)
            runner = Path(tmp_py.name)

        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as tmp_out:
            out_json = Path(tmp_out.name)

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
            result["dynamic"] = {"kernel_available": True, "exec_ok": False, "error": f"Timed out after {timeout}s"}
            result["pass_preflight"] = False
            result["actionable_fixes"] = _dedupe_fixes(
                static_fixes
                + [
                    {
                        "sev": "err",
                        "code": "EXEC_TIMEOUT",
                        "targets": [str(path)],
                        "fix": f"CadQuery script execution timed out after {timeout}s; avoid dense makeLoft(ruled=False) + outer.cut(inner) hangs (use open-shell BRepOffsetAPI_ThruSections(False, True) + planar caps + BRepBuilderAPI_Sewing) or heavy booleans.",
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
        for tmp_file in (runner, cfg_path, out_json):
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

    if not full and result["pass_preflight"] is True and not all_fixes:
        occt = dyn.get("occt") or {}
        export_smoke = dyn.get("export_smoke_test") or {}
        min_dyn: dict[str, Any] = {
            "exec_ok": True,
            "solid_count": dyn.get("solid_count"),
            "bbox_mm": dyn.get("bbox_mm"),
            "valid": bool(occt.get("valid", True)),
            "watertight": bool(occt.get("watertight", True)),
            "manifold": bool(occt.get("manifold", True)),
            "step_reimport_ok": bool(export_smoke.get("step_reimport_ok", True)),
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
            "pass_preflight": True,
            "static": {"ok": True},
            "dynamic": min_dyn,
            "actionable_fixes": [],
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
