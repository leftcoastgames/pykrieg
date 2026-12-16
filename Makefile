# The one check verb (AGENTS.md §3) — the gate, identical in CI.
# Long deliberate runs (full self-play batteries) are separate acts.
# Python: the repo's venv supplies pytest/ruff/mypy on PATH.

.PHONY: check map

check:
	python -m pytest tests/ --doctest-modules src/pykrieg -p no:cacheprovider
	ruff check .
	python -m mypy src/
	python scripts/projectmap.py --check
	python scripts/random_selfplay.py --games 2 --turns 30

map:
	python scripts/projectmap.py