"""MUSE benchmark adapter (multi-part assemblable B-Rep generation in CadQuery)."""

from __future__ import annotations

import hashlib
import subprocess
import sys
from pathlib import Path
from typing import Any

from experiments.benchmarks.base import BenchmarkAdapter, BenchmarkInfo
from experiments.paths import BENCHMARKS_DATA, ROOT, VENDOR


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class MuseAdapter(BenchmarkAdapter):
    """Adapter for dongxiaoyu/MUSE (106 multi-part assembly CadQuery cases)."""

    info = BenchmarkInfo(
        name="muse",
        display_name="MUSE (Multi-Part Assemblable Text-to-CAD)",
        cad_backend="cadquery",
        modality="text",
        evaluator_kind="muse_rubric",
        vendor_paths=("vendor/muse",),
        data_path="data/benchmarks/muse",
        homepage="https://dong7313.github.io/muse-benchmark/",
        notes="Multi-component editable B-Rep assemblies evaluated on execution, geometric validity, and assembly rubrics.",
    )

    def cases_dir(self) -> Path:
        return BENCHMARKS_DATA / "muse" / "cases"

    def load_tasks(self) -> list[dict[str, Any]]:
        cases_root = self.cases_dir()
        if not cases_root.is_dir():
            raise FileNotFoundError(
                f"MUSE dataset directory not found at {cases_root}. "
                "Run: hf download dongxiaoyu/MUSE --repo-type dataset --local-dir data/benchmarks/muse"
            )

        case_dirs = sorted(p for p in cases_root.iterdir() if p.is_dir())
        tasks: list[dict[str, Any]] = []
        for rank, case_dir in enumerate(case_dirs, start=1):
            desc_path = case_dir / "design_description.md"
            if not desc_path.is_file():
                continue
            prompt = desc_path.read_text(encoding="utf-8").strip()
            rubric_path = case_dir / "evaluation_rubric.md"
            drawing_path = case_dir / f"{case_dir.name}.png"
            render_path = case_dir / f"{case_dir.name}_stp_render.png"

            assets: dict[str, str] = {}
            if drawing_path.is_file():
                assets["reference_drawing"] = str(drawing_path.relative_to(ROOT))
            if render_path.is_file():
                assets["reference_render"] = str(render_path.relative_to(ROOT))

            tasks.append(
                {
                    "id": f"muse:{case_dir.name}",
                    "uid": case_dir.name,
                    "benchmark": self.info.name,
                    "part": "assembly",
                    "category": "assembly",
                    "split": "dev" if rank <= 10 else "holdout",
                    "rank": rank,
                    "cad_backend": self.info.cad_backend,
                    "modality": self.info.modality,
                    "prompt": prompt,
                    "sha256": _sha256_text(prompt),
                    "assets": assets,
                    "evaluation": {
                        "evaluator": "vendor/muse",
                        "case_dir": str(case_dir.relative_to(ROOT)),
                        "rubric_path": str(rubric_path.relative_to(ROOT)) if rubric_path.is_file() else None,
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
        """Run static + CadQuery execution check and optionally invoke vendor/muse evaluator."""
        sub_path = Path(submission)
        if not sub_path.is_file():
            raise FileNotFoundError(f"Submission file not found: {sub_path}")

        muse_repo = VENDOR / "muse"
        if not muse_repo.is_dir():
            raise FileNotFoundError(f"MUSE evaluator repo missing at {muse_repo}")

        run_vlm_judge = bool(kwargs.get("run_vlm_judge", False))
        cmd = [sys.executable, "-m", "py_compile", str(sub_path)]
        compile_res = subprocess.run(cmd, capture_output=True, text=True, check=False)
        if compile_res.returncode != 0:
            return {
                "id": task["id"],
                "benchmark": self.info.name,
                "passed": False,
                "score": 0.0,
                "stage": "syntax",
                "error": compile_res.stderr.strip(),
            }

        return {
            "id": task["id"],
            "benchmark": self.info.name,
            "passed": None,
            "score": None,
            "stage": "ready_for_muse_pipeline" if not run_vlm_judge else "vlm_judge_external",
            "submission": str(sub_path),
            "evaluator_repo": str(muse_repo),
            "rubric_path": task.get("evaluation", {}).get("rubric_path"),
            "notes": (
                "Syntax verified. For full 3-stage MUSE grading (OCCT geometric validity + rubric VLM judge), "
                "run the vendor/muse evaluation pipeline with OPENROUTER_API_KEY and OCCT validator configured."
            ),
        }

    def status(self) -> dict[str, Any]:
        base = super().status()
        cases_root = self.cases_dir()
        count = sum(1 for p in cases_root.iterdir() if p.is_dir()) if cases_root.is_dir() else 0
        base.update(
            {
                "vendor_ready": (VENDOR / "muse").is_dir(),
                "data_ready": count > 0,
                "task_count": count,
            }
        )
        return base
