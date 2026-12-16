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

### Supported Python Versions

Pykrieg supports exactly the Python versions that still receive security
fixes, per the table on <https://devguide.python.org/versions/> — currently
3.11 through 3.15.

Each October a new Python is released and the oldest one goes end-of-life, so
update these places together:

1. `pyproject.toml`: `requires-python`, the `Programming Language` classifiers
   and the mypy/ruff/black target versions
2. `mypy.ini`: `python_version`
3. The `python-version` matrices in `.github/workflows/` (`gates.yml`,
   `test.yml`, `release.yml`)

Every listed version must run in CI; every version not listed must not be
claimed in `requires-python`.

### Making Changes

1. Create a new branch for your feature or bugfix
2. Make your changes following the coding standards below
3. Write tests for your changes
4. Ensure all tests pass: `pytest`
5. Run linting and the docstring gate: `ruff check .`, `mypy src/`, `python scripts/projectmap.py --check`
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

### Comment Conventions

Docstrings follow one house convention, enforced by `python scripts/projectmap.py --check`
(the gate runs it in CI too). The same script generates `memory-bank/projectMap.md`, the
module map agents and reviewers read first — it is tracked in git and must be regenerated
(`python scripts/projectmap.py`) whenever docstrings change.

- **Module docstring: exactly three lines**, each a full sentence on its own line, the first
  on the opening quotes:
  1. What the module is — usually "The X — ...", naming the thing and its role.
  2. What it does — the behaviour, the mechanics, the key operations.
  3. Who uses it, and what it deliberately does not do.
- **Every function, method and class** (dunders excepted) carries a **one-line summary**
  sitting on the opening quotes of its docstring: one sentence, ending with a period.
  Details (Args, Returns, Raises, doctest examples) may follow after a blank line.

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

The 0.4.0 release is planned as three phases, developed on the `0.4.0`
branch while `main` keeps the last released version — see
[ROADMAP.md](ROADMAP.md) for the full plan and the current status:

1. **Rules overhaul** — done; every rule pinned by `tests/test_conformance.py`
2. **Separate the console demo from the engine**
3. **Engine API to python-chess level**

When contributing, check which phase your change belongs to and keep the
CHANGELOG's Unreleased section up to date.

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
