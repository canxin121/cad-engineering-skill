"""Multi-benchmark registry (MUSE, Parametric CAD Bench v3, CADWorld)."""

from experiments.benchmarks.base import BenchmarkAdapter, BenchmarkInfo
from experiments.benchmarks.cadworld import CadWorldAdapter
from experiments.benchmarks.muse import MuseAdapter
from experiments.benchmarks.parametric_cad_bench import ParametricCadBenchV3Adapter
from experiments.benchmarks.registry import BENCHMARKS, get_adapter, status_all, sync_all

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
