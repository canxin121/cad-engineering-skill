"""Unit tests for the self-contained `skills/cad-engineering/` skill and bundled scripts."""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path
from typing import Any
from unittest import TestCase

from experiments.paths import ROOT

SKILL_DIR = ROOT / "skills" / "cad-engineering"
SCRIPTS_DIR = SKILL_DIR / "scripts"
CAD_KIT = SCRIPTS_DIR / "cad_kit.py"


def _load_script_module(mod_name: str, filename: str):
    if str(SCRIPTS_DIR) not in sys.path:
        sys.path.insert(0, str(SCRIPTS_DIR))
    spec = importlib.util.spec_from_file_location(mod_name, SCRIPTS_DIR / filename)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _load_static_checks():
    return _load_script_module("cad_engineering_static_checks", "static_checks.py")


def _load_fc_archive_probe():
    return _load_script_module("cad_engineering_fc_archive_probe", "fc_archive_probe.py")


def _load_fc_probe():
    return _load_script_module("cad_engineering_fc_probe", "fc_probe.py")


def _is_ok(res: dict[str, Any]) -> bool:
    if "ok" in res:
        return bool(res["ok"])
    if "pass_preflight" in res:
        return res["pass_preflight"] is True
    for key in ("actionable_fixes", "issues"):
        items = res.get(key)
        if isinstance(items, list) and any(isinstance(i, dict) and i.get("sev") == "err" for i in items):
            return False
    return not bool(res.get("errors"))


def _all_messages(res: dict[str, Any]) -> list[str]:
    msgs: list[str] = []
    for key in ("errors", "warnings", "actionable_fixes"):
        val = res.get(key)
        if isinstance(val, list):
            msgs.extend(str(item) for item in val)
    return msgs


def _make_fcstd(
    path: Path,
    objects_xml: str,
    object_data_xml: str,
    extra_members: dict[str, str] | None = None,
) -> Path:
    doc_xml = (
        "<?xml version='1.0' encoding='utf-8'?>\n"
        '<Document SchemaVersion="4" ProgramVersion="1.0.0">\n'
        '  <Properties Count="0"/>\n'
        f"  <Objects>\n{objects_xml}\n  </Objects>\n"
        f"  <ObjectData>\n{object_data_xml}\n  </ObjectData>\n"
        "</Document>\n"
    )
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("Document.xml", doc_xml)
        for name, content in (extra_members or {}).items():
            zf.writestr(name, content)
    return path


def _placement_prop(px: float = 0.0, py: float = 0.0, pz: float = 0.0) -> str:
    return (
        '      <Property name="Placement" type="App::PropertyPlacement">\n'
        f'        <PropertyPlacement Px="{px}" Py="{py}" Pz="{pz}" Q0="0" Q1="0" Q2="0" Q3="1"/>\n'
        "      </Property>"
    )


class StaticChecksTest(TestCase):
    def test_cadquery_final_result_error(self):
        sc = _load_static_checks()
        bad_code = (
            "import cadquery as cq\n"
            "final_result = cq.Workplane('XY').box(10, 10, 10).union(cq.Workplane('XY').box(5, 5, 5))\n"
        )
        res = sc.check_cadquery_static(bad_code, mode="assembly")
        self.assertFalse(res["ok"])
        self.assertTrue(any("final_result" in e for e in res["errors"]), res)

    def test_cadquery_result_inside_main_guard_accepted(self):
        sc = _load_static_checks()
        code = (
            "import cadquery as cq\n"
            "if __name__ == '__main__':\n"
            "    result = cq.Workplane('XY').box(10, 10, 10)\n"
        )
        res = sc.check_cadquery_static(code, mode="single")
        self.assertTrue(res["ok"], res)

    def test_cadquery_show_object_flagged_but_plt_show_ignored(self):
        sc = _load_static_checks()
        code_show = (
            "import cadquery as cq\n"
            "result = cq.Workplane('XY').box(10, 10, 10)\n"
            "show_object(result)\n"
        )
        res_show = sc.check_cadquery_static(code_show, mode="single")
        self.assertTrue(any(i.get("code") == "GUI_DISPLAY_CALL" for i in res_show.get("issues", [])), res_show)

        code_plt = (
            "import cadquery as cq\n"
            "import matplotlib.pyplot as plt\n"
            "result = cq.Workplane('XY').box(10, 10, 10)\n"
            "plt.show()\n"
        )
        res_plt = sc.check_cadquery_static(code_plt, mode="single")
        self.assertTrue(res_plt["ok"], res_plt)
        self.assertFalse(
            any("show_object" in m or "plt.show" in m for m in _all_messages(res_plt)),
            res_plt,
        )

    def test_cadquery_missing_import_math_flagged(self):
        sc = _load_static_checks()
        code = (
            "import cadquery as cq\n"
            "r = 10.0 * math.sin(math.pi / 4.0)\n"
            "result = cq.Workplane('XY').box(r, r, 10)\n"
        )
        res = sc.check_cadquery_static(code, mode="single")
        self.assertTrue(any("math" in m.lower() for m in _all_messages(res)), res)

    def test_cadquery_raw_assembly_warned_and_tocompound_accepted(self):
        sc = _load_static_checks()
        raw_assy = (
            "import cadquery as cq\n"
            "a = cq.Workplane('XY').box(10, 10, 10)\n"
            "b = cq.Workplane('XY').transformed(offset=(0, 0, 10)).box(10, 10, 5)\n"
            "assy = cq.Assembly()\n"
            "assy.add(a, name='base')\n"
            "assy.add(b, name='top')\n"
            "result = assy\n"
        )
        res_raw = sc.check_cadquery_static(raw_assy, mode="assembly")
        self.assertTrue(
            any("tocompound" in w.lower() or "assembly" in w.lower() for w in res_raw["warnings"]),
            res_raw,
        )

        clean_assy = (
            "import cadquery as cq\n"
            "a = cq.Workplane('XY').box(10, 10, 10)\n"
            "b = cq.Workplane('XY').transformed(offset=(0, 0, 10)).box(10, 10, 5)\n"
            "assy = cq.Assembly()\n"
            "assy.add(a, name='base')\n"
            "assy.add(b, name='top')\n"
            "result = assy.toCompound()\n"
        )
        res_clean = sc.check_cadquery_static(clean_assy, mode="assembly")
        self.assertTrue(res_clean["ok"], res_clean)
        self.assertEqual(res_clean["warnings"], [])

    def test_cadquery_reassigned_assembly_tocompound_clears_raw_assembly_warning(self):
        sc = _load_static_checks()
        code = (
            "import cadquery as cq\n"
            "box = cq.Workplane('XY').box(10, 10, 10)\n"
            "result = cq.Assembly()\n"
            "result.add(box, name='box')\n"
            "result = result.toCompound()\n"
        )
        res = sc.check_cadquery_static(code, mode="assembly")
        self.assertTrue(res["ok"], res)
        self.assertEqual(res["warnings"], [], res)
        codes = {i.get("code") for i in res.get("issues", [])}
        self.assertNotIn("RAW_ASSEMBLY_EXPORT", codes, res)

    def test_cadquery_top_level_for_loop_result_accepted(self):
        sc = _load_static_checks()
        code = (
            "import cadquery as cq\n"
            "for i in range(2):\n"
            "    result = cq.Workplane('XY').box(10 + i, 10, 10)\n"
        )
        res = sc.check_cadquery_static(code, mode="single")
        self.assertTrue(res["ok"], res)
        codes = {i.get("code") for i in res.get("issues", [])}
        self.assertNotIn("MISSING_RESULT", codes, res)

    def test_cadquery_long_script_warning(self):
        sc = _load_static_checks()
        long_code = (
            "import cadquery as cq\n"
            + ("# parametric dimension comment padding line\n" * 15)
            + "result = cq.Workplane('XY').box(10, 10, 10)\n"
        )
        res = sc.check_cadquery_static(long_code, mode="single", max_chars=200)
        self.assertTrue(res["warnings"], res)

    def test_freecad_part_make_and_shapebinder_vs_subshapebinder(self):
        sc = _load_static_checks()
        bad_fc = (
            "import FreeCAD, Part\n"
            "doc = FreeCAD.newDocument('Doc')\n"
            "body = doc.addObject('PartDesign::Body', 'Body')\n"
            "binder = body.newObject('PartDesign::ShapeBinder', 'Binder')\n"
            "box = Part.makeBox(10, 10, 10)\n"
            "doc.recompute()\n"
            "doc.saveAs('/tmp/out.FCStd')\n"
        )
        res_bad = sc.check_freecad_static(bad_fc, expect_mode="partdesign")
        msgs_bad = _all_messages(res_bad)
        self.assertTrue(any("part.make" in m.lower() for m in msgs_bad), res_bad)
        self.assertTrue(any("shapebinder" in m.lower() for m in msgs_bad), res_bad)

        good_fc = (
            "import FreeCAD\n"
            "doc = FreeCAD.newDocument('Doc')\n"
            "body = doc.addObject('PartDesign::Body', 'Body')\n"
            "binder = body.newObject('PartDesign::SubShapeBinder', 'SubBinder')\n"
            "doc.recompute()\n"
            "doc.saveAs('/tmp/out.FCStd')\n"
        )
        res_good = sc.check_freecad_static(good_fc, expect_mode="partdesign")
        self.assertTrue(res_good["ok"], res_good)
        self.assertFalse(any("shapebinder" in m.lower() for m in _all_messages(res_good)), res_good)

    def test_freecad_part_mode_allows_part_primitives_without_body(self):
        sc = _load_static_checks()
        part_code = (
            "import FreeCAD, Part\n"
            "doc = FreeCAD.newDocument('Doc')\n"
            "box_obj = doc.addObject('Part::Box', 'Box')\n"
            "shape = Part.makeBox(10, 20, 30)\n"
            "doc.recompute()\n"
            "doc.saveAs('/tmp/part_out.FCStd')\n"
        )
        res = sc.check_freecad_static(part_code, expect_mode="part")
        self.assertTrue(res["ok"], res)
        codes = {i.get("code") for i in res.get("issues", [])}
        self.assertNotIn("DISALLOWED_STATIC_SHAPE", codes, res)
        self.assertNotIn("MISSING_PARTDESIGN_BODY", codes, res)

    def test_freecad_recompute_after_saveas_flagged(self):
        sc = _load_static_checks()
        bad_order = (
            "import FreeCAD\n"
            "doc = FreeCAD.newDocument('Doc')\n"
            "body = doc.addObject('PartDesign::Body', 'Body')\n"
            "doc.saveAs('/tmp/out.FCStd')\n"
            "doc.recompute()\n"
        )
        res = sc.check_freecad_static(bad_order, expect_mode="partdesign")
        msgs = _all_messages(res)
        self.assertTrue(any("recompute" in m.lower() and "save" in m.lower() for m in msgs), res)

    def test_freecad_helper_save_above_main_no_false_recompute_after_save(self):
        sc = _load_static_checks()
        code = (
            "import FreeCAD\n"
            "def save_doc(doc, path):\n"
            "    doc.saveAs(path)\n"
            "\n"
            "def main():\n"
            "    doc = FreeCAD.newDocument('Doc')\n"
            "    body = doc.addObject('PartDesign::Body', 'Body')\n"
            "    doc.recompute()\n"
            "    save_doc(doc, '/tmp/out.FCStd')\n"
            "\n"
            "if __name__ == '__main__':\n"
            "    main()\n"
        )
        res = sc.check_freecad_static(code, expect_mode="partdesign")
        self.assertTrue(res["ok"], res)
        codes = {i.get("code") for i in res.get("issues", [])}
        self.assertNotIn("RECOMPUTE_AFTER_SAVE", codes, res)

    def test_freecad_face_reference_in_attachment_support_warned(self):
        sc = _load_static_checks()
        code = (
            "import FreeCAD\n"
            "doc = FreeCAD.newDocument('Doc')\n"
            "body = doc.addObject('PartDesign::Body', 'Body')\n"
            "sketch = body.newObject('Sketcher::SketchObject', 'Sketch')\n"
            "sketch.AttachmentSupport = [(pad, 'Face12')]\n"
            "doc.recompute()\n"
            "doc.saveAs('/tmp/out.FCStd')\n"
        )
        res = sc.check_freecad_static(code, expect_mode="partdesign")
        self.assertTrue(
            any("face" in w.lower() or "topological" in w.lower() for w in res["warnings"]),
            res,
        )

    def test_freecad_edit_script_with_opendocument_not_flagged_for_missing_body(self):
        sc = _load_static_checks()
        edit_code = (
            "import FreeCAD\n"
            "doc = FreeCAD.openDocument('/tmp/base.FCStd')\n"
            "pad = doc.getObject('Pad')\n"
            "pad.Length = 25.0\n"
            "doc.recompute()\n"
            "doc.saveAs('/tmp/out.FCStd')\n"
        )
        res = sc.check_freecad_static(edit_code, expect_mode="partdesign", has_precondition=True)
        self.assertTrue(res["ok"], res)
        self.assertFalse(any("PartDesign::Body" in e for e in res["errors"]), res)

    def test_freecad_precondition_missing_opendocument_flagged_despite_path_open(self):
        sc = _load_static_checks()
        bad_pre = (
            "from pathlib import Path\n"
            "import FreeCAD\n"
            "with Path('/tmp/log.txt').open('w') as f:\n"
            "    f.write('ok')\n"
            "doc = FreeCAD.newDocument('X')\n"
            "doc.recompute()\n"
            "doc.saveAs('/tmp/x.FCStd')\n"
        )
        res = sc.check_freecad_static(bad_pre, expect_mode="assembly", has_precondition=True)
        self.assertFalse(res["ok"], res)
        self.assertTrue(any("opendocument" in e.lower() for e in res["errors"]), res)


class FcArchiveProbeTest(TestCase):
    def test_partdesign_valid_vs_missing_body_tip(self):
        ap = _load_fc_archive_probe()
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            valid_path = _make_fcstd(
                tmp_dir / "valid_pd.FCStd",
                '    <Object type="PartDesign::Body" name="Body"/>\n'
                '    <Object type="PartDesign::Pad" name="Pad"/>',
                '    <Object name="Body">\n'
                "      <Properties>\n"
                '        <Property name="Label" type="App::PropertyString"><String value="Body"/></Property>\n'
                '        <Property name="Tip" type="App::PropertyLink"><Link value="Pad"/></Property>\n'
                "      </Properties>\n"
                "    </Object>\n"
                '    <Object name="Pad">\n'
                "      <Properties>\n"
                '        <Property name="Label" type="App::PropertyString"><String value="Pad"/></Property>\n'
                "      </Properties>\n"
                "    </Object>",
                extra_members={"PartShape.brp": "DBRep_DrawableShape"},
            )
            res_valid = ap.inspect_fcstd_archive(valid_path, expect_mode="partdesign")
            self.assertTrue(_is_ok(res_valid), res_valid)

            missing_tip = _make_fcstd(
                tmp_dir / "missing_tip.FCStd",
                '    <Object type="PartDesign::Body" name="Body"/>\n'
                '    <Object type="PartDesign::Pad" name="Pad"/>',
                '    <Object name="Body">\n'
                "      <Properties>\n"
                '        <Property name="Label" type="App::PropertyString"><String value="Body"/></Property>\n'
                '        <Property name="Tip" type="App::PropertyLink"><Link value=""/></Property>\n'
                "      </Properties>\n"
                "    </Object>",
            )
            res_missing = ap.inspect_fcstd_archive(missing_tip, expect_mode="partdesign")
            self.assertFalse(_is_ok(res_missing), res_missing)
            self.assertTrue(any("tip" in m.lower() for m in _all_messages(res_missing)), res_missing)

    def test_infer_mode_part_mesh_and_measure_with_body(self):
        ap = _load_fc_archive_probe()
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            part_box = _make_fcstd(
                tmp_dir / "part_box.FCStd",
                '    <Object type="Part::Box" name="Box"/>',
                '    <Object name="Box">\n'
                "      <Properties>\n"
                '        <Property name="Label" type="App::PropertyString"><String value="Box"/></Property>\n'
                "      </Properties>\n"
                "    </Object>",
                extra_members={"PartShape.brp": "DBRep_DrawableShape"},
            )
            res_part = ap.inspect_fcstd_archive(part_box, expect_mode="auto")
            self.assertEqual(res_part["resolved_mode"], "part", res_part)

            mesh_with_body = _make_fcstd(
                tmp_dir / "mesh_with_body.FCStd",
                '    <Object type="PartDesign::Body" name="Body"/>\n'
                '    <Object type="Mesh::Feature" name="Mesh"/>',
                '    <Object name="Body"><Properties/></Object>\n'
                '    <Object name="Mesh"><Properties/></Object>',
                extra_members={"MeshKernel.bms": "MESH"},
            )
            res_mesh = ap.inspect_fcstd_archive(mesh_with_body, expect_mode="auto")
            self.assertEqual(res_mesh["resolved_mode"], "mesh", res_mesh)

            measure_with_body = _make_fcstd(
                tmp_dir / "measure_with_body.FCStd",
                '    <Object type="PartDesign::Body" name="Body"/>\n'
                '    <Object type="Measure::MeasureDistance" name="Distance"/>',
                '    <Object name="Body"><Properties/></Object>\n'
                '    <Object name="Distance"><Properties/></Object>',
            )
            res_measure = ap.inspect_fcstd_archive(measure_with_body, expect_mode="auto")
            self.assertEqual(res_measure["resolved_mode"], "measure", res_measure)

    def test_sketch_unconstrained_and_root_axis_heuristic(self):
        ap = _load_fc_archive_probe()
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            sketch_path = _make_fcstd(
                tmp_dir / "sketch.FCStd",
                '    <Object type="Sketcher::SketchObject" name="Sketch"/>',
                '    <Object name="Sketch">\n'
                "      <Properties>\n"
                '        <Property name="FullyConstrained" type="App::PropertyBool"><Bool value="false"/></Property>\n'
                '        <Property name="Constraints" type="Sketcher::PropertyConstraintList">\n'
                '          <ConstraintList count="3">\n'
                '            <Constrain Name="" Type="1" First="0" FirstPos="1" Second="-1" SecondPos="1"/>\n'
                '            <Constrain Name="" Type="13" First="0" FirstPos="2" Second="-1" SecondPos="0"/>\n'
                '            <Constrain Name="" Type="13" First="1" FirstPos="1" Second="-2" SecondPos="0"/>\n'
                "          </ConstraintList>\n"
                "        </Property>\n"
                "      </Properties>\n"
                "    </Object>",
            )
            res = ap.inspect_fcstd_archive(sketch_path, expect_mode="sketch")
            msgs = _all_messages(res)
            self.assertTrue(
                any("fullyconstrained" in m.lower() or "constrain" in m.lower() for m in msgs),
                res,
            )
            serialized = json.dumps(res).lower()
            self.assertTrue(
                "root" in serialized or "axis" in serialized or "over" in serialized or "constrain" in serialized,
                res,
            )

    def test_sketch_deactivated_root_axis_constraint_ignored(self):
        ap = _load_fc_archive_probe()
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            sketch_path = _make_fcstd(
                tmp_dir / "sketch_inactive_root.FCStd",
                '    <Object type="Sketcher::SketchObject" name="Sketch"/>',
                '    <Object name="Sketch">\n'
                "      <Properties>\n"
                '        <Property name="FullyConstrained" type="App::PropertyBool"><Bool value="true"/></Property>\n'
                '        <Property name="Geometry" type="Part::PropertyGeometryList">\n'
                '          <GeometryList count="1">\n'
                '            <Geometry type="Part::GeomLineSegment"/>\n'
                "          </GeometryList>\n"
                "        </Property>\n"
                '        <Property name="Constraints" type="Sketcher::PropertyConstraintList">\n'
                '          <ConstraintList count="1">\n'
                '            <Constrain Name="" Type="10" First="-1" FirstPos="0" '
                'Second="0" SecondPos="1" IsActive="0"/>\n'
                "          </ConstraintList>\n"
                "        </Property>\n"
                "      </Properties>\n"
                "    </Object>",
            )
            res = ap.inspect_fcstd_archive(sketch_path, expect_mode="sketch")
            codes = {f.get("code") for f in res.get("actionable_fixes", [])}
            self.assertNotIn("SKETCH_ROOT_AXIS_CONSTRAINT", codes, res)
            self.assertTrue(_is_ok(res), res)

    def test_assembly_grounded_joint_and_joint_type_counts(self):
        ap = _load_fc_archive_probe()
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            assy_path = _make_fcstd(
                tmp_dir / "assy.FCStd",
                '    <Object type="Assembly::AssemblyObject" name="Assembly"/>\n'
                '    <Object type="PartDesign::Body" name="BasePart"/>\n'
                '    <Object type="PartDesign::Body" name="ArmPart"/>\n'
                '    <Object type="App::FeaturePython" name="GroundedJoint"/>\n'
                '    <Object type="App::FeaturePython" name="RevoluteJoint"/>',
                '    <Object name="GroundedJoint">\n'
                "      <Properties>\n"
                '        <Property name="ObjectToGround" type="App::PropertyLink"><Link value="BasePart"/></Property>\n'
                "      </Properties>\n"
                "    </Object>\n"
                '    <Object name="RevoluteJoint">\n'
                "      <Properties>\n"
                '        <Property name="JointType" type="App::PropertyEnumeration">\n'
                '          <Integer value="1"/>\n'
                '          <CustomEnumList count="2">\n'
                '            <CustomEnum value="Fixed"/>\n'
                '            <CustomEnum value="Revolute"/>\n'
                "          </CustomEnumList>\n"
                "        </Property>\n"
                "      </Properties>\n"
                "    </Object>",
                extra_members={"PartShape.brp": "DBRep_DrawableShape"},
            )
            res = ap.inspect_fcstd_archive(assy_path, expect_mode="assembly")
            self.assertTrue(_is_ok(res), res)
            serialized = json.dumps(res).lower()
            self.assertIn("grounded", serialized)
            self.assertIn("joint", serialized)

    def test_assembly_custom_enum_rackpinion_gears_and_groundedjoint001(self):
        ap = _load_fc_archive_probe()
        enum_list = (
            '          <CustomEnumList count="12">\n'
            '            <Enum value="Fixed"/>\n'
            '            <Enum value="Revolute"/>\n'
            '            <Enum value="Cylindrical"/>\n'
            '            <Enum value="Slider"/>\n'
            '            <Enum value="Ball"/>\n'
            '            <Enum value="Distance"/>\n'
            '            <Enum value="Parallel"/>\n'
            '            <Enum value="Perpendicular"/>\n'
            '            <Enum value="Angle"/>\n'
            '            <Enum value="RackPinion"/>\n'
            '            <Enum value="Screw"/>\n'
            '            <Enum value="Gears"/>\n'
            "          </CustomEnumList>"
        )
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            assy_path = _make_fcstd(
                tmp_dir / "assy_enums.FCStd",
                '    <Object type="Assembly::AssemblyObject" name="Assembly"/>\n'
                '    <Object type="PartDesign::Body" name="BasePart"/>\n'
                '    <Object type="App::FeaturePython" name="GroundedJoint001"/>\n'
                '    <Object type="App::FeaturePython" name="RackJoint"/>\n'
                '    <Object type="App::FeaturePython" name="GearJoint"/>',
                '    <Object name="GroundedJoint001">\n'
                "      <Properties>\n"
                '        <Property name="ObjectToGround" type="App::PropertyLink"><Link value="BasePart"/></Property>\n'
                "      </Properties>\n"
                "    </Object>\n"
                '    <Object name="RackJoint">\n'
                "      <Properties>\n"
                '        <Property name="JointType" type="App::PropertyEnumeration">\n'
                '          <Integer value="9"/>\n'
                f"{enum_list}\n"
                "        </Property>\n"
                "      </Properties>\n"
                "    </Object>\n"
                '    <Object name="GearJoint">\n'
                "      <Properties>\n"
                '        <Property name="JointType" type="App::PropertyEnumeration">\n'
                '          <Integer value="11"/>\n'
                f"{enum_list}\n"
                "        </Property>\n"
                "      </Properties>\n"
                "    </Object>",
                extra_members={"PartShape.brp": "DBRep_DrawableShape"},
            )
            res = ap.inspect_fcstd_archive(assy_path, expect_mode="assembly")
            self.assertTrue(_is_ok(res), res)
            self.assertIn("GroundedJoint001", res["assembly"]["grounded_joints"], res)
            joint_counts = res["assembly"]["joint_counts"]
            self.assertEqual(joint_counts.get("RackPinion"), 1, res)
            self.assertEqual(joint_counts.get("Gears"), 1, res)

    def test_cam_nc_presence_and_precondition_diff(self):
        ap = _load_fc_archive_probe()
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            cam_objs = (
                '    <Object type="PartDesign::Body" name="Body"/>\n'
                '    <Object type="Part::FeaturePython" name="Stock"/>\n'
                '    <Object type="Path::FeaturePython" name="Job"/>\n'
                '    <Object type="Path::FeaturePython" name="Profile"/>'
            )
            cam_data = (
                '    <Object name="Body">\n'
                "      <Properties>\n"
                f"{_placement_prop(0.0, 0.0, 0.0)}\n"
                '        <Property name="Tip" type="App::PropertyLink"><Link value="Pad"/></Property>\n'
                "      </Properties>\n"
                "    </Object>\n"
                '    <Object name="Stock">\n'
                "      <Properties>\n"
                f"{_placement_prop(0.0, 0.0, 0.0)}\n"
                "      </Properties>\n"
                "    </Object>\n"
                '    <Object name="Job">\n'
                "      <Properties>\n"
                '        <Property name="Label" type="App::PropertyString"><String value="Job"/></Property>\n'
                "      </Properties>\n"
                "    </Object>"
            )
            cam_dir_missing = tmp_dir / "cam_missing"
            cam_dir_missing.mkdir()
            cam_missing = _make_fcstd(cam_dir_missing / "job.FCStd", cam_objs, cam_data)
            res_missing_nc = ap.inspect_fcstd_archive(cam_missing, expect_mode="cam")
            msgs_missing = _all_messages(res_missing_nc)
            self.assertTrue(
                not _is_ok(res_missing_nc) or any(".nc" in m.lower() or "gcode" in m.lower() for m in msgs_missing),
                res_missing_nc,
            )

            cam_dir_valid = tmp_dir / "cam_valid"
            cam_dir_valid.mkdir()
            cam_valid = _make_fcstd(
                cam_dir_valid / "job.FCStd",
                cam_objs,
                cam_data,
                extra_members={
                    "Profile.nc": "G90\nG21\nG0 Z10.0\nG1 X10.0 Y20.0 F300\nM30\n",
                    "Profile.removalshape.brp": "DBRep_DrawableShape",
                },
            )
            res_valid_nc = ap.inspect_fcstd_archive(cam_valid, expect_mode="cam")
            self.assertTrue(_is_ok(res_valid_nc), res_valid_nc)

            # Precondition diff: deleted Body
            cam_deleted = _make_fcstd(
                cam_dir_valid / "job_deleted.FCStd",
                '    <Object type="Part::FeaturePython" name="Stock"/>\n'
                '    <Object type="Path::FeaturePython" name="Job"/>',
                '    <Object name="Stock">\n'
                "      <Properties>\n"
                f"{_placement_prop(0.0, 0.0, 0.0)}\n"
                "      </Properties>\n"
                "    </Object>",
            )
            res_deleted = ap.inspect_fcstd_archive(
                cam_deleted,
                expect_mode="cam",
                base_path=cam_valid,
                has_precondition=True,
            )
            self.assertFalse(_is_ok(res_deleted), res_deleted)
            self.assertTrue(any("body" in m.lower() for m in _all_messages(res_deleted)), res_deleted)

            # Precondition diff: moved Stock
            cam_moved_data = cam_data.replace(
                '    <Object name="Stock">\n'
                "      <Properties>\n"
                f"{_placement_prop(0.0, 0.0, 0.0)}",
                '    <Object name="Stock">\n'
                "      <Properties>\n"
                f"{_placement_prop(25.0, 0.0, 0.0)}",
            )
            cam_moved = _make_fcstd(cam_dir_valid / "job_moved.FCStd", cam_objs, cam_moved_data)
            res_moved = ap.inspect_fcstd_archive(
                cam_moved,
                expect_mode="cam",
                base_path=cam_valid,
                has_precondition=True,
            )
            self.assertFalse(_is_ok(res_moved), res_moved)
            self.assertTrue(any("stock" in m.lower() for m in _all_messages(res_moved)), res_moved)

    def test_cam_job001_nc_excluded_from_operation_nc_count(self):
        ap = _load_fc_archive_probe()
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            cam_path = _make_fcstd(
                tmp_dir / "cam_job001.FCStd",
                '    <Object type="PartDesign::Body" name="Body"/>\n'
                '    <Object type="Part::FeaturePython" name="Stock"/>\n'
                '    <Object type="Path::FeaturePython" name="Job001"/>',
                '    <Object name="Job001">\n'
                "      <Properties>\n"
                '        <Property name="Label" type="App::PropertyString"><String value="Job001"/></Property>\n'
                "      </Properties>\n"
                "    </Object>",
                extra_members={"Job001.nc": "G90\nG21\nM30\n"},
            )
            res = ap.inspect_fcstd_archive(cam_path, expect_mode="cam")
            self.assertEqual(res["cam"]["operation_nc_count"], 0, res)
            codes = {f.get("code") for f in res.get("actionable_fixes", [])}
            self.assertIn("CAM_NO_OPERATION_NC", codes, res)

    def test_fem_and_check_fem_csv(self):
        ap = _load_fc_archive_probe()
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            valid_csv = tmp_dir / "results_valid.csv"
            valid_csv.write_text(
                "node_id,disp_mm,von_mises_mpa\n1,0.012,45.3\n2,0.025,88.1\n",
                encoding="utf-8",
            )
            nan_csv = tmp_dir / "results_nan.csv"
            nan_csv.write_text(
                "node_id,disp_mm,von_mises_mpa\n1,NaN,45.3\n2,0.025,88.1\n",
                encoding="utf-8",
            )
            empty_csv = tmp_dir / "results_empty.csv"
            empty_csv.write_text("", encoding="utf-8")

            self.assertTrue(_is_ok(ap.check_fem_csv(valid_csv)))
            self.assertFalse(_is_ok(ap.check_fem_csv(nan_csv)))
            self.assertFalse(_is_ok(ap.check_fem_csv(empty_csv)))

            fem_path = _make_fcstd(
                tmp_dir / "fem.FCStd",
                '    <Object type="Fem::FemAnalysis" name="Analysis"/>\n'
                '    <Object type="App::MaterialObjectPython" name="MaterialSolid"/>\n'
                '    <Object type="Fem::ConstraintFixed" name="ConstraintFixed"/>\n'
                '    <Object type="Fem::ConstraintForce" name="ConstraintForce"/>\n'
                '    <Object type="Fem::FemMeshObject" name="FEMMeshGmsh"/>\n'
                '    <Object type="Fem::FemSolverObjectPython" name="SolverCcxTools"/>\n'
                '    <Object type="Fem::FemResultObject" name="CCX_Results"/>',
                '    <Object name="Analysis">\n'
                "      <Properties>\n"
                '        <Property name="Label" type="App::PropertyString"><String value="Analysis"/></Property>\n'
                "      </Properties>\n"
                "    </Object>",
                extra_members={"FemMesh.unv": "2411\n", "Data.vtu": "<VTKFile/>"},
            )
            res_fem_ok = ap.inspect_fcstd_archive(fem_path, expect_mode="fem", check_csv=valid_csv)
            self.assertTrue(_is_ok(res_fem_ok), res_fem_ok)

            res_fem_bad = ap.inspect_fcstd_archive(fem_path, expect_mode="fem", check_csv=nan_csv)
            self.assertFalse(_is_ok(res_fem_bad), res_fem_bad)

    def test_fem_displacement_and_pressure_accepted_as_support_and_load(self):
        ap = _load_fc_archive_probe()
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            fem_path = _make_fcstd(
                tmp_dir / "fem_disp_press.FCStd",
                '    <Object type="Fem::FemAnalysis" name="Analysis"/>\n'
                '    <Object type="App::MaterialObjectPython" name="MaterialSolid"/>\n'
                '    <Object type="Fem::ConstraintDisplacement" name="ConstraintDisplacement"/>\n'
                '    <Object type="Fem::ConstraintPressure" name="ConstraintPressure"/>\n'
                '    <Object type="Fem::FemMeshObject" name="FEMMeshGmsh"/>\n'
                '    <Object type="Fem::FemSolverObjectPython" name="SolverCcxTools"/>\n'
                '    <Object type="Fem::FemResultObject" name="CCX_Results"/>',
                '    <Object name="Analysis">\n'
                "      <Properties>\n"
                '        <Property name="Label" type="App::PropertyString"><String value="Analysis"/></Property>\n'
                "      </Properties>\n"
                "    </Object>",
                extra_members={"FemMesh.unv": "2411\n", "Data.vtu": "<VTKFile/>"},
            )
            res = ap.inspect_fcstd_archive(fem_path, expect_mode="fem")
            self.assertTrue(_is_ok(res), res)
            codes = {f.get("code") for f in res.get("actionable_fixes", [])}
            self.assertNotIn("FEM_MISSING_FIXED_CONSTRAINT", codes, res)
            self.assertNotIn("FEM_MISSING_FORCE_CONSTRAINT", codes, res)

    def test_archive_token_compactness_and_full_flag(self):
        ap = _load_fc_archive_probe()
        obj_lines = [
            '    <Object type="PartDesign::Body" name="Body"/>',
            '    <Object type="PartDesign::Pad" name="Pad"/>',
            '    <Object type="Sketcher::SketchObject" name="Sketch"/>',
        ]
        data_lines = [
            (
                '    <Object name="Body"><Properties>'
                '<Property name="Tip" type="App::PropertyLink"><Link value="Pad"/></Property>'
                "</Properties></Object>"
            ),
            (
                '    <Object name="Pad"><Properties>'
                '<Property name="Length" type="App::PropertyLength"><Float value="20.0"/></Property>'
                "</Properties></Object>"
            ),
            (
                '    <Object name="Sketch"><Properties>'
                '<Property name="FullyConstrained" type="App::PropertyBool"><Bool value="true"/></Property>'
                "</Properties></Object>"
            ),
        ]
        boilerplate_types = ("App::Origin", "App::Plane", "App::Line", "App::Point")
        boilerplate_names: list[str] = []
        for idx in range(37):
            btype = boilerplate_types[idx % len(boilerplate_types)]
            bname = f"Boilerplate_{idx:02d}"
            boilerplate_names.append(bname)
            obj_lines.append(f'    <Object type="{btype}" name="{bname}"/>')
            data_lines.append(
                f'    <Object name="{bname}">\n'
                "      <Properties>\n"
                f'        <Property name="Label" type="App::PropertyString"><String value="{bname}"/></Property>\n'
                f"{_placement_prop(float(idx), 0.0, 0.0)}\n"
                "      </Properties>\n"
                "    </Object>"
            )

        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            fcstd_path = _make_fcstd(
                tmp_dir / "forty_objs.FCStd",
                "\n".join(obj_lines),
                "\n".join(data_lines),
                extra_members={"PartShape.brp": "DBRep_DrawableShape"},
            )
            res_compact = ap.inspect_fcstd_archive(fcstd_path, expect_mode="partdesign")
            compact_bytes = len(json.dumps(res_compact, separators=(",", ":")).encode("utf-8"))
            self.assertLess(compact_bytes, 2500, f"Compact archive JSON too large ({compact_bytes} bytes)")
            compact_obj_names = {o.get("name") for o in res_compact.get("objects", [])}
            self.assertTrue(
                compact_obj_names.isdisjoint(boilerplate_names),
                f"Boilerplate objects leaked into compact output: {compact_obj_names & set(boilerplate_names)}",
            )

            res_full = ap.inspect_fcstd_archive(fcstd_path, expect_mode="partdesign", full=True)
            self.assertIsInstance(res_full.get("objects"), list, res_full)
            self.assertEqual(len(res_full["objects"]), 40, res_full)


class FcProbeAndRealFixtureTest(TestCase):
    def test_probe_freecad_py_preserves_issue_codes_and_strips_duplicate_static_fields(self):
        fp = _load_fc_probe()
        with tempfile.TemporaryDirectory() as tmp:
            py_path = Path(tmp) / "missing_recompute.py"
            py_path.write_text(
                "import FreeCAD\n"
                "doc = FreeCAD.newDocument('Doc')\n"
                "body = doc.addObject('PartDesign::Body', 'Body')\n"
                "doc.saveAs('/tmp/out.FCStd')\n",
                encoding="utf-8",
            )
            res = fp.probe_freecad(py_path, expect_mode="partdesign")
            self.assertFalse(res["pass_preflight"], res)
            codes = {f.get("code") for f in res.get("actionable_fixes", [])}
            self.assertIn("MISSING_RECOMPUTE", codes, res)
            self.assertNotIn("STATIC_ERROR", codes, res)
            static_block = res.get("static") or {}
            for dup_key in ("errors", "warnings", "issues"):
                self.assertNotIn(dup_key, static_block, res)

            res_full = fp.probe_freecad(py_path, expect_mode="partdesign", full=True)
            static_full = res_full.get("static") or {}
            self.assertTrue(
                any(k in static_full for k in ("errors", "warnings", "issues")),
                res_full,
            )

    def test_dynamic_fc_script_allows_app_point_and_checks_fully_constrained(self):
        fp = _load_fc_probe()
        script = fp._DYNAMIC_FC_SCRIPT
        self.assertTrue('"App::Point"' in script or "'App::Point'" in script)
        self.assertIn("FullyConstrained", script)
        self.assertNotIn('s["dof"] > 0', script)
        self.assertNotIn("s['dof'] > 0", script)

    def test_real_precondition_fixtures_smoke(self):
        fixture_dir = ROOT / "vendor" / "cadworld" / "evaluation_examples" / "fixtures" / "precondition"
        if not fixture_dir.is_dir():
            self.skipTest("Precondition fixtures directory not present.")

        mesh_fixture = fixture_dir / "freecad-mesh-001-precondition.FCStd"
        if mesh_fixture.is_file():
            for cmd in (
                [sys.executable, str(CAD_KIT), "check-fc", str(mesh_fixture), "--expect-mode", "auto"],
                [sys.executable, str(CAD_KIT), "inspect", str(mesh_fixture)],
            ):
                proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
                self.assertIn(proc.returncode, (0, 1, 2), proc.stderr)
                payload = json.loads(proc.stdout)
                self.assertEqual(payload["archive"]["resolved_mode"], "mesh", payload)

        assy002_fixture = fixture_dir / "freecad-assemble-002-precondition.FCStd"
        if assy002_fixture.is_file():
            for cmd in (
                [sys.executable, str(CAD_KIT), "check-fc", str(assy002_fixture), "--expect-mode", "auto"],
                [sys.executable, str(CAD_KIT), "inspect", str(assy002_fixture)],
            ):
                proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
                self.assertIn(proc.returncode, (0, 1, 2), proc.stderr)
                out_text = proc.stdout
                _ = json.loads(out_text)
                self.assertTrue(
                    len(out_text.encode("utf-8")) < 3000
                    or "rackpinion" in out_text.lower()
                    or "gears" in out_text.lower(),
                    f"Unexpected output for {assy002_fixture.name}: {len(out_text)} bytes",
                )

        assy020_fixture = fixture_dir / "freecad-assemble-020-precondition.FCStd"
        if assy020_fixture.is_file():
            for cmd, limit in (
                ([sys.executable, str(CAD_KIT), "check-fc", str(assy020_fixture), "--expect-mode", "auto"], 2000),
                ([sys.executable, str(CAD_KIT), "inspect", str(assy020_fixture)], 4500),
            ):
                proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
                self.assertIn(proc.returncode, (0, 1, 2), proc.stderr)
                _ = json.loads(proc.stdout)
                out_bytes = len(proc.stdout.encode("utf-8"))
                self.assertLess(
                    out_bytes,
                    limit,
                    f"{cmd[2]} output for {assy020_fixture.name} too large ({out_bytes} bytes)",
                )


class CadKitStandaloneCliTest(TestCase):
    def test_cli_standalone_outside_repo(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)

            # 1. `doctor` defaults to compact JSON and supports `--pretty` and `--python`
            proc_doc = subprocess.run(
                [sys.executable, str(CAD_KIT), "doctor"],
                cwd=tmp,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc_doc.returncode, 0, proc_doc.stderr)
            self.assertEqual(len(proc_doc.stdout.strip().splitlines()), 1)
            doc_payload = json.loads(proc_doc.stdout)
            self.assertIn("kernels", doc_payload)
            self.assertIn("freecad_lib_paths", doc_payload["kernels"])

            proc_pretty = subprocess.run(
                [sys.executable, str(CAD_KIT), "doctor", "--pretty", "--python", sys.executable],
                cwd=tmp,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc_pretty.returncode, 0, proc_pretty.stderr)
            self.assertGreater(len(proc_pretty.stdout.strip().splitlines()), 1)
            self.assertIn("kernels", json.loads(proc_pretty.stdout))

            # 2. `inspect` on synthetic `.FCStd`
            assy_fcstd = _make_fcstd(
                tmp_dir / "assy_cli.FCStd",
                '    <Object type="Assembly::AssemblyObject" name="Assembly"/>\n'
                '    <Object type="PartDesign::Body" name="BasePart"/>\n'
                '    <Object type="App::FeaturePython" name="GroundedJoint"/>',
                '    <Object name="GroundedJoint">\n'
                "      <Properties>\n"
                '        <Property name="ObjectToGround" type="App::PropertyLink"><Link value="BasePart"/></Property>\n'
                "      </Properties>\n"
                "    </Object>",
            )
            proc_ins = subprocess.run(
                [sys.executable, str(CAD_KIT), "inspect", str(assy_fcstd)],
                cwd=tmp,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc_ins.returncode, 0, proc_ins.stderr)
            ins_payload = json.loads(proc_ins.stdout)
            self.assertIsInstance(ins_payload, dict)

            # 3. `check-cq` with `--compact` after subcommand
            bad_cq = tmp_dir / "bad_cq.py"
            bad_cq.write_text("x = 1\n", encoding="utf-8")
            proc_cq = subprocess.run(
                [sys.executable, str(CAD_KIT), "check-cq", str(bad_cq), "--mode", "assembly", "--compact"],
                cwd=tmp,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc_cq.returncode, 1, proc_cq.stderr)
            self.assertEqual(len(proc_cq.stdout.strip().splitlines()), 1)
            cq_payload = json.loads(proc_cq.stdout)
            self.assertFalse(cq_payload["pass_preflight"])
            self.assertTrue(cq_payload.get("actionable_fixes"))

            # Invalid `--target-bbox` emits clean JSON error instead of traceback
            proc_bbox = subprocess.run(
                [sys.executable, str(CAD_KIT), "check-cq", str(bad_cq), "--target-bbox", "10,20"],
                cwd=tmp,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc_bbox.returncode, 1)
            bbox_payload = json.loads(proc_bbox.stdout)
            self.assertFalse(bbox_payload["pass_preflight"])
            self.assertIn("error", bbox_payload)

            # 4. `check-fc --expect-mode assembly` on synthetic `.FCStd` works even without FreeCAD installed
            proc_fc = subprocess.run(
                [sys.executable, str(CAD_KIT), "check-fc", str(assy_fcstd), "--expect-mode", "assembly"],
                cwd=tmp,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertIn(proc_fc.returncode, (0, 1, 2), proc_fc.stderr)
            fc_payload = json.loads(proc_fc.stdout)
            self.assertIsInstance(fc_payload, dict)
            fc_serialized = json.dumps(fc_payload).lower()
            self.assertTrue(
                "archive" in fc_serialized or "grounded" in fc_serialized or "objects" in fc_serialized,
                fc_payload,
            )

    def test_cli_help_flags_and_expanded_expect_modes(self):
        proc_cq_help = subprocess.run(
            [sys.executable, str(CAD_KIT), "check-cq", "--help"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc_cq_help.returncode, 0, proc_cq_help.stderr)
        self.assertIn("--bbox-tol", proc_cq_help.stdout)
        self.assertIn("--full", proc_cq_help.stdout)
        self.assertIn("overlap ratio", proc_cq_help.stdout)
        self.assertNotIn("overlap volume", proc_cq_help.stdout)

        proc_fc_help = subprocess.run(
            [sys.executable, str(CAD_KIT), "check-fc", "--help"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc_fc_help.returncode, 0, proc_fc_help.stderr)
        self.assertIn("--full", proc_fc_help.stdout)
        for mode in ("part", "appearance", "spreadsheet", "cloudpoint"):
            self.assertIn(mode, proc_fc_help.stdout)

        proc_ins_help = subprocess.run(
            [sys.executable, str(CAD_KIT), "inspect", "--help"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc_ins_help.returncode, 0, proc_ins_help.stderr)
        self.assertIn("--full", proc_ins_help.stdout)

    def test_skill_layout_and_benchmark_agnosticism(self):
        expected_files = [
            SKILL_DIR / "SKILL.md",
            SKILL_DIR / "references" / "01-assembly-and-kinematics.md",
            SKILL_DIR / "references" / "02-parametric-feature-modeling.md",
            SKILL_DIR / "references" / "03-engineering-drawing-reconstruction.md",
            SKILL_DIR / "references" / "04-downstream-cam-fem.md",
            SCRIPTS_DIR / "cad_kit.py",
            SCRIPTS_DIR / "static_checks.py",
            SCRIPTS_DIR / "cq_probe.py",
            SCRIPTS_DIR / "fc_probe.py",
            SCRIPTS_DIR / "fc_archive_probe.py",
        ]
        self.assertEqual(len(expected_files), 10)
        forbidden = ("MUSE", "CADWorld", "Parametric CAD Bench", "CADTestBench", "cad-engineering-skill")
        for path in expected_files:
            self.assertTrue(path.is_file(), f"Missing bundled skill file: {path}")
            text = path.read_text(encoding="utf-8")
            for term in forbidden:
                self.assertNotIn(term.lower(), text.lower(), f"Found forbidden term '{term}' in {path}")

    def test_unused_bore_parameter_detection(self):
        if str(SCRIPTS_DIR) not in sys.path:
            sys.path.insert(0, str(SCRIPTS_DIR))
        import cq_probe

        missing = cq_probe._check_unused_bore_params(
            "hole_radius = 1.5\nboard_w = 30.0\n",
            {"surfaces": {"PLANE": 12}},
        )
        self.assertEqual(len(missing), 1)
        self.assertEqual(missing[0]["code"], "UNUSED_BORE_PARAMETER")
        self.assertEqual(missing[0]["targets"], ["hole_radius"])

        present = cq_probe._check_unused_bore_params(
            "hole_radius = 1.5\n",
            {"surfaces": {"PLANE": 12, "CYLINDER": 4}},
        )
        self.assertEqual(present, [])

        unrelated = cq_probe._check_unused_bore_params(
            "width = 100.0\nheight = 50.0\n",
            {"surfaces": {"PLANE": 6}},
        )
        self.assertEqual(unrelated, [])

        missed_hole_call = cq_probe._check_unused_bore_params(
            "import cadquery as cq\nresult = cq.Workplane('XY').box(10, 10, 2).hole(2)\n",
            {"surfaces": {"PLANE": 6}},
        )
        self.assertEqual(len(missed_hole_call), 1)
        self.assertEqual(missed_hole_call[0]["code"], "UNUSED_BORE_PARAMETER")
        self.assertEqual(missed_hole_call[0]["targets"], ["hole()"])

    def test_extrude_both_split_static_warning(self):
        if str(SCRIPTS_DIR) not in sys.path:
            sys.path.insert(0, str(SCRIPTS_DIR))
        from static_checks import check_cadquery_static

        split_code = (
            "import cadquery as cq\n"
            "result = cq.Workplane('XY').circle(5).extrude(10, both=True)\n"
        )
        split_res = check_cadquery_static(split_code, mode="single")
        self.assertTrue(split_res["ok"])  # warn, not error
        self.assertIn("EXTRUDE_BOTH_SPLIT", [it["code"] for it in split_res["issues"]])

        clean_code = (
            "import cadquery as cq\n"
            "result = cq.Workplane('XY').workplane(offset=-5).circle(5).extrude(10)\n"
        )
        clean_res = check_cadquery_static(clean_code, mode="single")
        self.assertTrue(clean_res["ok"])
        self.assertNotIn("EXTRUDE_BOTH_SPLIT", [it["code"] for it in clean_res["issues"]])

    def test_positive_cut_blind_static_warning(self):
        if str(SCRIPTS_DIR) not in sys.path:
            sys.path.insert(0, str(SCRIPTS_DIR))
        from static_checks import check_cadquery_static

        bad_lit = (
            "import cadquery as cq\n"
            "result = cq.Workplane('XY').box(10, 10, 10).faces('>Z').workplane().rect(4, 4).cutBlind(3)\n"
        )
        res_lit = check_cadquery_static(bad_lit, mode="single")
        self.assertTrue(res_lit["ok"])
        self.assertIn("POSITIVE_CUT_BLIND", [it["code"] for it in res_lit["issues"]])

        bad_var = (
            "import cadquery as cq\n"
            "d = 3.0\n"
            "result = cq.Workplane('XY').box(10, 10, 10).faces('>Z').workplane().rect(4, 4).cutBlind(d)\n"
        )
        self.assertIn("POSITIVE_CUT_BLIND", [it["code"] for it in check_cadquery_static(bad_var, mode="single")["issues"]])

        good_neg = (
            "import cadquery as cq\n"
            "d = 3.0\n"
            "result = cq.Workplane('XY').box(10, 10, 10).faces('>Z').workplane().rect(4, 4).cutBlind(-d)\n"
        )
        self.assertNotIn("POSITIVE_CUT_BLIND", [it["code"] for it in check_cadquery_static(good_neg, mode="single")["issues"]])

        good_str = (
            "import cadquery as cq\n"
            "result = cq.Workplane('XY').box(10, 10, 10).faces('>Z').workplane().rect(4, 4).cutBlind('last')\n"
        )
        self.assertNotIn("POSITIVE_CUT_BLIND", [it["code"] for it in check_cadquery_static(good_str, mode="single")["issues"]])

    def test_bare_all_edges_fillet_static_warning(self):
        if str(SCRIPTS_DIR) not in sys.path:
            sys.path.insert(0, str(SCRIPTS_DIR))
        from static_checks import check_cadquery_static

        bare = (
            "import cadquery as cq\n"
            "result = cq.Workplane('XY').box(10, 10, 2).edges().fillet(0.5)\n"
        )
        res = check_cadquery_static(bare, mode="single")
        self.assertTrue(res["ok"])
        self.assertIn("BARE_ALL_EDGES_FILLET", [it["code"] for it in res["issues"]])

        filtered = (
            "import cadquery as cq\n"
            "result = cq.Workplane('XY').box(10, 10, 2).edges('|Z').fillet(0.5)\n"
        )
        self.assertNotIn("BARE_ALL_EDGES_FILLET", [it["code"] for it in check_cadquery_static(filtered, mode="single")["issues"]])

    def test_non_ruled_periodic_loft_static_check(self):
        if str(SCRIPTS_DIR) not in sys.path:
            sys.path.insert(0, str(SCRIPTS_DIR))
        from static_checks import check_cadquery_static

        bad_code = (
            "import cadquery as cq\n"
            "e = cq.Edge.makeSpline([], periodic=True)\n"
            "result = cq.Solid.makeLoft([], ruled=False)\n"
        )
        bad_res = check_cadquery_static(bad_code, mode="single")
        self.assertFalse(bad_res["ok"])
        self.assertIn("NON_RULED_PERIODIC_LOFT", [it["code"] for it in bad_res["issues"]])

        good_ruled = (
            "import cadquery as cq\n"
            "e = cq.Edge.makeSpline([], periodic=True)\n"
            "result = cq.Solid.makeLoft([], ruled=True)\n"
        )
        self.assertTrue(check_cadquery_static(good_ruled, mode="single")["ok"])

        good_non_periodic = (
            "import cadquery as cq\n"
            "result = cq.Solid.makeLoft([], ruled=False)\n"
        )
        self.assertTrue(check_cadquery_static(good_non_periodic, mode="single")["ok"])

    def test_cq_probe_single_mode_telemetry_and_multi_solid_guard(self):
        cq_py = ROOT / "vendor" / "CADTestBench" / ".venv" / "bin" / "python"
        if not cq_py.is_file():
            self.skipTest("Local CadQuery test interpreter not available")
        if str(SCRIPTS_DIR) not in sys.path:
            sys.path.insert(0, str(SCRIPTS_DIR))
        import cq_probe

        with tempfile.TemporaryDirectory() as td:
            unit_part = Path(td) / "unit_part.py"
            unit_part.write_text(
                "import cadquery as cq\n"
                "result = cq.Workplane('XY').box(0.75, 0.30, 0.15).faces('>Z').workplane().hole(0.10)\n",
                encoding="utf-8",
            )
            res = cq_probe.probe_cadquery(unit_part, mode="single", python_bin=str(cq_py))
            self.assertTrue(res["pass_preflight"], res)
            self.assertEqual(res["actionable_fixes"], [])
            dyn = res["dynamic"]
            self.assertEqual(dyn["solid_count"], 1)
            self.assertGreater(dyn["volume"], 0.03)
            self.assertEqual(dyn["surfaces"].get("CYLINDER"), 1)
            self.assertIn([0.05, 1], dyn.get("cyl_radii", []))

            two_solids = Path(td) / "two_solids.py"
            two_solids.write_text(
                "import cadquery as cq\n"
                "a = cq.Workplane('XY').box(1.0, 1.0, 1.0)\n"
                "b = cq.Workplane('XY').box(1.0, 1.0, 1.0).translate((2.0, 0.0, 0.0))\n"
                "result = a.add(b)\n",
                encoding="utf-8",
            )
            res2 = cq_probe.probe_cadquery(two_solids, mode="single", python_bin=str(cq_py))
            self.assertFalse(res2["pass_preflight"], res2)
            self.assertIn("SINGLE_PART_MULTI_SOLID", [it["code"] for it in res2["actionable_fixes"]])
            res2_ok = cq_probe.probe_cadquery(
                two_solids, mode="single", expected_solids=2, python_bin=str(cq_py)
            )
            self.assertTrue(res2_ok["pass_preflight"], res2_ok)

