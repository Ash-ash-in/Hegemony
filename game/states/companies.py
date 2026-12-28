import logging
from typing import Any
logger = logging.getLogger(__name__)
from dataclasses import dataclass

from game.states.workers import Worker
from game.assets.references import industries
from game.assets.helpers import ClassMethodError

class Company:
    def __init__(
        self,
        card_id: str,
        comp_id: str,
        name: str,
        faction: str,
        industry: str,
        cost: int,
        base_production: int,
        bonus_production: int,
        wages: dict[str, int] | None, # eg. 'L1': 5,
        wage_level: str | None,
        worker_requirements: list[dict[str,str]], # eg. 1: {'faction': 'Working Class', 'skill': 'Luxury'}
        ):
        self.__card_id = card_id
        self.__comp_id = comp_id
        self._name = name
        self._faction = faction
        self._industry = industry
        self._cost = cost
        self._base_production = base_production
        self._bonus_production = bonus_production
        self._wages = wages
        self._wage_level = wage_level
        self._worker_requirements = worker_requirements
        self._workers: list[Worker | None] = []
        self._in_play: bool = False
        self._active: bool = False
        self._striking: bool = False
        self._committed: bool = False
        self._bonus_active: bool = False

    def __repr__(self) -> str:
        return f"{self.name}: {self.faction} company with {len(self.worker_requirements)} worker slots. Produces {self.production} {industries[self.industry]}"

    ### Attributes ###
    @property
    def name(self) -> str:
        return self._name
    @property
    def faction(self) -> str:
        return self._faction
    @property
    def industry(self) -> str:
        return self._industry
    @property
    def cost(self) -> int:
        return self._cost
    @property
    def base_production(self) -> int:
        return self._base_production
    @property
    def production(self) -> int:
        if self._bonus_active:
            return self._base_production + self._bonus_production
        return self._base_production
    @property
    def bonus_production(self) -> int:
        return self._bonus_production
    @property
    def wages(self) -> dict | None:
        return self._wages
    @property
    def worker_requirements(self) -> list:
        return self._worker_requirements
    @property
    def workers(self) -> list:
        return self._workers
    @property
    def card_id(self) -> str:
        return self.__card_id
    @property
    def comp_id(self) -> str:
        return self.__comp_id
    @property
    def in_play(self) -> bool:
        return self._in_play
    @property
    def active(self) -> bool:
        return self._active
    @property
    def staffed(self) -> bool:
        if len(self._workers) > 0:
            return True
        return False
    @property
    def bonus_active(self) -> bool:
        return self._bonus_active
    @property
    def striking(self) -> bool:
        return self._striking

    ### Internal Methods ###

    ### External Methods ###
    def is_active(self) -> bool:
        if not self._in_play:
            return False
        if self._wages is None:
            return True
        if self._striking:
            return False
        if len(self._workers) == 0:
            return False
        return True

    def update_active(self) -> None:
        self._active = self.is_active()

    def put_in_play(self) -> str:
        if self._in_play:
            raise ValueError(f"{self._name} already in play")
        self._in_play = True
        self.update_active()
        return f"{self._name} in play."

    def remove_from_play(self) -> str:
        if len(self._workers) == 0:
            raise ClassMethodError("Company still has workers")
        self._in_play = False
        self.update_active()
        return f"{self._name} no longer in play"

    def set_wages(self, new_level: str) -> str:
        if self._wages is None:
            raise TypeError(f"{self._name} has no wage levels")
        if new_level == self._wage_level:
            raise ValueError(f"Wage already at {new_level}")
        if new_level not in self._wages.keys():
            raise ValueError(f"Wage level '{new_level}' not recognised")
        self._wage_level = new_level
        self.update_active()
        return f"Set {self._name} wages to {new_level} (${self._wages[new_level]})"

    def start_strike(self) -> str:
        if self._wages == None:
            raise TypeError("Cannot strike automated companies")
        if self._committed:
            raise ValueError("Cannot strike when workers are committed")
        if self._wage_level == "L3":
            raise ValueError("Cannot strike when wages are at maximum")
        if (len(self._workers) == 0) or (self._workers[-1] is not None and self._workers[-1].faction != "Working Class"):
            raise IndexError("Cannot strike where working class workers are not hired")
        if self._striking:
            raise ValueError("Company is already striking")
        self._striking = True
        self.update_active()
        return f"Strike started at {self._name}"

    def end_strike(self) -> str:
        if not self._striking:
            raise ValueError("Company is not on strike")
        self._striking = False
        self.update_active()
        return f"Strike ended at {self._name}"

    def automate(self) -> str:
        if self._bonus_active:
            raise ValueError("Production bonus is already active")
        if self._bonus_production == 0:
            raise AttributeError(f"{self._name} cannot be automated")
        if len(self._worker_requirements) > 0 and \
             self._worker_requirements[-1]["faction"] != self._worker_requirements[0]["faction"]:
            raise AttributeError(f"{self._name} needs a supporting worker for bonus and cannot be automated")
        self._bonus_active = True
        return f"{self._name} is now automated"

    def change_owner(self, old_faction, new_faction) -> str:
        if self._faction != old_faction:
            raise ValueError(f"{old_faction} does not own {self._name}")
        self._faction = new_faction
        return f"{self._name} transfered to {new_faction}"
        

@dataclass
class Union:
    """
    Unions are basically independent worker slots
    
    They have basic internal checks for when workers are assigned, 
    but cannot see the wider gamestate. 

    Worker assignment/unassignment should always follow a worker count validity check
    """
    industry: str
    occupant: Worker | None
    active: bool = False

    def assign_worker(self, worker: Worker) -> str:
        if self.occupant is not None:
            raise Exception("Cannot assign worker to occupied union")
        if worker.skill != self.industry:
            raise Exception(f"{worker.skill} worker assigned to {self.industry} union")
        if worker.faction != "Working Class":
            raise Exception("Middle Class worker assigned to union")
        self.occupant = worker
        self.active = True
        return f"{self.industry} union now active"

    def unassign_worker(self):
        if self.occupant is None:
            raise ValueError("Union is not active")
        self.occupant = None
        self.active = False
        return