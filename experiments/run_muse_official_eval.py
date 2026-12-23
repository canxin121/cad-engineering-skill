#!/usr/bin/env python3
"""
Official MUSE 3-Stage Funnel Evaluator (Stage 1 Sandbox + Stage 2 OCCT Geometry/Interpenetration + Stage 3 VLM Rubric Judge).

Conforms directly to upstream `dong7313/muse` (`vendor/muse/src/judge_system/`):
  - Stage 1: Sandbox execution (`sandbox_ok`, `result_solid_count`, `component_count_match`, `bbox_mm`).
  - Stage 2: OCCT B-Rep topology & pairwise interpenetration (`occt_valid`, `watertight_strict`, `manifold`,
             `watertight`, `volume_valid`, `interpenetration_free` at <= 1% overlap).
  - Stage 3: Per-case `evaluation_rubric.md` 6-category binary (0/1) VLM scoring via `codex exec`
             using the verbatim upstream `generate_score_sp` + `_build_alignment_prompt`, Image 1 `<Reference_SVG>`,
             and Image 2 `<Generated_SVG>` (ISO 4-view engineering drawing for the 97 standard cases;
             3D VTK render for the 9 `render_only_cases.txt` organic-vase cases), with Stage 1/2 zero-gating.
"""
from __future__ import annotations

import argparse
import base64
import json
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from PIL import Image

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
from experiments.run_muse_model import TASKS_META_PATH, candidate_attempt_dirs

_VENDOR_CQ_PY = REPO / "vendor" / "CADTestBench" / ".venv" / "bin" / "python"
CQ_PY = (
    "/tmp/cq-venv/bin/python"
    if Path("/tmp/cq-venv/bin/python").is_file()
    else (str(_VENDOR_CQ_PY) if _VENDOR_CQ_PY.is_file() else "/tmp/cq-venv/bin/python")
)
CODEX_BIN = shutil.which("codex") or str(Path.home() / ".local" / "bin" / "codex")
CLAUDE_BIN = shutil.which("claude") or str(Path.home() / ".local" / "bin" / "claude")
CASES_DIR = REPO / "data" / "benchmarks" / "muse" / "cases"
FOURVIEW_SCRIPT = REPO / "scripts" / "render_4view_drawing.py"
VTK_SCRIPT = REPO / "scripts" / "render_vtk_cad.py"

RENDER_ONLY_CASES = {
    "vase_wave_blossom",
    "vase_wave_dune",
    "vase_wave_fluted",
    "vase_wave_petal",
    "vase_wave_ripple",
    "vase_wave_scallop",
    "vase_wave_shell",
    "vase_wave_twist",
    "wave_vase",
}

RUBRIC_CATEGORIES = [
    "Assembly Readiness",
    "Joint Design",
    "Tolerance",
    "Functional Adaptation",
    "Usage Stability",
    "Manufacturability",
]

# Verbatim upstream system prompt from vendor/muse/src/judge_system/prompts/generate_score.py
UPSTREAM_GENERATE_SCORE_SP = """# Role & Objective

You are an expert Vision-LLM serving as a strict CAD (Computer-Aided Design) evaluator. Your task is to score a newly generated 3D model's 2D projection against a high-quality reference, strictly following the provided Evaluation Rubric.

# Input Variables

You will be provided with the following information via placeholders:

1. `<Task_Doc>`: The original design constraints and requirements.
2. `<Reference_SVG>`: The gold-standard visual anchor.
3. `<Generated_SVG>`: The candidate model's visual output to be evaluated.
4. `<Evaluation_Rubric>`: The strict, case-specific 0-1 Pass/Fail scoring criteria you MUST follow.

# Core Directives

1. **Strict Rubric Adherence**: Do NOT invent your own scoring rules. You must score each category exactly as 0 or 1 according to the Pass/Fail definitions provided in `<Evaluation_Rubric>`.
2. **Score the Generated Model**: Your final score and rationale MUST evaluate `<Generated_SVG>`. `<Reference_SVG>` is only a visual benchmark showing what correct geometry, topology, joints, proportions, and manufacturability may look like. Do NOT evaluate the reference image as the subject.
3. **Visual Evidence First**: Base your reasoning on the visual evidence present in `<Generated_SVG>`. Look for the specific visual evidence mentioned in the rubric, such as component boundaries, graph-node structure, physical joint regions, seams, clearances, wall thickness, support posture, openings, contact regions, load-bearing members, or shape proportions.
4. **Equivalence over Identity**: Do not penalize minor differences in viewpoint, rendering style, projection angle, or harmless geometric variation, as long as the physical logic, component topology, joint behavior, functional intent, usage stability, and manufacturing constraints required by the rubric are preserved.
5. **No Hidden Assumptions**: If a feature is not visually supported by `<Generated_SVG>`, do not assume it exists. Award a point only when the required evidence is visible or can be reliably inferred from the projection.
6. **Fail on Fatal Violations**: If `<Generated_SVG>` clearly violates a category's Fail condition in the rubric, assign 0 for that category even if some minor aspects look correct.

# Scoring and Normalization

Evaluate exactly the six rubric categories:
1. Assembly Readiness
2. Joint Design
3. Tolerance
4. Functional Adaptation
5. Usage Stability
6. Manufacturability

Each category receives either 1 (Pass) or 0 (Fail). Compute `overall_score_normalized = sum(category scores) / 6`.
Output strict JSON only. Do not include Markdown, comments, or extra text."""

JUDGE_OUTPUT_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["overall_score_normalized", "overall_summary", "items"],
    "properties": {
        "overall_score_normalized": {"type": "number"},
        "overall_summary": {"type": "string"},
        "items": {
            "type": "array",
            "minItems": 6,
            "maxItems": 6,
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["category_en", "score", "rationale"],
                "properties": {
                    "category_en": {"type": "string", "enum": RUBRIC_CATEGORIES},
                    "score": {"type": "integer", "enum": [0, 1]},
                    "rationale": {"type": "string"},
                },
            },
        },
    },
}

STAGE12_WORKER_CODE = r"""
import json
import os
import sys
from pathlib import Path
import cadquery as cq
from OCP.BRep import BRep_Tool
from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE
from OCP.TopExp import TopExp
from OCP.TopTools import TopTools_IndexedDataMapOfShapeListOfShape
from OCP.TopoDS import TopoDS

sys.path.insert(0, sys.argv[1])
from scripts.render_vtk_cad import extract_solids

sol_path = str(Path(sys.argv[2]).resolve())
os.chdir(str(Path(sol_path).parent))
gt_count = int(sys.argv[3])
rel_thresh = 0.01

try:
    solids = extract_solids(sol_path)
except Exception as exc:
    print(json.dumps({"sandbox_ok": False, "error": f"{type(exc).__name__}: {exc}"}))
    sys.exit(0)

n = len(solids)
comp = cq.Compound.makeCompound(solids)
bb = comp.BoundingBox()
bbox_mm = [round(float(bb.xlen), 3), round(float(bb.ylen), 3), round(float(bb.zlen), 3)]

occt_valid = True
open_edges = 0
non_manifold_edges = 0
vol_errors = 0
bbs = []
vols = []

for s in solids:
    if hasattr(s, "val"):
        s = s.val()
    if not s.isValid():
        occt_valid = False
    try:
        v = float(s.Volume())
    except Exception:
        v = 0.0
    if v <= 1e-6:
        vol_errors += 1
    vols.append(abs(v))
    sbb = s.BoundingBox()
    bbs.append((sbb.xmin, sbb.ymin, sbb.zmin, sbb.xmax, sbb.ymax, sbb.zmax))

    emap = TopTools_IndexedDataMapOfShapeListOfShape()
    TopExp.MapShapesAndAncestors_s(s.wrapped, TopAbs_EDGE, TopAbs_FACE, emap)
    for idx in range(1, emap.Extent() + 1):
        edge = TopoDS.Edge_s(emap.FindKey(idx))
        if BRep_Tool.Degenerated_s(edge):
            continue
        nf = emap.FindFromIndex(idx).Extent()
        if nf < 2:
            open_edges += 1
        elif nf > 2:
            non_manifold_edges += 1

watertight_strict = open_edges == 0
manifold = non_manifold_edges == 0
watertight = watertight_strict and manifold
volume_valid = vol_errors == 0
geometry_valid = bool(occt_valid and watertight and volume_valid)

eps = 1e-6
pairs_checked = 0
pairs_flagged = 0
max_ratio = 0.0
if n >= 2:
    for i in range(n):
        b1 = bbs[i]
        for j in range(i + 1, n):
            b2 = bbs[j]
            if not (
                b1[0] < b2[3] - eps and b2[0] < b1[3] - eps
                and b1[1] < b2[4] - eps and b2[1] < b1[4] - eps
                and b1[2] < b2[5] - eps and b2[2] < b1[5] - eps
            ):
                continue
            try:
                common = solids[i].intersect(solids[j])
                cv = abs(float(common.Volume())) if common is not None else 0.0
            except Exception:
                continue
            pairs_checked += 1
            denom = min(vols[i], vols[j]) or 1.0
            ratio = cv / denom
            if ratio > max_ratio:
                max_ratio = ratio
            if ratio > rel_thresh:
                pairs_flagged += 1

print(json.dumps({
    "sandbox_ok": True,
    "error": "",
    "result_solid_count": n,
    "gt_component_count": gt_count,
    "component_count_match": (n == gt_count),
    "bbox_mm": bbox_mm,
    "occt_valid": occt_valid,
    "watertight_strict": watertight_strict,
    "manifold": manifold,
    "watertight": watertight,
    "volume_valid": volume_valid,
    "geometry_valid": geometry_valid,
    "open_edge_count": open_edges,
    "non_manifold_edge_count": non_manifold_edges,
    "interpenetration_free": (pairs_flagged == 0),
    "interpenetrating_pairs": pairs_flagged,
    "max_overlap_ratio": round(max_ratio, 5),
    "pairs_checked": pairs_checked,
}))
"""


def build_alignment_prompt(task_text: str, rubric_text: str, ref_name: str, cand_name: str) -> str:
    return f"""{UPSTREAM_GENERATE_SCORE_SP}

<Task_Doc>
{task_text.strip()}
</Task_Doc>

<Reference_SVG>
The gold-standard reference rendering from the dataset ({ref_name}).
Provided as Image 1 (the first attached image). Use this as the visual anchor for "what correct looks like".
</Reference_SVG>

<Generated_SVG>
The candidate model's CAD artifact ({cand_name}), generated from the model under evaluation.
Provided as Image 2 (the second attached image). This is the subject you must score.
</Generated_SVG>

<Evaluation_Rubric>
{rubric_text.strip()[:16000]}
</Evaluation_Rubric>

Task instructions:
- Do NOT invoke any shell commands or tools; evaluate directly from the two attached images (`Image 1` = `<Reference_SVG>`, `Image 2` = `<Generated_SVG>`).
- Evaluate `<Generated_SVG>` (Image 2) strictly against `<Evaluation_Rubric>` across all 6 categories.
- Use `<Reference_SVG>` (Image 1) only as the visual anchor for comparison (do NOT score Image 1).
- Output strict JSON matching the required schema:
  {{"overall_score_normalized": <float 0..1>, "overall_summary": "<string>", "items": [{{"category_en": "Assembly Readiness", "score": 0 or 1, "rationale": "<string>"}}, {{"category_en": "Joint Design", "score": 0 or 1, "rationale": "<string>"}}, {{"category_en": "Tolerance", "score": 0 or 1, "rationale": "<string>"}}, {{"category_en": "Functional Adaptation", "score": 0 or 1, "rationale": "<string>"}}, {{"category_en": "Usage Stability", "score": 0 or 1, "rationale": "<string>"}}, {{"category_en": "Manufacturability", "score": 0 or 1, "rationale": "<string>"}}]}}"""


def ensure_white_bg_png(src_png: Path, dst_png: Path) -> Path:
    if dst_png.is_file() and dst_png.stat().st_size > 1000:
        return dst_png
    dst_png.parent.mkdir(parents=True, exist_ok=True)
    raw = Image.open(src_png).convert("RGBA")
    bg = Image.new("RGBA", raw.size, (255, 255, 255, 255))
    Image.alpha_composite(bg, raw).convert("RGB").save(dst_png, optimize=True)
    return dst_png


def run_stage12_and_drawing(
    model_dir: Path,
    meta: dict,
    arm: str,
    rec: dict,
    ref_cache_dir: Path,
    attempt_mode: str = "pass3",
) -> dict:
    tid = meta["task_id"]
    tdir = model_dir / tid
    arm_dir = tdir / arm
    is_render_only = tid in RENDER_ONLY_CASES

    best_dir = candidate_attempt_dirs(arm_dir, rec)[0]
    if attempt_mode == "sample1" and best_dir.name != "attempt_1":
        s12_cache = arm_dir / "official_stage12_sample1.json"
        att1_dir = arm_dir / "attempt_1"
        sol_path = (att1_dir / "solution.py") if (att1_dir / "solution.py").is_file() else None
        att1_fixes = (rec.get("attempts") or [{}])[0].get("fixes") or []
        if "EXEC_TIMEOUT" in att1_fixes and not s12_cache.is_file():
            s12 = {"sandbox_ok": False, "error": "EXEC_TIMEOUT (>120s)"}
            s12_cache.write_text(json.dumps(s12, indent=2), encoding="utf-8")
    else:
        s12_cache = arm_dir / "official_stage12.json"
        sol_path = None
        for d in candidate_attempt_dirs(arm_dir, rec):
            if (d / "solution.py").is_file():
                sol_path = d / "solution.py"
                break

    if s12_cache.is_file():
        s12 = json.loads(s12_cache.read_text(encoding="utf-8"))
    elif sol_path is None:
        s12 = {"sandbox_ok": False, "error": "NO_SOLUTION_FILE"}
        s12_cache.write_text(json.dumps(s12, indent=2), encoding="utf-8")
    else:
        try:
            proc = subprocess.run(
                [CQ_PY, "-c", STAGE12_WORKER_CODE, str(REPO), str(sol_path), str(meta["expected_solids"])],
                capture_output=True,
                text=True,
                timeout=180,
                check=False,
            )
            lines = (proc.stdout or "").strip().splitlines()
            s12 = json.loads(lines[-1]) if lines else {"sandbox_ok": False, "error": (proc.stderr or "empty")[:300]}
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            s12 = {"sandbox_ok": False, "error": f"{type(exc).__name__}: {exc}"}
        s12_cache.write_text(json.dumps(s12, indent=2), encoding="utf-8")

    # Prepare official <Reference_SVG> (white-composited PNG) & <Generated_SVG>
    case_dir = CASES_DIR / tid
    raw_ref = case_dir / (f"{tid}_stp_render.png" if is_render_only else f"{tid}.png")
    ref_white = ensure_white_bg_png(raw_ref, ref_cache_dir / f"{tid}_ref.png")

    use_s1_separate = (attempt_mode == "sample1" and best_dir.name != "attempt_1")
    if is_render_only:
        cand_png = (arm_dir / "official_vtk_sample1.png") if use_s1_separate else (tdir / ("bl_vtk.png" if arm == "baseline" else "ws_vtk.png"))
        if (not cand_png.is_file() or cand_png.stat().st_size < 1000) and sol_path is not None and s12.get("sandbox_ok"):
            try:
                subprocess.run(
                    [CQ_PY, str(VTK_SCRIPT), str(sol_path), str(cand_png), "#4a86c8", "-50", "24"],
                    capture_output=True,
                    timeout=120,
                    check=False,
                )
            except subprocess.TimeoutExpired:
                pass
    else:
        cand_png = (arm_dir / "official_4view_sample1.png") if use_s1_separate else (arm_dir / "official_4view.png")
        if (not cand_png.is_file() or cand_png.stat().st_size < 1000) and sol_path is not None and s12.get("sandbox_ok"):
            try:
                subprocess.run(
                    [CQ_PY, str(FOURVIEW_SCRIPT), str(sol_path), str(cand_png), tid],
                    capture_output=True,
                    timeout=120,
                    check=False,
                )
            except subprocess.TimeoutExpired:
                pass

    s12["is_render_only"] = is_render_only
    s12["reference_visual_png"] = str(ref_white)
    s12["candidate_visual_png"] = str(cand_png) if cand_png.is_file() else ""
    s12["stage1_pass"] = bool(s12.get("sandbox_ok"))
    # Official MUSE Stage 2 gate: geometry_valid (OCCT valid + watertight + manifold + positive volume) & interpenetration_free
    s12["stage2_pass"] = bool(
        s12.get("sandbox_ok") and s12.get("geometry_valid") and s12.get("interpenetration_free")
    )
    s12_cache.write_text(json.dumps(s12, indent=2), encoding="utf-8")
    return s12


def extract_valid_judge_payload(raw_text: str) -> dict | None:
    txt = raw_text.strip()
    if not txt:
        return None
    txt = re.sub(r"^```(?:json)?\s*", "", txt, flags=re.IGNORECASE)
    txt = re.sub(r"\s*```$", "", txt)
    candidates = [txt]
    first_b = txt.find("{")
    last_b = txt.rfind("}")
    if first_b != -1 and last_b > first_b:
        candidates.append(txt[first_b : last_b + 1])
    for cand in candidates:
        try:
            obj = json.loads(cand)
        except json.JSONDecodeError:
            continue
        if not isinstance(obj, dict):
            continue
        items = obj.get("items")
        if not isinstance(items, list):
            continue
        found_cats = {it.get("category_en") for it in items if isinstance(it, dict)}
        if set(RUBRIC_CATEGORIES).issubset(found_cats):
            return obj
    return None


def run_claude_vlm_judge(
    *,
    tid: str,
    s12: dict,
    judge_model: str,
    judge_api_model: str,
    reasoning_effort: str,
    codex_sem: threading.Semaphore,
    empty_dir: Path,
    timeout_s: int = 540,
) -> dict:
    cand_png = Path(s12["candidate_visual_png"]) if s12.get("candidate_visual_png") else None
    ref_png = Path(s12["reference_visual_png"])
    if not s12.get("sandbox_ok") or cand_png is None or not cand_png.is_file():
        zero_items = [
            {"category_en": c, "score": 0, "rationale": "Sandbox execution failed; no candidate visual."}
            for c in RUBRIC_CATEGORIES
        ]
        return {
            "judge_model": judge_model,
            "judge_runner": "claude",
            "judged": False,
            "raw_rubric_score": 0.0,
            "official_gated_score": 0.0,
            "overall_summary": "Sandbox failed; forced to 0 per official MUSE funnel.",
            "items": zero_items,
            "category_scores": {c: 0 for c in RUBRIC_CATEGORIES},
            "error": s12.get("error") or "missing_candidate_visual",
        }

    case_dir = CASES_DIR / tid
    task_text = (case_dir / "design_description.md").read_text(encoding="utf-8")
    rubric_text = (case_dir / "evaluation_rubric.md").read_text(encoding="utf-8")
    prompt = (
        build_alignment_prompt(task_text, rubric_text, ref_png.name, cand_png.name)
        + "\n- Keep internal reasoning concise (inspect each of the 6 categories once without repetition, then emit the JSON immediately)."
    )

    ref_b64 = base64.b64encode(ref_png.read_bytes()).decode("ascii")
    cand_b64 = base64.b64encode(cand_png.read_bytes()).decode("ascii")
    stream_input = (
        json.dumps(
            {
                "type": "user",
                "message": {
                    "role": "user",
                    "content": [
                        {
                            "type": "image",
                            "source": {"type": "base64", "media_type": "image/png", "data": ref_b64},
                        },
                        {
                            "type": "image",
                            "source": {"type": "base64", "media_type": "image/png", "data": cand_b64},
                        },
                        {"type": "text", "text": prompt},
                    ],
                },
            }
        )
        + "\n"
    )

    payload = None
    last_exc = ""
    cmd = [
        CLAUDE_BIN,
        "-p",
        "--no-session-persistence",
        "--dangerously-skip-permissions",
        "--disable-slash-commands",
        "--no-chrome",
        "--model",
        judge_api_model,
        "--effort",
        reasoning_effort,
        "--input-format",
        "stream-json",
        "--output-format",
        "stream-json",
        "--verbose",
        "--tools",
        "",
    ]
    for attempt in range(1, 4):
        with codex_sem:
            try:
                proc = subprocess.run(
                    cmd,
                    cwd=str(empty_dir),
                    input=stream_input,
                    capture_output=True,
                    text=True,
                    timeout=timeout_s,
                    check=False,
                )
                result_text = ""
                for ln in (proc.stdout or "").splitlines():
                    ln = ln.strip()
                    if not ln or '"type":"result"' not in ln:
                        continue
                    try:
                        ev = json.loads(ln)
                    except json.JSONDecodeError:
                        continue
                    if ev.get("type") == "result" and not ev.get("is_error"):
                        result_text = str(ev.get("result") or "")
                parsed = extract_valid_judge_payload(result_text)
                if proc.returncode == 0 and parsed is not None:
                    payload = parsed
                    break
                err_tail = ((proc.stderr or "") + "\n" + result_text[-200:]).strip()[-300:]
                last_exc = f"att={attempt} rc={proc.returncode}: {err_tail}"
            except (OSError, ValueError, subprocess.SubprocessError) as exc:
                last_exc = f"att={attempt} exc={type(exc).__name__}: {exc}"
        if attempt < 3:
            time.sleep(2.0 * attempt)

    if payload is None:
        zero_items = [
            {"category_en": c, "score": 0, "rationale": f"Judge error: {last_exc[:160]}"}
            for c in RUBRIC_CATEGORIES
        ]
        return {
            "judge_model": judge_model,
            "judge_runner": "claude",
            "judged": False,
            "raw_rubric_score": 0.0,
            "official_gated_score": 0.0,
            "overall_summary": "",
            "items": zero_items,
            "category_scores": {c: 0 for c in RUBRIC_CATEGORIES},
            "error": last_exc,
        }

    cat_map = {c: 0 for c in RUBRIC_CATEGORIES}
    for it in payload.get("items") or []:
        c = it.get("category_en")
        if c in cat_map:
            cat_map[c] = 1 if int(it.get("score", 0)) >= 1 else 0
    raw_score = round(sum(cat_map.values()) / 6.0, 4)
    gated_score = raw_score if s12["stage2_pass"] else 0.0
    return {
        "judge_model": judge_model,
        "judge_runner": "claude",
        "judged": True,
        "raw_rubric_score": raw_score,
        "official_gated_score": gated_score,
        "overall_summary": str(payload.get("overall_summary", "")),
        "items": payload.get("items") or [],
        "category_scores": cat_map,
        "error": "",
    }


def run_codex_vlm_judge(
    *,
    tid: str,
    s12: dict,
    judge_model: str,
    provider: str,
    reasoning_effort: str,
    codex_sem: threading.Semaphore,
    schema_path: Path,
    empty_dir: Path,
    timeout_s: int = 240,
    service_tier: str | None = None,
) -> dict:
    cand_png = Path(s12["candidate_visual_png"]) if s12.get("candidate_visual_png") else None
    ref_png = Path(s12["reference_visual_png"])
    if not s12.get("sandbox_ok") or cand_png is None or not cand_png.is_file():
        zero_items = [{"category_en": c, "score": 0, "rationale": "Sandbox execution failed; no candidate visual."} for c in RUBRIC_CATEGORIES]
        return {
            "judge_model": judge_model,
            "judged": False,
            "raw_rubric_score": 0.0,
            "official_gated_score": 0.0,
            "overall_summary": "Sandbox failed; forced to 0 per official MUSE funnel.",
            "items": zero_items,
            "category_scores": {c: 0 for c in RUBRIC_CATEGORIES},
            "error": s12.get("error") or "missing_candidate_visual",
        }

    case_dir = CASES_DIR / tid
    task_text = (case_dir / "design_description.md").read_text(encoding="utf-8")
    rubric_text = (case_dir / "evaluation_rubric.md").read_text(encoding="utf-8")
    prompt = build_alignment_prompt(task_text, rubric_text, ref_png.name, cand_png.name)

    with tempfile.NamedTemporaryFile(mode="w+", suffix=".json", delete=False) as tmp_out:
        out_path = Path(tmp_out.name)

    payload = None
    last_exc = ""
    try:
        for attempt in range(1, 4):
            out_path.unlink(missing_ok=True)
            with codex_sem:
                cmd = [
                    CODEX_BIN,
                    "exec",
                    "-c",
                    f'model_provider="{provider}"',
                    "-m",
                    judge_model,
                    "-c",
                    f'model_reasoning_effort="{reasoning_effort}"',
                    "-c",
                    "rmcp_client=false",
                ]
                if service_tier:
                    cmd.extend(["-c", f'service_tier="{service_tier}"'])
                cmd.extend(
                    [
                        "--dangerously-bypass-approvals-and-sandbox",
                        "--skip-git-repo-check",
                        "--ephemeral",
                        "-C",
                        str(empty_dir),
                        "-i",
                        str(ref_png),
                        "-i",
                        str(cand_png),
                        "--output-schema",
                        str(schema_path),
                        "-o",
                        str(out_path),
                        "-",
                    ]
                )
                try:
                    proc = subprocess.run(
                        cmd, input=prompt, capture_output=True, text=True, timeout=timeout_s, check=False
                    )
                    if proc.returncode == 0 and out_path.is_file() and out_path.stat().st_size > 0:
                        payload = json.loads(out_path.read_text(encoding="utf-8"))
                        break
                    err_tail = ((proc.stderr or "") + "\n" + (proc.stdout or "")).strip()[-300:]
                    last_exc = f"att={attempt} rc={proc.returncode}: {err_tail}"
                except (OSError, ValueError, subprocess.SubprocessError) as exc:
                    last_exc = f"att={attempt} exc={type(exc).__name__}: {exc}"
            if attempt < 3:
                time.sleep(2.0 * attempt)
    finally:
        out_path.unlink(missing_ok=True)

    if payload is None:
        zero_items = [{"category_en": c, "score": 0, "rationale": f"Judge error: {last_exc[:160]}"} for c in RUBRIC_CATEGORIES]
        return {
            "judge_model": judge_model,
            "judged": False,
            "raw_rubric_score": 0.0,
            "official_gated_score": 0.0,
            "overall_summary": "",
            "items": zero_items,
            "category_scores": {c: 0 for c in RUBRIC_CATEGORIES},
            "error": last_exc,
        }

    cat_map = {c: 0 for c in RUBRIC_CATEGORIES}
    for it in payload.get("items") or []:
        c = it.get("category_en")
        if c in cat_map:
            cat_map[c] = 1 if int(it.get("score", 0)) >= 1 else 0
    raw_score = round(sum(cat_map.values()) / 6.0, 4)
    gated_score = raw_score if s12["stage2_pass"] else 0.0
    return {
        "judge_model": judge_model,
        "judged": True,
        "raw_rubric_score": raw_score,
        "official_gated_score": gated_score,
        "overall_summary": str(payload.get("overall_summary", "")),
        "items": payload.get("items") or [],
        "category_scores": cat_map,
        "error": "",
    }


def summarize_official_model(model: str, judge_model: str, rows: list[dict]) -> dict:
    by_arm = {arm: [r for r in rows if r["arm"] == arm] for arm in ("baseline", "with_skill")}
    arm_stats = {}
    for arm, arows in by_arm.items():
        n = len(arows) or 1
        has_s3 = any(r.get("stage3") is not None for r in arows)
        cat_gated = {}
        cat_raw = {}
        if has_s3:
            for c in RUBRIC_CATEGORIES:
                cat_raw[c] = round(100.0 * sum(r["stage3"]["category_scores"][c] for r in arows) / n, 1)
                cat_gated[c] = round(
                    100.0 * sum((r["stage3"]["category_scores"][c] if r["stage12"]["stage2_pass"] else 0) for r in arows) / n,
                    1,
                )
        arm_stats[arm] = {
            "n": len(arows),
            "stage1_sandbox_ok": sum(1 for r in arows if r["stage12"].get("sandbox_ok")),
            "stage1_sandbox_pct": round(100.0 * sum(1 for r in arows if r["stage12"].get("sandbox_ok")) / n, 1),
            "stage2_watertight": sum(1 for r in arows if r["stage12"].get("watertight")),
            "stage2_manifold": sum(1 for r in arows if r["stage12"].get("manifold")),
            "stage2_interpenetration_free": sum(1 for r in arows if r["stage12"].get("interpenetration_free")),
            "stage2_component_count_match": sum(1 for r in arows if r["stage12"].get("component_count_match")),
            "stage2_all_pass": sum(1 for r in arows if r["stage12"].get("stage2_pass")),
            "stage2_all_pass_pct": round(100.0 * sum(1 for r in arows if r["stage12"].get("stage2_pass")) / n, 1),
            "stage3_raw_rubric_pct": (
                round(100.0 * sum(r["stage3"]["raw_rubric_score"] for r in arows) / n, 1) if has_s3 else None
            ),
            "official_final_gated_pct": (
                round(100.0 * sum(r["stage3"]["official_gated_score"] for r in arows) / n, 1) if has_s3 else None
            ),
            "official_strict_6of6_pass": (
                sum(1 for r in arows if r["stage3"]["official_gated_score"] >= 0.999) if has_s3 else None
            ),
            "category_raw_pct": cat_raw,
            "category_gated_pct": cat_gated,
        }
    return {
        "benchmark": "muse_official_3stage",
        "evaluated_model": model,
        "judge_model": judge_model if any(r.get("stage3") is not None for r in rows) else None,
        "total_tasks": len(rows) // 2,
        "arms": arm_stats,
    }


def evaluate_model(
    *,
    model: str,
    judge_model: str,
    provider: str,
    workers: int,
    stage12_workers: int,
    reasoning_effort: str,
    stage12_only: bool,
    force_stage3: bool,
    attempt_mode: str = "pass3",
    only_tasks: set[str] | None = None,
    judge_runner: str = "codex",
    judge_api_model: str | None = None,
    service_tier: str | None = None,
) -> dict:
    model_dir = REPO / "results" / "muse" / model
    tasks = [m for m in json.loads(TASKS_META_PATH.read_text(encoding="utf-8")) if not only_tasks or m["task_id"] in only_tasks]
    ref_cache_dir = REPO / "data" / "benchmarks" / "muse" / "refs_white_4view"
    ref_cache_dir.mkdir(parents=True, exist_ok=True)

    jobs = [(meta, arm) for meta in tasks for arm in ("baseline", "with_skill")]
    print(f"=== [{model}] Running Official MUSE Stage 1 + Stage 2 + 4-View Drawings ({len(jobs)} arms, {stage12_workers} workers) ===", flush=True)

    s12_map: dict[tuple[str, str], dict] = {}
    t0 = time.monotonic()
    with ThreadPoolExecutor(max_workers=stage12_workers) as ex:
        fut_map = {
            ex.submit(
                run_stage12_and_drawing,
                model_dir,
                meta,
                arm,
                json.loads((model_dir / meta["task_id"] / arm / "record.json").read_text(encoding="utf-8")),
                ref_cache_dir,
                attempt_mode,
            ): (meta["task_id"], arm)
            for meta, arm in jobs
        }
        for done_cnt, fut in enumerate(as_completed(fut_map), 1):
            tid, arm = fut_map[fut]
            s12_map[(tid, arm)] = fut.result()
            if done_cnt % 40 == 0 or done_cnt == len(jobs):
                print(f"  [{model} Stage1+2] {done_cnt}/{len(jobs)} done ({time.monotonic() - t0:.1f}s)", flush=True)

    rows: list[dict] = []
    if stage12_only:
        for meta, arm in jobs:
            tid = meta["task_id"]
            rows.append({"task_id": tid, "arm": arm, "stage12": s12_map[(tid, arm)], "stage3": None})
        summ = summarize_official_model(model, judge_model, rows)
        if not only_tasks:
            (model_dir / "official_stage12_summary.json").write_text(json.dumps(summ, indent=2), encoding="utf-8")
        return summ

    empty_dir = Path(tempfile.mkdtemp(prefix="muse_blind_judge_"))
    schema_path = empty_dir / "rubric_schema.json"
    schema_path.write_text(json.dumps(JUDGE_OUTPUT_SCHEMA, indent=2), encoding="utf-8")
    codex_sem = threading.Semaphore(workers)
    eff_judge_api = judge_api_model or judge_model
    judge_slug = judge_model.replace("/", "_")

    print(
        f"=== [{model}] Running Official MUSE Stage 3 VLM Judge via {judge_runner} ({judge_model}, max_workers={workers}) ===",
        flush=True,
    )

    def eval_s3(item: tuple[dict, str]) -> dict:
        meta, arm = item
        tid = meta["task_id"]
        arm_dir = model_dir / tid / arm
        rec = json.loads((arm_dir / "record.json").read_text(encoding="utf-8"))
        best_dir = candidate_attempt_dirs(arm_dir, rec)[0]
        use_s1_sep = (attempt_mode == "sample1" and best_dir.name != "attempt_1")
        out_f = arm_dir / (
            f"official_eval_sample1_{judge_slug}.json" if use_s1_sep else f"official_eval_{judge_slug}.json"
        )
        s12 = s12_map[(tid, arm)]
        if not force_stage3 and out_f.is_file():
            cached = json.loads(out_f.read_text(encoding="utf-8"))
            if cached.get("stage3", {}).get("judged") is True or not s12.get("sandbox_ok"):
                return cached
        if judge_runner == "claude":
            s3 = run_claude_vlm_judge(
                tid=tid,
                s12=s12,
                judge_model=judge_model,
                judge_api_model=eff_judge_api,
                reasoning_effort=reasoning_effort,
                codex_sem=codex_sem,
                empty_dir=empty_dir,
            )
        else:
            s3 = run_codex_vlm_judge(
                tid=tid,
                s12=s12,
                judge_model=eff_judge_api,
                provider=provider,
                reasoning_effort=reasoning_effort,
                codex_sem=codex_sem,
                schema_path=schema_path,
                empty_dir=empty_dir,
                service_tier=service_tier,
            )
        rec_out = {"task_id": tid, "arm": arm, "stage12": s12, "stage3": s3}
        out_f.write_text(json.dumps(rec_out, indent=2, ensure_ascii=False), encoding="utf-8")
        if attempt_mode == "pass3":
            (arm_dir / "official_eval.json").write_text(json.dumps(rec_out, indent=2, ensure_ascii=False), encoding="utf-8")
        return rec_out

    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = [ex.submit(eval_s3, jb) for jb in jobs]
        for done_s3, fut in enumerate(as_completed(futs), 1):
            r = fut.result()
            rows.append(r)
            if done_s3 % 10 == 0 or done_s3 == len(jobs):
                b_done = [x["stage3"]["official_gated_score"] for x in rows if x["arm"] == "baseline"]
                w_done = [x["stage3"]["official_gated_score"] for x in rows if x["arm"] == "with_skill"]
                b_avg = (100.0 * sum(b_done) / len(b_done)) if b_done else 0.0
                w_avg = (100.0 * sum(w_done) / len(w_done)) if w_done else 0.0
                print(
                    f"  [{model} Stage3] {done_s3:3d}/{len(jobs)} ({time.monotonic() - t0:.0f}s) | "
                    f"last={r['task_id']}/{r['arm']}={r['stage3']['official_gated_score']:.2f} | "
                    f"LIVE base={b_avg:.1f}% (n={len(b_done)}) -> skill={w_avg:.1f}% (n={len(w_done)})",
                    flush=True,
                )

    rows.sort(key=lambda x: (x["task_id"], x["arm"]))
    summ = summarize_official_model(model, judge_model, rows)
    summ["attempt_mode"] = attempt_mode
    if not only_tasks:
        sname = "official_sample1_summary.json" if attempt_mode == "sample1" else "official_summary.json"
        rname = "official_sample1_results.jsonl" if attempt_mode == "sample1" else "official_results.jsonl"
        (model_dir / sname).write_text(json.dumps(summ, indent=2), encoding="utf-8")
        with open(model_dir / rname, "w", encoding="utf-8") as fout:
            fout.writelines(json.dumps(row, ensure_ascii=False) + "\n" for row in rows)
    return summ


def main() -> None:
    ap = argparse.ArgumentParser(description="Run Official 3-Stage MUSE Evaluation Pipeline.")
    ap.add_argument("--models", nargs="+", default=["gpt-6.2-sol", "gpt-6-luna"])
    ap.add_argument("--judge-model", default="gpt-6.2-sol")
    ap.add_argument("--judge-runner", choices=["codex", "claude"], default="codex")
    ap.add_argument("--judge-api-model", default=None)
    ap.add_argument("--provider", default="local")
    ap.add_argument("--service-tier", default=None)
    ap.add_argument("--workers", type=int, default=10, help="Max concurrent VLM judge processes (<= 10).")
    ap.add_argument("--stage12-workers", type=int, default=24)
    ap.add_argument("--reasoning-effort", default="high")
    ap.add_argument("--stage12-only", action="store_true")
    ap.add_argument("--force-stage3", action="store_true")
    ap.add_argument("--attempt-mode", choices=["pass3", "sample1"], default="pass3")
    ap.add_argument("--tasks", nargs="+", default=None)
    args = ap.parse_args()

    only = set(args.tasks) if args.tasks else None
    for m in args.models:
        s = evaluate_model(
            model=m,
            judge_model=args.judge_model,
            provider=args.provider,
            workers=min(args.workers, 10),
            stage12_workers=args.stage12_workers,
            reasoning_effort=args.reasoning_effort,
            stage12_only=args.stage12_only,
            force_stage3=args.force_stage3,
            attempt_mode=args.attempt_mode,
            only_tasks=only,
            judge_runner=args.judge_runner,
            judge_api_model=args.judge_api_model,
            service_tier=args.service_tier,
        )
        print(json.dumps(s, indent=2), flush=True)


if __name__ == "__main__":
    main()
