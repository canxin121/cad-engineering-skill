#!/usr/bin/env python3
"""Self-contained CAD verification CLI bundled inside the `cad-engineering` skill.

Zero external dependencies required to launch; dynamically engages CadQuery/OCCT
or FreeCAD Python kernels when available (or via `--python`).
"""

from __future__ import annotations

import argparse
import importlib.machinery
import importlib.util
import json
import math
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

# Ensure sibling modules under scripts/ are importable regardless of cwd
_SCRIPT_DIR = str(Path(__file__).resolve().parent)
if _SCRIPT_DIR not in sys.path:
    sys.path.insert(0, _SCRIPT_DIR)

from cq_probe import probe_cadquery
from fc_probe import discover_freecad_lib_paths, inspect_cad_file, probe_freecad

_DOCTOR_SUBPROCESS_CODE = """
import importlib.machinery
import importlib.util
import json
import sys

fc_paths = json.loads(sys.argv[1])

def has_mod(name, extra_paths=None):
    if importlib.util.find_spec(name) is not None:
        return True
    if extra_paths:
        return importlib.machinery.PathFinder.find_spec(name, extra_paths) is not None
    return False

print(json.dumps({
    "python": sys.version.split()[0],
    "cadquery": has_mod("cadquery"),
    "ocp": has_mod("OCP"),
    "freecad": has_mod("FreeCAD", fc_paths),
}))
"""


def _emit(payload: dict[str, Any], *, pretty: bool) -> None:
    if pretty:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print(json.dumps(payload, ensure_ascii=False, separators=(",", ":")))


def _add_format_flags(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--compact",
        action="store_false",
        dest="pretty",
        default=argparse.SUPPRESS,
        help="Emit minified JSON (default, token-efficient for agents).",
    )
    parser.add_argument(
        "--pretty",
        action="store_true",
        dest="pretty",
        default=argparse.SUPPRESS,
        help="Emit indented JSON for human readability.",
    )


def _parse_target_bbox(raw: str | None) -> list[float] | None:
    if raw is None or not raw.strip():
        return None
    parts = [p.strip() for p in raw.split(",")]
    if len(parts) != 3:
        raise ValueError(f"Invalid --target-bbox {raw!r}: expected 'dx,dy,dz' with 3 comma-separated numbers.")
    vals: list[float] = []
    for part in parts:
        try:
            val = float(part)
        except ValueError as exc:
            raise ValueError(f"Invalid --target-bbox {raw!r}: {part!r} is not a valid number.") from exc
        if not math.isfinite(val) or val < 0:
            raise ValueError(f"Invalid --target-bbox {raw!r}: dimensions must be finite and non-negative.")
        vals.append(val)
    return vals


def _doctor(python_bin: str | None = None) -> dict[str, Any]:
    fc_lib_paths = discover_freecad_lib_paths()
    fc_lib_env = os.environ.get("FREECAD_LIB", "")
    fc_cli = shutil.which("freecad") or shutil.which("freecadcmd") or ""

    if python_bin:
        try:
            proc = subprocess.run(
                [python_bin, "-c", _DOCTOR_SUBPROCESS_CODE, json.dumps(fc_lib_paths)],
                capture_output=True,
                text=True,
                timeout=15,
                check=False,
            )
        except OSError as exc:
            return {
                "python_bin": python_bin,
                "script_dir": _SCRIPT_DIR,
                "error": f"Failed to execute {python_bin!r}: {exc}",
            }
        except subprocess.TimeoutExpired:
            return {
                "python_bin": python_bin,
                "script_dir": _SCRIPT_DIR,
                "error": f"Timed out probing interpreter {python_bin!r}.",
            }
        if proc.returncode != 0:
            err = (proc.stderr or proc.stdout).strip() or f"exit code {proc.returncode}"
            return {
                "python_bin": python_bin,
                "script_dir": _SCRIPT_DIR,
                "error": f"Interpreter probe failed ({python_bin!r}): {err}",
            }
        try:
            probed = json.loads(proc.stdout.strip().splitlines()[-1])
        except (IndexError, json.JSONDecodeError) as exc:
            return {
                "python_bin": python_bin,
                "script_dir": _SCRIPT_DIR,
                "error": f"Invalid JSON from interpreter probe ({python_bin!r}): {exc}",
            }
        return {
            "python": probed["python"],
            "python_bin": python_bin,
            "script_dir": _SCRIPT_DIR,
            "kernels": {
                "cadquery": bool(probed["cadquery"]),
                "ocp": bool(probed["ocp"]),
                "freecad": bool(probed["freecad"]),
                "freecad_lib_paths": fc_lib_paths,
                "freecad_lib_env": fc_lib_env,
                "freecad_cli": fc_cli,
            },
        }

    def _has_mod(name: str, extra_paths: list[str] | None = None) -> bool:
        if importlib.util.find_spec(name) is not None:
            return True
        if extra_paths:
            return importlib.machinery.PathFinder.find_spec(name, extra_paths) is not None
        return False

    return {
        "python": sys.version.split()[0],
        "python_bin": sys.executable,
        "script_dir": _SCRIPT_DIR,
        "kernels": {
            "cadquery": _has_mod("cadquery"),
            "ocp": _has_mod("OCP"),
            "freecad": _has_mod("FreeCAD", fc_lib_paths),
            "freecad_lib_paths": fc_lib_paths,
            "freecad_lib_env": fc_lib_env,
            "freecad_cli": fc_cli,
        },
    }


def _exit_code_for_check(payload: dict[str, Any]) -> int:
    preflight = payload.get("pass_preflight")
    if preflight is True:
        return 0
    if preflight is None:
        return 2
    return 1


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="cad_kit.py",
        description="Self-contained, low-token CAD verification CLI for AI agents.",
    )
    parser.set_defaults(pretty=False)
    _add_format_flags(parser)
    sub = parser.add_subparsers(dest="command", required=True)

    p_doc = sub.add_parser("doctor", help="Check installed CAD kernels in the current environment.")
    p_doc.add_argument("--python", default=None, help="Optional Python executable to probe for CAD kernels.")
    _add_format_flags(p_doc)

    p_ins = sub.add_parser("inspect", help="Inspect a CAD file (.FCStd, .step, .stl, etc.) for geometry/metadata.")
    p_ins.add_argument("target", help="Path to CAD file to inspect.")
    p_ins.add_argument("--full", action="store_true", help="Include full verbose object and diagnostic details.")
    p_ins.add_argument("--python", default=None, help="Optional Python executable with FreeCAD.")
    p_ins.add_argument("--timeout", type=int, default=60, help="Subprocess timeout in seconds (default: 60).")
    _add_format_flags(p_ins)

    p_cq = sub.add_parser("check-cq", help="Static + dynamic CadQuery / OCCT / assembly probe.")
    p_cq.add_argument("script", help="Path to CadQuery .py script.")
    p_cq.add_argument("--mode", choices=("assembly", "single"), default="assembly")
    p_cq.add_argument("--export-step", default=None, help="Optional STEP output path.")
    p_cq.add_argument("--render-svg", default=None, help="Optional SVG output path.")
    p_cq.add_argument("--render-views", default=None, help="Optional directory to render multi-view images.")
    p_cq.add_argument("--expected-solids", type=int, default=None, help="Expected number of solids.")
    p_cq.add_argument("--target-bbox", default=None, help="Expected bounding box dimensions as 'dx,dy,dz'.")
    p_cq.add_argument(
        "--bbox-tol",
        type=float,
        default=None,
        help="Optional bounding box tolerance in mm (default: None).",
    )
    p_cq.add_argument(
        "--max-overlap",
        type=float,
        default=0.01,
        help="Maximum allowed pairwise solid overlap ratio (default: 0.01).",
    )
    p_cq.add_argument(
        "--no-stability",
        action="store_true",
        help="Skip ground-contact convex hull stability check (for wall/door-mounted or hanging parts).",
    )
    p_cq.add_argument("--full", action="store_true", help="Include full verbose diagnostic details.")
    p_cq.add_argument("--python", default=None, help="Optional Python executable with cadquery.")
    p_cq.add_argument("--timeout", type=int, default=120, help="Subprocess timeout in seconds (default: 120).")
    _add_format_flags(p_cq)

    p_fc = sub.add_parser("check-fc", help="Static (.py) or dynamic/archive (.FCStd) FreeCAD probe.")
    p_fc.add_argument("target", help="Path to FreeCAD .py script or .FCStd document.")
    p_fc.add_argument(
        "--expect-mode",
        choices=(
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
        ),
        default="partdesign",
    )
    p_fc.add_argument("--base", default=None, help="Optional base .FCStd for incremental edit diff verification.")
    p_fc.add_argument("--precondition", action="store_true", help="Assert precondition .FCStd preservation rules.")
    p_fc.add_argument("--check-csv", default=None, help="Optional FEM/result CSV path to validate.")
    p_fc.add_argument("--full", action="store_true", help="Include full verbose object and diagnostic details.")
    p_fc.add_argument("--python", default=None, help="Optional Python executable with FreeCAD.")
    p_fc.add_argument("--timeout", type=int, default=60, help="Subprocess timeout in seconds (default: 60).")
    _add_format_flags(p_fc)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    pretty = bool(getattr(args, "pretty", False))

    try:
        if args.command == "doctor":
            res = _doctor(python_bin=args.python)
            _emit(res, pretty=pretty)
            return 1 if "error" in res else 0

        if args.command == "inspect":
            res = inspect_cad_file(
                args.target,
                full=args.full,
                python_bin=args.python,
                timeout=args.timeout,
            )
            _emit(res, pretty=pretty)
            return 1 if "error" in res else 0

        if args.command == "check-cq":
            target_bbox = _parse_target_bbox(args.target_bbox)
            res = probe_cadquery(
                args.script,
                mode=args.mode,
                export_step=args.export_step,
                render_svg=args.render_svg,
                render_views=args.render_views,
                expected_solids=args.expected_solids,
                target_bbox=target_bbox,
                bbox_tol=args.bbox_tol,
                max_overlap=args.max_overlap,
                no_stability=args.no_stability,
                full=args.full,
                python_bin=args.python,
                timeout=args.timeout,
            )
            _emit(res, pretty=pretty)
            return _exit_code_for_check(res)

        if args.command == "check-fc":
            res = probe_freecad(
                args.target,
                expect_mode=args.expect_mode,
                base_path=args.base,
                has_precondition=args.precondition,
                check_csv=args.check_csv,
                full=args.full,
                python_bin=args.python,
                timeout=args.timeout,
            )
            _emit(res, pretty=pretty)
            return _exit_code_for_check(res)

        _emit({"pass_preflight": False, "error": f"Unknown command: {args.command!r}"}, pretty=pretty)
        return 1
    except Exception as exc:  # noqa: BLE001
        _emit({"pass_preflight": False, "error": f"{type(exc).__name__}: {exc}"}, pretty=pretty)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
