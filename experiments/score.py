"""Unified multi-benchmark evaluation dispatcher (MUSE, Parametric CAD Bench v3, CADWorld)."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from experiments.benchmarks import BENCHMARKS, get_adapter
from experiments.paths import RESULTS
from experiments.tasks import folder, save, sha, tasks

SCORER = "multi-benchmark-v2"


def grade(
    task: dict[str, Any],
    submission: Path | str,
    *,
    cache: Path | None = None,
    **kwargs: Any,
) -> dict[str, Any]:
    """Grade a single task submission through its registered benchmark adapter."""
    adapter = get_adapter(task["benchmark"])
    result = adapter.grade(task, submission, **kwargs)
    if cache is not None:
        sub_path = Path(submission)
        digest = sha(sub_path.read_bytes()) if sub_path.is_file() else sha(str(sub_path))
        save(cache / task["benchmark"] / task["uid"] / f"{digest}.json", result)
    return result


def run(args: argparse.Namespace) -> None:
    selected = tasks(
        phase=args.phase,
        start=args.first,
        end=args.last,
        benchmark=args.benchmark,
        category=args.category,
    )
    cache = RESULTS / "grade_cache"
    summary: list[dict[str, Any]] = []

    for task in selected:
        task_dir = folder(args.model, task)
        row: dict[str, Any] = {"id": task["id"], "benchmark": task["benchmark"], "branches": {}}
        for branch in args.branches:
            candidate = task_dir / f"{branch}.{args.ext}"
            if not candidate.exists():
                row["branches"][branch] = {"status": "missing", "path": str(candidate)}
                continue
            row["branches"][branch] = grade(task, candidate, cache=cache)
        summary.append(row)

    print(json.dumps({"count": len(summary), "results": summary}, ensure_ascii=False, indent=2))


def main() -> None:
    parser = argparse.ArgumentParser(description="Score model runs on registered CAD benchmarks.")
    parser.add_argument("--benchmark", choices=sorted(BENCHMARKS.keys()), default="muse")
    parser.add_argument("--category", default="all")
    parser.add_argument("--phase", default="all")
    parser.add_argument("--first", type=int, default=1)
    parser.add_argument("--last", type=int, default=10)
    parser.add_argument("--model", default="luna")
    parser.add_argument("--branches", nargs="+", default=["draft", "final"])
    parser.add_argument("--ext", default="py", help="Submission file extension (py for MUSE, FCStd for FreeCAD).")
    run(parser.parse_args())


if __name__ == "__main__":
    main()
