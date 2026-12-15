"""Rule options for Pykrieg - the switchable readings of ambiguous rules.

Most of Debord's rules are unambiguous and the engine simply enforces them.
A small number of rules, however, are read differently by the sources (the
Nicholson-Smith translation, Galloway's Kriegspiel manual, the Class Wargames
film script, the FreeBoardGames implementation) or admit two readings inside
one text. For each of those the engine picks one reading as the default and
keeps the other behind a named option, so a host application can toggle the
rule without patching the engine.

A :class:`RuleSet` is an immutable value object. Pass it to :class:`Board`::

    from pykrieg import Board, RuleSet

    board = Board()                                   # every option at its default
    board = Board(ruleset=RuleSet(adjacency_relay_propagation=True))
    board.set_rule("adjacency_relay_propagation", False)   # change one mid-game

Unknown option names and non-boolean values raise :class:`ValueError`; nothing
is silently ignored.
"""

from dataclasses import dataclass
from typing import Dict, List, Mapping, Optional, Tuple


@dataclass(frozen=True)
class RuleOption:
    """Description of one switchable rule.

    Attributes:
        name: Keyword accepted by :class:`RuleSet`.
        default: Reading the engine applies unless the option is set.
        rule_id: Identifier of the rule in the project's rule matrix.
        question: The point on which the sources disagree.
        readings: One ``(value, text)`` pair per reading, default first.
        sources: Where each reading comes from.
    """
    name: str
    default: bool
    rule_id: str
    question: str
    readings: Tuple[Tuple[bool, str], ...]
    sources: str


OPTIONS: Tuple[RuleOption, ...] = (
    RuleOption(
        name="adjacency_relay_propagation",
        default=False,
        rule_id="adjacency_relay_rule",
        question="Does a communications unit that merely stands next to an "
                 "in-communication unit redirect lines of communication?",
        readings=(
            (False, "A relay redirects lines only from a square that is itself on a "
                    "line (classic reading)."),
            (True, "A relay activated by adjacency also redirects lines (optional "
                   "rule in rules.md)."),
        ),
        sources="False: Nicholson-Smith section 4 (a line is reorientated from a square "
                "along its trajectory), RSG manual (relays relay only in direct line of "
                "sight), Class Wargames script. True: rules.md optional rule.",
    ),
    RuleOption(
        name="adjacency_through_relays",
        default=True,
        rule_id="adjacency_transitive",
        question="Does indirect communication pass through a communications unit?",
        readings=(
            (True, "Indirect communication runs through any adjacent friendly unit, "
                   "relays included."),
            (False, "Only fighting units in physical contact conduct indirect "
                    "communication."),
        ),
        sources="True: RSG manual, Wikipedia and the Class Wargames script (any friendly "
                "unit in contact). False: Nicholson-Smith section 4, first sentence "
                "('any other fighting units ... in contact with it').",
    ),
    RuleOption(
        name="fortress_cavalry_breaks_charge",
        default=True,
        rule_id="charge_broken_by_fort",
        question="Does a cavalry unit standing in a fort break a charging column "
                 "that passes through its square?",
        readings=(
            (True, "The column stops at the cavalry in the fort; that cavalry and the "
                   "cavalry behind it attack at their normal factor of 4."),
            (False, "The cavalry in the fort does not take part but does not break the "
                    "alignment; it fires at its normal factor of 4 and the cavalry behind "
                    "it still charge at 7."),
        ),
        sources="Neither printed source says whether the column is interrupted or only "
                "loses one member. True: Nicholson-Smith section 2 ('aligned without a "
                "break') read with section 5, and the FreeBoardGames implementation, "
                "which stops the column at a cavalry in a fortress. False: RSG manual "
                "('any cavalry currently occupying a fortress can not participate in a "
                "charge'), read as exclusion from the charge rather than interruption "
                "of it.",
    ),
    RuleOption(
        name="relay_may_enter_enemy_arsenal",
        default=True,
        rule_id="only_fighters_take_arsenal",
        question="May a communications unit move onto an enemy arsenal square?",
        readings=(
            (True, "It may occupy the square, but the arsenal is not eliminated."),
            (False, "The move is refused; only fighting units may enter an enemy arsenal."),
        ),
        sources="True: Nicholson-Smith section 5 (communications units 'cannot eliminate "
                "an arsenal by occupying it') and the FreeBoardGames implementation, "
                "which lets a unit without offensive power stand on an enemy arsenal. "
                "False: a stricter reading of the same sentences; no source states the "
                "prohibition on entering explicitly.",
    ),
    RuleOption(
        name="dislodged_offline_unit_destroyed",
        default=True,
        rule_id="no_retreat_square",
        question="A dislodged unit that is out of communication cannot move at all. "
                 "Is it destroyed?",
        readings=(
            (True, "A unit that cannot make its retreat is destroyed, whether the "
                   "neighbouring squares are occupied or merely out of reach."),
            (False, "Only a unit whose eight neighbouring squares are all occupied is "
                    "destroyed; a dislodged unit that is merely out of communication "
                    "stays where it is and adds no attack that turn."),
        ),
        sources="True: Nicholson-Smith section 3 destroys a unit 'unable to vacate its "
                "position', illustrated by all surrounding squares being occupied, and the "
                "FreeBoardGames implementation removes a unit with nowhere to retreat or out "
                "of supply. False: the RSG manual says only 'if there is no open square "
                "available for retreat, the unit is automatically captured', which read "
                "literally lets an offline unit with free neighbours survive.",
    ),
)

OPTIONS_BY_NAME: Dict[str, RuleOption] = {option.name: option for option in OPTIONS}


class RuleSet:
    """Immutable set of rule options; see :mod:`pykrieg.ruleset` for the list.

    Args:
        **options: Any subset of the option names in :data:`OPTIONS`.

    Raises:
        ValueError: For an unknown option name or a value that is not a bool.

    Examples:
        >>> RuleSet().adjacency_relay_propagation
        False
        >>> RuleSet(adjacency_relay_propagation=True).to_dict()["adjacency_relay_propagation"]
        True
        >>> RuleSet(fortress_cavalry_breaks_charge="no")
        Traceback (most recent call last):
            ...
        ValueError: Rule option 'fortress_cavalry_breaks_charge' must be True or False, got 'no'
    """

    __slots__ = ("_values",)

    _values: Dict[str, bool]

    def __init__(self, **options: object) -> None:
        unknown = sorted(set(options) - set(OPTIONS_BY_NAME))
        if unknown:
            raise ValueError(
                f"Unknown rule option(s): {', '.join(unknown)}. "
                f"Valid options are: {', '.join(OPTIONS_BY_NAME)}"
            )
        values: Dict[str, bool] = {}
        for name, option in OPTIONS_BY_NAME.items():
            value = options.get(name, option.default)
            if not isinstance(value, bool):
                raise ValueError(
                    f"Rule option '{name}' must be True or False, got {value!r}"
                )
            values[name] = value
        object.__setattr__(self, "_values", values)

    # Immutability ---------------------------------------------------------

    def __setattr__(self, name: str, value: object) -> None:
        raise AttributeError(
            "RuleSet is immutable; use with_changes(**options) to derive a new one"
        )

    def __delattr__(self, name: str) -> None:
        raise AttributeError("RuleSet is immutable")

    # Access ---------------------------------------------------------------

    def get(self, name: str) -> bool:
        """Return the value of one option.

        Raises:
            ValueError: If ``name`` is not a known option.
        """
        if name not in OPTIONS_BY_NAME:
            raise ValueError(
                f"Unknown rule option: {name!r}. "
                f"Valid options are: {', '.join(OPTIONS_BY_NAME)}"
            )
        return self._values[name]

    def to_dict(self) -> Dict[str, bool]:
        """Return every option as a new dictionary."""
        return dict(self._values)

    def with_changes(self, **options: object) -> "RuleSet":
        """Return a new RuleSet equal to this one apart from the given options."""
        merged: Dict[str, object] = dict(self._values)
        merged.update(options)
        return RuleSet(**merged)

    @classmethod
    def from_dict(cls, data: Optional[Mapping[str, object]]) -> "RuleSet":
        """Build a RuleSet from a mapping; ``None`` gives the defaults."""
        if data is None:
            return cls()
        return cls(**dict(data))

    @property
    def adjacency_relay_propagation(self) -> bool:
        """Relays activated by adjacency also redirect lines (default False)."""
        return self._values["adjacency_relay_propagation"]

    @property
    def adjacency_through_relays(self) -> bool:
        """Indirect communication passes through relays (default True)."""
        return self._values["adjacency_through_relays"]

    @property
    def fortress_cavalry_breaks_charge(self) -> bool:
        """Cavalry in a fort interrupts a charging column (default True)."""
        return self._values["fortress_cavalry_breaks_charge"]

    @property
    def relay_may_enter_enemy_arsenal(self) -> bool:
        """Relays may stand on an enemy arsenal without eliminating it (default True)."""
        return self._values["relay_may_enter_enemy_arsenal"]

    @property
    def dislodged_offline_unit_destroyed(self) -> bool:
        """A dislodged unit that cannot retreat is destroyed (default True)."""
        return self._values["dislodged_offline_unit_destroyed"]

    # Helpers --------------------------------------------------------------

    @staticmethod
    def option_names() -> List[str]:
        """Return the names of every option, in a stable order."""
        return list(OPTIONS_BY_NAME)

    @classmethod
    def describe(cls) -> str:
        """Return a human-readable description of every option and its default."""
        lines: List[str] = []
        for option in OPTIONS:
            lines.append(
                f"{option.name} (default {option.default}) [{option.rule_id}]")
            lines.append("  " + option.question)
            for value, text in option.readings:
                lines.append(f"  - {value}: {text}")
            lines.append("  Sources: " + option.sources)
        return "\n".join(lines)

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, RuleSet):
            return NotImplemented
        return self._values == other._values

    def __hash__(self) -> int:
        return hash(tuple(sorted(self._values.items())))

    def __repr__(self) -> str:
        return "RuleSet({})".format(
            ", ".join(f"{name}={self._values[name]!r}" for name in OPTIONS_BY_NAME)
        )
