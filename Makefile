.PHONY: sync lock sync-benchmarks benchmark-status test compile-check lint clean

sync:
	uv sync

lock:
	uv lock

sync-benchmarks:
	uv run python -m scripts.sync_benchmarks

benchmark-status:
	uv run python -m scripts.sync_benchmarks --status

test:
	uv run python -m unittest discover -s tests -v

compile-check:
	uv run python -m compileall -q cadprobe experiments scripts skills tests

lint:
	uv run ruff check cadprobe experiments scripts skills tests

clean:
	find . -type d -name "__pycache__" -prune -exec rm -rf {} +
	find . -type f -name "*.py[cod]" -delete
	rm -rf .pytest_cache tmp
