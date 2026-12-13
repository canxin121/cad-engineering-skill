"""Shared benchmark adapter interface and normalized task schema."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class BenchmarkInfo:
    """Static descriptor for a registered benchmark suite."""

    name: str
    display_name: str
    cad_backend: str  # "cadquery" | "freecad_script" | "freecad_gui"
    modality: str  # "text" | "text+image" | "gui+vision"
    evaluator_kind: str  # "muse_rubric" | "freecad_validator" | "cadworld_vm"
    vendor_paths: tuple[str, ...]
    data_path: str
    homepage: str
    notes: str = ""
    extra: dict[str, Any] = field(default_factory=dict)


class BenchmarkAdapter(ABC):
    """Base adapter implemented by each benchmark integration."""

    info: BenchmarkInfo

    @abstractmethod
    def load_tasks(self) -> list[dict[str, Any]]:
        """Load all public tasks for this benchmark in normalized task dict format."""

    @abstractmethod
    def grade(
        self,
        task: dict[str, Any],
        submission: Path | str,
        *,
        work_dir: Path | None = None,
        **kwargs: Any,
    ) -> dict[str, Any]:
        """Evaluate a candidate submission against this benchmark's official verifier."""

    def status(self) -> dict[str, Any]:
        """Return local readiness status (vendor repos and dataset presence)."""
        return {
            "benchmark": self.info.name,
            "display_name": self.info.display_name,
            "cad_backend": self.info.cad_backend,
            "evaluator_kind": self.info.evaluator_kind,
            "homepage": self.info.homepage,
        }
