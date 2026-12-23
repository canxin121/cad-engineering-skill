#!/usr/bin/env python3
"""
Multi-model 106-task MUSE CadQuery benchmark runner (`results/muse/<model>/`).

Evaluates both `baseline` (no skill) and `with_skill` (`skills/cad-engineering/`)
symmetrically from scratch (`fresh_pass@k_no_resume`) with bounded `codex` concurrency,
renders all 106 3-column VTK Z-Buffer comparison cards (`1800 x 620`), and builds a
standalone offline HTML gallery (`results/muse/<model>/index.html`).
"""
from __future__ import annotations

import argparse
import html
import json
import shutil
import subprocess
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

REPO = Path(__file__).resolve().parents[1]
MUSE_DATA = REPO / "data" / "benchmarks" / "muse"
PROMPTS_DIR = MUSE_DATA / "prompts"
REFS_DIR = MUSE_DATA / "refs"
TASKS_META_PATH = MUSE_DATA / "tasks_meta.json"
CAD_KIT = REPO / "skills" / "cad-engineering" / "scripts" / "cad_kit.py"
VTK_RENDERER = REPO / "scripts" / "render_vtk_cad.py"
_VENDOR_CQ_PY = REPO / "vendor" / "CADTestBench" / ".venv" / "bin" / "python"
CQ_PY = (
    "/tmp/cq-venv/bin/python"
    if Path("/tmp/cq-venv/bin/python").is_file()
    else (str(_VENDOR_CQ_PY) if _VENDOR_CQ_PY.is_file() else "/tmp/cq-venv/bin/python")
)
CODEX_BIN = shutil.which("codex") or str(Path.home() / ".local" / "bin" / "codex")
CLAUDE_BIN = shutil.which("claude") or str(Path.home() / ".local" / "bin" / "claude")


def parse_tokens(events_path: Path) -> dict:
    in_tok = cached_tok = uncached_override = out_tok = reason_tok = turns = cmd_count = 0
    fallback_in_tok = fallback_out_chars = 0
    has_uncached_override = False
    has_result_event = False
    completed = False
    seen_bash_ids: set[str] = set()
    seen_msg_ids: set[str] = set()
    if not events_path.is_file():
        return {
            "input_tokens": 0,
            "cached_input_tokens": 0,
            "uncached_input_tokens": 0,
            "output_tokens": 0,
            "reasoning_output_tokens": 0,
            "turns": 0,
            "cmd_count": 0,
            "completed": False,
        }
    for line in events_path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            ev = json.loads(line)
        except json.JSONDecodeError:
            continue
        et = ev.get("type")
        if et == "turn.completed":
            turns += 1
            completed = True
            u = ev.get("usage") or {}
            in_tok += int(u.get("input_tokens", 0) or 0)
            cached_tok += int(u.get("cached_input_tokens", 0) or 0)
            out_tok += int(u.get("output_tokens", 0) or 0)
            reason_tok += int(u.get("reasoning_output_tokens", 0) or 0)
        elif et == "item.completed":
            item = ev.get("item") or {}
            if item.get("type") == "command_execution":
                cmd_count += 1
        elif et == "assistant":
            msg = ev.get("message") or {}
            mid = str(msg.get("id") or "")
            if mid and mid not in seen_msg_ids:
                seen_msg_ids.add(mid)
                mu = msg.get("usage") or {}
                fallback_in_tok += (
                    int(mu.get("input_tokens", 0) or 0)
                    + int(mu.get("cache_creation_input_tokens", 0) or 0)
                    + int(mu.get("cache_read_input_tokens", 0) or 0)
                )
            for blk in msg.get("content") or []:
                if not isinstance(blk, dict):
                    continue
                btype = blk.get("type")
                if btype == "tool_use" and blk.get("name") == "Bash":
                    tid = str(blk.get("id") or f"idx_{cmd_count}")
                    if tid not in seen_bash_ids:
                        seen_bash_ids.add(tid)
                        cmd_count += 1
                if btype in ("thinking", "text", "tool_use"):
                    fallback_out_chars += len(
                        str(blk.get("thinking") or blk.get("text") or json.dumps(blk.get("input") or ""))
                    )
        elif et == "result":
            has_result_event = True
            completed = not bool(ev.get("is_error", False))
            turns = int(ev.get("num_turns", 0) or turns)
            u = ev.get("usage") or {}
            uncached = int(u.get("input_tokens", 0) or 0) + int(u.get("cache_creation_input_tokens", 0) or 0)
            cached = int(u.get("cache_read_input_tokens", 0) or 0)
            in_tok = uncached + cached
            cached_tok = cached
            uncached_override = uncached
            has_uncached_override = True
            out_tok = int(u.get("output_tokens", 0) or 0)
            details = u.get("output_tokens_details") or {}
            reason_tok = int(details.get("thinking_tokens", 0) or 0)
    if not has_result_event and seen_msg_ids:
        in_tok = fallback_in_tok
        turns = len(seen_msg_ids)
        out_tok = max(out_tok, fallback_out_chars // 4)
    return {
        "input_tokens": in_tok,
        "cached_input_tokens": cached_tok,
        "uncached_input_tokens": uncached_override if has_uncached_override else max(0, in_tok - cached_tok),
        "output_tokens": out_tok,
        "reasoning_output_tokens": reason_tok,
        "turns": turns,
        "cmd_count": cmd_count,
        "completed": completed,
    }


def sum_tokens(tok_list: list[dict]) -> dict:
    keys = (
        "input_tokens",
        "cached_input_tokens",
        "uncached_input_tokens",
        "output_tokens",
        "reasoning_output_tokens",
        "turns",
        "cmd_count",
    )
    out = {k: sum(int(t.get(k, 0) or 0) for t in tok_list) for k in keys}
    out["completed"] = any(bool(t.get("completed")) for t in tok_list)
    return out


def _is_non_freestanding_spec(meta: dict) -> bool:
    """Return True when the design spec describes a wall-mounted, hanging, or suspended part."""
    spec_text = (meta.get("spec_md") or meta.get("design_spec") or meta.get("task_id") or "").lower()
    return any(tok in spec_text for tok in ("over-the-door", "over_the_door", "wall-mounted", "wall mounted", "suspended"))


def probe_solution(meta: dict, attempt_dir: Path) -> tuple[dict, dict]:
    sol = attempt_dir / "solution.py"
    mode = meta["mode"]
    tb = meta["target_bbox"]
    tb_str = ",".join(str(v) for v in tb) if isinstance(tb, (list, tuple)) else str(tb)

    if sol.is_file():
        pcmd = [
            "python3",
            str(CAD_KIT),
            "check-cq",
            str(sol),
            "--python",
            CQ_PY,
            "--mode",
            mode,
            "--expected-solids",
            str(meta["expected_solids"]),
            "--target-bbox",
            tb_str,
            "--full",
        ]
        if _is_non_freestanding_spec(meta):
            pcmd.append("--no-stability")
        try:
            p = subprocess.run(pcmd, capture_output=True, text=True, timeout=150, check=False)
            probe_out = json.loads(p.stdout)
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            probe_out = {
                "pass_preflight": False,
                "actionable_fixes": [{"sev": "err", "code": "PROBE_EXCEPTION", "fix": str(exc)}],
            }
    else:
        probe_out = {
            "pass_preflight": False,
            "actionable_fixes": [{"sev": "err", "code": "NO_SOLUTION_FILE", "fix": "solution.py missing"}],
        }

    (attempt_dir / "probe.json").write_text(json.dumps(probe_out, indent=2), encoding="utf-8")
    dyn = probe_out.get("dynamic") or {}
    assy = dyn.get("assembly") or {}
    fixes = [f["code"] for f in (probe_out.get("actionable_fixes") or []) if f.get("sev") == "err"]
    return probe_out, {
        "pass_preflight": bool(probe_out.get("pass_preflight", False)),
        "fixes": fixes,
        "solid_count": dyn.get("solid_count"),
        "bbox_mm": dyn.get("bbox_mm"),
        "connected_components": assy.get("connected_components") if mode == "assembly" else 1,
        "overlap_count": len(assy.get("overlaps") or []) if mode == "assembly" else 0,
    }


def crop_ref_image(ref_path: Path) -> Image.Image | None:
    if not ref_path.is_file():
        return None
    raw = Image.open(ref_path).convert("RGBA")
    bg_col = (248, 250, 252)
    bg = Image.new("RGBA", raw.size, bg_col + (255,))
    comp = Image.alpha_composite(bg, raw).convert("RGB")
    arr = np.asarray(comp)
    corners = np.array([arr[0, 0], arr[0, -1], arr[-1, 0], arr[-1, -1]], dtype=np.float32)
    ref_bg = np.median(corners, axis=0)
    mask = np.max(np.abs(arr.astype(np.float32) - ref_bg), axis=2) > 12
    ys, xs = np.where(mask)
    if len(xs) > 0 and len(ys) > 0:
        x0, x1 = max(0, int(xs.min()) - 10), min(comp.width, int(xs.max()) + 10)
        y0, y1 = max(0, int(ys.min()) - 10), min(comp.height, int(ys.max()) + 10)
        return comp.crop((x0, y0, x1, y1))
    return comp


def candidate_attempt_dirs(arm_dir: Path, rec: dict) -> list[Path]:
    ordered: list[Path] = []
    seen: set[Path] = set()

    def _add(d: Path) -> None:
        if d not in seen and d.is_dir() and ((d / "solution.py").is_file() or any(d.glob("*.st*p"))):
            seen.add(d)
            ordered.append(d)

    win = rec.get("winning_attempt")
    if win is not None:
        _add(arm_dir / f"attempt_{win}")

    atts = list(rec.get("attempts") or [])
    for a in reversed(atts):
        if (a.get("solid_count") or 0) > 0:
            _add(arm_dir / f"attempt_{a['attempt']}")
    for a in reversed(atts):
        d = arm_dir / f"attempt_{a['attempt']}"
        ec_file = d / "exit_code.txt"
        if ec_file.is_file() and ec_file.read_text(encoding="utf-8").strip() == "0":
            _add(d)
    used = int(rec.get("attempts_used") or max(len(atts), 1))
    for k in range(used, 0, -1):
        _add(arm_dir / f"attempt_{k}")
    if not ordered:
        ordered.append(arm_dir / f"attempt_{used}")
    return ordered


def pick_best_attempt_dir(arm_dir: Path, rec: dict) -> Path:
    return candidate_attempt_dirs(arm_dir, rec)[0]


def agg_slice(recs: list[dict]) -> dict:
    n = len(recs)
    if n == 0:
        return {}
    p1 = sum(1 for r in recs if r["pass_at_1"])
    p3 = sum(1 for r in recs if r["pass_preflight"])
    return {
        "n": n,
        "pass_at_1": p1,
        "pass_at_1_pct": round(100.0 * p1 / n, 1),
        "pass_at_3": p3,
        "pass_at_3_pct": round(100.0 * p3 / n, 1),
        "avg_attempts": round(sum(r["attempts_used"] for r in recs) / n, 2),
        "avg_wall_s_total": round(sum(r["wall_s_total"] for r in recs) / n, 1),
        "avg_wall_s_final": round(sum(r["wall_s_final"] for r in recs) / n, 1),
        "avg_in_tok_total": round(sum(r["tokens_total"]["input_tokens"] for r in recs) / n, 1),
        "avg_in_tok_final": round(sum(r["tokens_final"]["input_tokens"] for r in recs) / n, 1),
        "avg_out_tok_total": round(sum(r["tokens_total"]["output_tokens"] for r in recs) / n, 1),
        "avg_out_tok_final": round(sum(r["tokens_final"]["output_tokens"] for r in recs) / n, 1),
        "avg_cmds_total": round(sum(r["tokens_total"]["cmd_count"] for r in recs) / n, 2),
        "avg_cmds_final": round(sum(r["tokens_final"]["cmd_count"] for r in recs) / n, 2),
        "failed_tasks": sorted(r["task_id"] for r in recs if not r["pass_preflight"]),
    }


class MuseModelRunner:
    def __init__(
        self,
        model: str,
        out_dir: Path,
        workers: int = 10,
        max_attempts: int = 3,
        timeout_s: int = 540,
        reasoning_effort: str = "high",
        reuse_vtk: bool = False,
        force_render: bool = False,
        runner: str = "codex",
        api_model: str | None = None,
        provider: str | None = None,
        service_tier: str | None = None,
        is_subset: bool = False,
    ) -> None:
        self.model = model
        self.runner = runner
        self.api_model = api_model or model
        self.provider = provider
        self.service_tier = service_tier
        self.is_subset = is_subset
        self.out_dir = out_dir
        self.comp_dir = out_dir / "comparisons"
        self.workers = workers
        self.max_attempts = max_attempts
        self.timeout_s = timeout_s
        self.reasoning_effort = reasoning_effort
        self.reuse_vtk = reuse_vtk
        self.force_render = force_render
        self.codex_sem = threading.Semaphore(workers)
        self.lock = threading.Lock()
        self.html_lock = threading.Lock()
        self.arm_done: dict[str, dict[str, dict]] = {}
        self.done_tasks: dict[str, tuple[dict, dict]] = {}
        self.start_time = time.monotonic()

    def run_single_attempt(self, meta: dict, prompt_text: str, attempt_dir: Path) -> dict:
        if attempt_dir.exists():
            shutil.rmtree(attempt_dir)
        attempt_dir.mkdir(parents=True, exist_ok=True)
        (attempt_dir / "prompt.txt").write_text(prompt_text, encoding="utf-8")

        events_path = attempt_dir / "events.jsonl"
        stderr_path = attempt_dir / "stderr.log"
        run_cwd: str | None = None
        sandbox_dir: Path | None = None
        if self.runner == "claude":
            sandbox_dir = Path(tempfile.mkdtemp(prefix="muse_job_"))
            cmd = [
                CLAUDE_BIN,
                "-p",
                "--no-session-persistence",
                "--dangerously-skip-permissions",
                "--disable-slash-commands",
                "--no-chrome",
                "--disallowedTools",
                "Agent",
                "--model",
                self.api_model,
                "--effort",
                self.reasoning_effort,
                "--output-format",
                "stream-json",
                "--verbose",
            ]
            run_cwd = str(sandbox_dir)
        else:
            cmd = [
                CODEX_BIN,
                "exec",
                "-m",
                self.api_model,
                "-c",
                f'model_reasoning_effort="{self.reasoning_effort}"',
            ]
            if self.provider:
                cmd.extend(["-c", f'model_provider="{self.provider}"'])
            if self.service_tier:
                cmd.extend(["-c", f'service_tier="{self.service_tier}"'])
            cmd.extend(
                [
                    "--dangerously-bypass-approvals-and-sandbox",
                    "--skip-git-repo-check",
                    "--json",
                    "-C",
                    str(attempt_dir),
                    "-",
                ]
            )

        with self.codex_sem:
            t0 = time.monotonic()
            rc = -1
            try:
                with open(events_path, "w", encoding="utf-8") as fout, open(stderr_path, "w", encoding="utf-8") as ferr:
                    proc = subprocess.run(
                        cmd,
                        cwd=run_cwd,
                        input=prompt_text,
                        stdout=fout,
                        stderr=ferr,
                        text=True,
                        timeout=self.timeout_s,
                        check=False,
                    )
                    rc = proc.returncode
            except subprocess.TimeoutExpired:
                rc = 124
            wall_s = round(time.monotonic() - t0, 2)

        if self.runner == "claude" and events_path.is_file():
            kept = [
                ln
                for ln in events_path.read_text(encoding="utf-8", errors="replace").splitlines()
                if '"subtype":"thinking_tokens"' not in ln
            ]
            events_path.write_text("\n".join(kept) + ("\n" if kept else ""), encoding="utf-8")

        if sandbox_dir is not None:
            try:
                for pat in ("*.py", "*.step", "*.stp", "*.stl"):
                    for f in sandbox_dir.glob(pat):
                        if f.is_file():
                            shutil.copy2(f, attempt_dir / f.name)
            finally:
                shutil.rmtree(sandbox_dir, ignore_errors=True)
        (attempt_dir / "exit_code.txt").write_text(f"{rc}\n", encoding="utf-8")
        if rc == 124 and not (attempt_dir / "solution.py").is_file():
            pinfo = {
                "pass_preflight": False,
                "fixes": ["EXEC_TIMEOUT"],
                "solid_count": None,
                "bbox_mm": None,
                "connected_components": None,
                "overlap_count": 0,
            }
            (attempt_dir / "probe.json").write_text(
                json.dumps({"pass_preflight": False, "actionable_fixes": [{"sev": "err", "code": "EXEC_TIMEOUT"}]}),
                encoding="utf-8",
            )
        else:
            _, pinfo = probe_solution(meta, attempt_dir)
        tokens = parse_tokens(events_path)

        arec = {
            "rc": rc,
            "wall_s": wall_s,
            **pinfo,
            "tokens": tokens,
        }
        (attempt_dir / "record.json").write_text(json.dumps(arec, indent=2), encoding="utf-8")
        return arec

    def build_arm_record(self, meta: dict, arm: str, attempts: list[dict], winning_attempt: int | None) -> dict:
        first = attempts[0]
        final = attempts[-1]
        return {
            "benchmark": "muse",
            "model": self.model,
            "runner": self.runner,
            "api_model": self.api_model,
            "task_id": meta["task_id"],
            "split": meta["split"],
            "mode": meta["mode"],
            "expected_solids": meta["expected_solids"],
            "target_bbox": meta["target_bbox"],
            "arm": arm,
            "max_attempts": self.max_attempts,
            "attempts_used": len(attempts),
            "winning_attempt": winning_attempt,
            "pass_at_1": bool(first["pass_preflight"]),
            "pass_preflight": bool(winning_attempt is not None),
            "rc": final["rc"],
            "wall_s_first": first["wall_s"],
            "wall_s_final": final["wall_s"],
            "wall_s_total": round(sum(a["wall_s"] for a in attempts), 2),
            "tokens_first": first["tokens"],
            "tokens_final": final["tokens"],
            "tokens_total": sum_tokens([a["tokens"] for a in attempts]),
            "fixes": final["fixes"],
            "solid_count": final["solid_count"],
            "bbox_mm": final["bbox_mm"],
            "connected_components": final["connected_components"],
            "overlap_count": final["overlap_count"],
            "attempts": attempts,
        }

    def run_arm(self, meta: dict, arm: str) -> dict:
        tid = meta["task_id"]
        arm_dir = self.out_dir / tid / arm
        rec_path = arm_dir / "record.json"
        if rec_path.is_file():
            rec = json.loads(rec_path.read_text(encoding="utf-8"))
            if rec.get("model") != self.model or rec.get("benchmark") != "muse":
                rec = {"benchmark": "muse", "model": self.model, **rec}
                rec_path.write_text(json.dumps(rec, indent=2), encoding="utf-8")
            return rec

        arm_dir.mkdir(parents=True, exist_ok=True)
        prompt_text = (PROMPTS_DIR / tid / f"{arm}.txt").read_text(encoding="utf-8")
        if CQ_PY != "/tmp/cq-venv/bin/python":
            prompt_text = prompt_text.replace("/tmp/cq-venv/bin/python", CQ_PY)
        (arm_dir / "prompt.txt").write_text(prompt_text, encoding="utf-8")

        attempts = []
        winning_attempt = None
        for idx in range(1, self.max_attempts + 1):
            attempt_dir = arm_dir / f"attempt_{idx}"
            arec = self.run_single_attempt(meta, prompt_text, attempt_dir)
            arec["attempt"] = idx
            attempts.append(arec)
            if arec["pass_preflight"]:
                winning_attempt = idx
                break
            if idx < self.max_attempts:
                print(
                    f"[RETRY {idx}->{idx + 1}] {self.model} {tid}/{arm} failed "
                    f"({','.join(arec['fixes'][:3]) or 'ERR'}, dt={arec['wall_s']}s)",
                    flush=True,
                )

        rec = self.build_arm_record(meta, arm, attempts, winning_attempt)
        rec_path.write_text(json.dumps(rec, indent=2), encoding="utf-8")
        return rec

    def render_comparison_card(self, meta: dict, bl_rec: dict, ws_rec: dict) -> Path:
        tid = meta["task_id"]
        out_card = self.comp_dir / f"compare_{tid}.png"
        task_card = self.out_dir / tid / f"compare_{tid}.png"
        if not self.force_render and out_card.is_file() and out_card.stat().st_size > 15000:
            if not task_card.is_file():
                shutil.copy2(out_card, task_card)
            return out_card

        tdir = self.out_dir / tid
        bl_png = tdir / "bl_vtk.png"
        ws_png = tdir / "ws_vtk.png"

        def try_vtk(arm_dir: Path, png_p: Path, color: str, rec: dict) -> str | None:
            if self.reuse_vtk and png_p.is_file() and png_p.stat().st_size > 1000:
                return None
            cands = candidate_attempt_dirs(arm_dir, rec)
            last_err = "NO_SOLUTION_FILE"
            for cand_dir in cands:
                sol_p = cand_dir / "solution.py"
                if not sol_p.is_file():
                    continue
                try:
                    subprocess.run(
                        [CQ_PY, str(VTK_RENDERER), str(sol_p), str(png_p), color, "-50", "24"],
                        check=True,
                        capture_output=True,
                        text=True,
                        timeout=180,
                    )
                    if png_p.is_file() and png_p.stat().st_size > 1000:
                        return None
                    last_err = "RENDER_EMPTY"
                except subprocess.TimeoutExpired:
                    last_err = "RENDER_TIMEOUT (>180s)"
                except subprocess.CalledProcessError as e:
                    err_line = (e.stderr or "").strip().splitlines()
                    last_err = f"EXEC_ERR: {err_line[-1][:46]}" if err_line else "EXEC_ERROR"
            return last_err

        bl_color = "#5b7c99" if bl_rec["pass_preflight"] else "#94a3b8"
        ws_color = "#4a86c8" if ws_rec["pass_preflight"] else "#d97706"
        bl_err = try_vtk(tdir / "baseline", bl_png, bl_color, bl_rec)
        ws_err = try_vtk(tdir / "with_skill", ws_png, ws_color, ws_rec)

        w_px, h_px = 1800, 620
        canvas = Image.new("RGB", (w_px, h_px), "#ffffff")
        draw = ImageDraw.Draw(canvas)
        f_title = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 20)
        f_hdr = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 15)
        f_cap = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 13)

        tb = meta["target_bbox"]
        tb_str = "x".join(f"{float(v):.1f}" for v in tb) if isinstance(tb, (list, tuple)) else str(tb).replace(",", "x")
        pretty = tid.replace("_", " ").title()
        n_parts = int(meta["expected_solids"])
        title_str = f"{pretty} ({tid} — {n_parts} part{'s' if n_parts != 1 else ''}, target {tb_str} mm)"
        draw.text((20, 13), title_str[:92], fill="#111827", font=f_title)

        # Model pill badge in top-right header
        pill_txt = f"Model: {self.model}"
        tw = int(draw.textlength(pill_txt, font=f_hdr))
        px1 = w_px - 18
        px0 = px1 - tw - 24
        draw.rounded_rectangle([px0, 10, px1, 38], radius=14, fill="#eff6ff", outline="#bfdbfe", width=1)
        draw.text((px0 + 12, 15), pill_txt, fill="#1e40af", font=f_hdr)

        def fmt_cap(rec: dict) -> str:
            bb = rec.get("bbox_mm") or [0, 0, 0]
            sc = rec.get("solid_count")
            sc_s = "?" if sc is None else str(sc)
            cc = rec.get("connected_components")
            cc_s = "?" if cc is None else str(cc)
            ov = rec.get("overlap_count", 0)
            att = rec.get("winning_attempt") or rec.get("attempts_used") or 1
            return (
                f"Att {att}/{self.max_attempts} | Solids: {sc_s}/{n_parts} | "
                f"Comps: {cc_s} | Overlaps: {ov} | {bb[0]:.1f}x{bb[1]:.1f}x{bb[2]:.1f} mm"
            )

        def fmt_hdr(prefix: str, rec: dict) -> tuple[str, str, str]:
            if rec["pass_preflight"]:
                return f"{prefix} — PASS (att={rec['winning_attempt']})", "#dcfce7", "#15803d"
            errs = ", ".join((rec.get("fixes") or ["FAIL"])[:2])
            return f"{prefix} — FAIL ({errs})", "#fee2e2", "#b91c1c"

        bl_hdr, bl_bg, bl_fg = fmt_hdr("Baseline (No Skill)", bl_rec)
        ws_hdr, ws_bg, ws_fg = fmt_hdr("With-Skill (Physics-Verified)", ws_rec)
        if not ws_rec["pass_preflight"]:
            ws_bg, ws_fg = "#fef3c7", "#b45309"

        gt_img = crop_ref_image(REFS_DIR / f"{tid}_stp_render.png")
        bl_img = Image.open(bl_png).convert("RGB") if (bl_err is None and bl_png.is_file()) else None
        ws_img = Image.open(ws_png).convert("RGB") if (ws_err is None and ws_png.is_file()) else None

        cols = [
            (
                "MUSE Official Reference (Ground Truth)",
                "#dbeafe",
                "#1d4ed8",
                gt_img,
                None,
                f"Official MUSE Ground Truth ({tid} | target {tb_str} mm)",
            ),
            (bl_hdr, bl_bg, bl_fg, bl_img, bl_err, fmt_cap(bl_rec)),
            (ws_hdr, ws_bg, ws_fg, ws_img, ws_err, fmt_cap(ws_rec)),
        ]

        cw = 580
        for idx, (hdr, bg, fg, im, err_msg, cap) in enumerate(cols):
            x0 = 15 + idx * 595
            draw.rounded_rectangle([x0, 48, x0 + cw, 78], radius=6, fill=bg)
            draw.text((x0 + 10, 55), hdr[:58], fill=fg, font=f_hdr)
            draw.rectangle([x0, 84, x0 + cw, 574], outline="#e5e7eb", width=1, fill="#f8fafc")
            if im is not None:
                im_c = im.copy()
                im_c.thumbnail((cw - 16, 474), Image.Resampling.LANCZOS)
                ix = x0 + (cw - im_c.width) // 2
                iy = 84 + (490 - im_c.height) // 2
                canvas.paste(im_c, (ix, iy))
            else:
                msg = err_msg or "NO_RENDERABLE_SOLID"
                draw.rounded_rectangle(
                    [x0 + 40, 275, x0 + cw - 40, 385], radius=10, fill="#fef2f2", outline="#ef4444", width=2
                )
                draw.text((x0 + 60, 318), msg[:48], fill="#b91c1c", font=f_hdr)
            draw.text((x0 + 8, 584), cap[:76], fill="#374151", font=f_cap)

        self.comp_dir.mkdir(parents=True, exist_ok=True)
        canvas.save(out_card, optimize=True)
        shutil.copy2(out_card, task_card)
        return out_card

    def compute_summary(self, done_map: dict[str, tuple[dict, dict]], total_expected: int = 106) -> dict:
        bl_list = [pair[0] for _, pair in sorted(done_map.items())]
        ws_list = [pair[1] for _, pair in sorted(done_map.items())]
        by_arm = {"baseline": bl_list, "with_skill": ws_list}

        slices_fn = {
            "all": lambda r: True,
            "assembly": lambda r: r["mode"] == "assembly",
            "single": lambda r: r["mode"] == "single",
            "hard_10plus": lambda r: int(r["expected_solids"]) >= 10,
            "dev": lambda r: r["split"] == "dev",
            "holdout": lambda r: r["split"] == "holdout",
        }
        summary = {
            "benchmark": "muse",
            "model": self.model,
            "runner": self.runner,
            "api_model": self.api_model,
            "protocol": f"fresh_pass@{self.max_attempts}_no_resume",
            "max_attempts": self.max_attempts,
            "completed_tasks": len(done_map),
            "total_tasks": total_expected,
            "elapsed_s": round(time.monotonic() - self.start_time, 1),
            "slices": {},
            "paired": {},
        }
        for sname, pred in slices_fn.items():
            summary["slices"][sname] = {
                arm: agg_slice([r for r in by_arm[arm] if pred(r)]) for arm in ("baseline", "with_skill")
            }

        for metric_key, field in (("pass_at_1", "pass_at_1"), ("pass_at_3", "pass_preflight")):
            both_pass = sorted(t for t, (b, w) in done_map.items() if b[field] and w[field])
            skill_only = sorted(t for t, (b, w) in done_map.items() if (not b[field]) and w[field])
            base_only = sorted(t for t, (b, w) in done_map.items() if b[field] and (not w[field]))
            both_fail = sorted(t for t, (b, w) in done_map.items() if (not b[field]) and (not w[field]))
            summary["paired"][metric_key] = {
                "both_pass": len(both_pass),
                "skill_only_pass": len(skill_only),
                "base_only_pass": len(base_only),
                "both_fail": len(both_fail),
                "skill_only_tasks": skill_only,
                "base_only_tasks": base_only,
                "both_fail_tasks": both_fail,
            }
        return summary

    def write_html_gallery(self, done_map: dict[str, tuple[dict, dict]], summary: dict) -> None:
        s_all = summary["slices"].get("all") or {}
        b_all = s_all.get("baseline") or {}
        w_all = s_all.get("with_skill") or {}
        paired3 = summary["paired"].get("pass_at_3") or {}
        n_done = len(done_map)
        esc_model = html.escape(self.model)

        cards_html = []
        for idx, (tid, (b, w)) in enumerate(sorted(done_map.items()), start=1):
            ws_pass = bool(w["pass_preflight"])
            bl_pass = bool(b["pass_preflight"])
            skill_win = ws_pass and (not bl_pass)
            is_assy = w["mode"] == "assembly"
            is_hard = int(w["expected_solids"]) >= 10
            tags = ["all", "ws_pass" if ws_pass else "ws_fail"]
            if not bl_pass:
                tags.append("bl_fail")
            if skill_win:
                tags.append("skill_win")
            tags.append("assembly" if is_assy else "single")
            if is_hard:
                tags.append("hard10")

            w_badge = (
                f'<span class="badge pass">With-Skill PASS@{w["winning_attempt"]}</span>'
                if ws_pass
                else f'<span class="badge fail">With-Skill FAIL ({html.escape(",".join(w["fixes"][:2]))})</span>'
            )
            b_badge = (
                f'<span class="badge pass">Baseline PASS@{b["winning_attempt"]}</span>'
                if bl_pass
                else f'<span class="badge bfail">Baseline FAIL ({html.escape(",".join(b["fixes"][:2]) or "ERR")})</span>'
            )
            img_rel = f"comparisons/compare_{tid}.png"
            cards_html.append(
                f'<div class="card" data-tags="{" ".join(tags)}" data-tid="{html.escape(tid)}">'
                f'<div class="card-hdr">'
                f'<div><strong>#{idx}. {html.escape(tid)}</strong> '
                f'<span class="meta">({w["mode"]}, {w["expected_solids"]} parts, split={w["split"]})</span></div>'
                f'<div>{b_badge} {w_badge}</div>'
                f'</div>'
                f'<a href="{img_rel}" target="_blank"><img loading="lazy" src="{img_rel}" alt="{html.escape(tid)}" /></a>'
                f'</div>'
            )

        page = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>MUSE 106-Task Gallery — {esc_model}</title>
<style>
  body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; background: #f1f5f9; color: #0f172a; margin: 0; padding: 20px; }}
  .wrap {{ max-width: 1840px; margin: 0 auto; }}
  h1 {{ margin: 0 0 6px 0; font-size: 24px; }}
  .sub {{ color: #475569; font-size: 14px; margin-bottom: 16px; }}
  .kpis {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); gap: 12px; margin-bottom: 16px; }}
  .kpi {{ background: #fff; border-radius: 10px; padding: 14px 16px; box-shadow: 0 1px 3px rgba(0,0,0,0.06); border: 1px solid #e2e8f0; }}
  .kpi .lbl {{ font-size: 12px; color: #64748b; text-transform: uppercase; letter-spacing: 0.04em; }}
  .kpi .val {{ font-size: 21px; font-weight: 700; margin-top: 4px; }}
  .kpi .val.green {{ color: #15803d; }}
  .controls {{ background: #fff; padding: 12px 16px; border-radius: 10px; border: 1px solid #e2e8f0; display: flex; flex-wrap: wrap; gap: 8px; align-items: center; margin-bottom: 18px; position: sticky; top: 8px; z-index: 10; box-shadow: 0 2px 6px rgba(0,0,0,0.05); }}
  button.flt {{ border: 1px solid #cbd5e1; background: #f8fafc; color: #334155; padding: 6px 12px; border-radius: 6px; cursor: pointer; font-size: 13px; font-weight: 600; }}
  button.flt.active {{ background: #1d4ed8; color: #fff; border-color: #1d4ed8; }}
  input#q {{ margin-left: auto; padding: 7px 12px; border: 1px solid #cbd5e1; border-radius: 6px; min-width: 240px; font-size: 13px; }}
  .card {{ background: #fff; border-radius: 12px; border: 1px solid #e2e8f0; padding: 12px 14px; margin-bottom: 18px; box-shadow: 0 1px 3px rgba(0,0,0,0.05); }}
  .card-hdr {{ display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px; flex-wrap: wrap; gap: 8px; }}
  .card img {{ width: 100%; height: auto; border-radius: 6px; border: 1px solid #e2e8f0; display: block; }}
  .meta {{ color: #64748b; font-size: 13px; margin-left: 6px; }}
  .badge {{ display: inline-block; padding: 3px 9px; border-radius: 999px; font-size: 12px; font-weight: 600; }}
  .badge.pass {{ background: #dcfce7; color: #15803d; }}
  .badge.fail {{ background: #fef3c7; color: #b45309; }}
  .badge.bfail {{ background: #fee2e2; color: #b91c1c; }}
  .mtag {{ display: inline-block; background: #eff6ff; color: #1e40af; border: 1px solid #bfdbfe; padding: 2px 10px; border-radius: 999px; font-size: 14px; vertical-align: middle; margin-left: 8px; }}
</style>
</head>
<body>
<div class="wrap">
  <h1>MUSE Full 106-Task VTK 3-Column Gallery <span class="mtag">{esc_model}</span></h1>
  <div class="sub">Completed: <strong>{n_done} / 106</strong> tasks · Protocol: <code>fresh_pass@{self.max_attempts}_no_resume</code> · Click any 1800×620 card to open full-resolution PNG</div>
  <div class="kpis">
    <div class="kpi"><div class="lbl">Baseline Pass@3 (Pass@1)</div><div class="val">{b_all.get('pass_at_3', 0)}/{n_done} ({b_all.get('pass_at_3_pct', 0)}%) · P@1: {b_all.get('pass_at_1', 0)}</div></div>
    <div class="kpi"><div class="lbl">With-Skill Pass@3 (Pass@1)</div><div class="val green">{w_all.get('pass_at_3', 0)}/{n_done} ({w_all.get('pass_at_3_pct', 0)}%) · P@1: {w_all.get('pass_at_1', 0)}</div></div>
    <div class="kpi"><div class="lbl">Paired Win / Loss</div><div class="val green">+{paired3.get('skill_only_pass', 0)} Skill Wins / -{paired3.get('base_only_pass', 0)} Losses</div></div>
    <div class="kpi"><div class="lbl">Avg Wall Time (Base → Skill)</div><div class="val">{b_all.get('avg_wall_s_total', 0)}s → {w_all.get('avg_wall_s_total', 0)}s</div></div>
    <div class="kpi"><div class="lbl">Avg Attempts (Base → Skill)</div><div class="val">{b_all.get('avg_attempts', 0)} → {w_all.get('avg_attempts', 0)}</div></div>
  </div>
  <div class="controls">
    <button class="flt active" onclick="setFilter('all', this)">All ({n_done})</button>
    <button class="flt" onclick="setFilter('skill_win', this)">Skill-Only Wins ({paired3.get('skill_only_pass', 0)})</button>
    <button class="flt" onclick="setFilter('ws_fail', this)">With-Skill FAIL ({len(w_all.get('failed_tasks') or [])})</button>
    <button class="flt" onclick="setFilter('bl_fail', this)">Baseline FAIL ({len(b_all.get('failed_tasks') or [])})</button>
    <button class="flt" onclick="setFilter('assembly', this)">Assemblies</button>
    <button class="flt" onclick="setFilter('single', this)">Single Parts</button>
    <button class="flt" onclick="setFilter('hard10', this)">Hard ≥10 Parts</button>
    <input id="q" type="text" placeholder="Filter by task_id (e.g. chair, stool, vase)..." oninput="applyFilters()" />
  </div>
  <div id="gallery">
    {''.join(cards_html)}
  </div>
</div>
<script>
let curTag = 'all';
function setFilter(tag, btn) {{
  curTag = tag;
  document.querySelectorAll('button.flt').forEach(b => b.classList.remove('active'));
  btn.classList.add('active');
  applyFilters();
}}
function applyFilters() {{
  const q = document.getElementById('q').value.trim().toLowerCase();
  document.querySelectorAll('.card').forEach(c => {{
    const tags = c.dataset.tags.split(' ');
    const tid = c.dataset.tid.toLowerCase();
    const show = (curTag === 'all' || tags.includes(curTag)) && (!q || tid.includes(q));
    c.style.display = show ? '' : 'none';
  }});
}}
</script>
</body>
</html>
"""
        tmp_html = self.out_dir / "index.html.tmp"
        tmp_html.write_text(page, encoding="utf-8")
        tmp_html.replace(self.out_dir / "index.html")

    def run_job(self, meta: dict, arm: str, total_tasks: int) -> None:
        tid = meta["task_id"]
        rec = self.run_arm(meta, arm)

        pair_ready: tuple[dict, dict] | None = None
        with self.lock:
            slot = self.arm_done.setdefault(tid, {})
            slot[arm] = rec
            if "baseline" in slot and "with_skill" in slot:
                pair_ready = (slot["baseline"], slot["with_skill"])

        if pair_ready is None:
            return

        bl_rec, ws_rec = pair_ready
        try:
            self.render_comparison_card(meta, bl_rec, ws_rec)
        except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as render_exc:
            print(f"[WARN] render_comparison_card failed on {tid}: {render_exc}", flush=True)

        with self.lock:
            self.done_tasks[tid] = (bl_rec, ws_rec)
            n_done = len(self.done_tasks)
            b_p1 = sum(1 for b, _ in self.done_tasks.values() if b["pass_at_1"])
            b_p3 = sum(1 for b, _ in self.done_tasks.values() if b["pass_preflight"])
            w_p1 = sum(1 for _, w in self.done_tasks.values() if w["pass_at_1"])
            w_p3 = sum(1 for _, w in self.done_tasks.values() if w["pass_preflight"])
            elapsed = time.monotonic() - self.start_time
            w_st = (
                f"PASS@{ws_rec['winning_attempt']}"
                if ws_rec["pass_preflight"]
                else f"FAIL({','.join(ws_rec['fixes'][:2]) or 'ERR'})"
            )
            b_st = (
                f"PASS@{bl_rec['winning_attempt']}"
                if bl_rec["pass_preflight"]
                else f"FAIL({','.join(bl_rec['fixes'][:2]) or 'ERR'})"
            )
            print(
                f"[{n_done:3d}/{total_tasks} | {elapsed / 60:5.1f}m] {tid:28s} | "
                f"base={b_st:22s} | skill={w_st:22s} (dt={ws_rec['wall_s_total']:5.1f}s) | "
                f"CUM base={b_p3}/{n_done} (p@1={b_p1}) -> skill={w_p3}/{n_done} (p@1={w_p1})",
                flush=True,
            )
            snap = dict(self.done_tasks)

        with self.html_lock:
            summ = self.compute_summary(snap, total_expected=total_tasks)
            (self.out_dir / "summary.json").write_text(json.dumps(summ, indent=2), encoding="utf-8")
            self.write_html_gallery(snap, summ)

    def run_all(self, tasks: list[dict]) -> None:
        self.out_dir.mkdir(parents=True, exist_ok=True)
        self.comp_dir.mkdir(parents=True, exist_ok=True)

        print(
            f"=== Launching MUSE 106-Task Benchmark for model={self.model} "
            f"(workers={self.workers}, max_attempts={self.max_attempts}, timeout={self.timeout_s}s) ===",
            flush=True,
        )

        # Interleave (with_skill, baseline) per task ordered by -expected_solids so all worker slots stay 100% utilized
        jobs = [(meta, arm) for meta in tasks for arm in ("with_skill", "baseline")]
        with ThreadPoolExecutor(max_workers=self.workers) as ex:
            futs = [ex.submit(self.run_job, meta, arm, len(tasks)) for meta, arm in jobs]
            for f in as_completed(futs):
                f.result()

        with open(self.out_dir / "results.jsonl", "w", encoding="utf-8") as fout:
            for tid in sorted(self.done_tasks.keys()):
                bl_rec, ws_rec = self.done_tasks[tid]
                fout.write(json.dumps(bl_rec) + "\n")
                fout.write(json.dumps(ws_rec) + "\n")

        final_summary = self.compute_summary(self.done_tasks, total_expected=len(tasks))
        (self.out_dir / "summary.json").write_text(json.dumps(final_summary, indent=2), encoding="utf-8")
        self.write_html_gallery(self.done_tasks, final_summary)

        missing_pngs = [m["task_id"] for m in tasks if not (self.comp_dir / f"compare_{m['task_id']}.png").is_file()]
        assert not missing_pngs, f"Missing comparison PNGs: {missing_pngs}"

        if not self.is_subset:
            (self.out_dir / "ALL_DONE").write_text("done\n", encoding="utf-8")
        print(f"=== ALL_{len(tasks)}_MUSE_DONE [{self.model} via {self.runner}] ===", flush=True)
        print(json.dumps(final_summary["slices"]["all"], indent=2), flush=True)
        print(json.dumps(final_summary["paired"]["pass_at_3"], indent=2), flush=True)


def main() -> None:
    ap = argparse.ArgumentParser(description="Run full 106-task MUSE CadQuery benchmark for a given model.")
    ap.add_argument("--model", required=True, help="Model slug for results/muse/<model> (e.g. deepseek-v4.1-flash-1214)")
    ap.add_argument("--runner", choices=["codex", "claude"], default="codex", help="Agent CLI runner (codex or claude)")
    ap.add_argument("--api-model", default=None, help="Underlying API model ID if different from --model slug")
    ap.add_argument("--provider", default=None, help="Optional Codex model_provider override (e.g. cx)")
    ap.add_argument("--service-tier", default=None, help="Optional Codex service_tier override (e.g. fast)")
    ap.add_argument("--workers", type=int, default=10, help="Max concurrent agent processes (default: 10)")
    ap.add_argument("--max-attempts", type=int, default=3, help="Max fresh attempts per arm (default: 3)")
    ap.add_argument("--timeout", type=int, default=540, help="Per-attempt timeout in seconds (default: 540)")
    ap.add_argument("--reasoning-effort", default="high", help="Reasoning effort level (default: high)")
    ap.add_argument("--out-dir", type=Path, default=None, help="Override output dir (default: results/muse/<model>)")
    ap.add_argument("--tasks", nargs="+", default=None, help="Optional subset of task_ids for smoke tests")
    ap.add_argument("--fresh", action="store_true", help="Wipe existing model output dir before starting")
    ap.add_argument(
        "--refresh-cards-only",
        action="store_true",
        help="Re-composite 3-column PNG cards & HTML gallery from cached records and VTK renders",
    )
    args = ap.parse_args()

    out_dir = args.out_dir or (REPO / "results" / "muse" / args.model)
    if args.fresh and out_dir.exists():
        shutil.rmtree(out_dir)

    all_tasks = json.loads(TASKS_META_PATH.read_text(encoding="utf-8"))
    assert len(all_tasks) == 106, f"Expected 106 tasks, got {len(all_tasks)}"
    if args.tasks:
        wanted = set(args.tasks)
        tasks = [m for m in all_tasks if m["task_id"] in wanted]
        assert tasks, f"No matching tasks for {args.tasks}"
    else:
        tasks = all_tasks

    runner = MuseModelRunner(
        model=args.model,
        out_dir=out_dir,
        workers=min(args.workers, 10),
        max_attempts=args.max_attempts,
        timeout_s=args.timeout,
        reasoning_effort=args.reasoning_effort,
        reuse_vtk=args.refresh_cards_only,
        force_render=args.refresh_cards_only,
        runner=args.runner,
        api_model=args.api_model,
        provider=args.provider,
        service_tier=args.service_tier,
        is_subset=bool(args.tasks),
    )
    runner.run_all(tasks)


if __name__ == "__main__":
    main()
