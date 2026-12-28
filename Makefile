# The one check verb (AGENTS.md §3) — the gate, identical in CI.
# Long deliberate runs (full self-play batteries) are separate acts.
# Python: the repo's venv supplies pytest/ruff/mypy on PATH, with both
# distributions installed editable (pip install -e ".[dev]" -e ./console).

.PHONY: check map markdown-lint

check:
	python -m pytest tests/ --doctest-modules src/pykrieg -p no:cacheprovider
	cd console && python -m pytest -p no:cacheprovider
	ruff check .
	python -m mypy src/ console/src/
	python scripts/check_packaging.py
	python scripts/projectmap.py --check
	python scripts/gen_api_docs.py --check
	python tools/markdown_lint.py
	python scripts/random_selfplay.py --games 2 --turns 30

map:
	python scripts/projectmap.py

markdown-lint:
	python tools/markdown_lint.py
