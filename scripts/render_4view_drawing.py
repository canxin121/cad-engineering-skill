#!/usr/bin/env python3
"""
Render an ISO 4-view engineering drawing PNG (1588 x 1123) matching official MUSE <case>.png layout:
  Top-Left:     Isometric view (Z-up)
  Top-Right:    Top view (X horizontal, Y vertical + X x Y dimension callouts)
  Bottom-Left:  Front view (X horizontal, Z-up vertical + X x Z dimension callouts)
  Bottom-Right: Right view (Y horizontal, Z-up vertical + Y x Z dimension callouts + title block)

Uses explicit 3-argument OCCT `gp_Ax2(origin, proj_dir, x_dir)` HLR vector SVG projection
so Z is strictly vertical in Isometric, Front, and Right views (never tipped 90 degrees by OCCT's
2-arg `gp_Ax2` default), rasterized via `resvg_py`, with a VTK parallel-projection fallback.
"""
from __future__ import annotations

import io
import math
import signal
import sys
from pathlib import Path

import cadquery as cq
import cadquery.occ_impl.exporters.svg as cq_svg
import numpy as np
import resvg_py
import vtk
from OCP.BRepLib import BRepLib
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
from OCP.HLRAlgo import HLRAlgo_Projector
from OCP.HLRBRep import HLRBRep_Algo, HLRBRep_HLRToShape
from PIL import Image, ImageDraw, ImageFont
from vtkmodules.util import numpy_support

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.render_vtk_cad import extract_solids, solid_to_polydata


class _HlrTimeoutError(RuntimeError):
    pass


def _alarm_handler(_signum, _frame):
    raise _HlrTimeoutError("OCCT HLR SVG timeout")


def _autocrop_rgb(im: Image.Image, bg=(255, 255, 255), thresh: int = 12, pad: int = 8) -> Image.Image:
    arr = np.asarray(im.convert("RGB"), dtype=np.int16)
    mask = np.max(np.abs(arr - np.array(bg, dtype=np.int16)), axis=2) > thresh
    ys, xs = np.where(mask)
    if len(xs) == 0 or len(ys) == 0:
        return im.convert("RGB")
    x0, x1 = max(0, int(xs.min()) - pad), min(im.width, int(xs.max()) + pad)
    y0, y1 = max(0, int(ys.min()) - pad), min(im.height, int(ys.max()) + pad)
    return im.convert("RGB").crop((x0, y0, x1, y1))


def _project_hlr_svg(solids: list, proj_dir: tuple[float, float, float], x_dir: tuple[float, float, float]) -> str:
    hlr = HLRBRep_Algo()
    for _s in solids:
        hlr.Add((_s.val() if hasattr(_s, 'val') else _s).wrapped)
    ax2 = gp_Ax2(gp_Pnt(0.0, 0.0, 0.0), gp_Dir(*proj_dir), gp_Dir(*x_dir))
    hlr.Projector(HLRAlgo_Projector(ax2))
    hlr.Update()
    hlr.Hide()

    hlr_shapes = HLRBRep_HLRToShape(hlr)
    visible = []
    for getter in (hlr_shapes.VCompound, hlr_shapes.Rg1LineVCompound, hlr_shapes.OutLineVCompound):
        s = getter()
        if not s.IsNull():
            visible.append(s)
    hidden = []
    for getter in (hlr_shapes.HCompound, hlr_shapes.OutLineHCompound):
        s = getter()
        if not s.IsNull():
            hidden.append(s)

    for el in visible:
        BRepLib.BuildCurves3d_s(el, 1e-6)
    for el in hidden:
        BRepLib.BuildCurves3d_s(el, 1e-6)

    vis_cq = [cq.Shape(s) for s in visible]
    hid_cq = [cq.Shape(s) for s in hidden]
    hidden_paths, visible_paths = cq_svg.getPaths(vis_cq, hid_cq)
    all_shapes = hid_cq + vis_cq
    if not all_shapes:
        raise RuntimeError("Empty HLR projection")

    bb = cq.Compound.makeCompound(all_shapes).BoundingBox()
    width, height = 1000.0, 720.0
    margin_l, margin_t = 36.0, 36.0
    bx = max(float(bb.xlen), 1e-3)
    by = max(float(bb.ylen), 1e-3)
    unit_scale = min((width - 2 * margin_l) / bx, (height - 2 * margin_t) / by)
    x_trans = (0.0 - float(bb.xmin)) + margin_l / unit_scale
    y_trans = (0.0 - float(bb.ymax)) - margin_t / unit_scale
    stroke_w = 1.45 / unit_scale

    hid_content = "".join(cq_svg.PATHTEMPLATE % p for p in hidden_paths)
    vis_content = "".join(cq_svg.PATHTEMPLATE % p for p in visible_paths)
    return cq_svg.SVG_TEMPLATE % {
        "unitScale": str(unit_scale),
        "strokeWidth": str(stroke_w),
        "strokeColor": "15,23,42",
        "hiddenColor": "148,163,184",
        "hiddenContent": hid_content,
        "visibleContent": vis_content,
        "xTranslate": str(x_trans),
        "yTranslate": str(y_trans),
        "width": str(width),
        "height": str(height),
        "textboxY": str(height - 30),
        "uom": "mm",
        "axesIndicator": "",
    }


def _render_hlr_views(solids: list, hlr_timeout_s: int = 40) -> dict[str, Image.Image]:
    # Explicit (proj_dir, x_dir) guarantees Vy = proj_dir x x_dir = +Z on Isometric, Front, and Right!
    view_specs = {
        "iso": ((1.0, -1.0, 0.8), (1.0, 1.0, 0.0)),
        "top": ((0.0, 0.0, 1.0), (1.0, 0.0, 0.0)),
        "front": ((0.0, -1.0, 0.0), (1.0, 0.0, 0.0)),
        "right": ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0)),
    }
    out: dict[str, Image.Image] = {}
    old_handler = signal.signal(signal.SIGALRM, _alarm_handler)
    signal.alarm(hlr_timeout_s)
    try:
        for vname, (pdir, xdir) in view_specs.items():
            svg_str = _project_hlr_svg(solids, pdir, xdir)
            png_bytes = resvg_py.svg_to_bytes(svg_string=svg_str, width=1100, background="white")
            raw = Image.open(io.BytesIO(png_bytes)).convert("RGBA")
            bg = Image.new("RGBA", raw.size, (255, 255, 255, 255))
            rgb = Image.alpha_composite(bg, raw).convert("RGB")
            out[vname] = _autocrop_rgb(rgb)
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM, old_handler)
    return out


def _render_vtk_ortho_views(solids: list) -> dict[str, Image.Image]:
    b0 = solids[0].BoundingBox()
    gx0, gx1, gy0, gy1, gz0, gz1 = b0.xmin, b0.xmax, b0.ymin, b0.ymax, b0.zmin, b0.zmax
    for s in solids[1:]:
        sb = s.BoundingBox()
        gx0, gx1 = min(gx0, sb.xmin), max(gx1, sb.xmax)
        gy0, gy1 = min(gy0, sb.ymin), max(gy1, sb.ymax)
        gz0, gz1 = min(gz0, sb.zmin), max(gz1, sb.zmax)
    cx, cy, cz = 0.5 * (gx0 + gx1), 0.5 * (gy0 + gy1), 0.5 * (gz0 + gz1)
    diag = max(math.sqrt((gx1 - gx0) ** 2 + (gy1 - gy0) ** 2 + (gz1 - gz0) ** 2), 1.0)
    tol = min(0.35, max(0.05, diag / 300.0))
    pds = [solid_to_polydata(s, tol=tol, ang_tol=0.22) for s in solids]

    cams = {
        "iso": ((1.0, -1.0, 0.8), (0.0, 0.0, 1.0)),
        "top": ((0.0, 0.0, 1.0), (0.0, 1.0, 0.0)),
        "front": ((0.0, -1.0, 0.0), (0.0, 0.0, 1.0)),
        "right": ((1.0, 0.0, 0.0), (0.0, 0.0, 1.0)),
    }
    out: dict[str, Image.Image] = {}
    for vname, (dvec, upvec) in cams.items():
        ren = vtk.vtkRenderer()
        ren.SetBackground(1.0, 1.0, 1.0)
        for pd in pds:
            if pd.GetNumberOfCells() == 0:
                continue
            mapper = vtk.vtkPolyDataMapper()
            mapper.SetInputData(pd)
            mapper.SetResolveCoincidentTopologyToPolygonOffset()
            actor = vtk.vtkActor()
            actor.SetMapper(mapper)
            actor.GetProperty().SetColor(0.95, 0.96, 0.98)
            actor.GetProperty().SetAmbient(0.75)
            actor.GetProperty().SetDiffuse(0.25)
            ren.AddActor(actor)

            fe = vtk.vtkFeatureEdges()
            fe.SetInputData(pd)
            fe.BoundaryEdgesOn()
            fe.FeatureEdgesOn()
            fe.ManifoldEdgesOff()
            fe.NonManifoldEdgesOff()
            fe.SetFeatureAngle(25.0)
            fe.Update()
            em = vtk.vtkPolyDataMapper()
            em.SetInputConnection(fe.GetOutputPort())
            em.ScalarVisibilityOff()
            ea = vtk.vtkActor()
            ea.SetMapper(em)
            ea.GetProperty().SetColor(0.06, 0.09, 0.16)
            ea.GetProperty().SetLineWidth(1.6)
            ren.AddActor(ea)

        dist = max(diag * 2.4, 50.0)
        dn = math.sqrt(sum(c * c for c in dvec))
        cam = ren.GetActiveCamera()
        cam.SetFocalPoint(cx, cy, cz)
        cam.SetPosition(cx + dist * dvec[0] / dn, cy + dist * dvec[1] / dn, cz + dist * dvec[2] / dn)
        cam.SetViewUp(*upvec)
        cam.ParallelProjectionOn()
        ren.ResetCamera()
        cam.Zoom(1.08)

        rw = vtk.vtkEGLRenderWindow() if hasattr(vtk, "vtkEGLRenderWindow") else vtk.vtkRenderWindow()
        rw.SetOffScreenRendering(1)
        rw.SetSize(760, 520)
        rw.SetMultiSamples(4)
        rw.AddRenderer(ren)
        rw.Render()

        w2i = vtk.vtkWindowToImageFilter()
        w2i.SetInput(rw)
        w2i.SetInputBufferTypeToRGB()
        w2i.ReadFrontBufferOff()
        w2i.Update()
        vimg = w2i.GetOutput()
        dims = vimg.GetDimensions()
        arr = numpy_support.vtk_to_numpy(vimg.GetPointData().GetScalars()).reshape(dims[1], dims[0], 3)
        arr = np.flipud(arr)
        rw.Finalize()
        out[vname] = _autocrop_rgb(Image.fromarray(arr))
    return out


def _draw_dim_h(draw: ImageDraw.ImageDraw, x0: int, x1: int, y: int, label: str, font) -> None:
    col = "#1e3a8a"
    draw.line([(x0, y - 10), (x0, y + 6)], fill=col, width=1)
    draw.line([(x1, y - 10), (x1, y + 6)], fill=col, width=1)
    draw.line([(x0, y), (x1, y)], fill=col, width=1)
    tw = int(draw.textlength(label, font=font))
    mx = (x0 + x1 - tw) // 2
    draw.rectangle([mx - 4, y - 9, mx + tw + 4, y + 9], fill="#ffffff")
    draw.text((mx, y - 8), label, fill=col, font=font)


def _draw_dim_v(draw: ImageDraw.ImageDraw, x: int, y0: int, y1: int, label: str, font) -> None:
    col = "#1e3a8a"
    draw.line([(x - 10, y0), (x + 6, y0)], fill=col, width=1)
    draw.line([(x - 10, y1), (x + 6, y1)], fill=col, width=1)
    draw.line([(x, y0), (x, y1)], fill=col, width=1)
    tw = int(draw.textlength(label, font=font))
    my = (y0 + y1) // 2
    draw.rectangle([x - tw // 2 - 4, my - 9, x + tw // 2 + 4, my + 9], fill="#ffffff")
    draw.text((x - tw // 2, my - 8), label, fill=col, font=font)


def render_4view_sheet(sol_path: str, out_png: str, task_id: str = "") -> None:
    out_abs = Path(out_png).resolve()
    out_abs.parent.mkdir(parents=True, exist_ok=True)
    if not task_id:
        task_id = Path(sol_path).stem

    solids = extract_solids(sol_path)
    compound = cq.Compound.makeCompound(solids)
    bb = compound.BoundingBox()
    dx, dy, dz = float(bb.xlen), float(bb.ylen), float(bb.zlen)

    try:
        views = _render_hlr_views(solids, hlr_timeout_s=40)
    except Exception:  # noqa: BLE001
        views = _render_vtk_ortho_views(solids)

    w_px, h_px = 1588, 1123
    canvas = Image.new("RGB", (w_px, h_px), "#ffffff")
    draw = ImageDraw.Draw(canvas)
    f_lbl = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 16)
    f_dim = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 13)
    f_tb = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 12)

    m = 18
    draw.rectangle([m, m, w_px - m, h_px - m], outline="#334155", width=2)
    mid_x, mid_y = w_px // 2, h_px // 2
    draw.line([(mid_x, m), (mid_x, h_px - m)], fill="#cbd5e1", width=1)
    draw.line([(m, mid_y), (w_px - m, mid_y)], fill="#cbd5e1", width=1)

    quads = [
        ("Isometric", "iso", (m + 10, m + 10, mid_x - 10, mid_y - 10), None),
        ("Top", "top", (mid_x + 10, m + 10, w_px - m - 10, mid_y - 10), (f"{dx:.1f}", f"{dy:.1f}")),
        ("Front", "front", (m + 10, mid_y + 10, mid_x - 10, h_px - m - 10), (f"{dx:.1f}", f"{dz:.1f}")),
        ("Right", "right", (mid_x + 10, mid_y + 10, w_px - m - 10, h_px - m - 64), (f"{dy:.1f}", f"{dz:.1f}")),
    ]

    for title, key, (qx0, qy0, qx1, qy1), dims_hv in quads:
        draw.text((qx0 + 10, qy0 + 6), title, fill="#0f172a", font=f_lbl)
        im = views[key].copy()
        avail_w = max(80, (qx1 - qx0) - 96)
        avail_h = max(80, (qy1 - qy0) - 86)
        scale = min(avail_w / max(im.width, 1), avail_h / max(im.height, 1))
        nw, nh = max(1, int(im.width * scale)), max(1, int(im.height * scale))
        im_rs = im.resize((nw, nh), Image.Resampling.LANCZOS)
        px = qx0 + 36 + (avail_w - nw) // 2
        py = qy0 + 34 + (avail_h - nh) // 2
        canvas.paste(im_rs, (px, py))
        if dims_hv is not None:
            _draw_dim_h(draw, px, px + nw, py + nh + 18, f"{dims_hv[0]} mm", f_dim)
            _draw_dim_v(draw, px + nw + 26, py, py + nh, f"{dims_hv[1]} mm", f_dim)

    tb_x0, tb_y0 = w_px - m - 420, h_px - m - 52
    draw.rectangle([tb_x0, tb_y0, w_px - m, h_px - m], outline="#334155", width=1, fill="#f8fafc")
    draw.text(
        (tb_x0 + 10, tb_y0 + 7),
        f"Part/Assy: {task_id}  |  Solids: {len(solids)}",
        fill="#0f172a",
        font=f_tb,
    )
    draw.text(
        (tb_x0 + 10, tb_y0 + 28),
        f"Overall BBox: {dx:.1f} x {dy:.1f} x {dz:.1f} mm  |  Units: mm",
        fill="#334155",
        font=f_tb,
    )
    canvas.save(out_abs, optimize=True)


if __name__ == "__main__":
    sol_arg = sys.argv[1]
    out_arg = sys.argv[2]
    tid_arg = sys.argv[3] if len(sys.argv) > 3 else ""
    render_4view_sheet(sol_arg, out_arg, tid_arg)
