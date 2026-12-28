from dataclasses import dataclass
import logging
logger = logging.getLogger(__name__)
import inspect

from game.engine import rules as r
from game.states.gamestate import GameState
from game.states.players import Player, WorkingClass, MiddleClass
from game.assets.messages import CheckResponse, ActionResult


@dataclass    
class FreeAction:
    """
    Used by the DecisionContext to create a list of possible actions, which it will check for validity

    Args
        player: Player instance

    Returns
        dict (name: (classmethod, checkresponse)
    """
    
    @dataclass
    class RepayLoan:

        @staticmethod
        def check(gamestate: GameState, player: Player, args: dict = {}) -> CheckResponse:
            logger.debug('RepayLoan check called')

            # This has a simple intermediate step, so call that 
            return r._LoanRemove.check(player)

        @staticmethod
        def resolve(gamestate: GameState, player: Player, args: dict = {}) -> ActionResult:
            logger.debug('ReplayLoan resolve called')

            # Confirm validity
            check = FreeAction.RepayLoan.check(gamestate, player, args)
            if not check.validity:
                raise Exception("Invalid call to resolve loan repayment. Ensure validity check is being called prior and is working.")

            # This has a simple intermediate step, so call that 
            return r._LoanRemove.resolve(player)

@dataclass
class MainAction:

    @dataclass
    class TestAction1:
        """
        Sends 30 quid to the player. Don't forget to remove before training begins!
        """

        @staticmethod
        def context(gamestate: GameState, player: Player, parent) -> dict:
            """Builds the args for a successful call 
            These are made with the context layer for complex decisions 
            Otherwise a blank dictionary is returned""" 
            from game.context import Context
            if not isinstance(parent, Context):
                raise Exception("parent arg must be a Context instance")
            return {}

        @staticmethod
        def check(gamestate: GameState, player: Player, args: dict = {}) -> CheckResponse:
            check = r._MoneyTransfer.check(None, player, 30, False)
            if not check.validity:
                return CheckResponse(False, f"Money check failed: {check.tooltip}")
            return CheckResponse(True, '')
        
        @staticmethod
        def resolve(gamestate: GameState, player: Player, args: dict = {}) -> ActionResult:

            # Validity
            check = MainAction.TestAction1.check(gamestate, player, args)
            if not check.validity:
                raise Exception('Check failed when calling resolve')
            
            # Resolve
            result = r._MoneyTransfer.resolve(None, player, 30, False)
            return ActionResult(result.state_changes)

    @dataclass
    class TestAction2:
        """
        Adds a loan to a player. Don't forget to remove before training begins!
        """

        @staticmethod
        def context(gamestate: GameState, player: Player, parent) -> dict:
            """Builds the args for a successful call 
            These are made with the context layer for complex decisions 
            Otherwise a blank dictionary is returned""" 
            from game.context import Context
            if not isinstance(parent, Context):
                raise Exception("parent arg must be a Context instance")
            return {}

        @staticmethod
        def check(gamestate: GameState, player: Player, args: dict = {}) -> CheckResponse:
            logger.warning('Called MainAction.TestAction2.check()')
            return CheckResponse(True, '')
        
        @staticmethod
        def resolve(gamestate: GameState, player: Player, args: dict = {}) -> ActionResult:
            logger.warning('Called MainAction.TestAction2.resolve()')

            # Validity
            check = MainAction.TestAction2.check(gamestate, player, args)
            if not check.validity:
                raise Exception('Check failed when calling resolve')
            
            # Resolve
            player._take_loan()
            logger.info(f"{player.faction} took a loan.")
            state_changes = [f"{player.faction} took a loan."]
            return ActionResult(state_changes)





########################## Intermediate Rule Layer ###########################
### These rules handle functions of the system ###
### Or handle actions the require more than one simple rule to be checked ###
##############################################################################

@dataclass
class ImmigrationCardDraw:
    """
    Handles drawing of the card
    Spawning the worker
    Requesting the agent to choose if necessary
    """
    logger.debug("called ImmigrationCardDraw")

    @staticmethod
    def check(gamestate: GameState, player: Player):
        logger.debug("called ImmigrationCardDraw.check")
        if player.faction in ('State','Capitalists'):
            return CheckResponse(False, f"{player.faction} cannot draw immigration cards", "Intermediate", [])
        return CheckResponse(True, "")
    
    @staticmethod
    def resolve(gamestate: GameState, player: WorkingClass | MiddleClass):
        logger.debug("Called ImmigrationCardDraw.resolve")
        check = ImmigrationCardDraw.check(gamestate, player)
        if not check.validity:
            raise Exception("Invalid call to resolve immigration card. Ensure validity check is being called prior and is working.")
        changes = []

        # Draw a card
        card = gamestate.immigration_cards[0]
        gamestate.update_immigration_card # Moves the card to the back of the deck
        changes.append('Immigration card drawn')

        # Check if a worker of that skill is available
        if player.faction == 'Working Class':
            skill = card.WorkingClass[1]
        else:
            skill = card.MiddleClass[1]
        check = r._WorkerSpawn.check(gamestate, player, skill)

        # Request player decision if worker skill not available
        if not check.validity:
            logger.info(f"No {player.faction} worker available with skill: {skill}")

            # Handle no workers at all (extremely rare)
            if len(gamestate.worker_pool[player.faction]) == 0:
                changes.append("No workers were available")
                return ActionResult(changes)

            if skill == 'Unskilled':
                # Request to agent
                from game.decisions import SpawnWorkerDecision
                from training import postprocessing as pp
                decision = SpawnWorkerDecision(gamestate, player, "agent_ref", [], None, 1, {'faction':[player.faction]})
                gamestate, d_chain = decision.run()
                d_chain = pp.score_decision(d_chain, gamestate, player)
                pp.save_decision_log(d_chain)
            else:
                skill = 'Unskilled'
            # Now handling the alternative skill
            check = r._WorkerSpawn.check(gamestate, player, skill)
            if not check.validity:
                raise Exception(f"{skill} worker was returned by SpawnWorkerSkillDecision, but check could not be validated")

        # Spawn the worker
        inner_response = r._WorkerSpawn.resolve(gamestate, player, skill)
        changes += inner_response.state_changes
        return ActionResult(changes)

    
