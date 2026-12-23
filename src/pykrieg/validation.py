"""The typed rejections — RejectionReason values and the text that explains them.
describe_rejection() turns a reason into the message a player reads; IllegalActionError carries one.
The board's *_rejection() methods and the console refusals speak in these terms.
"""

from enum import Enum, IntFlag, auto
from typing import Dict, Optional


class RejectionReason(Enum):
    """Why an action was rejected.

    Each value is a short stable identifier (``str(reason.value)``); use
    :func:`describe_rejection` for a sentence.
    """

    # Applies to every action
    GAME_OVER = "GAME_OVER"

    # Movement phase
    NOT_MOVEMENT_PHASE = "NOT_MOVEMENT_PHASE"
    NO_UNIT_AT_SOURCE = "NO_UNIT_AT_SOURCE"
    NOT_YOUR_UNIT = "NOT_YOUR_UNIT"
    UNIT_ALREADY_MOVED = "UNIT_ALREADY_MOVED"
    ANOTHER_UNIT_MUST_RETREAT = "ANOTHER_UNIT_MUST_RETREAT"
    MOVE_LIMIT_REACHED = "MOVE_LIMIT_REACHED"
    UNIT_OUT_OF_COMMUNICATION = "UNIT_OUT_OF_COMMUNICATION"
    ILLEGAL_MOVE = "ILLEGAL_MOVE"
    RELAY_CANNOT_ENTER_ARSENAL = "RELAY_CANNOT_ENTER_ARSENAL"

    # Battle phase
    NOT_BATTLE_PHASE = "NOT_BATTLE_PHASE"
    ATTACK_ALREADY_MADE = "ATTACK_ALREADY_MADE"
    UNIT_MUST_RETREAT = "UNIT_MUST_RETREAT"
    NO_TARGET = "NO_TARGET"
    FRIENDLY_TARGET = "FRIENDLY_TARGET"
    NO_UNIT_IN_RANGE = "NO_UNIT_IN_RANGE"

    # Ending a turn
    ATTACK_OR_PASS_REQUIRED = "ATTACK_OR_PASS_REQUIRED"


_DESCRIPTIONS: Dict[RejectionReason, str] = {
    RejectionReason.GAME_OVER: "the game is over",
    RejectionReason.NOT_MOVEMENT_PHASE: "units move in the movement phase",
    RejectionReason.NO_UNIT_AT_SOURCE: "there is no unit on the source square",
    RejectionReason.NOT_YOUR_UNIT: "that unit belongs to the other player",
    RejectionReason.UNIT_ALREADY_MOVED: "that unit has already moved this turn",
    RejectionReason.ANOTHER_UNIT_MUST_RETREAT:
        "a dislodged unit must retreat before any other unit moves",
    RejectionReason.MOVE_LIMIT_REACHED: "five units have already moved this turn",
    RejectionReason.UNIT_OUT_OF_COMMUNICATION:
        "that unit is out of communication and can neither move nor fight",
    RejectionReason.ILLEGAL_MOVE: "no legal path leads to that square",
    RejectionReason.RELAY_CANNOT_ENTER_ARSENAL:
        "a communications unit may not enter an enemy arsenal",
    RejectionReason.NOT_BATTLE_PHASE: "attacks are declared in the battle phase",
    RejectionReason.ATTACK_ALREADY_MADE: "you have already attacked this turn",
    RejectionReason.UNIT_MUST_RETREAT:
        "a dislodged unit must retreat before its side does anything else",
    RejectionReason.NO_TARGET: "there is no unit on the target square",
    RejectionReason.FRIENDLY_TARGET: "the unit on the target square is one of your own",
    RejectionReason.NO_UNIT_IN_RANGE:
        "no unit of yours is in communication, within range and able to fire on the target",
    RejectionReason.ATTACK_OR_PASS_REQUIRED:
        "attack or pass before ending the turn in the battle phase",
}


def describe_rejection(reason: RejectionReason) -> str:
    """Return a human-readable sentence for a rejection reason."""
    return _DESCRIPTIONS[reason]


class IllegalActionError(ValueError):
    """Raised by a mutator whose action the rules reject.

    Attributes:
        reason: The :class:`RejectionReason` that describes the problem.
        action: The kind of action ('move', 'attack', 'end_turn' or 'pass').
    """

    def __init__(self, action: str, reason: RejectionReason, message: Optional[str] = None):
        self.action = action
        self.reason = reason
        if message is None:
            message = f"Cannot {action}: {describe_rejection(reason)}"
        super().__init__(message)


class Status(IntFlag):
    """Position validity flags; ``board.status()`` reports what is wrong instead of raising.

    A valid position carries no flags (``status == Status.VALID``).

    >>> int(Status.VALID)
    0
    """

    VALID = 0
    UNIT_ON_MOUNTAIN = auto()
    ARSENAL_WITHOUT_OWNER = auto()
    INCONSISTENT_RETREAT = auto()

