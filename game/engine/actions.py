from dataclasses import dataclass
import logging
logger = logging.getLogger(__name__)
import inspect

from game import rules as r
from game.states import GameState, Player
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
        def context(gamestate: GameState, player: Player, parent) -> dict:
            """Builds the args for a successful call 
            These are made with the context layer for complex decisions 
            Otherwise a blank dictionary is returned""" 
            if not isinstance(parent, Context):
                raise Exception("parent arg must be a Context instance")
            return {}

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
