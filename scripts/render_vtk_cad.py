#!/usr/bin/env python3
"""Studio-grade offscreen VTK Z-buffered CAD renderer with adaptive tessellation & auto-crop."""
import math
import sys
from pathlib import Path

import cadquery as cq
import numpy as np
import vtk
from PIL import Image
from vtkmodules.util import numpy_support


def hex_to_rgb(h: str):
    h = h.lstrip("#")
    return tuple(int(h[i:i+2], 16) / 255.0 for i in (0, 2, 4))


def extract_solids(sol_path: str):
    ns = {"__name__": "__main__"}
    code = Path(sol_path).read_text(encoding="utf-8")
    _saved_argv = sys.argv[:]
    try:
        sys.argv = [str(sol_path)]
        try:
            exec(compile(code, sol_path, "exec"), ns)  # noqa: S102
        except SystemExit as _se:
            if _se.code not in (0, None) or "result" not in ns:
                raise RuntimeError(f"SystemExit({_se.code})") from _se
    finally:
        sys.argv = _saved_argv
    res = ns.get("result")
    if res is None:
        raise RuntimeError("No `result` variable exported")
    if isinstance(res, cq.Assembly):
        res = res.toCompound()
    if isinstance(res, cq.Workplane):
        solids = res.solids().vals()
        if not solids:
            v = res.val()
            solids = list(v.Solids()) if hasattr(v, "Solids") else [v]
    elif hasattr(res, "Solids"):
        solids = list(res.Solids())
    elif isinstance(res, (list, tuple)):
        solids = []
        for item in res:
            if isinstance(item, cq.Assembly):
                item = item.toCompound()
            if hasattr(item, "val"):
                item = item.val()
            if hasattr(item, "Solids"):
                solids.extend(item.Solids())
            else:
                solids.append(item)
    else:
        if hasattr(res, "val"):
            res = res.val()
        solids = list(res.Solids()) if hasattr(res, "Solids") else [res]
    if not solids:
        raise RuntimeError("0 solids extracted from `result`")
    return solids


def solid_to_polydata(solid, tol=0.20):
    if hasattr(solid, "val"):
        solid = solid.val()
    verts, tris = solid.tessellate(tol)
    points = vtk.vtkPoints()
    for v in verts:
        points.InsertNextPoint(v.x, v.y, v.z)
    cells = vtk.vtkCellArray()
    for t in tris:
        cells.InsertNextCell(3)
        cells.InsertCellPoint(t[0])
        cells.InsertCellPoint(t[1])
        cells.InsertCellPoint(t[2])
    pd = vtk.vtkPolyData()
    pd.SetPoints(points)
    pd.SetPolys(cells)

    clean = vtk.vtkCleanPolyData()
    clean.SetInputData(pd)
    clean.SetTolerance(1e-5)
    clean.Update()

    normals = vtk.vtkPolyDataNormals()
    normals.SetInputConnection(clean.GetOutputPort())
    normals.SetFeatureAngle(35.0)
    normals.SplittingOn()
    normals.ConsistencyOn()
    normals.AutoOrientNormalsOn()
    normals.Update()
    return normals.GetOutput()


def render_script(sol_path: str, out_png: str, color_hex: str = "#4a86c8",
                  azim_deg: float = -50.0, elev_deg: float = 24.0,
                  width: int = 840, height: int = 750):
    solids = extract_solids(sol_path)

    # Overall bbox for adaptive tessellation tolerance
    b0 = solids[0].BoundingBox()
    gx0, gx1, gy0, gy1, gz0, gz1 = b0.xmin, b0.xmax, b0.ymin, b0.ymax, b0.zmin, b0.zmax
    for s in solids[1:]:
        sb = s.BoundingBox()
        gx0, gx1 = min(gx0, sb.xmin), max(gx1, sb.xmax)
        gy0, gy1 = min(gy0, sb.ymin), max(gy1, sb.ymax)
        gz0, gz1 = min(gz0, sb.zmin), max(gz1, sb.zmax)
    gdiag = math.sqrt((gx1 - gx0) ** 2 + (gy1 - gy0) ** 2 + (gz1 - gz0) ** 2)
    tol = min(0.25, max(0.02, gdiag / 380.0))

    ren = vtk.vtkRenderer()
    ren.SetBackground(0.972, 0.980, 0.988)  # #f8fafc

    rgb = hex_to_rgb(color_hex)
    xmin = ymin = zmin = float("inf")
    xmax = ymax = zmax = float("-inf")
    added = 0

    for s in solids:
        pd = solid_to_polydata(s, tol=tol)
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

    rw = vtk.vtkRenderWindow()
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

    # Tight auto-crop & uniform centering so every object fills the frame consistently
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
        canvas.save(out_png)
    else:
        im.save(out_png)


if __name__ == "__main__":
    sol = sys.argv[1]
    out = sys.argv[2]
    col = sys.argv[3] if len(sys.argv) > 3 else "#4a86c8"
    az = float(sys.argv[4]) if len(sys.argv) > 4 else -50.0
    el = float(sys.argv[5]) if len(sys.argv) > 5 else 24.0
    render_script(sol, out, col, az, el)
