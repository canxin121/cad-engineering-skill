"""CADWorld benchmark adapter (200 long-horizon FreeCAD GUI tasks across 11 workflows)."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from experiments.benchmarks.base import BenchmarkAdapter, BenchmarkInfo
from experiments.paths import ROOT, VENDOR


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class CadWorldAdapter(BenchmarkAdapter):
    """Adapter for Zdong104/CADWORLD (200 FreeCAD tasks spanning assembly, CAM, FEM, etc.)."""

    info = BenchmarkInfo(
        name="cadworld",
        display_name="CADWorld (Long-Horizon FreeCAD Workflows)",
        cad_backend="freecad_gui",
        modality="gui+vision",
        evaluator_kind="cadworld_vm",
        vendor_paths=("vendor/cadworld",),
        data_path="vendor/cadworld/evaluation_examples",
        homepage="https://cad-world.github.io/",
        notes="200 stateful FreeCAD tasks across 11 workflow categories (assemble, cam, fem, part, sketch, techdraw, etc.).",
    )

    def examples_root(self) -> Path:
        return VENDOR / "cadworld" / "evaluation_examples"

    def load_tasks(self) -> list[dict[str, Any]]:
        ex_root = self.examples_root()
        meta_path = ex_root / "test_all.json"
        if not meta_path.is_file():
            raise FileNotFoundError(
                f"CADWorld task index not found at {meta_path}. Ensure vendor/cadworld is cloned."
            )

        index: dict[str, list[str]] = json.loads(meta_path.read_text(encoding="utf-8"))
        tasks: list[dict[str, Any]] = []
        rank = 0
        for category in sorted(index.keys()):
            for task_id in index[category]:
                task_file = ex_root / "examples" / category / f"{task_id}.json"
                if not task_file.is_file():
                    continue
                rank += 1
                raw = json.loads(task_file.read_text(encoding="utf-8"))
                instruction = str(raw.get("instruction", "")).strip()
                assets: dict[str, Any] = {}
                if raw.get("instruction_images"):
                    assets["instruction_images"] = [
                        str((VENDOR / "cadworld" / p).relative_to(ROOT)) for p in raw["instruction_images"]
                    ]
                if raw.get("precondition_path"):
                    assets["precondition_path"] = str(
                        (VENDOR / "cadworld" / raw["precondition_path"]).relative_to(ROOT)
                    )

                tasks.append(
                    {
                        "id": f"cadworld:{task_id}",
                        "uid": task_id,
                        "benchmark": self.info.name,
                        "part": category,
                        "category": category,
                        "split": "dev" if rank <= 20 else "holdout",
                        "rank": rank,
                        "cad_backend": self.info.cad_backend,
                        "modality": self.info.modality,
                        "prompt": instruction,
                        "sha256": _sha256_text(instruction),
                        "assets": assets,
                        "evaluation": {
                            "evaluator": "vendor/cadworld",
                            "task_json": str(task_file.relative_to(ROOT)),
                            "requires_precondition": bool(raw.get("requires_precondition", False)),
                            "reference_solution_path": (
                                str((VENDOR / "cadworld" / raw["reference_solution_path"]).relative_to(ROOT))
                                if raw.get("reference_solution_path")
                                else None
                            ),
                            "has_assembly_plan": "assembly_evaluation_plan" in raw,
                            "coverage": raw.get("coverage", []),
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
        """Validate a FreeCAD .FCStd submission path and return CADWorld evaluation descriptor."""
        sub_path = Path(submission)
        if not sub_path.is_file():
            raise FileNotFoundError(f"Submission artifact not found: {sub_path}")

        cw_repo = VENDOR / "cadworld"
        vm_image = cw_repo / "vm_data" / "FreeCAD-Ubuntu.qcow2"
        return {
            "id": task["id"],
            "benchmark": self.info.name,
            "passed": None,
            "score": None,
            "stage": "ready_for_cadworld_evaluator",
            "submission": str(sub_path),
            "evaluator_repo": str(cw_repo),
            "vm_image_ready": vm_image.is_file(),
            "download_vm_command": "cd vendor/cadworld && uv run python scripts/python/download_vm_image.py",
        }

    def status(self) -> dict[str, Any]:
        base = super().status()
        meta_path = self.examples_root() / "test_all.json"
        count = 0
        categories: dict[str, int] = {}
        if meta_path.is_file():
            index: dict[str, list[str]] = json.loads(meta_path.read_text(encoding="utf-8"))
            categories = {k: len(v) for k, v in sorted(index.items())}
            count = sum(categories.values())
        vm_image = VENDOR / "cadworld" / "vm_data" / "FreeCAD-Ubuntu.qcow2"
        base.update(
            {
                "vendor_ready": (VENDOR / "cadworld").is_dir(),
                "data_ready": count > 0,
                "task_count": count,
                "categories": categories,
                "vm_image_ready": vm_image.is_file(),
            }
        )
        return base
