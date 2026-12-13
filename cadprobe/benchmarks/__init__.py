"""Multi-benchmark registry (MUSE, Parametric CAD Bench v3, CADWorld)."""

from cadprobe.benchmarks.base import BenchmarkAdapter, BenchmarkInfo
from cadprobe.benchmarks.cadworld import CadWorldAdapter
from cadprobe.benchmarks.muse import MuseAdapter
from cadprobe.benchmarks.parametric_cad_bench import ParametricCadBenchV3Adapter
from cadprobe.benchmarks.registry import BENCHMARKS, get_adapter, status_all, sync_all

__all__ = [
    "BENCHMARKS",
    "BenchmarkAdapter",
    "BenchmarkInfo",
    "CadWorldAdapter",
    "MuseAdapter",
    "ParametricCadBenchV3Adapter",
    "get_adapter",
    "status_all",
    "sync_all",
]
