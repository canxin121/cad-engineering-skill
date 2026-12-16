#!/usr/bin/env python3
"""Studio-grade offscreen VTK Z-buffered CAD renderer with vectorized mesh build & auto-crop."""
import math
import os
import sys
from pathlib import Path

import cadquery as cq
import numpy as np
import vtk
from PIL import Image
from vtkmodules.util import numpy_support


def hex_to_rgb(h: str) -> tuple[float, float, float]:
    h = h.lstrip("#")
    return (int(h[0:2], 16) / 255.0, int(h[2:4], 16) / 255.0, int(h[4:6], 16) / 255.0)


def _unwrap_solids(res) -> list:
    if isinstance(res, cq.Assembly):
        res = res.toCompound()
    if isinstance(res, cq.Workplane):
        solids = res.solids().vals()
        if not solids:
            v = res.val()
            solids = list(v.Solids()) if hasattr(v, "Solids") else [v]
        return solids
    if hasattr(res, "Solids"):
        solids = list(res.Solids())
        return solids if solids else [res]
    if isinstance(res, (list, tuple)):
        out = []
        for item in res:
            out.extend(_unwrap_solids(item))
        return out
    if hasattr(res, "val"):
        v = res.val()
        return list(v.Solids()) if hasattr(v, "Solids") else [v]
    return [res]


def extract_solids(sol_path: str) -> list:
    abs_path = Path(sol_path).resolve()
    code = abs_path.read_text(encoding="utf-8")
    ns = {
        "__name__": "__main__",
        "__file__": str(abs_path),
    }
    saved_argv = sys.argv[:]
    saved_cwd = os.getcwd()
    exec_err = None
    try:
        sys.argv = [str(abs_path)]
        os.chdir(abs_path.parent)
        try:
            exec(compile(code, str(abs_path), "exec"), ns)  # noqa: S102
        except SystemExit as se:
            if se.code not in (0, None) or "result" not in ns:
                exec_err = RuntimeError(f"SystemExit({se.code})")
        except Exception as exc:  # noqa: BLE001
            exec_err = exc
    finally:
        sys.argv = saved_argv
        os.chdir(saved_cwd)

    res = ns.get("result")
    if res is None:
        # Fallback: check for another Workplane/Shape/Assembly variable or exported .step in attempt dir
        for k, v in ns.items():
            if not k.startswith("_") and isinstance(v, (cq.Workplane, cq.Assembly, cq.Shape)):
                res = v
        if res is None:
            steps = sorted(abs_path.parent.glob("*.st*p"))
            if steps:
                res = cq.importers.importStep(str(steps[0]))
    if res is None:
        if exec_err is not None:
            raise RuntimeError(f"{type(exec_err).__name__}: {exec_err}") from exec_err
        raise RuntimeError("No `result` variable exported")

    solids = [s for s in _unwrap_solids(res) if s is not None]
    if not solids:
        raise RuntimeError("0 solids extracted from `result`")
    return solids


def solid_to_polydata(solid, tol: float = 0.20, ang_tol: float = 0.20) -> vtk.vtkPolyData:
    if hasattr(solid, "val"):
        solid = solid.val()
    verts, tris = solid.tessellate(tol, ang_tol)
    if not verts or not tris:
        return vtk.vtkPolyData()

    v_arr = np.array([[v.x, v.y, v.z] for v in verts], dtype=np.float32)
    t_arr = np.asarray(tris, dtype=np.int64)
    n_tris = len(t_arr)

    points = vtk.vtkPoints()
    points.SetData(numpy_support.numpy_to_vtk(v_arr, deep=True))

    offsets = np.arange(0, 3 * n_tris + 1, 3, dtype=np.int64)
    conn = t_arr.reshape(-1)
    cells = vtk.vtkCellArray()
    cells.SetData(
        numpy_support.numpy_to_vtkIdTypeArray(offsets, deep=True),
        numpy_support.numpy_to_vtkIdTypeArray(conn, deep=True),
    )

    pd = vtk.vtkPolyData()
    pd.SetPoints(points)
    pd.SetPolys(cells)

    if n_tris <= 180000:
        clean = vtk.vtkCleanPolyData()
        clean.SetInputData(pd)
        clean.SetTolerance(1e-5)
        clean.Update()
        src_port = clean.GetOutputPort()
    else:
        src_port = None

    normals = vtk.vtkPolyDataNormals()
    if src_port is not None:
        normals.SetInputConnection(src_port)
    else:
        normals.SetInputData(pd)
    normals.SetFeatureAngle(35.0)
    normals.SplittingOn()
    normals.ConsistencyOn()
    normals.AutoOrientNormalsOn()
    normals.Update()
    return normals.GetOutput()


def render_script(
    sol_path: str,
    out_png: str,
    color_hex: str = "#4a86c8",
    azim_deg: float = -50.0,
    elev_deg: float = 24.0,
    width: int = 840,
    height: int = 750,
) -> None:
    out_abs = str(Path(out_png).resolve())
    solids = extract_solids(sol_path)

    b0 = solids[0].BoundingBox()
    gx0, gx1, gy0, gy1, gz0, gz1 = b0.xmin, b0.xmax, b0.ymin, b0.ymax, b0.zmin, b0.zmax
    for s in solids[1:]:
        sb = s.BoundingBox()
        gx0, gx1 = min(gx0, sb.xmin), max(gx1, sb.xmax)
        gy0, gy1 = min(gy0, sb.ymin), max(gy1, sb.ymax)
        gz0, gz1 = min(gz0, sb.zmin), max(gz1, sb.zmax)
    gdiag = math.sqrt((gx1 - gx0) ** 2 + (gy1 - gy0) ** 2 + (gz1 - gz0) ** 2)
    tol = min(0.35, max(0.04, gdiag / 320.0))
    ang_tol = 0.22

    ren = vtk.vtkRenderer()
    ren.SetBackground(0.972, 0.980, 0.988)  # #f8fafc

    rgb = hex_to_rgb(color_hex)
    xmin = ymin = zmin = float("inf")
    xmax = ymax = zmax = float("-inf")
    added = 0

    for s in solids:
        pd = solid_to_polydata(s, tol=tol, ang_tol=ang_tol)
        if pd.GetNumberOfCells() == 0:
            continue
        added += 1
        b = pd.GetBounds()
        xmin, xmax = min(xmin, b[0]), max(xmax, b[1])
        ymin, ymax = min(ymin, b[2]), max(ymax, b[3])
        zmin, zmax = min(zmin, b[4]), max(zmax, b[5])

        mapper = vtk.vtkPolyDataMapper()
        mapper.SetInputData(pd)
        mapper.SetResolveCoincidentTopologyToPolygonOffset()
        actor = vtk.vtkActor()
        actor.SetMapper(mapper)
        prop = actor.GetProperty()
        prop.SetColor(*rgb)
        prop.SetAmbient(0.28)
        prop.SetDiffuse(0.72)
        prop.SetSpecular(0.18)
        prop.SetSpecularPower(24.0)
        ren.AddActor(actor)

        fe = vtk.vtkFeatureEdges()
        fe.SetInputData(pd)
        fe.BoundaryEdgesOn()
        fe.FeatureEdgesOn()
        fe.ManifoldEdgesOff()
        fe.NonManifoldEdgesOff()
        fe.SetFeatureAngle(30.0)
        fe.Update()

        emapper = vtk.vtkPolyDataMapper()
        emapper.SetInputConnection(fe.GetOutputPort())
        emapper.ScalarVisibilityOff()
        eactor = vtk.vtkActor()
        eactor.SetMapper(emapper)
        eprop = eactor.GetProperty()
        eprop.SetColor(0.12, 0.16, 0.22)
        eprop.SetLineWidth(1.3)
        ren.AddActor(eactor)

    if added == 0:
        raise RuntimeError("0 non-empty mesh solids rendered")

    ren.AutomaticLightCreationOff()
    for pos, intensity in [((1.0, -1.2, 1.4), 0.85), ((-1.2, 0.8, 0.9), 0.45), ((0.2, 1.3, -0.5), 0.25)]:
        light = vtk.vtkLight()
        light.SetLightTypeToSceneLight()
        light.SetPosition(pos[0] * 5000, pos[1] * 5000, pos[2] * 5000)
        light.SetFocalPoint(0, 0, 0)
        light.SetIntensity(intensity)
        ren.AddLight(light)

    cx, cy, cz = 0.5 * (xmin + xmax), 0.5 * (ymin + ymax), 0.5 * (zmin + zmax)
    diag = max(math.sqrt((xmax - xmin) ** 2 + (ymax - ymin) ** 2 + (zmax - zmin) ** 2), 1.0)
    dist = max(diag * 2.1, 50.0)
    az = math.radians(azim_deg)
    el = math.radians(elev_deg)
    cam = ren.GetActiveCamera()
    cam.SetFocalPoint(cx, cy, cz)
    cam.SetPosition(
        cx + dist * math.cos(el) * math.cos(az),
        cy + dist * math.cos(el) * math.sin(az),
        cz + dist * math.sin(el),
    )
    cam.SetViewUp(0, 0, 1)
    cam.ParallelProjectionOn()
    ren.ResetCamera()
    cam.Zoom(1.08)

    rw = vtk.vtkEGLRenderWindow() if hasattr(vtk, "vtkEGLRenderWindow") else vtk.vtkRenderWindow()
    rw.SetOffScreenRendering(1)
    rw.SetSize(width, height)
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

    bg_col = (248, 250, 252)
    mask = np.max(np.abs(arr.astype(np.int16) - np.array(bg_col, dtype=np.int16)), axis=2) > 6
    ys, xs = np.where(mask)
    im = Image.fromarray(arr)
    if len(xs) > 0 and len(ys) > 0:
        x0, x1 = max(0, int(xs.min()) - 8), min(im.width, int(xs.max()) + 8)
        y0, y1 = max(0, int(ys.min()) - 8), min(im.height, int(ys.max()) + 8)
        crop = im.crop((x0, y0, x1, y1))
        pad = 34
        scale = min((width - 2 * pad) / max(crop.width, 1), (height - 2 * pad) / max(crop.height, 1))
        nw, nh = max(1, int(crop.width * scale)), max(1, int(crop.height * scale))
        crop_rs = crop.resize((nw, nh), Image.Resampling.LANCZOS)
        canvas = Image.new("RGB", (width, height), bg_col)
        canvas.paste(crop_rs, ((width - nw) // 2, (height - nh) // 2))
        canvas.save(out_abs)
    else:
        im.save(out_abs)


if __name__ == "__main__":
    sol = sys.argv[1]
    out = sys.argv[2]
    col = sys.argv[3] if len(sys.argv) > 3 else "#4a86c8"
    az = float(sys.argv[4]) if len(sys.argv) > 4 else -50.0
    el = float(sys.argv[5]) if len(sys.argv) > 5 else 24.0
    render_script(sol, out, col, az, el)
