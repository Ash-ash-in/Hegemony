import logging
logger = logging.getLogger(__name__)
from dataclasses import dataclass
from abc import abstractmethod

from game.assets import references as refs
from game.states.companies import Company
from game.assets.helpers import positive, ClassMethodError

@dataclass
class Storage:
    resource: str
    capacity: int
    amount: int

@dataclass
class GoodsAndServices:
    resource: str
    amount: str

# @dataclass
# class CompanySlot:
#     """
#     The main element to interact with companies and workers.
#     References to companies and workers are held as attributes while they are placed here,
#     and are simply removed when they are not.

#     These are instantiated when the gamestate is first created, and are only modified from then on.

#     The validation checks only maintain internal consistency and are a last resort, 
#     real validity should take place at the rules layer
#     """
#     from game.assets.classes import Company, Worker
#     faction: str
#     company: Company | None
#     workers: list[Worker | None]
#     wage: int
#     bonus_active: bool
#     committed: bool
#     strike: bool
    
#     def __init__(
#                 self,
#                 faction: str
#             ):
#         self.faction = faction # Name of faction owning the slot
#         self.company = None
#         self.workers = []
#         self.wage = 0
#         self.bonus_active = False
#         self.committed = False
#         self.strike = False

#     def __repr__(self) -> str:
#         return f"Company: ({self.company}). Workers: {self.workers}"

#     def validate(self):
#     # Quicky Validity Checks to check internal rules. 
#     # Cannot prove all rules are met.
#     # Could benefit from extra check.
#         if self.company is not None:
#             # Wages
#             if self.company.wages is None:
#                 if self.wage != 0:
#                     raise Exception("Company does not have wages, value should be set to 0")
#             else:
#                 if self.wage < 1 or self.wage > 3:
#                     raise Exception("Companies with wages should be between 1 and 3")
#             # Bonus Production
#             if self.company.production_bonus == 0 and self.bonus_active:
#                 raise Exception("Company has no production bonus, yet was passed as true")
#             # Workers
#             if self.workers is not None:
#                 if len(self.company.worker_requirements.keys()) != len(self.workers):
#                     raise Exception(f"Number of workers positions passed ({len(self.workers)}) does not match number of slots in company ({len(self.company.worker_requirements.keys())})")
#                 if self.company.faction == "Middle Class" and self.bonus_active and self.workers[-1] is None:
#                     raise Exception("Middle Class company production bonus is active without worker")                                                              
#             # Strikes
#             if self.strike and not self.committed:
#                 raise Exception("Striking workers but be committed")

class Player():
    """
    Player contains all the information unique to a player

    It is stored in the Gamestate
    """
    ### Init ### 
    def __init__(
            self,
            faction: str
        ):
        self._faction = faction
        self._victory_points = 0
        self._money = 0
        self._loans = 0
        self._influence = 0
        self._market = []
        self._deck = [] # Setup later
        self._hand = []

    ### Attributes ###
    @property
    def faction(self) -> str:
        return self._faction
    @property
    def victory_points(self) -> int:
        return self._victory_points
    @property
    def money(self) -> int:
        return self._money
    @property
    def loans(self) -> int:
        return self._loans 
    @property
    def influence(self) -> int:
        return self._influence
    @property
    def market(self) -> list:
        return self._market
    @property
    def deck(self) -> list:
        return self._deck
    @property
    def hand(self) -> list:
        return self._hand
    

    ### Methods ###
    def to_dict(self) -> dict:
        return {k.lstrip('_'): v for k, v in vars(self).items()}

    def add_victory_points(self, points):
        """This will add or subtract points from the player.
        If subtracting more than they have, value is set to 0 without failing"""

        if points < 0 and self._victory_points < -1 * points:
            self._victory_points = 0
        else:
            self._victory_points += points
        return f"Changed {self.faction}'s victory points by {points}.\nCurrent points: {self._victory_points}"

    def add_money(self, amount):
        positive(amount)
        self._money += amount
        return f"Added ${amount} to {self._faction}. \nNew total: {self._money}"

    def remove_money(self, amount):
        positive(amount)
        self._money -= amount
        return f"Removed ${amount} from {self._faction}. \nNew total: {self._money}"

    def add_loan(self):
        self._loans += 1
        return f"Added loan to {self._faction}. \nTotal loans: {self._loans}"
    
    def remove_loan(self):
        if self._loans > 1:
            raise ClassMethodError("No loans to remove. Player class method failure - check relevant rule")
        self._loans -= 1
        return f"Removed loan from {self._faction}. \nRemaining loans: {self._loans}"

    def add_company_to_market(self, card: Company):
        if card.faction != self.faction:
            raise ClassMethodError(f"Company does not belong to {self.faction}. Player class method failure.")
        self._market.append(card)
        return f"Added company to {self._faction}'s market. \nMarket size: {len(self._market)}"

    def remove_company_from_market(self, card: Company):
        if card not in self._market:
            raise ClassMethodError(f"Company not in {self.faction}'s market")
        self._market.remove(card)
        return f"Removed {card.name} from {self._faction}'s market. \nRemaining market size: {len(self._market)}"

class PopulationMixin:    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Starting resources (excluding money)
        self._goods_and_services = {}
        for resource in refs.default_resources.keys():
            self._goods_and_services[resource] = 0
        self._goods_and_services["Influence"] = 1
        # Population & Prosperity
        self._population_track = 0
        self._population = self._update_population()
        self._prosperity_track = 0
        self._prosperity = self._update_prosperity()

    ### Attributes ###
    @property
    def goods_and_services(self) -> dict:
        return self._goods_and_services
    @property
    def food_gs(self) -> int:
        return self._goods_and_services["Food"]
    @property
    def luxiries_gs(self) -> int:
        return self._goods_and_services["Luxuries"]
    @property
    def health_gs(self) -> int:
        return self._goods_and_services["Health"]
    @property
    def education_gs(self) -> int:
        return self._goods_and_services["Education"]
    @property
    def population(self) -> int:
        return self._population
    @property
    def population_track(self) -> int:
        return self._population_track
    @property
    def prosperity(self) -> int:
        return self._prosperity
    @property
    def prosperity_track(self) -> int:
        return self._prosperity_track
        
    ### Internal Methods ###
    def _update_population(self) -> int:
        pt = self._population_track
        if pt < 30 and pt > 9:
            population = pt // 3
        elif pt >= 30:
            population = 10
        else:
            population = 3
        return population

    @abstractmethod
    def _update_prosperity(self) -> int:
        pass

    ### External Methods ###
    def add_population(self) -> str:
        old_pop = self._population
        self._population_track += 1
        self._update_population()
        if old_pop != self._population:
            suffix = "Population increased to"
        else:
            suffix = "Population remains at"
        return f"Added 1 to {getattr(self, "_faction")} population track.\n{suffix} {self._population}"
    
    def remove_population(self) -> str:
        if self._population_track == 0:
            raise ClassMethodError('Population already at 0')
        old_pop = self._population
        self._population_track -= 1
        self._update_population()
        if old_pop != self._population:
            suffix = "Population decreased to"
        else:
            suffix = "Population remains at"
        return f"Removed 1 from {getattr(self, "_faction")} population track.\n{suffix} {self._population}"

    def add_prosperity(self) -> str:
        """Increases prosperity by 1. Does not fail if prosperity is at 10"""
        if self._prosperity_track == 10:
            return f"{getattr(self, "_faction")} prosperity cannot go any higher"
        self._prosperity_track += 1
        self._update_prosperity()
        return f"Increased {getattr(self, "_faction")}'s prosperity.\nProsperity: {self._prosperity}"

    def remove_prosperity(self):
        if self._prosperity_track == 0:
            return f"{getattr(self, "_faction")} prosperity cannot go any lower"
        self._prosperity_track -= 1
        self._update_prosperity()
        return f"Decreased {getattr(self, "_faction")}'s prosperity.\nProsperity: {self._prosperity}"


class StorageMixin:
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._extra_storage = {r: False for r in refs.default_resources}
        self._storage = {}
        for resource in refs.default_resources.keys():
            self._storage[resource] = Storage(
                resource,
                8 if resource == "Food" else 12,
                0
            )

    ### Attributes ###
    @property
    def food_storage(self) -> int:
        return self._storage["Food"]
    @property
    def luxuries_storage(self) -> int:
        return self._storage["Luxuries"]
    @property
    def education_storage(self) -> int:
        return self._storage["Education"]
    @property
    def healthcare_storage(self) -> int:
        return self._storage["Healthcare"]
    @property
    def storage(self) -> dict:
        return self._storage
    @property
    def extra_storage(self) -> dict[str, bool]:
        return self._extra_storage
    
    def buy_storage(self, resource: str) -> str:
        """Adds one storage and expands capacity for a resource"""
        # Validation
        if resource not in refs.default_resources.keys():
            raise ValueError(f"{resource} is not a valid resource for building storage")
        if self._extra_storage[resource]:
            raise ValueError(f"{resource} extra storage already exists")
        if getattr(self, "_faction") == "State":
            raise ClassMethodError("State cannot buy storage")
        # Transformation
        self._extra_storage[resource] = True
        self._storage[resource].capacity += 8 if resource == "Food" else 12

        return f"{getattr(self, "_faction")} added extra {resource} storage"

    def add_to_storage(self, resource: str, amount: int) -> str:
        """Adds amount to resource, wasting any excess above capacity"""
        if resource not in self._storage.keys():
            raise IndexError(f"{resource} has no storage")
        positive(amount)
        st = self._storage[resource]
        if st.amount + amount > st.capacity:
            wasted = amount - (st.capacity - st.amount)
            st.amount = st.capacity
            return f"Added {amount} to {resource} storage, but wasted {wasted}."
        else:
            st.amount += amount
            return f"Add {amount} to {resource} storage."

    def remove_from_storage(self, resource: str, amount: int) -> str:
        """Removes amount from resource. Throws exception if not enough"""
        if resource not in self._storage.keys():
            raise IndexError(f"{resource} has no storage")
        positive(amount)
        st = self._storage[resource]
        if amount > st.amount:
            raise ValueError(f"Not enough {resource} in storage")
        st.amount -= amount
        return f"Removed {amount} from {resource} storage."


class WorkingClass(PopulationMixin, Player):
    def __init__(self,faction: str = "Working Class"):
        super().__init__(faction)
        self._strike_tokens = 7
        self._money = 30

    ### Attributes ###
    @property
    def strike_tokens(self) -> int:
        return self._strike_tokens 

    ### Internal Methods ###
    def _update_prosperity(self) -> int:
        """Simple pass through - required by PopulationMixin"""
        return self._prosperity 

    ### External Methods ###
    

class MiddleClass(PopulationMixin, StorageMixin, Player):
    def __init__(self, faction: str = "Middle Class"):
        super().__init__(faction)
        self._money = 40
        self._storage["Food"].amount = 1
        self._storage["Health"].amount = 1

    ### Attributes ###
    # No unique attributes
    
    ### Internal Methods ###

    def _update_prosperity(self):
        """Changes prosperity based on the tracker and returns the prosperity. 
        Required by PopulationMixin."""
        prosperity_tracker = [0,1,2,3,4,5,5,6,6,7,7]
        self._prosperity = prosperity_tracker[self._prosperity_track]
        return self._prosperity
    
    ### External Methods ###   
    

class Capitalists(StorageMixin, Player):
    def __init__(self, faction: str = "Capitalists"):
        super().__init__(faction)
        self._revenue = 0
        self._capital = 0
        self._free_trade_zone = {
            "Food": Storage("Food", 8, 0),
            "Luxuries": Storage("Luxuries", 12, 0)
        }
        self._machinery_tokens = 6

    ### Attributes ###
    @property
    def revenue(self) -> int:
        return self._revenue
    @property
    def capital(self) -> int:
        return self._capital
    @property # Overwrites parent property
    def money(self) -> int:
        return self._revenue + self._capital
    @property
    def free_trade_zone(self) -> dict:
        return self._free_trade_zone
    @property
    def machinery_tokens(self) -> int:
        return self._machinery_tokens

    ### External Methods ###
    def add_money(self, amount) -> str:
        positive(amount)
        self._revenue += amount
        return f"Added ${amount} to revenue. \nNew total: {self._revenue}"

    def remove_money(self, amount) -> str:
        positive(amount)
        if self.money < amount:
            raise ClassMethodError("Player does not have enough money")
        if self._revenue < amount:
            self._capital -= amount - self._revenue
            self._revenue = 0
            return f"Removed {amount} from {self._faction} - excess taken from capital."
        else:
            self._revenue -= amount
            return f"Removed {amount} from {self.faction}"

    def add_capital(self, amount) -> str:
        positive(amount)
        self._capital += amount
        return f"Added ${amount} to capital. \nNew total: {self._capital}"

    def remove_capital(self, amount) -> str:
        positive(amount)
        if self.money < amount:
            raise ClassMethodError("Player does not have enough money")
        if self._revenue < amount:
            self._revenue -= amount - self._capital
            self._capital = 0
            return f"Removed {amount} from {self._faction}'s capital - excess taken from revenue."
        else:
            self._capital -= amount
            return f"Removed {amount} from {self.faction}'s capital"


class NPCState(StorageMixin, Player): 
    def __init__(self, faction: str = "State"):
        logger.debug("Creating NPC State")
        super().__init__(faction)
        self._storage["Influence"] = Storage(
            "Influence",
            12,
            0
        )

    ### Attributes ###

    @property
    def food_storage(self) -> int:
        logger.error("NPC State cannot have food")
        return self._storage["Food"]
    @property
    def luxuries_storage(self) -> int:
        logger.error("NPC State cannot have luxuries")
        return self._storage["Luxuries"]
    @property
    def education_storage(self) -> int:
        return self._storage["Education"]
    @property
    def healthcare_storage(self) -> int:
        return self._storage["Healthcare"]
    @property
    def storage(self) -> dict:
        return self._storage
    @property
    def influence(self) -> int:
        logger.error("NPC State cannot have its own influence")
        return self._influence

    ### Internal Methods ###

class PlayerState(NPCState):
    def __init__(
            self,
            faction: str = "State",
            legitimacy: dict[str,int] = {"Working Class": 1, "Middle Class": 1, "Capitalists": 1}
        ):
        logger.debug("Creating Player State")
        super().__init__(faction)
        self._legitimacy = legitimacy
        self._legitimacy_tokens = {
            "Working Class": 6,
            "Middle Class": 6,
            "Capitalists": 6
            }

    @property
    def food_storage(self) -> int:
        return self._storage["Food"]
    @property
    def luxuries_storage(self) -> int:
        return self._storage["Luxuries"]
    @property
    def influence(self) -> int:
        return self._influence
    @property
    def legitmacy_tokens(self) -> dict:
        return self._legitimacy_tokens

