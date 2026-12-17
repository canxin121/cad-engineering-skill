"""Build data/public/tasks.json and data/release.json from configured benchmarks."""

from __future__ import annotations

import argparse
import json

from experiments.benchmarks import BENCHMARKS, status_all, sync_all


def main() -> None:
    parser = argparse.ArgumentParser(description="Index and inspect registered CAD benchmarks.")
    parser.add_argument(
        "--benchmarks",
        nargs="+",
        choices=sorted(BENCHMARKS.keys()),
        default=None,
        help="Subset of benchmarks to index (default: all).",
    )
    parser.add_argument("--status", action="store_true", help="Only print local readiness status.")
    args = parser.parse_args()

    if args.status:
        print(json.dumps(status_all(), ensure_ascii=False, indent=2))
        return

    release = sync_all(args.benchmarks)
    print(json.dumps(release, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
