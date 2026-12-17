"""Benchmark registry and unified manifest builder."""

from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path
from typing import Any

from experiments.benchmarks.base import BenchmarkAdapter
from experiments.benchmarks.cadworld import CadWorldAdapter
from experiments.benchmarks.muse import MuseAdapter
from experiments.benchmarks.parametric_cad_bench import ParametricCadBenchV3Adapter
from experiments.paths import DATA, PUBLIC, ROOT, VENDOR

BENCHMARKS: dict[str, BenchmarkAdapter] = {
    "muse": MuseAdapter(),
    "parametric_cad_bench_v3": ParametricCadBenchV3Adapter(),
    "cadworld": CadWorldAdapter(),
}


def get_adapter(name: str) -> BenchmarkAdapter:
    if name not in BENCHMARKS:
        raise KeyError(f"Unknown benchmark {name!r}. Available: {', '.join(BENCHMARKS)}")
    return BENCHMARKS[name]


def _git_head(repo_dir: Path) -> str | None:
    if not (repo_dir / ".git").exists():
        return None
    res = subprocess.run(
        ["git", "-C", str(repo_dir), "rev-parse", "HEAD"],
        capture_output=True,
        text=True,
        check=False,
    )
    return res.stdout.strip() if res.returncode == 0 else None


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _canonical_json(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def sync_all(selected: list[str] | None = None) -> dict[str, Any]:
    """Index all configured benchmarks into data/public/tasks.json and data/release.json."""
    names = selected or list(BENCHMARKS.keys())
    all_tasks: list[dict[str, Any]] = []
    summary: dict[str, Any] = {}

    for name in names:
        adapter = get_adapter(name)
        bench_tasks = adapter.load_tasks()
        all_tasks.extend(bench_tasks)
        vendor_commits = {vp: _git_head(ROOT / vp) for vp in adapter.info.vendor_paths}
        summary[name] = {
            "display_name": adapter.info.display_name,
            "cad_backend": adapter.info.cad_backend,
            "modality": adapter.info.modality,
            "evaluator_kind": adapter.info.evaluator_kind,
            "homepage": adapter.info.homepage,
            "task_count": len(bench_tasks),
            "vendor_commits": vendor_commits,
        }

    PUBLIC.mkdir(parents=True, exist_ok=True)
    tasks_path = PUBLIC / "tasks.json"
    tasks_bytes = (_canonical_json(all_tasks) + "\n").encode("utf-8")
    tasks_path.write_bytes(tasks_bytes)

    release = {
        "schema_version": 2,
        "benchmarks": summary,
        "total_tasks": len(all_tasks),
        "files": {
            "public/tasks.json": _sha256_bytes(tasks_bytes),
        },
        "vendor_dirs": sorted(p.name for p in VENDOR.iterdir() if p.is_dir()) if VENDOR.is_dir() else [],
    }
    release_path = DATA / "release.json"
    release_path.write_text(json.dumps(release, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return release


def status_all() -> dict[str, dict[str, Any]]:
    return {name: adapter.status() for name, adapter in BENCHMARKS.items()}
