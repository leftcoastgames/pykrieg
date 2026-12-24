"""The shared type aliases — players, unit types and phases used across signatures.
Aliases only; no runtime behaviour of its own.
Signatures and mypy read these; constants.py holds the values they name.
"""

from typing import List, Optional, Tuple


# Type aliases for common coordinate and board representations
Coordinate = Tuple[int, int]
CoordinateString = str
SquareIndex = int

Player = str  # 'NORTH' or 'SOUTH'
Territory = str  # 'NORTH' or 'SOUTH'

UnitType = str  # 'INFANTRY', 'CAVALRY', 'CANNON', 'ARSENAL', 'RELAY', 'SWIFT_CANNON', 'SWIFT_RELAY'

BoardData = List[List[Optional[object]]]
