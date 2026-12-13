"""Centralized repository path definitions."""

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = Path(os.environ.get("CADPROBE_DATA", ROOT / "data"))
BENCHMARKS_DATA = DATA / "benchmarks"
PUBLIC = DATA / "public"
RESULTS = Path(os.environ.get("CADPROBE_RESULTS", ROOT / "results"))
SKILLS = ROOT / "skills"
VENDOR = ROOT / "vendor"
