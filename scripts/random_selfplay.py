"""Random self-play with invariant checks (the CI gate).
Plays seeded games among the legal actions, closing on the enemy so battles happen.
Every action's invariants, undo, and redo are checked for exact restoration.
"""
import argparse
import random
import sys
import tempfile
from pathlib import Path
from typing import Dict, List, Optional, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from pykrieg.board import Board  # noqa: E402
from pykrieg.combat import preview_combat  # noqa: E402
from pykrieg.constants import UNIT_CAVALRY, UNIT_INFANTRY  # noqa: E402
from pykrieg.kfen import (  # noqa: E402
    KFENMetadata,
    read_kfen,
    reconstruct_board_from_history,
    write_kfen,
)
from pykrieg.layout import create_default_game  # noqa: E402
from pykrieg.ruleset import RuleSet  # noqa: E402

Square = Tuple[int, int]
DIRECTIONS = ((0, 1), (0, -1), (1, 0), (-1, 0), (1, 1), (1, -1), (-1, 1), (-1, -1))
STATE_GETTERS = (
    "turn_number",
    "phase",
    "_game_state",
    "moves_left",
    "attacks_left",
    "_get_pending_retreats",
    "_get_units_must_retreat",
)


def squares(board: Board) -> List[Square]:
    """Every square of the board as coordinate pairs."""
    return [(row, col) for row in range(board.rows) for col in range(board.cols)]


def read_state(board: Board, name: str) -> object:
    """Read a board attribute that may be a plain value or a method."""
    value = getattr(board, name)
    return value() if callable(value) else value


def snapshot(board: Board, arsenals: List[Square]) -> tuple:
    """Everything an undo or a save file has to restore."""
    units = []
    for row, col in squares(board):
        if board.unit_at((row, col)) is not None:
            units.append((
                row,
                col,
                board.unit_at((row, col)).unit_type,
                board.get_unit_owner(row, col),
                board._has_moved_this_turn(row, col),
                board._is_unit_retreated(row, col),
            ))
    owners = tuple(board.get_arsenal_owner(row, col) for row, col in arsenals)
    state = tuple(repr(read_state(board, name)) for name in STATE_GETTERS)
    return tuple(units), owners, state


def check_invariants(board: Board) -> None:
    """Asserts the engine's per-turn invariants: the five-move cap and the one-attack cap."""
    assert board.get_moves_this_turn() <= 5
    assert board.get_attacks_this_turn() <= 1
    for row, col in squares(board):
        if board.unit_at((row, col)) is None:
            continue
        assert board._get_terrain(row, col) != "MOUNTAIN", "unit standing on a mountain"
        owner = board.get_arsenal_owner(row, col)
        assert owner in (None, board.get_unit_owner(row, col)), "unit on a foreign arsenal"
    state = board._game_state
    board._check_victory()
    assert board._game_state == state, "victory check is not idempotent"


def act(board, action, arsenals, stats, trail, *args):
    """Play an action with every check; returns what the action returned."""
    before = snapshot(board, arsenals)
    result = action(*args)
    after = snapshot(board, arsenals)
    check_invariants(board)
    trail.append(after)
    if stats["undo_checks"]:
        board.undo()
        undone = snapshot(board, arsenals)
        assert undone == before, "undo did not restore the state before the action"
        board.redo()
        redone = snapshot(board, arsenals)
        assert redone == after, "redo did not restore the state after the action"
        stats["undo_redo"] += 1
    return result


def replay_whole_game(board: Board, arsenals, trail, opening, stats) -> None:
    """Undo every action still on the undo stack, then redo them all.

    Each undo has to give back the state the action before it left, and each
    redo the state its action had left, all the way to the oldest action the
    history still holds. ``trail`` holds the state after each action played,
    ``opening`` the state the game began in.
    """
    if not stats["undo_checks"]:
        return
    steps = len(board._undo_redo_manager.undo_stack)
    assert steps > 0, "actions were played but none can be undone"
    after = trail[-steps:]
    assert snapshot(board, arsenals) == after[-1], "the game is not in its last state"
    for index in range(steps - 1, 0, -1):
        board.undo()
        assert snapshot(board, arsenals) == after[index - 1], "undoing a whole game went wrong"
    # The oldest action still undoable; the game began there when none was trimmed
    board.undo()
    if len(trail) == steps:
        assert snapshot(board, arsenals) == opening, "the game did not rewind to its opening"
    assert not board.can_undo(), "more actions can be undone than were played"
    for expected in after:
        board.redo()
        assert snapshot(board, arsenals) == expected, "redoing a whole game went wrong"
    assert not board.can_redo(), "more actions can be redone than were played"
    stats["replayed"] += 1


def legal_moves(board: Board) -> List[Tuple[Square, Square]]:
    """Every legal movement move on the board as from/to pairs."""
    moves = []
    for row, col in squares(board):
        if board.unit_at((row, col)) is None:
            continue
        for step_row, step_col in DIRECTIONS:
            # Far enough for the unit that moves furthest
            for distance in (1, 2, 3, 4):
                target = (row + step_row * distance, col + step_col * distance)
                if not board.is_valid_square(target[0], target[1]):
                    continue
                if board.move_rejection(row, col, target[0], target[1]) is None:
                    moves.append(((row, col), target))
    return moves


def legal_attacks(board: Board) -> List[Square]:
    """Every legal attack's target square."""
    return [
        (row, col)
        for row, col in squares(board)
        if board.unit_at((row, col)) is not None
        and board.attack_rejection(row, col) is None
    ]


def choose_move(board: Board, rng: random.Random, moves) -> Tuple[Square, Square]:
    """Pick a move: at random when a retreat is owed, else mostly one that closes in.

    A player that moves at random almost never brings its units within range
    of the enemy: five games of forty turns saw a single attack. Half the time
    a cavalry pulls up next to enemy infantry when it can: its lone charge is
    the one attack that dislodges a unit, and the retreat rules hang on that.
    """
    enemy = [
        (row, col) for row, col in squares(board)
        if board.unit_at((row, col)) is not None
        and board.get_unit_owner(row, col) != board.turn
    ]
    if board.get_units_must_retreat() or not enemy or rng.random() < 0.3:
        return rng.choice(moves)
    enemy_infantry = [
        (row, col) for row, col in enemy if board.unit_at((row, col)).unit_type == UNIT_INFANTRY
    ]
    if rng.random() < 0.5:
        charges = [
            move for move in moves
            if board.unit_at(move[0]).unit_type == UNIT_CAVALRY
            and any(max(abs(move[1][0] - row), abs(move[1][1] - col)) == 1
                   for row, col in enemy_infantry)
        ]
        if charges:
            return rng.choice(charges)

    def distance_to_enemy(move):
        """The Chebyshev distance from a move's target to the nearest enemy."""
        target = move[1]
        return min(max(abs(target[0] - row), abs(target[1] - col)) for row, col in enemy)

    closest = min(distance_to_enemy(move) for move in moves)
    return rng.choice([move for move in moves if distance_to_enemy(move) == closest])


def choose_target(board: Board, rng: random.Random, targets: List[Square]) -> Square:
    """Pick a target, preferring one whose attack dislodges the defender.

    A retreat is the rarest outcome of an attack (a lone cavalry charging an
    infantry), and retreats are what exercises the retreat rules. Nine times
    out of ten the attack takes a target that would dislodge its unit.
    """
    defender = "SOUTH" if board.turn == "NORTH" else "NORTH"
    dislodging = [
        target for target in targets
        if preview_combat(board, target[0], target[1], board.turn,
                          defender)["outcome"].value == "RETREAT"
    ]
    if dislodging and rng.random() < 0.9:
        return rng.choice(dislodging)
    return rng.choice(targets)


def play_turn(board: Board, rng: random.Random, arsenals, stats, trail) -> bool:
    """Play one turn for the side to move; False when the game is over."""
    for _ in range(5):
        moves = legal_moves(board)
        # A unit that owes a retreat moves first; the turn cannot go on before
        # it has, and no other unit may move
        owed = board.get_units_must_retreat()
        assert not owed or moves, "a unit must retreat but no retreat is a legal move"
        if not moves or (not owed and board.get_moves_this_turn() and rng.random() < 0.3):
            break
        source, target = choose_move(board, rng, moves)
        act(board, board.make_turn_move, arsenals, stats, trail, source[0], source[1],
            target[0], target[1])
        stats["moves"] += 1
        if board.is_game_over():
            return True
    assert not board.get_units_must_retreat(), "the turn goes on with a retreat still owed"
    act(board, board.switch_to_battle_phase, arsenals, stats, trail)
    targets = legal_attacks(board)
    if targets and rng.random() < 0.7:
        target = choose_target(board, rng, targets)
        result = act(board, board.make_turn_attack, arsenals, stats, trail,
                     target[0], target[1])
        stats["attacks"] += 1
        count(stats, str(result["outcome"].value).title())
    else:
        act(board, board.pass_attack, arsenals, stats, trail)
        stats["passes"] += 1
    if not board.is_game_over():
        destroyed = act(board, board.end_turn, arsenals, stats, trail)
        # Units lost at the start of the next turn for want of a retreat square
        name = "lost for no retreat square"
        stats[name] = stats.get(name, 0) + len(destroyed)
    return True


def count(stats: Dict[str, int], name: str) -> None:
    """Bumps one named counter in the stats dict."""
    stats[name] = stats.get(name, 0) + 1


def play_game(seed: int, turns: int, stats: Dict[str, int], scratch: Optional[Path],
              ruleset: Optional[RuleSet] = None):
    """Plays one seeded self-play game with invariant checks and optional undo/redo probing."""
    rng = random.Random(seed)
    board = create_default_game(ruleset=ruleset)
    board.enable_networks()
    arsenals = [(row, col) for row, col in squares(board)
                if board.get_arsenal_owner(row, col) is not None]
    opening = snapshot(board, arsenals)
    trail = []
    for _ in range(turns):
        if not play_turn(board, rng, arsenals, stats, trail):
            break
        stats["turns"] += 1
        if scratch is not None:
            write_kfen(board, str(scratch))
            restored = reconstruct_board_from_history(read_kfen(str(scratch)))
            assert snapshot(restored, arsenals) == snapshot(board, arsenals), \
                "KFEN round trip changed the position"
            stats["roundtrips"] += 1
        if board.is_game_over():
            break
    replay_whole_game(board, arsenals, trail, opening, stats)
    stats["games"] += 1
    count(stats, str(board._game_state))
    return board


def rule_sets():
    """The default rules, then each with a single option switched."""
    yield "default rules", None
    for name in RuleSet.option_names():
        flipped = not getattr(RuleSet(), name)
        yield f"{name} {'on' if flipped else 'off'}", RuleSet(**{name: flipped})


COUNTED = ("games", "turns", "moves", "attacks", "passes", "undo_redo", "replayed",
           "roundtrips")


def report(label: str, stats: Dict[str, int]) -> None:
    """Prints the counted outcomes and the raw stats under a label."""
    played = {name: stats[name] for name in COUNTED}
    rest = {key: value for key, value in stats.items()
            if key not in COUNTED and key != "undo_checks"}
    print(f"self-play OK [{label}]:", played)
    print("  outcomes and game states:", rest)


def main() -> int:
    """Parses the CLI, runs the games, and reports."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--games", type=int, default=5)
    parser.add_argument("--turns", type=int, default=40)
    parser.add_argument("--seed", type=int, default=20261211)
    parser.add_argument("--write-default", metavar="PATH")
    parser.add_argument("--save", metavar="PATH")
    parser.add_argument("--save-turns", type=int, default=6)
    parser.add_argument("--scratch", metavar="PATH")
    parser.add_argument("--no-undo", action="store_true")
    parser.add_argument("--no-roundtrip", action="store_true")
    parser.add_argument("--default-rules-only", action="store_true",
                        help="play under the default rules only")
    args = parser.parse_args()

    scratch = None
    if not args.no_roundtrip:
        name = args.scratch or str(Path(tempfile.gettempdir()) / "pykrieg_selfplay.kfen")
        scratch = Path(name)

    if args.write_default:
        write_kfen(
            create_default_game(),
            args.write_default,
            metadata=KFENMetadata(game_name="Default Starting Position"),
        )
        print("default position written:", args.write_default)
    if args.save:
        stats = new_stats(not args.no_undo)
        board = play_game(args.seed, args.save_turns, stats, scratch)
        metadata = None
        try:
            metadata = read_kfen(args.save).metadata
        except (OSError, ValueError, KeyError):
            pass
        write_kfen(board, args.save, metadata=metadata)
        print("save written:", args.save, "| turns:", stats["turns"])

    batches = [("default rules", None)] if args.default_rules_only else list(rule_sets())
    for label, rules in batches:
        stats = new_stats(not args.no_undo)
        for game in range(args.games):
            play_game(args.seed + game, args.turns, stats, scratch, rules)
        report(label, stats)
    return 0


def new_stats(undo: bool) -> Dict[str, int]:
    """A fresh stats dict with the counted keys zeroed."""
    keys = ("turns", "moves", "attacks", "passes", "undo_redo", "replayed",
            "roundtrips", "games")
    stats: Dict[str, int] = dict.fromkeys(keys, 0)
    stats["undo_checks"] = int(undo)
    return stats


if __name__ == "__main__":
    sys.exit(main())
