#!/bin/bash
# play.sh — launch the pykrieg-console demo from a source checkout.
#
# Usage:
#   bash console/play.sh [options]
#
# Options:
#   --rich, -r     Force rich mode (Unicode + colors)
#   --compat, -c   Force compatibility mode (ASCII only)
#   --debug, -d    Write a debug log under the system cache directory
#   --help, -h     Show this help message
#
# The first run installs both distributions from the checkout: the engine
# (pykrieg) from the repository root and the demo (pykrieg-console) from
# console/. Afterwards the script only launches `python -m pykrieg_console`.

# This script lives in console/; the engine is the parent directory.
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

MODE_FLAG=""
DEBUG_FLAG=""

for arg in "$@"; do
    case "$arg" in
        --rich|-r)
            MODE_FLAG="--mode=curses"
            ;;
        --compat|-c)
            MODE_FLAG="--mode=compat"
            ;;
        --debug|-d)
            DEBUG_FLAG="--debug"
            ;;
        --help|-h)
            echo "Play Pykrieg - Launch the console demo"
            echo ""
            echo "Usage: $0 [options]"
            echo ""
            echo "Options:"
            echo "  --rich, -r     Force rich mode (Unicode + colors)"
            echo "  --compat, -c   Force compatibility mode (ASCII only)"
            echo "  --debug, -d    Write a debug log under the system cache directory"
            echo "  --help, -h     Show this help message"
            echo ""
            echo "Examples:"
            echo "  $0              Auto-detect terminal capabilities"
            echo "  $0 --rich       Force rich mode"
            echo "  $0 --compat     Force compatibility mode"
            echo "  $0 --debug      Play with a debug log"
            exit 0
            ;;
        *)
            echo "Unknown option: $arg"
            echo "Use --help for usage information"
            exit 1
            ;;
    esac
done

cd "$ROOT"

# Activate the checkout's virtual environment when there is one
if [ -d "venv" ]; then
    source venv/bin/activate
    echo "Virtual environment activated"
elif [ -d ".venv" ]; then
    source .venv/bin/activate
    echo "Virtual environment activated"
fi

# Install both distributions from the checkout the first time
if ! python -c "import pykrieg_console" 2>/dev/null; then
    echo "pykrieg-console not found. Installing the engine and the demo..."
    pip install -e "$ROOT" -e "$ROOT/console" || exit 1
fi

echo ""
echo "═════════════════════════════════════════════════════════"
echo "  Pykrieg - Guy Debord's Le Jeu de la Guerre"
echo "═════════════════════════════════════════════════════════"
echo ""
python -m pykrieg_console $MODE_FLAG $DEBUG_FLAG
