"""Public task index and JSON/file I/O utilities for multi-benchmark evaluation."""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
from pathlib import Path
from typing import Any

from experiments.paths import PUBLIC, RESULTS


def canonical(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def sha(payload: bytes | str) -> str:
    raw = payload if isinstance(payload, bytes) else payload.encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def read(path: Path | str) -> Any:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def put(path: Path | str, text: str) -> None:
    target = Path(path)
    target.parent.mkdir(exist_ok=True, parents=True)
    with tempfile.NamedTemporaryFile("w", dir=target.parent, delete=False, encoding="utf-8") as handle:
        handle.write(text)
    os.replace(handle.name, target)


def save(path: Path | str, data: Any) -> None:
    put(path, canonical(data) + "\n")


def tasks(
    phase: str | None = None,
    start: int | None = None,
    end: int | None = None,
    benchmark: str | None = None,
    category: str | None = None,
) -> list[dict[str, Any]]:
    rows = read(PUBLIC / "tasks.json")
    return [
        t
        for t in rows
        if (phase in (None, "all") or t["split"] == phase)
        and (not benchmark or benchmark == "all" or t.get("benchmark") == benchmark)
        and (not category or category == "all" or t.get("category") == category)
        and (not start or t["rank"] >= start)
        and (not end or t["rank"] <= end)
    ]


def folder(model: str, task: dict[str, Any]) -> Path:
    return RESULTS / "runs" / model / task["split"] / task["id"]
