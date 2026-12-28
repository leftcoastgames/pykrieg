"""The packaging gate — builds both wheels and audits their file lists.
Proves the engine wheel carries no console and the console wheel carries the demo, not the engine.
Runs under make check and CI (scripts/check_packaging.py); exits 1 on the first breach.
"""

import re
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path
from typing import List

ROOT = Path(__file__).resolve().parent.parent
PROJECTS = {"pykrieg": ROOT, "pykrieg-console": ROOT / "console"}
STRAY_SUFFIXES = (".log", ".kfen")


def build_wheel(project_dir: Path, out_dir: Path) -> Path:
    """Build the wheel of one project into out_dir and return its path."""
    out_dir.mkdir(parents=True, exist_ok=True)
    result = subprocess.run(
        [sys.executable, "-m", "build", "--wheel", "--outdir", str(out_dir), str(project_dir)],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        print(result.stdout)
        print(result.stderr, file=sys.stderr)
        raise SystemExit(f"packaging: the build failed for {project_dir}")
    wheels = list(out_dir.glob("*.whl"))
    if len(wheels) != 1:
        raise SystemExit(f"packaging: expected one wheel in {out_dir}, found {wheels}")
    return wheels[0]


def common_problems(label: str, names: List[str], package: str) -> List[str]:
    """Breaches every wheel shares: stray files, a foreign top-level directory."""
    problems: List[str] = []
    for name in names:
        if name.endswith(STRAY_SUFFIXES):
            problems.append(f"{label} carries a stray file: {name}")
        if name.startswith("tests/"):
            problems.append(f"{label} ships tests: {name}")
    for top in sorted({name.split("/", 1)[0] for name in names}):
        if top != package and not top.endswith(".dist-info"):
            problems.append(f"{label} carries a foreign top-level entry: {top}/")
    return problems


def engine_problems(names: List[str]) -> List[str]:
    """The engine wheel's breaches: any console file, or py.typed gone missing."""
    label = "the engine wheel"
    problems = common_problems(label, names, "pykrieg")
    if any(name.startswith("pykrieg/console/") for name in names):
        problems.append(f"{label} carries pykrieg/console/ — the demo must not ship in the engine")
    if "pykrieg/py.typed" not in names:
        problems.append(f"{label} lost pykrieg/py.typed")
    return problems


def console_problems(names: List[str], metadata: str) -> List[str]:
    """The console wheel's breaches: no entry point, the engine vendored, no dependency."""
    label = "the console wheel"
    problems = common_problems(label, names, "pykrieg_console")
    if "pykrieg_console/__main__.py" not in names:
        problems.append(f"{label} lacks pykrieg_console/__main__.py — python -m would not run")
    if any(name.startswith("pykrieg/") for name in names):
        problems.append(f"{label} bundles pykrieg/ — the engine is a dependency, never vendored")
    if not re.search(r"^Requires-Dist: pykrieg[<>=!~]", metadata, re.MULTILINE):
        problems.append(f"{label} does not require pykrieg")
    if not re.search(r"^Requires-Dist: windows-curses[^;]*; sys_platform == .win32.",
                     metadata, re.MULTILINE):
        problems.append(f"{label} must depend on windows-curses on win32 only")
    return problems


def main() -> int:
    """Build both wheels, audit them, and report the outcome on stdout."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        engine = build_wheel(PROJECTS["pykrieg"], tmp_path / "engine")
        console = build_wheel(PROJECTS["pykrieg-console"], tmp_path / "console")
        with zipfile.ZipFile(engine) as archive:
            engine_names = archive.namelist()
        with zipfile.ZipFile(console) as archive:
            console_names = archive.namelist()
            metadata = next(
                archive.read(name).decode("utf-8")
                for name in console_names
                if name.endswith(".dist-info/METADATA")
            )
    problems = engine_problems(engine_names) + console_problems(console_names, metadata)
    if problems:
        print("packaging: FAILED —", file=sys.stderr)
        for problem in problems:
            print(f"  - {problem}", file=sys.stderr)
        return 1
    print(
        f"packaging: OK — engine wheel {len(engine_names)} files, no pykrieg.console; "
        f"console wheel {len(console_names)} files, no pykrieg/"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
