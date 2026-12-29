"""Tests for the value types: the Square helpers, the IntoSquare coercion, and the Move type.
Square names roundtrip through the spreadsheet notation. Move notation mirrors the protocol.
The phase 3.1 acceptance reads these; the gate runs them with the engine suite.
"""

import dataclasses

import pytest

from pykrieg import (
    SQUARES,
    Cannon,
    Cavalry,
    Infantry,
    Move,
    Relay,
    SwiftCannon,
    SwiftRelay,
    Unit,
    coerce_square,
    parse_square,
    square,
    square_col,
    square_distance,
    square_mirror,
    square_name,
    square_row,
)


class TestSquareIndexing:
    """The square index: row-major construction, bounds, and the SQUARES constant."""
    def test_square_builds_row_major(self):
        """Squares build row-major: (4, 10) is index 110."""
        assert square(0, 0) == 0
        assert square(4, 10) == 110
        assert square(5, 10) == 135
        assert square(19, 24) == 499

    def test_square_bounds(self):
        """Squares outside the 20x25 window raise ValueError."""
        with pytest.raises(ValueError):
            square(20, 0)
        with pytest.raises(ValueError):
            square(0, 25)
        with pytest.raises(ValueError):
            square(-1, 0)

    def test_squares_constant(self):
        """SQUARES holds exactly the 500 window squares in order."""
        assert len(SQUARES) == 500
        assert SQUARES[0] == 0
        assert SQUARES[-1] == 499


class TestSquareNames:
    """The spreadsheet names: corners, order, roundtrips, case, errors, helpers."""
    def test_name_corners(self):
        """The corners name as 1A and 25A."""
        assert square_name((0, 0)) == '1A'
        assert square_name((0, 24)) == '25A'
        assert square_name((19, 0)) == '1T'
        assert square_name((19, 24)) == '25T'

    def test_name_is_column_then_row(self):
        """Names read column then row: (5, 10) is 11F."""
        assert square_name((5, 10)) == '11F'
        assert square_name((4, 10)) == '11E'

    def test_parse_roundtrip(self):
        """Names roundtrip through the parser."""
        for name in ('1A', '11F', '25T', '13S'):
            assert square_name(parse_square(name)) == name

    def test_parse_ignores_case(self):
        """The parser ignores name case."""
        assert parse_square('11f') == parse_square('11F')

    def test_parse_errors(self):
        """Malformed names raise ValueError."""
        for bad in ('11Z', '0A', '26A', '1', '', '11FF', 'AA'):
            with pytest.raises(ValueError):
                parse_square(bad)

    def test_row_col_helpers(self):
        """The row and column helpers read back the coordinates."""
        assert square_row('11F') == 5
        assert square_col('11F') == 10


class TestSquareDistance:
    """Distance is the Chebyshev reach between two names."""
    def test_zero_and_adjacent(self):
        """Distance is zero to self and one to an adjacent square."""
        assert square_distance('1A', '1A') == 0
        assert square_distance('1A', '1B') == 1
        assert square_distance('1A', '2B') == 1

    def test_chebyshev_reaches(self):
        """Distance spans the board's diagonal and full length."""
        assert square_distance('1A', '3C') == 2
        assert square_distance('1A', '25T') == 24


class TestSquareMirror:
    """The mirror is involutive and swaps the territories."""
    def test_involutive(self):
        """Mirroring twice restores the name."""
        for name in ('1A', '11F', '25T'):
            assert square_name(square_mirror(square_mirror(name))) == name

    def test_swaps_territory(self):
        """Mirroring swaps north's territory for south's."""
        assert square_name(square_mirror('1A')) == '1T'
        assert square_name(square_mirror('25J')) == '25K'


class TestIntoSquare:
    """The coercion: name, pair, and index agree, the result is an int, and bad forms raise."""
    def test_all_forms_agree(self):
        """The name, the pair, and the index coerce to the same square."""
        assert coerce_square('11F') == coerce_square((5, 10)) == coerce_square(135)

    def test_coerces_to_square_int(self):
        """The coerced square is a plain int."""
        assert isinstance(coerce_square('11F'), int)

    def test_bad_forms_raise(self):
        """Every malformed form raises ValueError."""
        for bad in ((), (5,), (5, 10, 15), '11Z', 500, -1, None, 3.5):
            with pytest.raises(ValueError):
                coerce_square(bad)


class TestMove:
    """The Move value type: construction, fields, notation, attacks, and behaviors."""
    def test_constructs_from_every_square_form(self):
        """A Move constructs from names, pairs, and indices alike."""
        assert Move('11F', '11G') == Move((5, 10), (6, 10)) == Move(135, 160)

    def test_fields(self):
        """A Move carries its from and to squares as indices."""
        move = Move('11F', '11G')
        assert move.from_square == 135
        assert move.to_square == 160

    def test_notation(self):
        """The notation joins the names with a space."""
        assert Move('11F', '11G').notation() == '11F 11G'

    def test_parse_spaced_and_compact(self):
        """The parser accepts the spaced and the compact forms."""
        assert Move.parse_notation('11F 11G') == Move('11F', '11G')
        assert Move.parse_notation('11F11G') == Move('11F', '11G')

    def test_parse_errors(self):
        """Malformed move notations raise ValueError."""
        for bad in ('11F 11G 12H', '', 'ZZ 11F', '11F11G12H'):
            with pytest.raises(ValueError):
                Move.parse_notation(bad)

    def test_attack_form_constructs(self):
        """The attack form names its target square."""
        # The attack form names one square; a same-square MOVE is refused by
        # the board's movement validation, not by the value type.
        attack = Move('11F', '11F')
        assert attack.is_attack
        assert attack.target_square == 135

    def test_attack_factory(self):
        """Move.attack builds an attack move."""
        attack = Move.attack('11G')
        assert attack.is_attack
        assert attack.target_square == 160
        assert attack == Move(160, 160)
        assert attack.notation() == '11G'

    def test_parse_single_name_is_attack(self):
        """A single-square notation parses as an attack."""
        assert Move.parse_notation('11G').is_attack
        assert Move.parse_notation('1A').is_attack

    def test_frozen(self):
        """A Move is frozen against mutation."""
        move = Move('11F', '11G')
        with pytest.raises(dataclasses.FrozenInstanceError):
            move.from_square = 0

    def test_hash_and_equality(self):
        """Moves hash and compare by value across construction forms."""
        assert hash(Move('11F', '11G')) == hash(Move((5, 10), (6, 10)))
        assert len({Move('11F', '11G'), Move('11F', '11G')}) == 1
        assert Move('11F', '11G') != Move('11F', '11H')

    def test_ordering(self):
        """Moves order by their squares."""
        assert Move('11F', '11G') < Move('11F', '11H')
        assert sorted([Move('11F', '11H'), Move('11F', '11G')])[0] == Move('11F', '11G')

    def test_repr(self):
        """repr renders the arrow form."""
        assert repr(Move('11F', '11G')) == "Move('11F' -> '11G')"


class TestUnitSymbols:
    """The unit symbols: uppercase for north, lowercase for south, and the symbol roundtrips."""
    def test_north_symbols_are_uppercase(self):
        """North's units carry uppercase symbols."""
        assert Infantry('NORTH').symbol() == 'I'
        assert Cavalry('NORTH').symbol() == 'C'
        assert Cannon('NORTH').symbol() == 'K'
        assert Relay('NORTH').symbol() == 'R'
        assert SwiftCannon('NORTH').symbol() == 'W'
        assert SwiftRelay('NORTH').symbol() == 'X'

    def test_south_symbols_are_lowercase(self):
        """South's units carry lowercase symbols."""
        assert Infantry('SOUTH').symbol() == 'i'
        assert Cavalry('SOUTH').symbol() == 'c'
        assert Cannon('SOUTH').symbol() == 'k'
        assert Relay('SOUTH').symbol() == 'r'
        assert SwiftCannon('SOUTH').symbol() == 'w'
        assert SwiftRelay('SOUTH').symbol() == 'x'

    def test_from_symbol_roundtrips(self):
        """Every unit kind roundtrips through its symbol for both owners."""
        for cls in (Infantry, Cavalry, Cannon, Relay, SwiftCannon, SwiftRelay):
            for owner in ('NORTH', 'SOUTH'):
                unit = cls(owner)
                assert Unit.from_symbol(unit.symbol()) == unit

    def test_from_symbol_case_carries_owner(self):
        """The symbol's case carries the owner."""
        assert Unit.from_symbol('i') == Infantry('SOUTH')
        assert Unit.from_symbol('I') == Infantry('NORTH')

    def test_from_symbol_errors(self):
        """Unknown symbols raise ValueError."""
        for bad in ('Z', 'II', '', 'i1'):
            with pytest.raises(ValueError):
                Unit.from_symbol(bad)

    def test_units_are_immutable(self):
        """Units are frozen against mutation."""
        unit = Infantry('NORTH')
        with pytest.raises(AttributeError):
            unit._owner = 'SOUTH'
        with pytest.raises(AttributeError):
            unit.owner = 'SOUTH'

    def test_equality_and_hash_kept(self):
        """Units compare by type and owner."""
        assert Infantry('NORTH') == Infantry('NORTH')
        assert Infantry('NORTH') != Cavalry('NORTH')
        assert hash(Infantry('NORTH')) == hash(Infantry('NORTH'))

    def test_useful_repr(self):
        """repr names the unit type and owner."""
        assert repr(Infantry('NORTH')) == "Infantry('NORTH')"


class TestPackageExports:
    """The value-type names and the outcome and status enums ride the package exports."""
    def test_value_type_names_exported(self):
        """The value-type names ride pykrieg's exports."""
        import pykrieg

        exported = ('Square', 'SQUARES', 'IntoSquare', 'square', 'square_name',
                    'parse_square', 'square_row', 'square_col', 'square_distance',
                    'square_mirror', 'coerce_square', 'Move')
        for name in exported:
            assert name in pykrieg.__all__
            assert getattr(pykrieg, name) is not None


class TestOutcome:
    """The Outcome value type: result scores, the frozen record, and the termination members."""
    def test_result_scores(self):
        """Outcome results carry their scores."""
        from pykrieg import Outcome, Termination

        assert Outcome(Termination.ANNIHILATION, 'NORTH').result() == '1-0'
        assert Outcome(Termination.ARSENALS_CAPTURED, 'SOUTH').result() == '0-1'
        assert Outcome(None, None).result() == '1/2-1/2'

    def test_frozen(self):
        """Outcome is frozen against mutation."""
        import dataclasses

        from pykrieg import Outcome, Termination

        outcome = Outcome(Termination.NETWORK_COLLAPSE, 'NORTH')
        with pytest.raises(dataclasses.FrozenInstanceError):
            outcome.winner = 'SOUTH'

    def test_termination_members(self):
        """Termination carries its ruled members."""
        from pykrieg import Termination

        for name in ('ARSENALS_CAPTURED', 'NETWORK_COLLAPSE', 'ANNIHILATION', 'SURRENDER'):
            assert Termination[name].value == name


class TestStatus:
    """The Status value type: VALID is zero and the flags combine into one value."""
    def test_valid_is_zero(self):
        """VALID is the zero status."""
        from pykrieg import Status

        assert int(Status.VALID) == 0
        assert Status.VALID == 0

    def test_flags_combine(self):
        """Status flags combine into one value."""
        from pykrieg import Status

        flags = Status.UNIT_ON_MOUNTAIN | Status.INCONSISTENT_RETREAT
        assert Status.UNIT_ON_MOUNTAIN in flags
        assert Status.ARSENAL_WITHOUT_OWNER not in flags
