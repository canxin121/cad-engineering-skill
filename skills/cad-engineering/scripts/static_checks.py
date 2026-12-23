"""Zero-dependency AST static pre-flight checks for CadQuery and FreeCAD scripts."""

from __future__ import annotations

import ast
import re
from typing import Any

_TOPO_NAME_RE = re.compile(r"\b(Face|Edge|Vertex)\d+\b")

_DISALLOWED_PARTDESIGN_TYPES = frozenset(
    {
        "Part::Feature",
        "Part::Box",
        "Part::Cylinder",
        "Part::Sphere",
        "Part::Cone",
        "Part::Torus",
        "Part::Fuse",
        "Part::Cut",
        "Part::Common",
        "Part::Scale",
        "Part::FeaturePython",
        "PartDesign::FeaturePython",
        "PartDesign::ShapeBinder",
    }
)

_DRESSUP_TYPES = frozenset(
    {
        "PartDesign::Fillet",
        "PartDesign::Chamfer",
        "PartDesign::Draft",
        "PartDesign::Thickness",
    }
)

_FILLET_CHAMFER_TYPES = frozenset({"PartDesign::Fillet", "PartDesign::Chamfer"})
_PRIMARY_PD_TYPES = frozenset({"PartDesign::Pad", "PartDesign::Pocket", "PartDesign::Hole"})
_DRESSUP_NAME_HINTS = ("fillet", "chamfer", "draft", "thickness")
_SUPPORTED_FREECAD_MODES = frozenset(
    {
        "partdesign",
        "part",
        "sketch",
        "assembly",
        "cam",
        "fem",
        "appearance",
        "spreadsheet",
        "cloudpoint",
        "techdraw",
        "mesh",
        "measure",
        "auto",
    }
)


def _extract_target_names(target: ast.AST) -> list[str]:
    if isinstance(target, ast.Name):
        return [target.id]
    if isinstance(target, (ast.Tuple, ast.List)):
        names: list[str] = []
        for elt in target.elts:
            names.extend(_extract_target_names(elt))
        return names
    if isinstance(target, ast.Starred):
        return _extract_target_names(target.value)
    return []


def _dotted_name(node: ast.AST) -> list[str]:
    parts: list[str] = []
    cur: ast.AST | None = node
    while isinstance(cur, ast.Attribute):
        parts.append(cur.attr)
        cur = cur.value
    if isinstance(cur, ast.Name):
        parts.append(cur.id)
    parts.reverse()
    return parts


def _is_assembly_constructor(call: ast.Call) -> bool:
    if isinstance(call.func, ast.Name) and call.func.id == "Assembly":
        return True
    return isinstance(call.func, ast.Attribute) and call.func.attr == "Assembly"


def _expr_is_raw_assembly(expr: ast.AST, assembly_vars: set[str]) -> bool:
    """Return True if expr evaluates to an Assembly without calling .toCompound()."""
    if isinstance(expr, ast.Name):
        return expr.id in assembly_vars
    if isinstance(expr, ast.Call):
        if _is_assembly_constructor(expr):
            return True
        if isinstance(expr.func, ast.Attribute):
            if expr.func.attr == "toCompound":
                return False
            if expr.func.attr in {"add", "constrain", "solve", "translate", "rotate", "copy"}:
                return _expr_is_raw_assembly(expr.func.value, assembly_vars)
    return False


def _record_assignment(
    target: ast.AST,
    is_raw_assy: bool,
    lineno: int,
    top_assigns: set[str],
    assembly_vars: set[str],
    result_raw_assembly_lines: list[int],
) -> None:
    names = _extract_target_names(target)
    top_assigns.update(names)
    if isinstance(target, ast.Name):
        if is_raw_assy:
            assembly_vars.add(target.id)
            if target.id == "result":
                result_raw_assembly_lines.append(lineno)
        else:
            assembly_vars.discard(target.id)
            if target.id == "result":
                result_raw_assembly_lines.clear()
    else:
        for nm in names:
            assembly_vars.discard(nm)
            if nm == "result":
                result_raw_assembly_lines.clear()


def _walk_module_scope(
    stmts: list[ast.stmt],
    top_assigns: set[str],
    assembly_vars: set[str],
    result_raw_assembly_lines: list[int],
) -> None:
    """Collect module-level assignments including inside top-level control-flow blocks."""
    for node in stmts:
        if isinstance(node, ast.Assign):
            is_raw_assy = _expr_is_raw_assembly(node.value, assembly_vars)
            lineno = getattr(node, "lineno", 0)
            for target in node.targets:
                _record_assignment(
                    target,
                    is_raw_assy,
                    lineno,
                    top_assigns,
                    assembly_vars,
                    result_raw_assembly_lines,
                )
        elif isinstance(node, ast.AnnAssign):
            lineno = getattr(node, "lineno", 0)
            if node.value is not None:
                is_raw_assy = _expr_is_raw_assembly(node.value, assembly_vars)
                _record_assignment(
                    node.target,
                    is_raw_assy,
                    lineno,
                    top_assigns,
                    assembly_vars,
                    result_raw_assembly_lines,
                )
            else:
                top_assigns.update(_extract_target_names(node.target))
        elif isinstance(node, ast.If):
            _walk_module_scope(node.body, top_assigns, assembly_vars, result_raw_assembly_lines)
            _walk_module_scope(node.orelse, top_assigns, assembly_vars, result_raw_assembly_lines)
        elif isinstance(node, (ast.For, ast.AsyncFor)):
            top_assigns.update(_extract_target_names(node.target))
            _walk_module_scope(node.body, top_assigns, assembly_vars, result_raw_assembly_lines)
            _walk_module_scope(node.orelse, top_assigns, assembly_vars, result_raw_assembly_lines)
        elif isinstance(node, ast.While):
            _walk_module_scope(node.body, top_assigns, assembly_vars, result_raw_assembly_lines)
            _walk_module_scope(node.orelse, top_assigns, assembly_vars, result_raw_assembly_lines)
        elif isinstance(node, (ast.Try, ast.TryStar)):
            _walk_module_scope(node.body, top_assigns, assembly_vars, result_raw_assembly_lines)
            for handler in node.handlers:
                _walk_module_scope(handler.body, top_assigns, assembly_vars, result_raw_assembly_lines)
            _walk_module_scope(node.orelse, top_assigns, assembly_vars, result_raw_assembly_lines)
            _walk_module_scope(node.finalbody, top_assigns, assembly_vars, result_raw_assembly_lines)
        elif isinstance(node, (ast.With, ast.AsyncWith)):
            for item in node.items:
                if item.optional_vars is not None:
                    top_assigns.update(_extract_target_names(item.optional_vars))
            _walk_module_scope(node.body, top_assigns, assembly_vars, result_raw_assembly_lines)


def _add_issue(
    issues: list[dict[str, str]],
    errors: list[str],
    warnings: list[str],
    *,
    sev: str,
    code: str,
    fix: str,
) -> None:
    issues.append({"sev": sev, "code": code, "fix": fix})
    if sev == "err":
        errors.append(fix)
    else:
        warnings.append(fix)


def _is_set_expr(expr: ast.AST) -> bool:
    if isinstance(expr, ast.Set):
        return True
    return isinstance(expr, ast.Call) and isinstance(expr.func, ast.Name) and expr.func.id == "set"


def check_cadquery_static(code: str, mode: str = "assembly", max_chars: int = 24000) -> dict[str, Any]:
    """Static pre-flight audit for CadQuery scripts (assembly or single solid)."""
    errors: list[str] = []
    warnings: list[str] = []
    issues: list[dict[str, str]] = []

    char_count = len(code)
    line_count = code.count("\n") + 1

    try:
        tree = ast.parse(code)
    except SyntaxError as exc:
        msg = f"SyntaxError at line {exc.lineno}: {exc.msg}"
        _add_issue(issues, errors, warnings, sev="err", code="SYNTAX_ERROR", fix=msg)
        return {
            "ok": False,
            "errors": errors,
            "warnings": warnings,
            "issues": issues,
            "metrics": {"char_count": char_count, "line_count": line_count, "exports": []},
        }

    top_assigns: set[str] = set()
    assembly_vars: set[str] = set()
    result_raw_assembly_lines: list[int] = []
    _walk_module_scope(tree.body, top_assigns, assembly_vars, result_raw_assembly_lines)

    set_vars: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and _is_set_expr(node.value):
            for tgt in node.targets:
                set_vars.update(_extract_target_names(tgt))
        elif isinstance(node, ast.AnnAssign) and node.value is not None and _is_set_expr(node.value):
            set_vars.update(_extract_target_names(node.target))

    imports: set[str] = set()
    method_calls: list[tuple[int, str]] = []
    gui_display_lines: list[int] = []
    uses_assembly = False
    math_attr_lines: list[int] = []
    has_periodic_spline = False
    non_ruled_loft_lines: list[int] = []
    extrude_both_lines: list[int] = []
    positive_cut_blind_lines: list[int] = []
    bare_all_edges_fillet_lines: list[int] = []

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                imports.add(alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom) and node.module:
            imports.add(node.module.split(".")[0])
        elif isinstance(node, ast.Attribute):
            if isinstance(node.value, ast.Name) and node.value.id == "math":
                math_attr_lines.append(getattr(node, "lineno", 0))
        elif isinstance(node, ast.Call):
            ln = getattr(node, "lineno", 0)
            for kw in node.keywords:
                if kw.arg == "combine" and isinstance(kw.value, ast.Constant) and kw.value.value is False:
                    uses_assembly = True
                if kw.arg == "periodic" and isinstance(kw.value, ast.Constant) and kw.value.value is True:
                    has_periodic_spline = True
            call_name = (
                node.func.id
                if isinstance(node.func, ast.Name)
                else (node.func.attr if isinstance(node.func, ast.Attribute) else "")
            )
            if call_name in {"makeLoft", "loft"}:
                for kw in node.keywords:
                    if kw.arg == "ruled" and isinstance(kw.value, ast.Constant) and kw.value.value is False:
                        non_ruled_loft_lines.append(ln)
            elif call_name == "extrude":
                for kw in node.keywords:
                    if kw.arg == "both" and isinstance(kw.value, ast.Constant) and kw.value.value is True:
                        extrude_both_lines.append(ln)
            elif call_name == "cutBlind":
                arg = node.args[0] if node.args else next((kw.value for kw in node.keywords if kw.arg == "until"), None)
                if arg is not None and not (isinstance(arg, ast.Constant) and isinstance(arg.value, str)):
                    is_neg = (
                        (isinstance(arg, ast.UnaryOp) and isinstance(arg.op, ast.USub))
                        or (isinstance(arg, ast.Constant) and isinstance(arg.value, (int, float)) and not isinstance(arg.value, bool) and float(arg.value) <= 0.0)
                    )
                    if not is_neg:
                        positive_cut_blind_lines.append(ln)
            elif call_name == "fillet":
                if (
                    isinstance(node.func, ast.Attribute)
                    and isinstance(node.func.value, ast.Call)
                    and isinstance(node.func.value.func, ast.Attribute)
                    and node.func.value.func.attr == "edges"
                    and not node.func.value.args
                    and not node.func.value.keywords
                ):
                    bare_all_edges_fillet_lines.append(ln)
            elif call_name == "BRepOffsetAPI_ThruSections":
                if (
                    len(node.args) >= 2
                    and isinstance(node.args[1], ast.Constant)
                    and node.args[1].value is False
                ):
                    non_ruled_loft_lines.append(ln)
                for kw in node.keywords:
                    if kw.arg == "ruled" and isinstance(kw.value, ast.Constant) and kw.value.value is False:
                        non_ruled_loft_lines.append(ln)
            if isinstance(node.func, ast.Name):
                fname = node.func.id
                if fname in {"show_object", "show"}:
                    gui_display_lines.append(ln)
                if fname in {"Assembly", "Compound", "makeCompound"}:
                    uses_assembly = True
            elif isinstance(node.func, ast.Attribute):
                attr = node.func.attr
                method_calls.append((ln, attr))
                chain = _dotted_name(node.func)
                if attr == "show_object" or (attr == "show" and len(chain) >= 2 and chain[-2] in {"vis", "helpers"}):
                    gui_display_lines.append(ln)
                if attr in {"Assembly", "makeCompound", "Compound"}:
                    uses_assembly = True
                if attr == "add":
                    recv = node.func.value
                    is_py_set = isinstance(recv, ast.Set) or (isinstance(recv, ast.Name) and recv.id in set_vars)
                    if not is_py_set:
                        uses_assembly = True

    if "cadquery" not in imports:
        _add_issue(
            issues,
            errors,
            warnings,
            sev="err",
            code="MISSING_IMPORT_CADQUERY",
            fix="Missing `import cadquery as cq`.",
        )

    if math_attr_lines and "math" not in imports:
        _add_issue(
            issues,
            errors,
            warnings,
            sev="err",
            code="MISSING_IMPORT_MATH",
            fix=f"`math.<attr>` used at line(s) {sorted(set(math_attr_lines))[:5]} without `import math`.",
        )

    if "result" not in top_assigns:
        if "final_result" in top_assigns:
            _add_issue(
                issues,
                errors,
                warnings,
                sev="err",
                code="MISSING_RESULT",
                fix=(
                    "Found `final_result` but missing `result`: export the finished shape/assembly "
                    "as module-level `result`."
                ),
            )
        else:
            _add_issue(
                issues,
                errors,
                warnings,
                sev="err",
                code="MISSING_RESULT",
                fix="Missing module-level `result` variable for CadQuery export.",
            )

    if result_raw_assembly_lines:
        _add_issue(
            issues,
            errors,
            warnings,
            sev="warn",
            code="RAW_ASSEMBLY_EXPORT",
            fix=(
                f"`result` assigned directly from `cq.Assembly()` at line(s) {result_raw_assembly_lines[:5]} "
                "without `.toCompound()`; convert via `result = assy.toCompound()` before exporting."
            ),
        )

    if gui_display_lines:
        _add_issue(
            issues,
            errors,
            warnings,
            sev="warn",
            code="GUI_DISPLAY_CALL",
            fix=(
                f"GUI display call detected at line(s) {sorted(set(gui_display_lines))[:5]}; "
                "remove in headless runs."
            ),
        )

    if has_periodic_spline and non_ruled_loft_lines:
        _add_issue(
            issues,
            errors,
            warnings,
            sev="err",
            code="NON_RULED_PERIODIC_LOFT",
            fix=(
                f"Non-ruled loft (`ruled=False`) combined with periodic spline sections at line(s) "
                f"{sorted(set(non_ruled_loft_lines))[:5]}; in OCCT this produces closed periodic BSpline "
                "shells prone to overshoot and dropped HLR silhouettes. Use `revolve(360)` for axisymmetric "
                "shells or ruled `BRepOffsetAPI_ThruSections(False, True, 1e-6)` / `ruled=True`."
            ),
        )

    if extrude_both_lines:
        _add_issue(
            issues,
            errors,
            warnings,
            sev="warn",
            code="EXTRUDE_BOTH_SPLIT",
            fix=(
                f"`.extrude(d, both=True)` at line(s) {sorted(set(extrude_both_lines))[:5]} extrudes `2*d` total "
                "AND creates an unmergeable mid-plane seam splitting side/cylindrical faces into two (e.g., 1 hole "
                "becomes 2 cylindrical faces and 3 circular edges). Offset the workplane and extrude one-way, or use `.hole()`."
            ),
        )

    if positive_cut_blind_lines:
        _add_issue(
            issues,
            errors,
            warnings,
            sev="warn",
            code="POSITIVE_CUT_BLIND",
            fix=(
                f"`.cutBlind(<positive>)` at line(s) {sorted(set(positive_cut_blind_lines))[:5]} cuts along the "
                "workplane's +normal (outward into empty air on `.faces(...).workplane()`, silently leaving the "
                "solid uncut). Pass a negative distance `.cutBlind(-d)` to cut into the body, or use explicit 3D `.cut(cutter)`."
            ),
        )

    if bare_all_edges_fillet_lines:
        _add_issue(
            issues,
            errors,
            warnings,
            sev="warn",
            code="BARE_ALL_EDGES_FILLET",
            fix=(
                f"Unfiltered `.edges().fillet(...)` at line(s) {sorted(set(bare_all_edges_fillet_lines))[:5]} rounds "
                "ALL 3D edges (e.g. 12 edges on a box). For a rounded 2D profile or extruded vertical corners, "
                "filter edges with `.edges('|Z').fillet(r)` (or fillet the 2D sketch) unless all 3D edges were explicitly requested."
            ),
        )

    if char_count > max_chars:
        _add_issue(
            issues,
            errors,
            warnings,
            sev="warn",
            code="SCRIPT_LENGTH_RISK",
            fix=(
                f"Script length is {char_count} chars (>{max_chars}); refactor repeated features "
                "into helper functions or loops."
            ),
        )

    if mode == "assembly":
        union_lines = [ln for ln, name in method_calls if name in {"union", "fuse"}]
        if union_lines and not uses_assembly:
            _add_issue(
                issues,
                errors,
                warnings,
                sev="warn",
                code="ASSEMBLY_MONOLITH_UNION",
                fix=(
                    f"Assembly mode: found union/fuse at line(s) {union_lines[:6]} without `cq.Assembly` or "
                    "`Compound.makeCompound`. Verify separate components are NOT fused into one monolithic solid."
                ),
            )
        if not uses_assembly:
            _add_issue(
                issues,
                errors,
                warnings,
                sev="warn",
                code="ASSEMBLY_NO_COMPOUND",
                fix=(
                    "Assembly mode: no `cq.Assembly()` / `Compound.makeCompound()` / multi-solid `.add()` or "
                    "`combine=False` pattern detected; multi-part designs must preserve independent closed solids."
                ),
            )

    exports = sorted(top_assigns & {"result", "final_result", "assy", "assembly"})
    return {
        "ok": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "issues": issues,
        "metrics": {
            "char_count": char_count,
            "line_count": line_count,
            "exports": exports,
            "uses_assembly": uses_assembly,
            "import_count": len(imports),
        },
    }


def _first_str_arg(call: ast.Call) -> str | None:
    if call.args and isinstance(call.args[0], ast.Constant) and isinstance(call.args[0].value, str):
        return call.args[0].value
    return None


def _is_dressup_target(target_obj: ast.AST, dressup_vars: set[str]) -> bool:
    if isinstance(target_obj, ast.Name):
        if target_obj.id in dressup_vars:
            return True
        lower = target_obj.id.lower()
        return any(hint in lower for hint in _DRESSUP_NAME_HINTS)
    if isinstance(target_obj, ast.Attribute):
        lower = target_obj.attr.lower()
        return any(hint in lower for hint in _DRESSUP_NAME_HINTS)
    return False


def _node_pos(node: ast.AST) -> tuple[int, int]:
    return (getattr(node, "lineno", 0), getattr(node, "col_offset", 0))


def _contains_topo_name(node: ast.AST) -> bool:
    return any(
        isinstance(sub, ast.Constant) and isinstance(sub.value, str) and bool(_TOPO_NAME_RE.search(sub.value))
        for sub in ast.walk(node)
    )


def _partition_scopes(tree: ast.Module) -> list[list[ast.AST]]:
    """Partition AST nodes into module top-level scope and each function scope separately."""
    scopes: list[list[ast.AST]] = []

    def _visit(stmts: list[ast.stmt]) -> None:
        current: list[ast.AST] = []
        stack: list[ast.AST] = list(stmts)
        while stack:
            node = stack.pop()
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                _visit(node.body)
                continue
            current.append(node)
            stack.extend(ast.iter_child_nodes(node))
        scopes.append(current)

    _visit(tree.body)
    return scopes


def check_freecad_static(
    code: str,
    expect_mode: str = "partdesign",
    has_precondition: bool = False,
) -> dict[str, Any]:
    """Static pre-flight audit for FreeCAD scripts."""
    errors: list[str] = []
    warnings: list[str] = []
    issues: list[dict[str, str]] = []

    norm_mode = expect_mode.strip().lower()
    if norm_mode not in _SUPPORTED_FREECAD_MODES:
        norm_mode = expect_mode.strip().lower()

    char_count = len(code)
    line_count = code.count("\n") + 1

    try:
        tree = ast.parse(code)
    except SyntaxError as exc:
        msg = f"SyntaxError at line {exc.lineno}: {exc.msg}"
        _add_issue(issues, errors, warnings, sev="err", code="SYNTAX_ERROR", fix=msg)
        return {
            "ok": False,
            "errors": errors,
            "warnings": warnings,
            "issues": issues,
            "metrics": {"char_count": char_count, "line_count": line_count, "expect_mode": norm_mode},
        }

    string_literals: set[str] = set()
    attr_calls: set[str] = set()
    imports: set[str] = set()
    recompute_positions: list[tuple[int, int]] = []
    save_positions: list[tuple[int, int]] = []

    disallowed_part_make: list[tuple[int, str]] = []
    disallowed_add_objects: list[tuple[int, str]] = []
    dressup_vars: set[str] = set()
    cam_op_positions: list[tuple[int, int]] = []

    scoped_calls: list[dict[str, list[tuple[int, int]]]] = []

    for scope_nodes in _partition_scopes(tree):
        s_recompute: list[tuple[int, int]] = []
        s_save: list[tuple[int, int]] = []
        s_fillet_chamfer: list[tuple[int, int]] = []
        s_primary_pd: list[tuple[int, int]] = []
        s_cam_op: list[tuple[int, int]] = []

        for node in scope_nodes:
            if isinstance(node, ast.Import):
                for alias in node.names:
                    imports.add(alias.name.split(".")[0])
            elif isinstance(node, ast.ImportFrom) and node.module:
                imports.add(node.module.split(".")[0])
            elif isinstance(node, ast.Constant) and isinstance(node.value, str):
                string_literals.add(node.value)
            elif isinstance(node, ast.Assign) and isinstance(node.value, ast.Call):
                if isinstance(node.value.func, ast.Attribute) and node.value.func.attr in {"addObject", "newObject"}:
                    obj_type = _first_str_arg(node.value)
                    if obj_type in _DRESSUP_TYPES:
                        for tgt in node.targets:
                            dressup_vars.update(_extract_target_names(tgt))
            elif isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
                attr = node.func.attr
                attr_calls.add(attr)
                pos = _node_pos(node)
                ln = pos[0]
                if attr == "recompute":
                    recompute_positions.append(pos)
                    s_recompute.append(pos)
                elif attr in {"saveAs", "save"}:
                    save_positions.append(pos)
                    s_save.append(pos)

                chain = _dotted_name(node.func)
                if attr.startswith("make") and (
                    (len(chain) >= 2 and chain[-2] == "Part")
                    or attr in {"makeBox", "makeCylinder", "makeSphere", "makeCone", "makeTorus"}
                ):
                    disallowed_part_make.append((ln, ".".join(chain[-2:]) if len(chain) >= 2 else attr))

                if attr in {"addObject", "newObject"}:
                    obj_type = _first_str_arg(node)
                    if obj_type in _DISALLOWED_PARTDESIGN_TYPES:
                        disallowed_add_objects.append((ln, obj_type))
                    if obj_type in _FILLET_CHAMFER_TYPES:
                        s_fillet_chamfer.append(pos)
                    if obj_type in _PRIMARY_PD_TYPES:
                        s_primary_pd.append(pos)
                    if obj_type and (obj_type.startswith("Path::") or "CAM" in obj_type):
                        cam_op_positions.append(pos)
                        s_cam_op.append(pos)

        scoped_calls.append(
            {
                "recompute": s_recompute,
                "save": s_save,
                "fillet_chamfer": s_fillet_chamfer,
                "primary_pd": s_primary_pd,
                "cam_op": s_cam_op,
            }
        )

    brittle_topo_lines: list[int] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            for tgt in node.targets:
                if (
                    isinstance(tgt, ast.Attribute)
                    and tgt.attr in {"AttachmentSupport", "Support"}
                    and not _is_dressup_target(tgt.value, dressup_vars)
                    and _contains_topo_name(node.value)
                ):
                    brittle_topo_lines.append(getattr(node, "lineno", 0))
        elif (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "setattr"
            and len(node.args) >= 3
            and isinstance(node.args[1], ast.Constant)
            and node.args[1].value in {"AttachmentSupport", "Support"}
            and not _is_dressup_target(node.args[0], dressup_vars)
            and _contains_topo_name(node.args[2])
        ):
            brittle_topo_lines.append(getattr(node, "lineno", 0))

    opens_existing = has_precondition or ("openDocument" in attr_calls)

    if not recompute_positions:
        _add_issue(
            issues,
            errors,
            warnings,
            sev="err",
            code="MISSING_RECOMPUTE",
            fix="Missing `doc.recompute()` call; FreeCAD Body/Tip shapes will be stale or null.",
        )
    else:
        for sc in scoped_calls:
            if sc["save"] and sc["recompute"]:
                last_save = max(sc["save"])
                if not any(pos < last_save for pos in sc["recompute"]):
                    _add_issue(
                        issues,
                        errors,
                        warnings,
                        sev="err",
                        code="RECOMPUTE_AFTER_SAVE",
                        fix=(
                            f"`recompute()` must be called before the final `saveAs()`/`save()` at line "
                            f"{last_save[0]} so persisted shapes are up to date."
                        ),
                    )
                    break

    if not save_positions:
        _add_issue(
            issues,
            errors,
            warnings,
            sev="warn",
            code="MISSING_SAVE",
            fix="No `doc.saveAs(...)` / `doc.save()` detected; ensure `.FCStd` artifact is written.",
        )

    if norm_mode == "partdesign":
        has_body = "PartDesign::Body" in string_literals
        if not has_body and not opens_existing:
            _add_issue(
                issues,
                errors,
                warnings,
                sev="err",
                code="MISSING_PARTDESIGN_BODY",
                fix="Missing `PartDesign::Body`: parametric PartDesign contract requires an editable Body feature tree.",
            )
        if disallowed_part_make:
            sample = ", ".join(f"{name}@L{ln}" for ln, name in disallowed_part_make[:5])
            _add_issue(
                issues,
                errors,
                warnings,
                sev="err",
                code="DISALLOWED_STATIC_SHAPE",
                fix=(
                    f"Disallowed static `Part.make*` shape injection in PartDesign mode ({sample}); "
                    "build via Sketcher + PartDesign Pad/Pocket/Revolution/Groove."
                ),
            )
        if disallowed_add_objects:
            sample = ", ".join(f"{typ}@L{ln}" for ln, typ in disallowed_add_objects[:5])
            _add_issue(
                issues,
                errors,
                warnings,
                sev="err",
                code="DISALLOWED_STATIC_SHAPE",
                fix=(
                    f"Disallowed static/non-parametric object creation in PartDesign mode ({sample}); "
                    "use PartDesign features or `PartDesign::SubShapeBinder` instead."
                ),
            )
        if "Sketcher::SketchObject" not in string_literals and not opens_existing:
            _add_issue(
                issues,
                errors,
                warnings,
                sev="warn",
                code="MISSING_SKETCH_OBJECT",
                fix="No `Sketcher::SketchObject` found; ensure dimensions are backed by constrained sketches.",
            )

    if brittle_topo_lines:
        _add_issue(
            issues,
            errors,
            warnings,
            sev="warn",
            code="BRITTLE_TOPO_NAMING",
            fix=(
                f"Brittle topological name (Face/Edge/Vertex index) in AttachmentSupport/Support at line(s) "
                f"{sorted(set(brittle_topo_lines))[:5]}; attach sketches to origin planes or datum planes."
            ),
        )

    for sc in scoped_calls:
        if sc["fillet_chamfer"] and sc["primary_pd"] and min(sc["fillet_chamfer"]) < max(sc["primary_pd"]):
            _add_issue(
                issues,
                errors,
                warnings,
                sev="warn",
                code="DRESSUP_BEFORE_FEATURE",
                fix=(
                    f"`PartDesign::Fillet`/`Chamfer` at line {min(sc['fillet_chamfer'])[0]} precedes a "
                    f"subsequent Pad/Pocket/Hole at line {max(sc['primary_pd'])[0]}; apply dress-up features last."
                ),
            )
            break

    if has_precondition:
        if "openDocument" not in attr_calls:
            _add_issue(
                issues,
                errors,
                warnings,
                sev="err",
                code="MISSING_OPEN_DOCUMENT",
                fix=(
                    "Precondition task must open the supplied `.FCStd` via `FreeCAD.openDocument(...)` "
                    "instead of creating a blank document from scratch."
                ),
            )
        if "newDocument" in attr_calls:
            _add_issue(
                issues,
                errors,
                warnings,
                sev="warn",
                code="NEW_DOCUMENT_IN_PRECONDITION",
                fix=(
                    "`newDocument` detected on a precondition task: verify you are not overwriting/discarding "
                    "supplied Target/Stock/Assembly fixtures."
                ),
            )

    if norm_mode == "sketch":
        if "addConstraint" not in attr_calls:
            _add_issue(
                issues,
                errors,
                warnings,
                sev="warn",
                code="SKETCH_NO_CONSTRAINTS",
                fix="Sketch mode: no `addConstraint(...)` call detected; fully constrain sketch geometry.",
            )
        if "solve" not in attr_calls and not recompute_positions:
            _add_issue(
                issues,
                errors,
                warnings,
                sev="warn",
                code="SKETCH_NO_SOLVE",
                fix="Sketch mode: call `sketch.solve()` and `doc.recompute()` to verify DOF == 0.",
            )
    elif norm_mode == "assembly":
        has_joints = any("Joint" in s for s in string_literals) or bool(attr_calls & {"createJoint", "addJoint"})
        if not has_joints:
            _add_issue(
                issues,
                errors,
                warnings,
                sev="warn",
                code="ASSEMBLY_NO_JOINTS",
                fix=(
                    "Assembly mode: no joint object (`Assembly::JointObject` / joint creation) detected; "
                    "constrain assembly parts with joints."
                ),
            )
    elif norm_mode == "cam":
        has_cam_ops = (
            bool(cam_op_positions)
            or any(s.startswith("Path") or "Profile" in s or "Pocket" in s or "Job" in s for s in string_literals)
            or ("Path" in imports)
        )
        if not has_cam_ops:
            _add_issue(
                issues,
                errors,
                warnings,
                sev="warn",
                code="CAM_NO_OPERATIONS",
                fix="CAM mode: no Path/CAM job or operation detected.",
            )
        for sc in scoped_calls:
            if sc["cam_op"] and sc["recompute"] and max(sc["recompute"]) < max(sc["cam_op"]):
                _add_issue(
                    issues,
                    errors,
                    warnings,
                    sev="warn",
                    code="CAM_OPERATION_RECOMPUTE",
                    fix="CAM mode: call `doc.recompute()` after adding all CAM operations so toolpaths regenerate.",
                )
                break
    elif norm_mode == "fem":
        has_solver = (
            "ObjectsFem" in imports
            or any("Solver" in s or "Fem::" in s or "CalculiX" in s for s in string_literals)
            or bool(attr_calls & {"makeSolverCalculiXCcxTools", "makeSolverCalculix", "run"})
        )
        has_csv = "csv" in imports or any(".csv" in s.lower() for s in string_literals) or ("to_csv" in attr_calls)
        if not has_solver:
            _add_issue(
                issues,
                errors,
                warnings,
                sev="warn",
                code="FEM_NO_SOLVER",
                fix="FEM mode: no FEM solver setup/execution detected (e.g., `ObjectsFem.makeSolverCalculiXCcxTools`).",
            )
        if not has_csv:
            _add_issue(
                issues,
                errors,
                warnings,
                sev="warn",
                code="FEM_NO_CSV_EXPORT",
                fix="FEM mode: no CSV results export detected; write solver summary metrics to CSV.",
            )

    return {
        "ok": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "issues": issues,
        "metrics": {
            "char_count": char_count,
            "line_count": line_count,
            "expect_mode": norm_mode,
            "opens_existing": opens_existing,
            "recompute_count": len(recompute_positions),
            "save_count": len(save_positions),
        },
    }
