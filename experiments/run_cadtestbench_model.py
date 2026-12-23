#!/usr/bin/env python3
"""
CADTestBench (NeurIPS 2026) benchmark runner for `baseline` vs `with_skill`.

Outputs exact directory structure required by official `cadtestbench evaluate`:
  results/cadtestbench/<model>/<partition>/<arm>/generated_models/<sample_id>/gpt_generated.py

Supports resumability, bounded `claude` concurrency, DeepSeek API model, and automatic
official `cadtestbench evaluate` scoring.
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
CAD_KIT = REPO / "skills" / "cad-engineering" / "scripts" / "cad_kit.py"
SKILL_MD = REPO / "skills" / "cad-engineering" / "SKILL.md"
_VENDOR_VENV = REPO / "vendor" / "CADTestBench" / ".venv" / "bin"
CQ_PY = str(_VENDOR_VENV / "python") if (_VENDOR_VENV / "python").is_file() else "/tmp/cq-venv/bin/python"
CADTESTBENCH_BIN = (
    str(_VENDOR_VENV / "cadtestbench")
    if (_VENDOR_VENV / "cadtestbench").is_file()
    else "/tmp/cq-venv/bin/cadtestbench"
)
CLAUDE_BIN = shutil.which("claude") or str(Path.home() / ".local" / "bin" / "claude")
CODEX_BIN = shutil.which("codex") or str(Path.home() / ".local" / "bin" / "codex")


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


def load_cadtestbench_samples(partition: str, limit: int | None = None, sample_ids: list[str] | None = None) -> list[dict]:
    code = (
        "import json; from datasets import load_dataset; "
        f"ds = load_dataset('dimitrismallis/CADTestBench', 'samples', split={partition!r}); "
        "print(json.dumps([{'sample_id': str(r['sample_id']), 'prompt': r['prompt']} for r in ds]))"
    )
    p = subprocess.run([CQ_PY, "-c", code], capture_output=True, text=True, check=True)
    rows = json.loads(p.stdout)
    if sample_ids:
        want = set(sample_ids)
        rows = [r for r in rows if r["sample_id"] in want]
    if limit is not None:
        rows = rows[:limit]
    return rows


def build_prompt(sample_prompt: str, arm: str) -> str:
    header = (
        "You are a CAD engineer tasked with implementing the following 3D CAD design in Python using CadQuery.\n"
        "Requirements:\n"
        "1. Write your complete CadQuery script to `gpt_generated.py` in the current working directory.\n"
        "2. Define a function `create_cad()` that returns the final `cadquery.Workplane` (or `cadquery.Compound`/`Shape`) "
        "and assign `final_result = create_cad()` at module scope.\n"
        "3. Also expose `result = final_result` at module scope for compatibility.\n"
        f"4. A Python interpreter with `cadquery` installed is available at `{CQ_PY}`.\n"
        "5. Execute the script to confirm it runs cleanly without errors and produces valid closed geometry matching all dimensions.\n"
    )
    if arm == "with_skill":
        skill_block = (
            "\nEngineering Workflow & Verification Skill:\n"
            f"- Before writing code, read and follow the CAD engineering skill at `{SKILL_MD}`.\n"
            "- After drafting `gpt_generated.py`, verify it with:\n"
            f"  `python3 {CAD_KIT} check-cq gpt_generated.py --python {CQ_PY} --mode single`\n"
            "- Fix any geometric, manifold, solid-count, or dimension issues until `pass_preflight` is true and every requirement in the prompt is satisfied.\n"
        )
    else:
        skill_block = ""
    return f"{header}{skill_block}\n=== DESIGN SPECIFICATION ===\n{sample_prompt.strip()}\n"


class CadTestBenchRunner:
    def __init__(
        self,
        model: str,
        api_model: str,
        partition: str,
        out_dir: Path,
        workers: int = 5,
        timeout_s: int = 360,
        effort: str = "high",
        runner: str = "codex",
        provider: str | None = None,
        service_tier: str | None = "fast",
    ) -> None:
        self.model = model
        self.api_model = api_model
        self.partition = partition
        self.out_dir = out_dir
        self.workers = workers
        self.timeout_s = timeout_s
        self.effort = effort
        self.runner = runner
        self.provider = provider
        self.service_tier = service_tier
        self.sem = threading.Semaphore(workers)
        self.lock = threading.Lock()
        self.start_time = time.monotonic()

    def _build_cmd(self, work_dir: Path) -> list[str]:
        if self.runner == "codex":
            cmd = [
                CODEX_BIN,
                "exec",
                "-m",
                self.api_model,
                "-c",
                f'model_reasoning_effort="{self.effort}"',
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
                    str(work_dir),
                    "-",
                ]
            )
            return cmd
        return [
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
            self.effort,
            "--output-format",
            "stream-json",
            "--verbose",
        ]

    def run_one(self, sample: dict, arm: str) -> dict:
        sid = sample["sample_id"]
        arm_root = self.out_dir / arm
        work_dir = arm_root / "generated_models" / sid
        rec_path = work_dir / "record.json"
        if rec_path.is_file():
            return json.loads(rec_path.read_text(encoding="utf-8"))

        work_dir.mkdir(parents=True, exist_ok=True)
        prompt_text = build_prompt(sample["prompt"], arm)
        (work_dir / "prompt.txt").write_text(prompt_text, encoding="utf-8")

        events_path = work_dir / "events.jsonl"
        stderr_path = work_dir / "stderr.log"
        cmd = self._build_cmd(work_dir)

        with self.sem:
            t0 = time.monotonic()
            rc = -1
            try:
                with open(events_path, "w", encoding="utf-8") as fout, open(stderr_path, "w", encoding="utf-8") as ferr:
                    proc = subprocess.run(
                        cmd,
                        cwd=str(work_dir),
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

        if events_path.is_file():
            kept = [
                ln
                for ln in events_path.read_text(encoding="utf-8", errors="replace").splitlines()
                if '"subtype":"thinking_tokens"' not in ln
            ]
            events_path.write_text("\n".join(kept) + ("\n" if kept else ""), encoding="utf-8")

        gen_py = work_dir / "gpt_generated.py"
        has_script = gen_py.is_file() and gen_py.stat().st_size > 10
        tokens = parse_tokens(events_path)
        rec = {
            "benchmark": "cadtestbench",
            "partition": self.partition,
            "model": self.model,
            "api_model": self.api_model,
            "sample_id": sid,
            "arm": arm,
            "rc": rc,
            "wall_s": wall_s,
            "has_script": has_script,
            "tokens": tokens,
        }
        rec_path.write_text(json.dumps(rec, indent=2), encoding="utf-8")
        return rec

    def run_official_eval(self, arm: str, sample_ids: list[str] | None = None) -> dict:
        arm_root = self.out_dir / arm
        eval_root = self.out_dir / "official_eval"
        eval_root.mkdir(parents=True, exist_ok=True)
        run_label = f"{self.model}_{self.partition}_{arm}"
        cmd = [
            CADTESTBENCH_BIN,
            "evaluate",
            str(arm_root),
            "--partition",
            self.partition,
            "--eval-root",
            str(eval_root),
            "--run-label",
            run_label,
            "--sample-timeout",
            "30",
        ]
        if sample_ids:
            cmd.extend(["--sample-ids", *sample_ids])
        p = subprocess.run(cmd, capture_output=True, text=True, check=False)
        (eval_root / f"{run_label}_stdout.log").write_text(p.stdout, encoding="utf-8")
        (eval_root / f"{run_label}_stderr.log").write_text(p.stderr, encoding="utf-8")
        return {"rc": p.returncode, "run_label": run_label, "stdout_tail": p.stdout[-1500:]}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--model", default="deepseek-v4.1-flash-1214")
    ap.add_argument("--api-model", default=None)
    ap.add_argument("--runner", choices=("codex", "claude"), default="claude")
    ap.add_argument("--provider", default=None)
    ap.add_argument("--service-tier", default="fast")
    ap.add_argument("--partition", choices=("detailed", "abstract"), default="detailed")
    ap.add_argument("--out-subdir", default=None)
    ap.add_argument("--workers", type=int, default=5)
    ap.add_argument("--timeout", type=int, default=360)
    ap.add_argument("--effort", default="high")
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--sample-ids", nargs="*", default=None)
    ap.add_argument("--arms", nargs="+", choices=("baseline", "with_skill"), default=["baseline", "with_skill"])
    ap.add_argument("--skip-eval", action="store_true")
    args = ap.parse_args()

    api_model = args.api_model or args.model
    subdir = args.out_subdir or args.partition
    out_dir = REPO / "results" / "cadtestbench" / args.model / subdir
    out_dir.mkdir(parents=True, exist_ok=True)
    samples = load_cadtestbench_samples(args.partition, limit=args.limit, sample_ids=args.sample_ids)
    print(
        f"[START] CADTestBench partition={args.partition} samples={len(samples)} "
        f"arms={args.arms} workers={args.workers} runner={args.runner} model={args.model} ({api_model})",
        flush=True,
    )

    runner = CadTestBenchRunner(
        model=args.model,
        api_model=api_model,
        partition=args.partition,
        out_dir=out_dir,
        workers=args.workers,
        timeout_s=args.timeout,
        effort=args.effort,
        runner=args.runner,
        provider=args.provider,
        service_tier=args.service_tier or None,
    )

    jobs = [(s, arm) for s in samples for arm in args.arms]
    done_records: list[dict] = []
    with ThreadPoolExecutor(max_workers=args.workers) as ex:
        futs = {ex.submit(runner.run_one, s, arm): (s["sample_id"], arm) for s, arm in jobs}
        for fut in as_completed(futs):
            sid, arm = futs[fut]
            try:
                rec = fut.result()
                done_records.append(rec)
                print(
                    f"[DONE {len(done_records)}/{len(jobs)}] {sid}/{arm} "
                    f"rc={rec['rc']} script={rec['has_script']} dt={rec['wall_s']}s "
                    f"cmds={rec['tokens']['cmd_count']}",
                    flush=True,
                )
            except Exception as exc:  # noqa: BLE001
                print(f"[ERR] {sid}/{arm}: {exc}", flush=True)

    summary = {
        "benchmark": "cadtestbench",
        "partition": args.partition,
        "model": args.model,
        "api_model": api_model,
        "total_jobs": len(jobs),
        "completed_jobs": len(done_records),
        "elapsed_s": round(time.monotonic() - runner.start_time, 1),
        "by_arm": {},
        "official_eval": {},
    }
    for arm in args.arms:
        arm_recs = [r for r in done_records if r["arm"] == arm]
        n = len(arm_recs)
        summary["by_arm"][arm] = {
            "n": n,
            "has_script": sum(1 for r in arm_recs if r["has_script"]),
            "avg_wall_s": round(sum(r["wall_s"] for r in arm_recs) / n, 1) if n else 0.0,
            "avg_in_tok": round(sum(r["tokens"]["input_tokens"] for r in arm_recs) / n, 1) if n else 0.0,
            "avg_out_tok": round(sum(r["tokens"]["output_tokens"] for r in arm_recs) / n, 1) if n else 0.0,
            "avg_cmds": round(sum(r["tokens"]["cmd_count"] for r in arm_recs) / n, 2) if n else 0.0,
        }

    if not args.skip_eval:
        sids = [s["sample_id"] for s in samples] if (args.limit or args.sample_ids) else None
        for arm in args.arms:
            print(f"[EVAL] Running official cadtestbench evaluate for {arm}...", flush=True)
            summary["official_eval"][arm] = runner.run_official_eval(arm, sample_ids=sids)

    (out_dir / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"[ALL DONE] Summary written to {out_dir / 'summary.json'}", flush=True)


if __name__ == "__main__":
    main()
