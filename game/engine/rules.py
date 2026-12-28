import logging
logger = logging.getLogger(__name__)
from dataclasses import dataclass

from game.states.players import Player, WorkingClass, MiddleClass, Capitalists, CompanySlot
from game.states.gamestate import GameState
from game.assets.messages import ActionResult
from game.assets import references as refs
from game.assets import classes as c
from game.assets.helpers import positive

class CheckException(Exception):
    def __init__(self):
        super().__init__("Rules check failed when attempting to resolve")

@dataclass
class CheckResponse:
    """Contains all the information that would allow an agent to successfully complete this action"""
    validity: bool
    tooltip: str

@dataclass
class PointAssign:
    """Handles positive and negative adjustment in victory points"""

    @staticmethod
    def check(gamestate: GameState, player: Player, amount: int) -> CheckResponse:
        # Basic check flow
        if refs.faction_instantiate_order.index(player.faction) > gamestate.player_count - 1:
            raise ValueError('Only active players in the game can receive points')
        return CheckResponse(True, '')

    @staticmethod
    def resolve(gamestate: GameState, player: Player, amount: int) -> ActionResult:
        # Confirm validity
        check = PointAssign.check(gamestate, player, amount)
        if not check.validity:
            raise CheckException()
        # Execute
        log = [player.add_victory_points(amount)]
        logger.info(*log)
        return ActionResult(log)


@dataclass
class PayBank:

    @staticmethod
    def check(payer: Player, amount: int, cap_first: bool = False) -> CheckResponse:
         # Basic check flow
        positive(amount)
        if payer.money < amount:
            # For senders with insufficient funds:
            return CheckResponse(False, f"Cannot afford to pay ${amount}. {payer.faction} has ${payer.money}")      
        return CheckResponse(True, "")

    @staticmethod
    def resolve(payer: Player, amount: int, cap_first: bool = False) -> ActionResult:
        # Confirm validity
        check = PayBank.check(payer,amount, cap_first)
        if not check.validity:
            raise CheckException()
        # Execute
        if payer.faction == "Capitalists" and cap_first:
            if not isinstance(payer, Capitalists):
                raise ValueError("Capitalist faction has incorrect class")
            log = [payer.remove_capital(amount)]
        else:
            log = [payer.remove_money(amount)]           
        logger.info(*log)
        return ActionResult(log)


@dataclass
class ChargeBank:

    @staticmethod
    def check(recipient: Player, amount: int, cap_first: bool = False):
        positive(amount)
        return CheckResponse(True, "")

    @staticmethod
    def resolve(recipient: Player, amount: int, cap_first: bool = False):
        # Confirm validity
        check = ChargeBank.check(recipient, amount, cap_first)
        if not check.validity:
            raise CheckException()  
        if recipient.faction == "Capitalists" and cap_first:
            if not isinstance(recipient, Capitalists):
                raise ValueError("Capitalist faction has incorrect class")
            log = [recipient.add_capital(amount)]
        else:
            log = [recipient.add_money(amount)]
        logger.info(*log)
        return ActionResult(log)


@dataclass
class WorkerSpawn:
    """
    Handles birthing workers from the pool to the unemployment area.
    There is no room for ambiguity, it needs to receive a class and skill to function.
    """

    @staticmethod
    def check(gamestate: GameState, player: WorkingClass | MiddleClass, skill: str) -> CheckResponse:
        # Check class
        if player.faction not in refs.factions_with_population:
           raise AttributeError(f'{player.faction} does not have workers')
        if player.faction == 'Middle Class' and gamestate.player_count < 3:
            raise IndexError(f'{player.faction} is not in the game')
        if len(gamestate.worker_pool[player.faction]) == 0:
            return CheckResponse(False, 'No workers available for this faction')

        # Check skill
        found = False
        for worker in gamestate.worker_pool[player.faction]:
            if worker.skill == skill:
                found = True
                break
        if not found:
            return CheckResponse(False, 'Worker of requested skill and class unavailable')
        return CheckResponse(True, '')

    @staticmethod
    def resolve(gamestate: GameState, player: WorkingClass | MiddleClass, skill: str) -> ActionResult:
        """
        Spawn the worker into the unemployment area. 
        Updates player's population.
        """
        # Confirm validity
        check = WorkerSpawn.check(gamestate, player, skill)
        if not check.validity:
            raise CheckException()
        
        ### Execute ###
        changes = []
        # Find the worker and remove from pool
        worker = None
        for candidate in gamestate.worker_pool[player.faction]:
            if candidate.skill == skill:
                worker = candidate
                gamestate.worker_pool[player.faction].remove(worker)
                logger.debug("Worker removed from worker_pool")
                break
        if worker is None:
            raise TypeError("worker not found and _WorkerSpawn.check failed to detect")
        # Add to unemployment area and update player's population
        gamestate.unemployed_workers[player.faction].append(worker)
        changes.append(f'{player.faction} {worker.skill} worker spawned in unemployment area')
        changes.append(player.add_population())
        logger.info(*changes)
        return ActionResult(changes)

@dataclass
class WorkerHire:
    """
    Moves a worker from the unemployment area to a company
    
    This handles the movement of a specific worker to a specific slot. 
    It does not check if this is wise.
    It does not check if this would result in a fully staffed company.
    It does not check if this would cause the source companies to become inactive.
    Handles checks related to worker skill and class.
    """

    @staticmethod
    def check(gamestate: GameState, worker: c.Worker, target_companyslot: CompanySlot, target_slot: int) -> CheckResponse:
        """
        ### Args
        source_company: Company | list (for company or unemployment_area)
        source_slot: int
        target_company: Company
        target_slot: int
        """
        # Validation flow
        if target_companyslot.company is None:
            return CheckResponse(False,"Slot has no company")
        if target_companyslot.workers[target_slot] is not None:
            return CheckResponse(False, "Slot already occupied")
        if worker not in gamestate.unemployed_workers[worker.faction]:
            return CheckResponse(False, "Worker is not currently unemployed")
        target_class = target_companyslot.company.worker_requirements[target_slot]["faction"]
        target_skill = target_companyslot.company.worker_requirements[target_slot]["skill"]
        if worker.faction != target_class and target_class != 'Any':
            return CheckResponse(False, "Worker class not suitable for slot")
        if worker.skill != target_skill and target_skill != 'Any':
            return CheckResponse(False, "Worker does not have the appropriate skill")
        return CheckResponse(True, "")

    @staticmethod
    def resolve(gamestate: GameState, worker: c.Worker, target_companyslot: CompanySlot, target_slot: int) -> ActionResult:
        """
        ### Args
        source_company: Company
        source_slot: int
        target_company: Company
        target_slot: int
        """
        ### Validation check
        if not WorkerHire.check(gamestate, worker, target_companyslot, target_slot).validity:
            raise CheckException()
        if target_companyslot.company is None:
            raise TypeError("Target slot is empty but check passed")

        ### Execute
        changes = []
        # Remove worker from unemplyment area
        gamestate.unemployed_workers[worker.faction].remove(worker)
        changes.append("Worker removed from unemployment area")

        # Add to new slot
        target_companyslot.workers[target_slot] = worker
        changes.append(f"Worker added to {target_companyslot.company.name} in worker slot {target_slot}")
        logger.info(*changes)
        return ActionResult(changes)

@dataclass
class RemoveLoan:

    @staticmethod
    def check(player: Player) -> CheckResponse:
        # Basic check flow
        if player.loans <= 0:
            return CheckResponse(False, "Player has no loans")
        return PayBank.check(player, 50, True)
    
    @staticmethod
    def resolve(player: Player) -> ActionResult:
        # Confirm validity
        check = RemoveLoan.check(player)
        if not check.validity:
            raise CheckException()
        # Enact
        changes = [player.remove_loan()]
        logger.info(*changes)
        return ActionResult(changes)

@dataclass
class CompanyFound:
    """
    Puts a company from one player's market onto the board
    
    This handles the physical aspects of putting the card in place, 
    but does not involve any exchange of money or assignment of workers.
    """
        
    @staticmethod
    def check(player: Player, gamestate: GameState, company: c.Company) -> CheckResponse:

        if company not in player.market:
            return CheckResponse(False, "Company is not in the player's hand")

        # Look for a free slot if not passed
        free_slot = -1
        for i in range(len(gamestate.companies[player.faction])):
            if gamestate.companies[player.faction][i].company is None:
                free_slot = i
                break
        if free_slot == -1:
            return CheckResponse(False, "No company slots free")
        return CheckResponse(True, "")

    @staticmethod
    def resolve(player: Player, gamestate: GameState, company: c.Company) -> ActionResult:
        # Validation check
        if not CompanyFound.check(player, gamestate, company).validity:
            raise CheckException()
        
        ### Execute ###
        changes = []
        # Point to slot
        slot = None
        slotnum = -1
        for i in range(len(gamestate.companies[player.faction])):
            if gamestate.companies[player.faction][i].company is None:
                slotnum = i
                slot = gamestate.companies[player.faction][i]
                break
        if slotnum == -1:
            raise IndexError("Company slot could not be found, but check already passed.")
        if slot is None:
            raise TypeError("company slot not found, _CompanyFound.check() failed to detect")

        # Remove card from market
        changes.append(player.remove_company_from_market(company))

        # Put company in slot
        slot.company = company
        changes.append(f'{company.name} founded in {player.faction} company slot {slotnum}')

        # Update CompanySlot's workers list
        worker_count = len(company.worker_requirements)
        for i in range(worker_count):
            slot.workers.append(None)
        logger.debug(*changes)
        logger.debug(f"{worker_count} empty worker slots founded in CompanySlot.workers")

        return ActionResult(changes)


