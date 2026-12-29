# instructions.md — Agent Rules for pykrieg

class: shipped library

gates: tests on, map on, comments on, a11y on, credits on

The a11y ruling (2026-12-28): the docs site is the engine's surface, so
the markdown a11y rules (`tools/markdown_lint.py`) are the auditor while
the engine has no UI surface; axe joins if a player surface ever lands.

The universal law lives in `AGENTS.md` (the shared standards file this repo
symlinks): boot order, comment law, the gate, the deploy ritual, secret law,
memory duty, working agreements. This file adds pykrieg's specifics.

## Canon

- `docs/rules.md` — Debord's Le Jeu de la Guerre, the game this engine
  implements. The rules are LAW; rule options (§9) are the only extension
  surface.
- `docs/kfen-specification.md` / `docs/protocol-specification.md` — the
  save and protocol formats; byte-compatibility is law.
- `docs/ROADMAP.md` — the roadmap; `CONTRIBUTING.md` — the contributor
  stub linking the fleet guide.
- `docs/PROJECT_MAP.md` — the generated map (`scripts/projectmap.py
  --check` audits it in CI; regenerate with the same script).

## The check verb

```sh
make check
```

One verb, one gate (AGENTS.md §3): the engine suite with doctests, the
console demo's suite, ruff, mypy, the wheel audit (`scripts/check_packaging.py`
— no console in the engine wheel, no engine vendored in the console wheel),
the PROJECT_MAP audit, the API-docs audit (`scripts/gen_api_docs.py --check`
— docs/api.rst is generated from the curated `__all__`) and the short
self-play smoke — the `check` target in the `Makefile` runs them in that
order. CI (`.github/workflows/ci.yml`) runs the same gate on 3.11–3.15, plus
a demo job that installs both distributions and runs `python -m
pykrieg_console`.
The markdown a11y rules audit the docs in the same gate
(`tools/markdown_lint.py`: alt text, heading order, links).

## Repo-specific laws

- The engine is pure: deterministic, seedable, no I/O in the core —
  frontends own the I/O.
- Two distributions, one repo: `pykrieg` (the engine, under `src/`, zero
  runtime dependencies) and `pykrieg-console` (the terminal demo, under
  `console/`, depends on the engine). Nothing with a user interface ships in
  the engine wheel; the demo never writes inside its install tree.
- Releases: tag `v*` → `release.yml` gates, builds both distributions,
  attaches them to a GitHub Release, and publishes both to PyPI via trusted
  publishing (`pykrieg` is configured on the PyPI project; `pykrieg-console`
  publishes through its pending publisher — the first publish creates it).
- Branches: `main` is the integration default; all work rides feature
  branches and lands through PRs; release tags are cut on `main` by
  `standards/tools/release.sh` (the `0.4.0` series closed 2026-12-28).


## The repo specifics (from the old root CONTRIBUTING, the authorship bounds)

# Contributing to Pykrieg

Thank you for your interest in contributing to Pykrieg! This document provides guidelines and instructions for contributing to the project.

## Code of Conduct

By participating in this project, you agree to maintain a respectful and inclusive environment. Be constructive, welcoming, and respectful in all interactions.

## Getting Started

### Development Setup

1. Fork the repository on GitHub
2. Clone your fork locally:
   ```bash
   git clone https://github.com/your-username/pykrieg.git
   cd pykrieg
   ```

3. Create a virtual environment:
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

4. Install the package in development mode:
   ```bash
   pip install -e ".[dev]"
   ```

5. Install pre-commit hooks (optional but recommended):
   ```bash
   pre-commit install
   ```

## Development Workflow

### Branch Strategy

- `main`: Stable production code
- Create feature branches from `main`: `feature/your-feature-name`
- Use descriptive branch names

### Making Changes

1. Create a new branch for your feature or bugfix
2. Make your changes following the coding standards below
3. Write tests for your changes
4. Ensure all tests pass: `pytest`
5. Run linting: `ruff check .` and `mypy src/`
6. Format code: `black .` and `isort .`
7. Commit your changes with a clear message
8. Push to your fork
9. Submit a pull request

### Commit Messages

Follow conventional commits format:
- `feat: add new unit type system`
- `fix: resolve combat calculation bug`
- `docs: update API documentation`
- `test: add integration tests for movement`
- `refactor: simplify board representation`

## Coding Standards

### Python Code Style

- Follow PEP 8 guidelines
- Use Black for formatting (line length: 100)
- Use isort for import sorting
- Use type hints for all function signatures
- Include docstrings for all public functions and classes
- Use descriptive variable names

### Testing

- Maintain minimum 85% code coverage (90%+ for core game logic)
- Write unit tests for individual components
- Write integration tests for component interactions
- Use pytest markers to categorize tests:
  - `@pytest.mark.unit`: Unit tests
  - `@pytest.mark.integration`: Integration tests
  - `@pytest.mark.slow`: Slow tests

### Documentation

- Update README.md if user-facing changes
- Add/update docstrings for modified code
- Include examples in docstrings
- Update inline comments for complex logic

## Pull Request Process

### Before Submitting

- Ensure your code passes all tests
- Update documentation as needed
- Add tests for new functionality
- Run pre-commit hooks locally

### Pull Request Template

When submitting a PR, include:

1. **Description**: What changes were made and why
2. **Type of change**: Bug fix, new feature, breaking change, documentation
3. **Testing**: How the changes were tested
4. **Screenshots**: If UI changes, include screenshots
5. **Related Issues**: Reference any related issues

### Review Process

- Maintainers will review your PR
- Address feedback from reviewers
- Once approved, your PR will be merged
- Thank you for your contribution!

## Development Phases

This project follows a phased approach (see `docs/prompt`). When contributing, consider which phase your changes align with:

- **Phase 1**: Foundation and Core Infrastructure
- **Phase 2**: Core Game Mechanics
- **Phase 3**: Advanced Mechanics
- **Phase 4**: Integration and Polish
- **Phase 5**: Community and Ecosystem

## Reporting Issues

When reporting bugs or requesting features:

1. Search existing issues first
2. Use appropriate issue templates
3. Provide clear, reproducible bug reports
4. Include environment information (Python version, OS)
5. Add relevant code examples or screenshots

## Questions and Support

- Open a GitHub issue for bugs or feature requests
- Use GitHub Discussions for questions
- Check existing documentation before asking

## Recognition

Contributors will be acknowledged in:
- README.md contributors section
- Release notes
- Project documentation

Thank you for helping make Pykrieg better!
