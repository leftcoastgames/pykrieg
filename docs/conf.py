"""Sphinx configuration for the Pykrieg documentation.
Puts the src tree on the path so the autodoc imports the real distribution.
Carries the project metadata and the theme setup.
"""

import os
import sys

# Add src directory to path for imports
sys.path.insert(0, os.path.abspath('../src'))

project = "Pykrieg"
author = "corey"
copyright = "2026, corey"

extensions = [
    'sphinx.ext.autodoc',
    'sphinx.ext.napoleon',
    'sphinx.ext.viewcode',
    'sphinx.ext.intersphinx',
    'myst_parser',
]

templates_path = ["_templates"]
exclude_patterns = [
    "_build",
    "Thumbs.db",
    ".DS_Store",
    # The memory bank is for the agents, not the docs site
    "PROJECT_MAP.md",
    "ROADMAP.md",
    "decisions.md",
    "current_plan.md",
    "dev_log.md",
    "instructions.md",
    "archive/**",
]

html_theme = "sphinx_rtd_theme"

autodoc_default_options = {
    'members': True,
    'member-order': 'bysource',
    'special-members': '__init__',
    'undoc-members': True,
    'exclude-members': '__weakref__'
}

intersphinx_mapping = {
    'python': ('https://docs.python.org/3', None),
}
