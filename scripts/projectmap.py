"""The project map generator — reads both packages and writes docs/PROJECT_MAP.md.
Parses the docstring convention with ast (3-line module docs, one-line summaries) into a map.
Strict: exits 1 and writes nothing on any violation; --check reports without writing.
"""

import argparse
import ast
import sys
from pathlib import Path
from typing import List, Optional, Tuple

MODULE_DOC_LINES = 3
MAX_LINE = 100

FunctionEntry = Tuple[str, str, str]  # (name, params, summary)
ClassEntry = Tuple[str, str, List[FunctionEntry]]  # (name, summary, methods)
ModuleEntry = Tuple[str, List[str], List[ClassEntry], List[FunctionEntry]]


class Violation:
    """One convention breach, rendered as `path:line — message`."""

    def __init__(self, path: Path, lineno: Optional[int], message: str) -> None:
        self.path = path
        self.lineno = lineno
        self.message = message

    def __str__(self) -> str:
        where = str(self.path)
        if self.lineno is not None:
            where += f":{self.lineno}"
        return f"{where} — {self.message}"


def list_modules(root: Path) -> List[Path]:
    """Every .py file under root, at any depth, sorted for stable output."""
    return sorted(root.rglob("*.py"))


def raw_docstring(node: ast.AST) -> Optional[str]:
    """The docstring's exact text, or None when the node has no docstring."""
    body = getattr(node, "body", None)
    if not body:
        return None
    first = body[0]
    if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant):
        value = first.value.value
        if isinstance(value, str):
            return value
    return None


def check_module_doc(
    path: Path, tree: ast.Module, src_lines: List[str]
) -> Tuple[Optional[List[str]], List[Violation]]:
    """Validate the module docstring; returns its three lines or the violations."""
    violations: List[Violation] = []
    raw = raw_docstring(tree)
    if raw is None:
        return None, [Violation(path, 1, "module docstring missing")]
    doc = tree.body[0]
    if raw.startswith("\n"):
        message = "module docstring must start on the opening quotes"
        return None, [Violation(path, doc.lineno, message)]
    lines = raw.rstrip("\n").split("\n")
    if len(lines) != MODULE_DOC_LINES:
        return None, [Violation(
            path, doc.lineno,
            f"module docstring has {len(lines)} lines, not exactly {MODULE_DOC_LINES}",
        )]
    for i, line in enumerate(lines):
        stripped = line.strip()
        physical = src_lines[doc.lineno + i - 1].rstrip("\n")
        if not stripped.endswith("."):
            violations.append(Violation(
                path, doc.lineno + i,
                f"module doc line {i + 1} must end with a period",
            ))
        if len(physical) > MAX_LINE:
            violations.append(Violation(
                path, doc.lineno + i,
                f"module doc line {i + 1} exceeds {MAX_LINE} columns",
            ))
    if violations:
        return None, violations
    return lines, []


def is_dunder(name: str) -> bool:
    """True for the double-underscore methods the convention does not document."""
    return name.startswith("__") and name.endswith("__")


def is_property(node: ast.FunctionDef) -> bool:
    """True when the definition is decorated with @property."""
    return any(isinstance(d, ast.Name) and d.id == "property" for d in node.decorator_list)


def signature_params(node: ast.FunctionDef) -> str:
    """The parameter names of a definition; self/cls dropped, *args/**kwargs kept."""
    args = node.args
    names = [a.arg for a in args.posonlyargs + args.args]
    if names and names[0] in ("self", "cls"):
        names = names[1:]
    parts = list(names)
    if args.vararg is not None:
        parts.append("*" + args.vararg.arg)
    if args.kwonlyargs:
        if args.vararg is None:
            parts.append("*")
        parts.extend(a.arg for a in args.kwonlyargs)
    if args.kwarg is not None:
        parts.append("**" + args.kwarg.arg)
    return ", ".join(parts)


def summary_of(node: ast.AST) -> str:
    """The summary line of a definition's docstring; empty when there is none."""
    raw = raw_docstring(node)
    if raw is None:
        return ""
    return raw.split("\n", 1)[0].strip()


def check_summary(
    path: Path, node: ast.AST, kind: str, name: str, src_lines: List[str]
) -> List[Violation]:
    """Validate one definition's one-line summary on the opening quotes."""
    raw = raw_docstring(node)
    if raw is None:
        return [Violation(path, node.lineno, f"{kind} {name} has no one-liner")]
    first = raw.split("\n", 1)[0].strip()
    if not first:
        return [Violation(
            path, node.lineno,
            f"{kind} {name} summary must sit on the opening quotes",
        )]
    if not first.endswith("."):
        return [Violation(path, node.lineno, f"{kind} {name} summary must end with a period")]
    physical = src_lines[node.body[0].lineno - 1].rstrip("\n")
    if len(physical) > MAX_LINE:
        return [Violation(
            path, node.body[0].lineno,
            f"{kind} {name} summary exceeds {MAX_LINE} columns",
        )]
    return []


def parse_module(path: Path) -> Tuple[List[Violation], Optional[ModuleEntry]]:
    """Parse one module into a map entry, collecting every docstring violation."""
    src = path.read_text()
    src_lines = src.splitlines()
    tree = ast.parse(src)
    violations: List[Violation] = []
    doc, module_violations = check_module_doc(path, tree, src_lines)
    violations.extend(module_violations)
    classes: List[ClassEntry] = []
    functions: List[FunctionEntry] = []
    for node in tree.body:
        if isinstance(node, ast.ClassDef):
            violations.extend(check_summary(path, node, "class", node.name, src_lines))
            methods: List[FunctionEntry] = []
            for child in node.body:
                if isinstance(child, ast.FunctionDef) and not is_dunder(child.name):
                    violations.extend(check_summary(path, child, "method", child.name, src_lines))
                    if is_property(child):
                        shown = f"{child.name}"
                    else:
                        shown = f"{child.name}({signature_params(child)})"
                    methods.append((shown, "", summary_of(child)))
            classes.append((node.name, summary_of(node), methods))
        elif isinstance(node, ast.FunctionDef) and not is_dunder(node.name):
            violations.extend(check_summary(path, node, "function", node.name, src_lines))
            functions.append((f"{node.name}({signature_params(node)})", "", summary_of(node)))
    entry: Optional[ModuleEntry] = None
    if doc is not None:
        entry = (str(path), doc, classes, functions)
    return violations, entry


def render_map(modules: List[ModuleEntry]) -> str:
    """Render the whole map as markdown from the parsed modules."""
    parts: List[str] = [
        "# Project Map — generated module map",
        "",
        "> GENERATED by `python scripts/projectmap.py` — do not hand-edit.",
        "> The comment conventions this map is built from live in CONTRIBUTING.md.",
        "",
    ]
    for path, doc, classes, functions in modules:
        parts.append(f"## {path}")
        parts.append("")
        parts.extend(doc)
        parts.append("")
        for name, summary, methods in classes:
            parts.append(f"- **class {name}** — {summary}")
            for shown, _, msummary in methods:
                parts.append(f"  - `{shown}` — {msummary}")
        for shown, _, fsummary in functions:
            parts.append(f"- `{shown}` — {fsummary}")
        parts.append("")
    return "\n".join(parts)


def main() -> int:
    """Run the checks, write the map, and report the outcome on stdout."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument(
        "--root",
        nargs="+",
        default=["src/pykrieg", "console/src/pykrieg_console"],
        help="package directories to scan (the engine, then the console demo)",
    )
    parser.add_argument("--map", default="docs/PROJECT_MAP.md", help="map file to write")
    parser.add_argument("--check", action="store_true", help="verify without writing")
    args = parser.parse_args()

    roots = [Path(root) for root in args.root]
    for root in roots:
        if not root.is_dir():
            print(f"projectmap: root {root} is not a directory", file=sys.stderr)
            return 2
    violations: List[Violation] = []
    modules: List[ModuleEntry] = []
    for root in roots:
        for path in list_modules(root):
            file_violations, entry = parse_module(path)
            violations.extend(file_violations)
            if entry is not None:
                modules.append(entry)
    if violations:
        print("projectmap: docstring convention violations — map NOT written:", file=sys.stderr)
        for violation in violations:
            print(f"  - {violation}", file=sys.stderr)
        return 1
    rendered = render_map(modules)
    map_path = Path(args.map)
    if args.check:
        if not map_path.is_file():
            print(f"projectmap: {map_path} missing — run python scripts/projectmap.py",
                  file=sys.stderr)
            return 1
        if map_path.read_text() != rendered:
            print(f"projectmap: {map_path} stale — run python scripts/projectmap.py",
                  file=sys.stderr)
            return 1
        print(f"projectmap: OK — {len(modules)} modules, map current")
        return 0
    map_path.parent.mkdir(parents=True, exist_ok=True)
    map_path.write_text(rendered)
    print(f"projectmap: wrote {map_path} — {len(modules)} modules")
    return 0


if __name__ == "__main__":
    sys.exit(main())
