"""
# game/actions.py

This is the orchestration file for handling decision chains.

## Notes
I still need to decide whether this is going to contain yield or return functions

    
## Hierarchy
#### Sits above:
- agents.py
- context.py
- rules.py
- messages.py
#### Sits below:
- engine.py
- HEGEMONY.py
"""
# Imports and Logging
import logging
logger = logging.getLogger(__name__)

from copy import deepcopy
from abc import ABC, abstractmethod
from typing import ClassVar # Create attributes that can't be overwritten

import game.context as ctx
from game import rules as r
from game import actions as act
import game.assets.agents.agents as ag
import game.assets.messages as msg
from game.assets.references import industries, factions_with_population
from game.states import GameState, Player
import training.postprocessing as pp

class Decision(ABC):
    """## Abstract Base Class for Decisions
    
    ### Class Vars
    registry: holds the different decision objects, which allows recursive creation of decisions by decisions.
    key: unique string (enforced) for each real decision object. Absract decisions don't get keys

    ### Setting up a new decision
    You need to define:
    - _get_contxt: provide the sibling context class and what limits can be imposed on it
    - _execute: is it optional? What decisions get created to resolve it?
    - 
    """
    registry: ClassVar[dict[str, type["Decision"]]] = {}
    key: ClassVar[str | None] = None   # abstract intermediates (e.g. MultiStepDecision) leave this None
    Context: ClassVar[type["ctx.BaseContext"] | None] = None

    def __init__(self, gamestate: GameState, player: Player, agent: ag.Agent, d_chain: list, parent: int | None) -> None:
        faction = player.faction
        self.acting_faction = faction
        self.gamestate = deepcopy(gamestate)
        self.player = self.gamestate.players[faction]
        self.agent = agent
        self.d_chain = d_chain
        self.parent = parent

    def __init_subclass__(cls, **kwargs) -> None:
        """Prevent duplicate keys being created by subclasses"""
        super().__init_subclass__(**kwargs)

        if cls.key is None:
            return # Abstract intermediates don't have these requirements
        if cls.key in Decision.registry:
            raise TypeError(
                f"Decision key {cls.key!r} already registered by "
                f"{Decision.registry[cls.key].__name__}; {cls.__name__} can't reuse it"
            )
        
        context_cls = cls.__dict__.get("Context")
        if context_cls is None:
            raise TypeError(f"{cls.__name__} has key but no context defined")
        if not (isinstance(context_cls, type) and issubclass(context_cls, ctx.BaseContext)):
            raise TypeError(f"{cls.__name__}.Context must be subclass of BaseContext")

        Decision.registry[cls.key] = cls

    @classmethod
    def create(cls, key: str, gamestate, player, agent, d_chain, parent, **kwargs) -> "Decision":
        """Builds the next decision using the registry"""
        try:
            decision_cls = cls.registry[key]
        except KeyError:
            raise KeyError(
                f"No Decision registered for {key!r}. Known: {sorted(cls.registry)}"
            ) from None
        return decision_cls(gamestate, player, agent, d_chain, parent, **kwargs)

    def _build_call(self, gamestate: GameState, player: Player, context: ctx.BaseContext) -> msg.ContextCall:
        """Transforms the context into a masked call for the agent"""
        return context.build_call(gamestate, player)

    def _call_agent(self, agent: ag.Agent, ctx_call: msg.ContextCall) -> msg.AgentAnswer:
        """Interacts with the agent"""
        return agent.call(ctx_call)
    
    def _get_context(self) -> ctx.BaseContext:
        """
        1. Point to the sibling context object
        2. Define what limitations can exist on that context
        """
        if self.Context is None:
            raise TypeError(f"{type(self).__name__} has no Context")
        return self.Context(
            self.gamestate,
            self.player,
            self.agent, 
            self.parent,
            **self._context_kwargs(),
        )

    def _context_kwargs(self) -> dict:
        """Designed to be overwritten for kwarg typechecking
        
        kwargs are a class attribute and should not ever be changed. 
        Execute this method instead to format each time they need to be passed."""
        return {}

    @abstractmethod
    def _execute(self, 
            gamestate: GameState, 
            player: Player, 
            agent: ag.Agent, 
            d_chain: list, 
            parent: int, # parent must be established before execution
            answer: msg.AgentAnswer
        ) -> tuple[GameState, list]:
        """
        - Enact the agent's choice
        - Trigger new deicisions as needed
        - Return the resulting gamestate and d_chain
        DO NOT ADD THIS EPISODE TO THE D_CHAIN YET - handled in run()
        """
        pass

    def run(self) -> tuple[GameState, list]:
        """
        Single command that pulls all of this together
        All handling of this decision's episode happens in here
        ADD TO D_CHAIN BEFORE EXECUTION
        """        
        gamestate, player, agent, parent, d_chain = self.gamestate, self.player, self.agent, self.parent, self.d_chain
        # if parent is None:
        #     raise ValueError("parent sequence must be passed to common decision")
        context = self._get_context()
        if parent is None:
            parent = context.parent_seq

        while context.step[0] <= context.step[-1]:
            episode = []
            context.compile_options(gamestate, player)
            call = self._build_call(gamestate, player, context)
            episode.append(call)
            agent_response = self._call_agent(agent, call)
            context.update_decision_in_progress(agent_response.answer)
            episode.append(agent_response)
            d_chain.append(msg.DecisionLogEntry(*episode))
            gamestate, d_chain = self._execute(gamestate, player, agent, d_chain, parent, agent_response)
            context.next_step()
        
        return gamestate, d_chain


class ActionDecision(Decision):
    """
    ActionDecision is one of two primary decisions taken. 
    All other decisions cascade from here until a full move is made.
    
    Handles action decisions:
    - Creates the context for the given player
    - Stores the seq from that context as the parent_seq, which is passed to all other contexts in the chain.
    - Saves that context as part [1/3] of the decision log
    - Calls agent to decide which option to pick
    - Saves that answer [2/3] for the decision log
    - Begins next decision process as requred
    - Runs recursion until no more decisions are required to execute
    - Receives all decision log entries generated from that recursion and appends them to chain
    - Saves the new context [3/3] for comparison
    - Calls post-processing to evaluate, backfill, and log decision chain
    - NOT BUILT: Repeat process again for FreeAction
    """
    key = "choose_action"
    Context = ctx.ActionContext

    def __init__(self, gamestate: GameState, player: Player, agent: ag.Agent, d_chain: list, parent: int | None) -> None:
        super().__init__(gamestate, player, agent, d_chain, parent)
        return

    def _execute(self, 
            gamestate: GameState, 
            player: Player, 
            agent: ag.Agent, 
            d_chain: list, 
            parent: int,
            answer: msg.AgentAnswer
            ) -> tuple[GameState, list]:
        # -------
        # logic for free/main action
        # launch new Decision based on answer
        # Pass parent info down
        # Get episode info back
        # -------

        # Handle 'None' free_action
        if answer.answer.get("free_action") == "None":
            return gamestate, d_chain

        # Start Trigger Recusrion
        next_decision = Decision.create(answer.answer["action"], gamestate, player, agent, d_chain, parent)
        gamestate, d_chain = next_decision.run()

        return gamestate, d_chain
    


class SpawnWorkerDecision(Decision):
    """
    kwargs:
    - spawn_count: int (default = 1)
    - limitations: ["faction": [str], "industry": [str]] (default = None)
    Pass the class or industries that are NOT allowed ^
    """
    key = "spawn_worker"
    kwarg_keys = ("limitations", "spawn_count")
    Context = ctx.SpawnWorkerSkillContext

    def __init__(self, 
            gamestate: GameState, 
            player: Player, 
            agent: ag.Agent, 
            d_chain: list, 
            parent: int | None,
            iterations: int = 1,
            limitations: dict[str,list[str]] = {}
            ) -> None:
        # TODO: At setup d_chain needs to be handled by engine as a single-step episode
        super().__init__(gamestate, player, agent, d_chain, parent)
        self.iterations = iterations
        self.limitations = self._validate_limtations(limitations)

    def _validate_limtations(self, limitations: dict):
        if not {"faction", "industry"}.issuperset(set(limitations.keys())):
            raise KeyError("Limitations may only be 'faction' or 'industry'")
        if not set(factions_with_population).issuperset(set(limitations.get("faction", []))):
            raise KeyError(f"Non-spawnable faction passed as faction limitation\nPassed: {limitations.get('faction', [])}")
        if not set(industries.keys()).issuperset(set(limitations.get("industry", []))):
            raise KeyError(f"Invalid industry passed as limitation\nPassed: {limitations.get('industry')}")

    def _context_kwargs(self) -> dict:        
        return {
            "iterations": self.iterations,
            "limitations": self.limitations
        }

    def _execute(self, 
            gamestate: GameState, 
            player: Player, 
            agent: ag.Agent, 
            d_chain: list, 
            parent: int,
            answer: msg.AgentAnswer
            ) -> tuple[GameState, list]:
        faction = answer.answer['worker'][0]
        skill = answer.answer['worker'][1]
        result = r._WorkerSpawn.resolve(gamestate, gamestate.players[faction], skill)
        return gamestate, d_chain

class Test1Decision(Decision):
    def __init__(self, gamestate: GameState, player: Player, agent: ag.Agent, d_chain: list, parent: int | None) -> None:
        super().__init__(gamestate, player, agent, d_chain, parent)

    key = "Test1"
    Context = ctx.Test1Context

    def _execute(self, gamestate: GameState, player: Player, agent: ag.Agent, d_chain: list, parent: int, answer: msg.AgentAnswer) -> tuple[GameState, list]:
        act.MainAction.TestAction1.resolve(gamestate, player)
        return gamestate, d_chain

class Test2Decision(Decision):
    def __init__(self, gamestate: GameState, player: Player, agent: ag.Agent, d_chain: list, parent: int | None) -> None:
        super().__init__(gamestate, player, agent, d_chain, parent)

    key = "Test2"
    Context = ctx.Test2Context

    def _execute(self, gamestate: GameState, player: Player, agent: ag.Agent, d_chain: list, parent: int, answer: msg.AgentAnswer) -> tuple[GameState, list]:
        act.MainAction.TestAction2.resolve(gamestate, player)
        return gamestate, d_chain
