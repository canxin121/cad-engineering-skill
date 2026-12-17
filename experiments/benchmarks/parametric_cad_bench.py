"""Parametric CAD Bench v3 adapter (FreeCAD text create, create+edit, and engineering drawings)."""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

from experiments.benchmarks.base import BenchmarkAdapter, BenchmarkInfo
from experiments.paths import ROOT, VENDOR


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class ParametricCadBenchV3Adapter(BenchmarkAdapter):
    """Adapter for gNucleus Parametric CAD Bench v3 (100 frozen FreeCAD tasks)."""

    info = BenchmarkInfo(
        name="parametric_cad_bench_v3",
        display_name="Parametric CAD Bench v3",
        cad_backend="freecad_script",
        modality="text+image",
        evaluator_kind="freecad_validator",
        vendor_paths=("vendor/cad-bench-submission", "vendor/freecad-validator"),
        data_path="data/benchmarks/parametric_cad_bench_v3",
        homepage="https://www.gnucleus.ai/cad-bench",
        notes="100 frozen FreeCAD 1.1.0 tasks (30 create, 30 create+edit, 40 engineering drawings) scored by freecad-validator.",
    )

    def manifest_path(self) -> Path:
        return VENDOR / "cad-bench-submission" / "benchmarks" / "v3.json"

    def load_tasks(self) -> list[dict[str, Any]]:
        manifest_file = self.manifest_path()
        if not manifest_file.is_file():
            raise FileNotFoundError(
                f"Parametric CAD Bench v3 manifest not found at {manifest_file}. "
                "Ensure vendor/cad-bench-submission is cloned."
            )
        manifest = json.loads(manifest_file.read_text(encoding="utf-8"))
        task_digests: dict[str, str] = manifest.get("task_digests", {})
        dataset_ref = f"{manifest['dataset']}@{manifest['dataset_content_hash']}"

        tasks: list[dict[str, Any]] = []
        for rank, (task_ref, digest) in enumerate(sorted(task_digests.items()), start=1):
            uid = task_ref.split("/", 1)[-1]
            prompt = (
                f"Parametric CAD Bench v3 task `{task_ref}` (digest `{digest}`). "
                f"Fetch full prompt, reference drawings, and FreeCAD 1.1.0 sandbox via Harbor dataset `{dataset_ref}`."
            )
            tasks.append(
                {
                    "id": f"pcb3:{uid}",
                    "uid": uid,
                    "benchmark": self.info.name,
                    "part": "freecad_v3",
                    "category": "parametric_freecad",
                    "split": "dev" if rank <= 10 else "holdout",
                    "rank": rank,
                    "cad_backend": self.info.cad_backend,
                    "modality": self.info.modality,
                    "prompt": prompt,
                    "sha256": _sha256_text(prompt),
                    "assets": {},
                    "evaluation": {
                        "evaluator": "vendor/freecad-validator",
                        "dataset": manifest["dataset"],
                        "tag": manifest["tag"],
                        "dataset_content_hash": manifest["dataset_content_hash"],
                        "freecad_version": manifest.get("freecad_version", "1.1.0"),
                        "harbor_task_ref": task_ref,
                        "task_digest": digest,
                        "manifest_path": str(manifest_file.relative_to(ROOT)),
                    },
                }
            )
        return tasks

    def grade(
        self,
        task: dict[str, Any],
        submission: Path | str,
        *,
        work_dir: Path | None = None,
        **kwargs: Any,
    ) -> dict[str, Any]:
        """Run Harbor / freecad-validator check when available, otherwise report exact execution command."""
        sub_path = Path(submission)
        if not sub_path.exists():
            raise FileNotFoundError(f"Submission path not found: {sub_path}")

        validator_repo = VENDOR / "freecad-validator"
        eval_meta = task.get("evaluation", {})
        dataset_ref = f"{eval_meta.get('dataset', 'gnucleus-ai/cad-bench')}@{eval_meta.get('dataset_content_hash', 'v3')}"
        harbor_bin = shutil.which("harbor")

        if harbor_bin and kwargs.get("execute_harbor", False):
            cmd = [
                harbor_bin,
                "run",
                "-d",
                dataset_ref,
                "--task",
                eval_meta["harbor_task_ref"],
            ]
            res = subprocess.run(cmd, cwd=work_dir or ROOT, capture_output=True, text=True, check=False)
            return {
                "id": task["id"],
                "benchmark": self.info.name,
                "passed": res.returncode == 0,
                "returncode": res.returncode,
                "stdout": res.stdout[-2000:],
                "stderr": res.stderr[-2000:],
            }

        return {
            "id": task["id"],
            "benchmark": self.info.name,
            "passed": None,
            "score": None,
            "stage": "ready_for_freecad_validator",
            "submission": str(sub_path),
            "validator_repo": str(validator_repo),
            "harbor_available": bool(harbor_bin),
            "harbor_command": f"harbor run -d {dataset_ref} -a <agent> -m <model>",
        }

    def status(self) -> dict[str, Any]:
        base = super().status()
        manifest_file = self.manifest_path()
        task_count = 0
        if manifest_file.is_file():
            manifest = json.loads(manifest_file.read_text(encoding="utf-8"))
            task_count = len(manifest.get("task_digests", {}))
        base.update(
            {
                "vendor_ready": (VENDOR / "cad-bench-submission").is_dir() and (VENDOR / "freecad-validator").is_dir(),
                "data_ready": task_count > 0,
                "task_count": task_count,
                "harbor_installed": shutil.which("harbor") is not None,
            }
        )
        return base
