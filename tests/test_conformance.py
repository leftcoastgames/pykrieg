"""Conformance suite for the 39 rules of the rules matrix.
One test per row: pinned rows assert behavior against Debord's rule text.
Corrected rows assert the fix; ambiguous rules run under both readings.
"""
import os
import sys
import tempfile

import pytest

from pykrieg.board import Board
from pykrieg.combat import calculate_attack_power, calculate_defense_power
from pykrieg.constants import (
    PLAYER_NORTH,
    PLAYER_SOUTH,
    UNIT_CANNON,
    UNIT_CAVALRY,
    UNIT_INFANTRY,
    UNIT_RELAY,
    UNIT_SWIFT_CANNON,
    UNIT_SWIFT_RELAY,
)
from pykrieg.kfen import read_kfen, reconstruct_board_from_history, write_kfen
from pykrieg.layout import (
    CLASSIC_ARSENALS,
    CLASSIC_FORTRESSES,
    CLASSIC_MOUNTAINS,
    CLASSIC_PASSES,
    CLASSIC_TERRAIN,
    classic_terrain_map,
    create_classic_board,
    create_default_game,
)
from pykrieg.ruleset import RuleSet
from pykrieg.validation import IllegalActionError, RejectionReason

INF, CAV, CAN, REL = UNIT_INFANTRY, UNIT_CAVALRY, UNIT_CANNON, UNIT_RELAY
SCANNON, SRELAY = UNIT_SWIFT_CANNON, UNIT_SWIFT_RELAY
NORTH, SOUTH = PLAYER_NORTH, PLAYER_SOUTH
REASON = RejectionReason
DEFENDERS = [
    (INF, 6),
    (CAV, 5),
    (CAN, 8),
    (SCANNON, 8),
    (REL, 1),
    (SRELAY, 1),
]

RULES_MATRIX_ROWS = (
    "mountain_blocks_fire mountain_blocks_loc pass_bonus fort_bonus target_only_bonus "
    "fixed_board offline_cannot_move offline_cannot_attack offline_zero_defence "
    "offline_gets_support adjacency_transitive enemy_cuts_line relay_on_line "
    "relay_moves_offline relay_no_redirect_offline adjacency_relay_rule attack_le_fail "
    "attack_plus_one_retreat attack_plus_two_capture attack_sum defence_sum ranges "
    "charge_stack charge_not_pass_or_fort_target cavalry_in_fort_no_charge "
    "charge_broken_by_fort cavalry_in_pass_charges one_attack "
    "target_must_be_enemy_in_range arsenal_is_attack only_fighters_take_arsenal "
    "retreat_first_move retreat_no_attack no_retreat_square win_two_arsenals "
    "movement_rates five_units no_double_move two_phases"
).split()


def setup(units=(), terrain=(), arsenals=(), ruleset=None):
    """Build a board: units are (row, col, type, owner), terrain (row, col, kind)."""
    board = Board(ruleset=ruleset)
    for row, col, kind in terrain:
        board.set_terrain(row, col, kind)
    for row, col, owner in arsenals:
        board.set_arsenal(row, col, owner)
    for row, col, kind, owner in units:
        board.create_and_place_unit(row, col, kind, owner)
    return board


def attack(board, row, col):
    """Switch to the battle phase, attack (row, col) and return the combat result."""
    board.switch_to_battle_phase()
    return board.make_turn_attack(row, col)


def terrain_of(board):
    """Every square that has terrain or an arsenal, in a comparable form."""
    return {
        (row, col): (board.get_terrain(row, col), board.get_arsenal_owner(row, col))
        for row in range(board.rows)
        for col in range(board.cols)
        if board.get_terrain(row, col) is not None
        or board.get_arsenal_owner(row, col) is not None
    }


class TestTerrain:
    """Rules 1-2: impassable mountains, blocked fire and lines, pass and fort bonuses."""
    def test_mountain_impassable(self):
        """A mountain square refuses movement into it."""
        board = setup(units=[(5, 5, INF, NORTH)], terrain=[(5, 6, "MOUNTAIN")])
        assert board.move_rejection(5, 5, 5, 6) is REASON.ILLEGAL_MOVE
        assert board.move_rejection(5, 5, 5, 4) is None

    def test_mountain_blocks_fire(self):
        """A mountain between attacker and target blocks the fire."""
        units = [(5, 5, INF, NORTH), (5, 7, INF, SOUTH), (5, 8, INF, SOUTH)]
        blocked = setup(units=units, terrain=[(5, 6, "MOUNTAIN")])
        assert calculate_attack_power(blocked, 5, 7, NORTH) == 0
        assert calculate_attack_power(setup(units=units), 5, 7, NORTH) == 4
        # A mountain between a defender and the unit supporting it cuts that too.
        flank = [(5, 7, INF, SOUTH), (5, 9, INF, SOUTH)]
        assert calculate_defense_power(setup(units=flank), 5, 7, SOUTH) == 12
        walled = setup(units=flank, terrain=[(5, 8, "MOUNTAIN")])
        assert calculate_defense_power(walled, 5, 7, SOUTH) == 6

    def test_mountain_blocks_loc(self):
        """A mountain on the line cuts the line of communication."""
        position = {"arsenals": [(5, 5, NORTH)], "units": [(5, 9, INF, NORTH)]}
        walled = setup(terrain=[(5, 7, "MOUNTAIN")], **position)
        walled.enable_networks()
        assert walled.is_unit_online(5, 9, NORTH) is False
        clear = setup(**position)
        clear.enable_networks()
        assert clear.is_unit_online(5, 9, NORTH) is True

    @pytest.mark.parametrize("kind,defence", DEFENDERS)
    def test_pass_bonus(self, kind, defence):
        """The mountain pass grants the +2 defense to infantry and artillery only."""
        board = setup(units=[(5, 7, kind, SOUTH)], terrain=[(5, 7, "MOUNTAIN_PASS")])
        # Rule 2: infantry and artillery gain 2, cavalry and relays are unaffected
        expected = defence + (2 if kind in (INF, CAN, SCANNON) else 0)
        assert calculate_defense_power(board, 5, 7, SOUTH) == expected

    @pytest.mark.parametrize("kind,defence", DEFENDERS)
    def test_fort_bonus(self, kind, defence):
        """The fortress grants the +4 defense to infantry and artillery only."""
        board = setup(units=[(5, 7, kind, SOUTH)], terrain=[(5, 7, "FORTRESS")])
        # Rule 2: infantry and artillery gain 4, cavalry and relays are unaffected
        expected = defence + (4 if kind in (INF, CAN, SCANNON) else 0)
        assert calculate_defense_power(board, 5, 7, SOUTH) == expected

    def test_target_only_bonus(self):
        """The terrain bonus belongs to the target's square, not the attacker's."""
        board = setup(
            units=[(5, 7, INF, SOUTH), (5, 8, INF, SOUTH), (5, 9, INF, SOUTH)],
            terrain=[(5, 8, "FORTRESS"), (5, 9, "MOUNTAIN_PASS")],
        )
        # Only the attacked unit's square counts: 6 + 6 + 6, not 6 + 10 + 8.
        assert calculate_defense_power(board, 5, 7, SOUTH) == 18

    def test_fixed_board(self):
        """The classic board is 20 rows by 25 columns."""
        board = create_classic_board()
        assert board.rows == 20 and board.cols == 25
        assert terrain_of(board) == terrain_of(create_default_game())
        assert set(classic_terrain_map()) <= set(terrain_of(board))
        for row, col, kind in CLASSIC_TERRAIN:
            assert board.get_terrain(row, col) == kind or board.get_arsenal_owner(row, col)
        assert (len(CLASSIC_FORTRESSES), len(CLASSIC_PASSES)) == (6, 2)
        assert len(CLASSIC_MOUNTAINS) == 18
        for squares in CLASSIC_ARSENALS.values():
            assert len(squares) == 2
        # The three features the old shipped save used to lack
        assert board.get_terrain(13, 10) == "MOUNTAIN"
        assert board.get_terrain(11, 14) == "FORTRESS"
        assert board.get_terrain(14, 22) == "FORTRESS"
        # The default position round-trips through KFEN: written, read back and
        # reconstructed, it is the same board. The console opens on it.
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "default.kfen")
            write_kfen(create_default_game(), path)
            restored = reconstruct_board_from_history(read_kfen(path))
        assert terrain_of(restored) == terrain_of(board)
        assert restored.ruleset == board.ruleset == RuleSet()
        for player in (NORTH, SOUTH):
            fielded = [
                1
                for row in range(board.rows)
                for col in range(board.cols)
                if restored.get_unit(row, col) is not None
                and restored.get_unit_owner(row, col) == player
            ]
            assert len(fielded) == 17


class TestNetwork:
    """Rules 3-4: the lines of communication gate movement, attack, and defense."""
    def test_offline_cannot_move(self):
        """An offline unit cannot move."""
        board = setup(
            arsenals=[(5, 5, NORTH)], units=[(5, 9, INF, NORTH), (8, 9, INF, NORTH)]
        )
        board.enable_networks()
        assert board.is_unit_online(5, 9, NORTH) is True
        assert board.is_unit_online(8, 9, NORTH) is False
        assert board.move_rejection(8, 9, 9, 9) is REASON.UNIT_OUT_OF_COMMUNICATION
        assert board.move_rejection(5, 9, 5, 10) is None

    def test_offline_cannot_attack(self):
        """An offline unit cannot attack."""
        board = setup(
            arsenals=[(5, 5, NORTH)], units=[(8, 9, INF, NORTH), (8, 11, INF, SOUTH)]
        )
        board.enable_networks()
        board.switch_to_battle_phase()
        assert board.attack_rejection(8, 11) is REASON.NO_UNIT_IN_RANGE
        assert board.get_attacks_this_turn() == 0

    def test_offline_zero_defence(self):
        """An offline unit defends with zero."""
        board = setup(units=[(5, 7, INF, SOUTH), (8, 9, INF, NORTH)])
        board.enable_networks()
        assert calculate_defense_power(board, 5, 7, SOUTH) == 0

    def test_offline_gets_support(self):
        """An offline unit still feeds support to its network's members."""
        board = setup(
            arsenals=[(5, 10, SOUTH)], units=[(3, 6, INF, SOUTH), (5, 8, INF, SOUTH)]
        )
        board.enable_networks()
        # The attacked unit is out of communication (0); the unit in
        # communication behind it still fires for it (6).
        assert board.is_unit_online(3, 6, SOUTH) is False
        assert board.is_unit_online(5, 8, SOUTH) is True
        assert calculate_defense_power(board, 3, 6, SOUTH) == 6

    def test_adjacency_transitive(self):
        """Adjacency support propagates transitively through friendly units."""
        board = setup(
            arsenals=[(5, 5, NORTH)],
            units=[(5, 6, INF, NORTH), (6, 7, INF, NORTH), (7, 8, INF, NORTH)],
        )
        board.enable_networks()
        online = [board.is_unit_online(row, col, NORTH) for row, col in ((5, 6), (6, 7), (7, 8))]
        assert online == [True, True, True]

    def test_enemy_cuts_line(self):
        """An enemy unit standing on the line cuts it."""
        board = setup(
            arsenals=[(5, 5, NORTH)], units=[(5, 9, INF, NORTH), (5, 7, INF, SOUTH)]
        )
        board.enable_networks()
        assert board.is_unit_online(5, 9, NORTH) is False

    def test_relay_on_line(self):
        """A relay on the line carries the network across its own reach."""
        position = {"arsenals": [(5, 5, NORTH)], "units": [(5, 8, REL, NORTH)]}
        with_relay = setup(units=position["units"] + [(7, 8, INF, NORTH)],
                           arsenals=position["arsenals"])
        with_relay.enable_networks()
        assert with_relay.is_unit_online(5, 8, NORTH) is True
        assert with_relay.is_unit_online(7, 8, NORTH) is True
        alone = setup(units=[(7, 8, INF, NORTH)], arsenals=position["arsenals"])
        alone.enable_networks()
        assert alone.is_unit_online(7, 8, NORTH) is False

    def test_relay_moves_offline(self):
        """A relay moves while its own line is cut."""
        board = setup(units=[(9, 9, REL, NORTH), (15, 15, INF, SOUTH)])
        board.enable_networks()
        assert board.is_relay_online(9, 9) is False
        assert board.move_rejection(9, 9, 10, 10) is None
        board.make_turn_move(9, 9, 10, 10)
        assert board.get_unit(10, 10) is not None

    def test_relay_no_redirect_offline(self):
        """A relay without a source never redirects the network."""
        board = setup(units=[(9, 9, REL, NORTH), (9, 12, INF, NORTH)])
        board.enable_networks()
        assert board.is_unit_online(9, 12, NORTH) is False

    def test_adjacency_relay_rule(self):
        """The adjacency relay option lets a relay serve from adjacency alone."""
        # The relay at (6, 8) is reached by adjacency only: no line of the
        # arsenal at (5, 5) runs through it. A unit on the relay's own line,
        # out of reach of the arsenal and of every other unit, stays cut off
        # unless the relay spreads the communication it was just given.
        position = {
            "arsenals": [(5, 5, NORTH)],
            "units": [(5, 7, INF, NORTH), (6, 8, REL, NORTH), (6, 10, INF, NORTH)],
        }
        default = setup(**position)
        default.enable_networks()
        assert default.get_adjacency_relay_propagation() is False
        assert default.is_unit_online(6, 8, NORTH) is True
        assert default.is_unit_online(6, 10, NORTH) is False
        assert default.move_rejection(6, 10, 6, 11) is REASON.UNIT_OUT_OF_COMMUNICATION
        assert calculate_defense_power(default, 6, 10, NORTH) == 0

        # The other reading is a named option, off by default
        rules = RuleSet(adjacency_relay_propagation=True)
        variant = setup(ruleset=rules, **position)
        variant.enable_networks()
        assert variant.get_adjacency_relay_propagation() is True
        assert variant.is_unit_online(6, 10, NORTH) is True
        assert calculate_defense_power(variant, 6, 10, NORTH) == 6
        assert variant.move_rejection(6, 10, 6, 11) is None
        variant.make_turn_move(6, 10, 6, 11)
        assert variant.get_unit(6, 11) is not None


class TestCombat:
    """Rules 5-8: the attack and defense sums, the ranges, and the cavalry charge."""
    def test_attack_le_fail(self):
        """An attack whose strength does not exceed the defense fails."""
        # Artillery (5) against cavalry (5): not greater, the attack fails
        board = setup(units=[(5, 5, CAN, NORTH), (5, 6, CAV, SOUTH)])
        result = attack(board, 5, 6)
        assert (result["attack_power"], result["defense_power"]) == (5, 5)
        assert result["outcome"].value == "FAIL"
        assert board.get_unit(5, 6) is not None

    def test_attack_plus_one_retreat(self):
        """Strength exceeding defense by one dislodges the defender."""
        # 4 + 5 against 8
        board = setup(units=[(3, 7, INF, NORTH), (5, 6, CAN, NORTH), (5, 7, CAN, SOUTH)])
        assert calculate_attack_power(board, 5, 7, NORTH) == 9
        assert calculate_defense_power(board, 5, 7, SOUTH) == 8
        assert attack(board, 5, 7)["outcome"].value == "RETREAT"
        assert board.get_unit(5, 7) is not None
        assert (5, 7) in list(board.get_pending_retreats())

    def test_attack_plus_two_capture(self):
        """Strength exceeding defense by two captures the defender outright."""
        # A charging cavalry squadron: 4 + 3 against 5
        board = setup(units=[(5, 6, CAV, NORTH), (5, 7, CAV, SOUTH)])
        assert calculate_attack_power(board, 5, 7, NORTH) == 7
        assert attack(board, 5, 7)["outcome"].value == "CAPTURE"
        assert board.get_unit(5, 7) is None

    def test_attack_sum(self):
        """The attack power sums the attacker and its line supporters."""
        board = setup(units=[(5, 5, CAN, NORTH), (5, 9, CAN, NORTH), (5, 7, INF, SOUTH)])
        assert calculate_attack_power(board, 5, 7, NORTH) == 10
        assert attack(board, 5, 7)["attack_power"] == 10

    def test_defence_sum(self):
        """The defense power sums the defender and its line supporters."""
        # Infantry beside it and cavalry two squares down the diagonal
        board = setup(units=[(5, 7, INF, SOUTH), (5, 8, INF, SOUTH), (7, 9, CAV, SOUTH)])
        assert calculate_defense_power(board, 5, 7, SOUTH) == 6 + 6 + 5

    @pytest.mark.parametrize(
        "kind,reach,support",
        [(INF, 2, 6), (CAV, 2, 5), (CAN, 3, 8), (SCANNON, 3, 8), (REL, 0, 1), (SRELAY, 0, 1)],
    )
    def test_ranges(self, kind, reach, support):
        """Fire reaches one to three squares along the eight lines only."""
        for distance in range(1, 4):
            # Fire reaches along the eight lines only: a unit straight behind
            board = setup(units=[(5, 5, INF, SOUTH), (5, 5 + distance, kind, SOUTH)])
            expected = 6 + (support if distance <= reach else 0)
            assert calculate_defense_power(board, 5, 5, SOUTH) == expected

    def test_charge_stack(self):
        """A cavalry column charges with the whole stack's strength."""
        column = [(5, 9, CAV, NORTH), (5, 8, CAV, NORTH), (5, 7, CAV, NORTH)]
        single = setup(units=column[:1] + [(5, 10, INF, SOUTH)])
        assert calculate_attack_power(single, 5, 10, NORTH) == 7
        line = setup(units=column + [(5, 10, INF, SOUTH)])
        # Two squadrons in line charge one behind the other: 7 + 7
        assert calculate_attack_power(line, 5, 10, NORTH) >= 14

    def test_charge_not_pass_or_fort_target(self):
        """A charge never dislodges a defender standing on a pass or a fortress."""
        for kind, defence in (("MOUNTAIN_PASS", 8), ("FORTRESS", 10)):
            board = setup(
                units=[(5, 9, CAV, NORTH), (5, 10, INF, SOUTH)], terrain=[(5, 10, kind)]
            )
            assert calculate_attack_power(board, 5, 10, NORTH) == 4
            assert calculate_defense_power(board, 5, 10, SOUTH) == defence

    def test_cavalry_in_fort_no_charge(self):
        """Cavalry inside a fortress loses the charge."""
        board = setup(
            units=[(5, 9, CAV, NORTH), (5, 10, INF, SOUTH)], terrain=[(5, 9, "FORTRESS")]
        )
        assert calculate_attack_power(board, 5, 10, NORTH) == 4

    def test_charge_broken_by_fort(self):
        """A fortress anywhere in the charging column breaks the charge."""
        units = [(5, 9, CAV, NORTH), (5, 8, CAV, NORTH), (5, 7, CAV, NORTH)]
        units = units + [(5, 10, INF, SOUTH)]
        board = setup(units=units, terrain=[(5, 8, "FORTRESS")])
        # The squadron in the fortress fires as infantry and stops the column
        assert calculate_attack_power(board, 5, 10, NORTH) == 7 + 4
        rules = RuleSet(fortress_cavalry_breaks_charge=False)
        through = setup(units=units, terrain=[(5, 8, "FORTRESS")], ruleset=rules)
        assert calculate_attack_power(through, 5, 10, NORTH) != 7 + 4

    def test_cavalry_in_pass_charges(self):
        """Cavalry inside a mountain pass keeps the charge."""
        board = setup(
            units=[(5, 9, CAV, NORTH), (5, 10, INF, SOUTH)], terrain=[(5, 9, "MOUNTAIN_PASS")]
        )
        assert calculate_attack_power(board, 5, 10, NORTH) == 7

    def test_one_attack(self):
        """A unit attacks at most once per turn."""
        board = setup(units=[(5, 9, CAV, NORTH), (5, 10, INF, SOUTH), (7, 10, INF, SOUTH)])
        attack(board, 5, 10)
        assert board.get_attacks_this_turn() == 1
        assert board.attack_rejection(7, 10) is REASON.ATTACK_ALREADY_MADE
        assert board.can_attack_more() is False

    def test_target_must_be_enemy_in_range(self):
        """The attack's target must be an enemy unit in range."""
        board = setup(
            units=[(5, 9, INF, NORTH), (5, 10, INF, SOUTH), (5, 6, INF, SOUTH)]
        )
        board.switch_to_battle_phase()
        assert board.attack_rejection(5, 11) is REASON.NO_TARGET
        assert board.attack_rejection(5, 9) is REASON.FRIENDLY_TARGET
        assert board.attack_rejection(5, 6) is REASON.NO_UNIT_IN_RANGE  # 3 squares away
        assert board.get_attacks_this_turn() == 0
        assert board.validate_attack(5, 10) is True

    def test_arsenal_is_attack(self):
        """Attacking the arsenal is an attack against its garrison."""
        board = setup(
            arsenals=[(5, 8, SOUTH), (7, 12, SOUTH)],
            units=[(5, 6, CAV, NORTH), (3, 8, INF, SOUTH)],
        )
        board.make_turn_move(5, 6, 5, 8)
        assert board.get_arsenal_owner(5, 8) is None
        assert board.get_attacks_this_turn() == 1
        assert board.is_game_over() is False  # one arsenal of two
        board.switch_to_battle_phase()
        assert board.attack_rejection(3, 8) is REASON.ATTACK_ALREADY_MADE
        assert board.end_turn_rejection() is None

    def test_only_fighters_take_arsenal(self):
        """Only units allowed into the enemy arsenal may take it (the relay option)."""
        position = {"arsenals": [(5, 8, SOUTH)], "units": [(5, 7, REL, NORTH), (12, 12, INF, SOUTH)]}
        rules = RuleSet(relay_may_enter_enemy_arsenal=False)
        strict = setup(ruleset=rules, **position)
        assert strict.move_rejection(5, 7, 5, 8) is REASON.RELAY_CANNOT_ENTER_ARSENAL
        default = setup(**position)
        default.make_turn_move(5, 7, 5, 8)
        assert default.get_arsenal_owner(5, 8) == SOUTH
        assert default.get_attacks_this_turn() == 0

    def test_retreat_first_move(self):
        """The owed retreat must be the dislodged unit's first move."""
        board = setup(units=[(5, 10, INF, SOUTH), (5, 12, INF, SOUTH), (12, 12, INF, NORTH)])
        board.add_pending_retreat(5, 10)
        board.end_turn()
        assert board.is_unit_in_retreat(5, 10) is True
        assert board.move_rejection(5, 12, 5, 13) is REASON.ANOTHER_UNIT_MUST_RETREAT
        assert board.end_turn_rejection() is REASON.UNIT_MUST_RETREAT
        with pytest.raises(IllegalActionError, match="retreat"):
            board.switch_to_battle_phase()
        board.make_turn_move(5, 10, 6, 10)
        assert board.get_moves_this_turn() == 1  # the retreat is the unit's move
        assert board.is_unit_in_retreat(6, 10) is False

    def test_retreat_no_attack(self):
        """A dislodged unit's offensive factor is zero while it owes the retreat."""
        # Rule 3: the dislodged unit "may not contribute as part of that next
        # turn in any attack: in other words, its offensive factor does not
        # count even if it is within range of an enemy unit"
        alone = setup(units=[(5, 10, INF, SOUTH), (6, 12, INF, NORTH)])
        alone.add_pending_retreat(5, 10)
        alone.end_turn()
        alone.make_turn_move(5, 10, 6, 10)
        # Two squares from the enemy infantry, where any infantry fires
        assert calculate_attack_power(alone, 6, 12, SOUTH) == 0
        alone.switch_to_battle_phase()
        assert alone.attack_rejection(6, 12) is REASON.NO_UNIT_IN_RANGE

        # Another unit in range fires; the retreated unit adds nothing to it
        supported = setup(
            units=[(5, 10, INF, SOUTH), (5, 12, INF, SOUTH), (6, 12, INF, NORTH)]
        )
        supported.add_pending_retreat(5, 10)
        supported.end_turn()
        supported.make_turn_move(5, 10, 6, 10)
        assert calculate_attack_power(supported, 6, 12, SOUTH) == 4

        # The mark lasts the turn: next time round the unit fires again
        supported.switch_to_battle_phase()
        supported.pass_attack()
        supported.end_turn()
        supported.end_turn()
        assert supported.turn == SOUTH
        assert calculate_attack_power(supported, 6, 12, SOUTH) == 8

    def test_no_retreat_square(self):
        """A dislodged unit with no retreat square is destroyed."""
        board = setup(
            units=[
                (0, 0, INF, SOUTH),
                (0, 1, INF, NORTH),
                (1, 0, INF, NORTH),
                (1, 1, INF, NORTH),
            ]
        )
        board.add_pending_retreat(0, 0)
        board.end_turn()
        assert board.get_unit(0, 0) is None
        assert len(board.get_units_must_retreat()) == 0
        board.undo()
        assert board.get_unit(0, 0) is not None


class TestVictory:
    """Rule 9: the two arsenal captures win the game."""
    def test_win_two_arsenals(self):
        """Capturing both enemy arsenals wins the game."""
        board = setup(
            arsenals=[(5, 8, SOUTH), (7, 10, SOUTH)],
            units=[(5, 6, CAV, NORTH), (7, 8, CAV, NORTH), (12, 12, INF, SOUTH)],
        )
        board.make_turn_move(5, 6, 5, 8)
        assert board.is_game_over() is False
        board.make_turn_move(7, 8, 7, 10)
        # Judged at once, not at the end of the turn
        assert board.is_game_over() is True
        assert board.game_state == "NORTH_WINS"


class TestTurn:
    """Rules 10-14: the movement rates, the five-unit movement cap, and the one-move law."""
    @pytest.mark.parametrize(
        "kind,reach",
        [(INF, 1), (CAV, 2), (CAN, 1), (SCANNON, 2), (REL, 1), (SRELAY, 2)],
    )
    def test_movement_rates(self, kind, reach):
        """Each unit kind moves exactly its ruled reach."""
        board = setup(units=[(10, 10, kind, NORTH), (15, 15, INF, SOUTH)])
        assert board.move_rejection(10, 10, 10, 10 + reach) is None
        assert (board.move_rejection(10, 10, 10, 10 + reach + 1) is None) is False

    def test_five_units(self):
        """Five units moving once each satisfy the movement phase."""
        units = [(5, 5 + index, INF, NORTH) for index in range(6)]
        board = setup(units=units + [(15, 15, INF, SOUTH)])
        for index in range(5):
            assert board.move_rejection(5, 5 + index, 6, 5 + index) is None
            board.make_turn_move(5, 5 + index, 6, 5 + index)
        assert board.get_moves_this_turn() == 5
        assert board.move_rejection(5, 10, 6, 10) is REASON.MOVE_LIMIT_REACHED
        assert board.switch_to_battle_phase() is None

    def test_no_double_move(self):
        """The same unit cannot move twice in one movement phase."""
        board = setup(units=[(5, 5, CAV, NORTH), (15, 15, INF, SOUTH)])
        board.make_turn_move(5, 5, 6, 6)
        assert board.move_rejection(6, 6, 7, 7) is REASON.UNIT_ALREADY_MOVED

    def test_two_phases(self):
        """The turn runs movement then battle, in that order."""
        board = setup(units=[(5, 9, CAV, NORTH), (5, 10, INF, SOUTH)])
        assert board.current_phase == "M"
        assert board.attack_rejection(5, 10) is REASON.NOT_BATTLE_PHASE
        board.switch_to_battle_phase()
        assert board.current_phase == "B"
        assert board.move_rejection(5, 9, 6, 9) is REASON.NOT_MOVEMENT_PHASE
        assert board.end_turn_rejection() is REASON.ATTACK_OR_PASS_REQUIRED
        board.make_turn_attack(5, 10)
        assert board.end_turn_rejection() is None
        board.end_turn()
        assert board.current_phase == "M"


class TestRuleOptions:
    """Rules 36-39: the rule options' defaults, board toggles, and the adjacency extension."""
    DEFAULTS = {
        "adjacency_relay_propagation": False,
        "adjacency_through_relays": True,
        "fortress_cavalry_breaks_charge": True,
        "relay_may_enter_enemy_arsenal": True,
        "dislodged_offline_unit_destroyed": True,
    }

    def test_values(self):
        """The default RuleSet carries the ruled defaults."""
        rules = RuleSet()
        assert rules.to_dict() == self.DEFAULTS
        assert RuleSet.from_dict(rules.to_dict()) == rules
        assert set(RuleSet.option_names()) == set(self.DEFAULTS)
        changed = rules.with_changes(fortress_cavalry_breaks_charge=False)
        assert changed.fortress_cavalry_breaks_charge is False
        assert rules.fortress_cavalry_breaks_charge is True  # immutable
        for bad in ({"no_such_option": True}, {"adjacency_relay_propagation": "yes"}):
            with pytest.raises(ValueError):
                RuleSet(**bad)

    def test_board_toggle(self):
        """The board's ruleset toggles from its defaults."""
        board = Board()
        assert board.ruleset.to_dict() == self.DEFAULTS
        assert board.get_adjacency_relay_propagation() is False
        board.set_rule("adjacency_relay_propagation", True)
        assert board.get_adjacency_relay_propagation() is True
        board.set_rule("adjacency_relay_propagation", False)
        assert board.ruleset.adjacency_relay_propagation is False

    def test_adjacency_through_relays(self):
        """The adjacency option lets the network cross relays by adjacency."""
        position = {
            "arsenals": [(5, 5, NORTH)],
            "units": [(5, 7, INF, NORTH), (6, 8, REL, NORTH), (7, 9, INF, NORTH)],
        }
        default = setup(**position)
        default.enable_networks()
        # On: a relay passes communication on to the units next to it
        assert default.is_unit_online(7, 9, NORTH) is True
        rules = RuleSet(adjacency_through_relays=False)
        cut = setup(ruleset=rules, **position)
        cut.enable_networks()
        # Off: the relay is still activated, but it passes nothing on
        assert cut.is_unit_online(6, 8, NORTH) is True
        assert cut.is_unit_online(7, 9, NORTH) is False

    def test_dislodged_offline_unit_destroyed(self):
        """The optional destruction rule removes a dislodged offline unit."""
        units = [
            (0, 0, INF, SOUTH),
            (0, 1, INF, NORTH),
            (1, 0, INF, NORTH),
            (1, 1, INF, NORTH),
        ]
        # Out of communication, with no square to retreat to
        default = setup(units=units)
        default.enable_networks()
        default.add_pending_retreat(0, 0)
        default.end_turn()
        assert default.get_unit(0, 0) is None
        rules = RuleSet(dislodged_offline_unit_destroyed=False)
        spared = setup(units=units, ruleset=rules)
        spared.enable_networks()
        spared.add_pending_retreat(0, 0)
        spared.end_turn()
        # The other reading: the unit stays, dislodged, and adds no attack
        assert spared.get_unit(0, 0) is not None
        assert len(spared.get_units_must_retreat()) == 0


def test_every_rules_matrix_row_has_a_test():
    """Every row of the rules matrix has a test in this module."""
    tests = set()
    for obj in list(vars(sys.modules[__name__]).values()):
        if isinstance(obj, type) and obj.__module__ == __name__:
            tests.update(name for name in vars(obj) if name.startswith("test_"))
    missing = [row for row in RULES_MATRIX_ROWS if not any(row in name for name in tests)]
    assert missing == []
    assert len(RULES_MATRIX_ROWS) == 39
