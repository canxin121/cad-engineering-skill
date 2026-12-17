"""Unit tests for the three-benchmark integration (MUSE, Parametric CAD Bench v3, CADWorld)."""

from unittest import TestCase

from experiments.benchmarks import BENCHMARKS, status_all
from experiments.evaluate import verify_release
from experiments.paths import VENDOR
from experiments.tasks import tasks


class BenchmarkIntegrationTest(TestCase):
    def test_release_manifest_valid(self):
        release = verify_release()
        self.assertEqual(release["schema_version"], 2)
        self.assertEqual(release["total_tasks"], 406)
        self.assertEqual(
            set(release["benchmarks"].keys()),
            {"muse", "parametric_cad_bench_v3", "cadworld"},
        )

    def test_status_all_ready(self):
        if not VENDOR.exists():
            self.skipTest("vendor/ not synced locally; run `make sync-benchmarks` first.")
        st = status_all()
        self.assertTrue(st["muse"]["vendor_ready"] and st["muse"]["data_ready"])
        self.assertTrue(st["parametric_cad_bench_v3"]["vendor_ready"] and st["parametric_cad_bench_v3"]["data_ready"])
        self.assertTrue(st["cadworld"]["vendor_ready"] and st["cadworld"]["data_ready"])

    def test_multi_benchmark_index_and_category_filtering(self):
        all_tasks = tasks()
        self.assertEqual(len(all_tasks), 406)
        for name, expected_count in (
            ("muse", 106),
            ("parametric_cad_bench_v3", 100),
            ("cadworld", 200),
        ):
            self.assertIn(name, BENCHMARKS)
            subset = tasks(benchmark=name)
            self.assertEqual(len(subset), expected_count)
            self.assertTrue(all(t["benchmark"] == name for t in subset))

        cw_assemble = tasks(benchmark="cadworld", category="assemble")
        self.assertGreater(len(cw_assemble), 0)
        self.assertTrue(all(t["category"] == "assemble" for t in cw_assemble))
        muse_tasks = tasks(benchmark="muse")
        self.assertTrue(all(t["cad_backend"] == "cadquery" for t in muse_tasks))
