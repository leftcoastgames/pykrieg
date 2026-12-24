"""The console demo — a terminal interface for pykrieg, in rich Unicode or plain ASCII modes.
Curses input with mouse and paste support, and a command parser with undo/redo and save/load.
Run with python -m pykrieg_console; console/play.sh installs and launches it from a source checkout.
"""

from .display import (
    BoardDisplay,
    DisplayMode,
    clear_screen,
    render_game_state,
)
from .game import (
    ConsoleGame,
    main,
)
from .input_buffer import (
    CommandBuffer,
    parse_multi_command_input,
)
from .mouse_handler import (
    MouseHandler,
    detect_mouse_support,
)
from .parser import (
    Command,
    CommandType,
    format_move,
    get_help_text,
    parse_command,
    validate_command,
)
from .terminal import (
    detect_best_mode,
    get_terminal_width,
    has_color_support,
    has_unicode_support,
)

__all__ = [
    # Display
    'BoardDisplay',
    'DisplayMode',
    'render_game_state',
    'clear_screen',

    # Terminal
    'has_unicode_support',
    'has_color_support',
    'get_terminal_width',
    'detect_best_mode',

    # Parser
    'CommandType',
    'Command',
    'parse_command',
    'validate_command',
    'format_move',
    'get_help_text',

    # Mouse Handler
    'MouseHandler',
    'detect_mouse_support',

    # Input Buffer
    'CommandBuffer',
    'parse_multi_command_input',

    # Main Game
    'ConsoleGame',
    'main',
]
