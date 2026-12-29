"""The API docs generator — docs/api.rst from the curated pykrieg.__all__, module by module.
Regenerate by running it; audit with --check, which the gate runs.
Sphinx's autodoc renders what this emits; hand edits to api.rst are overwritten.
"""

import argparse
import importlib
import inspect
import sys
from typing import Dict, List, Tuple

API_MODULES = [
    ('pykrieg.squares', 'Squares — the canonical board addresses'),
    ('pykrieg.pieces', 'Units'),
    ('pykrieg.board', 'The board'),
    ('pykrieg.moves', 'Moves and legal-move generation'),
    ('pykrieg.ruleset', 'Rule options'),
    ('pykrieg.layout', 'The classic board'),
    ('pykrieg.validation', 'The turn law and its refusals'),
    ('pykrieg.victory', "The game's end"),
    ('pykrieg.zobrist', 'The position hash'),
    ('pykrieg.game', 'The game record'),
    ('pykrieg.kfen', 'The KFEN document'),
    ('pykrieg.fen', 'The FEN string'),
    ('pykrieg.turn', 'The turn state'),
    ('pykrieg.combat', 'Combat'),
    ('pykrieg.movement', 'Movement'),
    ('pykrieg.protocol', 'The engine protocol'),
    ('pykrieg.constants', 'Shared constants'),
    ('pykrieg.types', 'Type aliases'),
]

HEADER = """API Reference
=============

Generated from the curated :data:`pykrieg.__all__` by ``scripts/gen_api_docs.py`` —
do not edit by hand; run the script instead.
"""


def _api_modules() -> List[Tuple[str, str]]:
    """Return the documented modules as (module name, section title) pairs."""
    return list(API_MODULES)


def _collect(modules: List[Tuple[str, str]]) -> Tuple[Dict[str, List[str]], List[str]]:
    """Group the curated names by their documenting module; return strays too.

    A name documents under the module whose path matches the name's own
    ``__module__``; names without a pykrieg ``__module__`` (constants, type
    aliases) document under the first API module that defines them.
    """
    import types as types_module

    import pykrieg

    claimed: Dict[str, List[str]] = {'pykrieg': [
        name for name in pykrieg.__all__
        if isinstance(getattr(pykrieg, name), types_module.ModuleType)
    ]}
    taken = set(claimed['pykrieg'])
    for module_name, _title in modules:
        module = importlib.import_module(module_name)
        claimed[module_name] = []
        for name in pykrieg.__all__:
            if name in taken:
                continue
            obj = getattr(pykrieg, name)
            origin = getattr(obj, '__module__', '')
            if origin == module_name or (
                not origin.startswith('pykrieg') and hasattr(module, name)
            ):
                claimed[module_name].append(name)
                taken.add(name)
    strays = [name for name in pykrieg.__all__ if name not in taken]
    return claimed, strays


def _directive_for(name: str) -> str:
    """Choose the Sphinx directive an exported name renders under."""
    import types as types_module

    import pykrieg

    obj = getattr(pykrieg, name)
    if isinstance(obj, types_module.ModuleType):
        return f'.. module:: pykrieg.{name}'
    if type(obj).__name__ == 'NewType':
        return f'.. data:: pykrieg.{name}'
    if inspect.isclass(obj):
        return f'.. autoclass:: pykrieg.{name}'
    # isroutine, not callable — typing aliases flip callable() across versions (IntoSquare at 3.14)
    if inspect.isroutine(obj):
        return f'.. autofunction:: pykrieg.{name}'
    return f'.. data:: pykrieg.{name}'


def generate() -> str:
    """Render docs/api.rst from the curated surface."""
    modules = _api_modules()
    claimed, strays = _collect(modules)
    lines: List[str] = [HEADER.rstrip(), '']
    package_underline = '=' * len('pykrieg')
    lines.append('pykrieg')
    lines.append(package_underline)
    lines.append('')
    lines.append('The packages')
    lines.append('')
    for name in claimed['pykrieg']:
        lines.append(_directive_for(name))
        lines.append('')
    for module_name, title in modules:
        names = claimed[module_name]
        if not names:
            continue
        underline = '=' * len(module_name)
        lines.append(f'{module_name}')
        lines.append(underline)
        lines.append('')
        lines.append(title)
        lines.append('')
        for name in names:
            lines.append(_directive_for(name))
            lines.append('')
    if strays:
        lines.append('Unattributed exports')
        lines.append('--------------------')
        lines.append('')
        for name in strays:
            lines.append(_directive_for(name))
            lines.append('')
        lines.append(
            '.. Every stray export above means gen_api_docs needs a module home for it.'
        )
        lines.append('')
    return '\n'.join(lines) + '\n'


def main() -> None:
    """Write docs/api.rst, or audit it when --check is given."""
    import pykrieg

    parser = argparse.ArgumentParser(description='Generate docs/api.rst from pykrieg.__all__')
    parser.add_argument('--check', action='store_true', help='audit instead of writing')
    args = parser.parse_args()

    generated = generate()
    current = ''
    try:
        with open('docs/api.rst') as handle:
            current = handle.read()
    except FileNotFoundError:
        pass

    if args.check:
        if generated != current:
            print('apidocs: docs/api.rst is stale — run python scripts/gen_api_docs.py')
            sys.exit(1)
        print(f'apidocs: OK — {len(pykrieg.__all__)} curated names documented')
        return

    with open('docs/api.rst', 'w') as handle:
        handle.write(generated)
    print(f'apidocs: wrote docs/api.rst — {len(pykrieg.__all__)} curated names documented')


if __name__ == '__main__':
    main()
