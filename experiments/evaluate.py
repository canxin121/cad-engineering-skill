"""Benchmark manifest verification and cohort evaluation entry point."""

from __future__ import annotations

import argparse
import json
from typing import Any

from experiments.benchmarks import BENCHMARKS, status_all
from experiments.paths import DATA, RESULTS
from experiments.score import grade
from experiments.tasks import folder, read, save, sha, tasks


def verify_release() -> dict[str, Any]:
    """Verify data/public/tasks.json integrity against data/release.json."""
    release = read(DATA / "release.json")
    tasks_path = DATA / "public" / "tasks.json"
    expected = release["files"]["public/tasks.json"]
    actual = sha(tasks_path.read_bytes())
    if actual != expected:
        raise AssertionError(f"tasks.json sha256 mismatch: expected {expected}, got {actual}")
    return release


def evaluate(
    model: str,
    benchmark: str = "muse",
    *,
    phase: str = "all",
    arms: list[str] | None = None,
    ext: str = "py",
) -> dict[str, Any]:
    """Evaluate all available submissions for a model on the selected benchmark."""
    verify_release()
    selected = tasks(phase=phase, benchmark=benchmark)
    branch_list = arms or ["draft", "react", "log", "final"]
    cache = RESULTS / "grade_cache"
    rows: dict[str, Any] = {}

    for task in selected:
        task_dir = folder(model, task)
        row: dict[str, Any] = {}
        for arm in branch_list:
            candidate = task_dir / f"{arm}.{ext}"
            if candidate.exists():
                row[arm] = grade(task, candidate, cache=cache)
            else:
                row[arm] = {"status": "missing"}
        rows[task["id"]] = row

    out_path = RESULTS / "scores" / f"{benchmark}_{model}.json"
    payload = {"model": model, "benchmark": benchmark, "phase": phase, "count": len(rows), "rows": rows}
    save(out_path, payload)
    return payload


def read_results(model: str, benchmark: str = "muse") -> dict[str, Any]:
    """Read saved score rows for a model on the given benchmark."""
    path = RESULTS / "scores" / f"{benchmark}_{model}.json"
    if not path.is_file():
        path = RESULTS / "scores" / f"{model}.json"
    return read(path)["rows"]


def main() -> None:
    parser = argparse.ArgumentParser(description="Verify release manifest and evaluate a model on a benchmark.")
    parser.add_argument("model", nargs="?", default="luna")
    parser.add_argument("--benchmark", choices=sorted(BENCHMARKS.keys()), default="muse")
    parser.add_argument("--phase", default="all")
    parser.add_argument("--ext", default="py")
    parser.add_argument("--status", action="store_true", help="Print readiness status of all benchmarks.")
    args = parser.parse_args()

    if args.status:
        print(json.dumps(status_all(), ensure_ascii=False, indent=2))
        return

    res = evaluate(args.model, args.benchmark, phase=args.phase, ext=args.ext)
    print(f"Evaluated {res['model']} on {res['benchmark']} ({res['count']} tasks)")


if __name__ == "__main__":
    main()
