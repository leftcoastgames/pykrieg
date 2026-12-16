"""The console entry point — launches the game loop.
Exists so the demo runs as python -m pykrieg.console.
game.main() does the work; this module only guards it.
"""

from .game import main

if __name__ == "__main__":
    main()
