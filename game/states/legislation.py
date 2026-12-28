import logging
logger = logging.getLogger(__name__)
from dataclasses import dataclass

@dataclass
class Law:
    id: int
    name: str
    position: int

@dataclass
class Election:
    """Shows the position of the current voting area"""
    proponents: dict[str,list[int]] # {"Faction":(cubes, influence)}
    opponents: dict[str,list[int]] # {"Faction":(cubes, influence)}
