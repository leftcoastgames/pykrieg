A Game of War 

Designed by Guy Debord 


1. Overview 

A Game of War is a strategy game for two players (North and South) simulating military conflict. Unlike Chess, the focus is not just on capturing pieces, but on maintaining a Lines of Communication (LOC) network. 

The Objective: Destroy the enemy by achieving one of the victory conditions (listed in Section 8). 


2. The Battlefield 

The game is played on a grid of 500 squares (20 x 25). The board is divided into North and South territories. Each territory contains: 

     1 Mountain Range: 9 squares of impassable terrain.
     1 Mountain Pass: Allows travel through mountains.
     2 Arsenals: The immobile power sources for your communications.
     3 Fortresses: Defensive structures.
     

Terrain Rules: 

     Mountains: Impassable. They block movement, attacks, and Lines of Communication.
     Mountain Passes: Traversable. They do not block Lines of Communication. They provide a +2 Defense bonus to the occupyinng unit.
     Fortresses: Traversable. They do not block Lines of Communication. They are neutral (any unit can occupy them). They provide a +4 Defense bonus to the occupying unit. Fortresses cannot be destroyed.
          Terrain bonuses apply only when the unit occupying the terrain is the target of the attack. If a unit on a Fortress or Pass is supporting the defense of another unit, it uses its base Defense stat and does not apply the terrain bonus.
     

3. Lines of Communication (The Network) 

This is the game's most critical mechanic. Your units rely on a "network" to function. 

     The Source: Your two Arsenals radiate Lines of Communication vertically, horizontally, and diagonally (45º).
     Relays: You have mobile Relay units that can reflect/extend these lines.
     Staying Online: A unit is considered "Online" if it is in direct connection with an Arsenal or is adjacent to a friendly unit that is Online.
     Going Offline: If a unit is not connected, it goes "Offline."
         Offline Units: Cannot move, cannot attack, and cannot defend themselves (they have 0 defense).
         Exception: An offline unit still receives defensive support from friendly units that are in communication and within range.
         Relays: Unlike other units, Relays are always treated as Online, and can always move.  However, they can only bring other units online if they are connected to the communication network.
         RULE OPTION `adjacency_relay_propagation` (off): In the rare case that a unit in communication is adjacent to a relay that is not on any line of communication, the relay is activated by the adjacency rule. pykrieg used to let that relay spread lines of its own; Debord's rules do not say whether it does, so it is now a rule option, off by default. See Section 9.
      
Blocking the Network:
Lines of Communication are blocked by Mountains and Enemy Units. 

     Note: Lines are not blocked by Mountain Passes.
     

4. Units & Stats 

Each player starts with the same force. All stats are listed as Attack / Defense / Movement / Range. 

Headquarters 

     Arsenal: Immobile. No Defense. Radiates communication.
         Special Rule: An enemy destroys your Arsenal simply by moving onto it (if empty). This counts as the attack for that turn.
        
    Communication Units 

     Relay: Atk 0 / Def 1 / Move 1 / Range 0.
     Swift Relay: Atk 0 / Def 1 / Move 2 / Range 0.
     
Combat Units 

     Infantry (x9): Atk 4 / Def 6 / Move 1 / Range 2.
         Sturdy and reliable.
         
     Cavalry (x4): Atk 4 / Def 5 / Move 2 / Range 2.
         Fast. Special Ability: Charge.
         
     Cannon (x1): Atk 5 / Def 8 / Move 1 / Range 3.
         Slow but long-ranged and hard to kill.
         
     Swift Cannon (x1): Atk 5 / Def 8 / Move 2 / Range 3.
         A faster version of the Cannon.
         
     
5. Setup 

    Each player places their units freely within their own territory. 
    Opponent set-ups are hidden until the game begins. 
    Roll a die to determine who moves first. 


6. Turn Sequence 

A turn consists of two phases: Movement and Combat. 

A. Movement Phase 

     The player may move up to 5 units per turn.
     You may move fewer than 5.
     A unit cannot move more than once per turn.
     Mounted Units (Cavalry, Swift Cannon, Swift Relay): If they move out of their lines of communication, they stop on the first square they enter in which they go offline.     


B. Combat Phase 

     The player may perform 1 Attack per turn.
     Attacking is optional.
     You may attack any enemy unit within range.
     Line of Sight: Attacks and defensive support can pass through friendly units, but are blocked by enemy units.
     
How Attack & Defense Work:
Combat is calculated by comparing power numbers along straight lines (vertical, horizontal, or diagonal). 

    Calculate Attack Power: Sum the Attack stats of all your units in a direct line with the target enemy unit. 
    Calculate Defense Power: Sum the Defense stats of all enemy units in a direct line supporting the target. 
    Compare the Totals:
         Offense ≤ Defense: The attack fails. The unit is secure.
         Offense = Defense + 1: Forced Retreat. The defender must move that unit at the start of their next turn; the retreat is the first move of that turn and counts as one of the five. The retreated unit adds no attack power for the rest of that turn. If there is no valid square to retreat to, the unit is captured (destroyed).
         Offense ≥ Defense + 2: Capture. The defending unit is destroyed immediately.
          
Cavalry Charge: 

     If a Cavalry unit is adjacent to the target, its Attack power increases from 4 to 7.
     Up to four Cavalry in a line can stack this bonus, raising the total attack up to 28.
     

7. Special Rules & Restrictions 

     Occupation: Only one unit may occupy a square at a time (Arsenals, Fortresses, and Passes included).
     Cavalry Restrictions:
         Cavalry cannot charge if the target is in a Fortress or Mountain Pass.
         Cavalry cannot charge if they are currently inside a Fortress.
         Cavalry can charge if they are inside a Mountain Pass.
         A charge line cannot pass through a Cavalry unit occupying a Fortress (as that unit cannot charge), effectively breaking the formation. A charge line may pass through a Cavalry unit occupying a Mountain Pass.
         
     
8. Summary of Victory 

To win the game, you must completely destroy the enemy's capacity to fight. You win instantly if you accomplish one of the following: 

    Total Annihilation: You destroy the last of your opponent's units. 
    Network Collapse: None of your opponent's units are online, or you destroy both of their arsenals.
    Surrender: Your opponent declares you the victor. 

9. Rule options

Debord's rules leave a few points open to interpretation, or pykrieg once read them another way. Each one is a named option with a default. A game is played under the options its board was created with, and a saved game keeps them. Every option is pinned by a test in `tests/test_conformance.py`.

     `adjacency_relay_propagation` (off)
         Whether a relay that was activated only by adjacency to a unit in communication spreads lines of communication of its own.
     `adjacency_through_relays` (on)
         Whether a communications unit passes communication on to the units next to it. The rules say "each fighting unit remains in communication with any other fighting units of its own army which are in contact with it", and then that communication "extends in this fashion to all units of the same army".
     `fortress_cavalry_breaks_charge` (on)
         Whether a cavalry unit in a fortress, which cannot charge, breaks the charge of the column behind it.
     `relay_may_enter_enemy_arsenal` (on)
         Whether a communications unit may enter an enemy arsenal. It never destroys the arsenal by doing so.
     `dislodged_offline_unit_destroyed` (on)
         What becomes of a dislodged unit that is out of communication while a square is free: destroyed like a unit with no square to retreat to (on), or it stays where it is and adds no attack power that turn (off).

Setting an option:

```python
from pykrieg import Board, RuleSet

board = Board(ruleset=RuleSet(adjacency_relay_propagation=True))
board.set_rule("fortress_cavalry_breaks_charge", False)   # the same, by name
```

Where the rules are quoted, the wording is Donald Nicholson-Smith's translation of Debord's "The Rules of the Game of War".