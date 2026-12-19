"""
# game/context.py

This file SHOULD contain everything to do with controlling the steps of a decision process. 
Including: 
- Creating snapshots of the game from a players perspective 
- Determining available options to a player
- Providing that information to an agent in a uniform format
- Passing parent_seq values around to maintain records of a chain
- Creating new seq values

## Hierarchy
Sits above:
- messages.py
Sit alongside (no interaction):
- agents.py
- rules.py
Sits below:
- engine.py
- HEGEMONY.py
"""
"""
OLD DESC
This module pertains to every part of making a call to an agent
- Masking the gamestate
- Building the file format (Context) to send
- Activating the agent's call function
- Updating the Context with the response
"""

# Imports and Logging
import logging
logger = logging.getLogger(__name__)

from typing import Any
import itertools
import inspect
from dataclasses import dataclass
from abc import ABC, abstractmethod

from game import rules as r
from game import actions as act
from game.assets.agents import agents as ag
from game.assets.references import worker_types
from game.assets.messages import MaskedState, ContextCall
from game.states import GameState, Player


class BaseContext(ABC):
    """
    Parent Class for Context objects, it cannot be called directly.

    - Establishes the basic structure of a context
    - Stores the seq generator
    - Masks gamestate from the players perspective
    - Compiles options for the player (unique per Context class)
    """
    seq_gen = itertools.count()
    
    def __init__(
            self,
            gamestate: GameState, 
            player: Player,
            agent,
            parent: int | None, # Not setting default so that None is only for parents
            **kwargs
        ):
        """Sets up the core components without masking or compiling options"""
        self.seq: int = next(self.seq_gen)
        self.game_id: str = gamestate.game_id
        self.parent_seq: int = parent if parent is not None else self.seq
        if self.seq < self.parent_seq:
            raise ValueError("Parent is greater than context seq")
        self.faction: str = player.faction
        self.agent_type: str = agent.name
        self.decision_in_progress: list = [] # Used for multi-step decisions like assign workers
        self.decision_type: str = ""
        self.step: tuple[int,int] = (1, kwargs.get("iterations", 1))
        self.available_choices: dict = {}
        self.references: dict = {}

    @abstractmethod
    def compile_options(self, gamestate, player) -> tuple[dict[str, list], dict]:
        raise Exception("Parent compile_options method called")

    def mask_state(self, gamestate, player) -> MaskedState:
        return MaskedState(gamestate, player)

    def build_call(self, gamestate, player) -> ContextCall:
        if self.decision_type == "":
            raise TypeError("decision_type not set, cannot build call")
        self.masked_state = self.mask_state(gamestate, player)
        self.options, self.references = self.compile_options(gamestate, player)

        call = ContextCall(
            self.masked_state, self.seq, self.game_id, self.parent_seq,
            self.faction, self.agent_type, self.decision_in_progress,
            self.decision_type, self.step, self.options
        )
        return call

    def update_decision_in_progress(self, decision: dict) -> None:
        """Updates decision in progress for multi-step decisions"""
        self.decision_in_progress.append(decision)
        return

    def next_step(self) -> bool:
        if self.step[0] == self.step[-1]:
            return False
        self.step = (self.step[0] + 1, self.step[-1])
        # Each step is a new sequence - there could be other decisions taken between each step
        self.seq = next(self.seq_gen)
        return True


class ActionContext(BaseContext):
    def __init__(self, gamestate, player, agent, parent, **kwargs) -> None:
        # Set up a context with 2 steps and no parent
        super().__init__(gamestate, player, agent, None, **kwargs)
        self.decision_type = 'choose_action'

    def compile_options(self, gamestate: GameState, player: Player) -> tuple[dict[str, list], dict[str, Any]]:
        """
        Takes the list of attributes from the Action classes. 
        Looks for a 'check' method (which all actions should have). 
        Runs the check and records the result. 
        Classes with a valid check are appended to self.available_choices.

        Returns:
        The first dict in the return is fixed, as it must be in a format that is 
        printable and readable by the NN. 
        - Keys must be strings, and must describe the thing that must be chosen (workers, company cards etc)
        - Values must be lists, and should contain simple variables that can be printed and understood by the NN.
        The second dict is the references object. More freedom is given here, so that objects can be passed for direct interaction.
        - Keys should be strings, should refer to the name of each option eg. "WC1"
        - Values can be anything. This freedom allows methods, classes, objects etc. to be referenced once an answer is returned. 
        
        The return looks like:
        ({Element of Decision: Option}, {Name of Reference: Reference Object})
        Example:
        ({"Worker": ["WC1", "WC2"], "Slot": ["C_comp_slot2"]}, {"WC1": WC1, "WC2": WC2})
        """

        self.available_choices["action"] = []

        # Determine what actions have already been taken
        if len(self.decision_in_progress) > 0:
            if self.decision_in_progress[self.step[0] - 1] in self.references["free_action"]:
                allowed_free = False
                allowed_main = True
            else:
                allowed_free = True
                allowed_main = False
        else:
            allowed_free = True
            allowed_main = True

        # Compile free actions from rules
        if allowed_free:
            self.references["free_action"] = {}
            for name, clsmthd in inspect.getmembers(act.FreeAction, inspect.isclass):
                if hasattr(clsmthd, "check"):
                    if clsmthd.check(gamestate, player).validity:
                        self.references["free_action"][name] = clsmthd
                        self.available_choices["action"].append(name)

            # Create a default option if only free action is available
            if not allowed_main:
                self.references["free_action"]['None'] = None
                self.available_choices["action"].append("None")

        # Compile main actions from rules
        if allowed_main:
            self.references["main_action"] = {}
            for name, clsmthd in inspect.getmembers(act.MainAction, inspect.isclass):
                if hasattr(clsmthd, "check"):
                    if clsmthd.check(gamestate, player).validity:
                        self.references["main_action"][name] = clsmthd
                        self.available_choices["action"].append(name)

        return self.available_choices, self.references

 
class SpawnWorkerSkillContext(BaseContext):
    """Used by a player to decide what worker to spawn"""
    def __init__(
            self, 
            gamestate: GameState, 
            player: Player, 
            agent: ag.Agent,
            parent: int,
            iterations: int = 1,
            limitations: dict[str,list[str]] = {}
        ) -> None:
        super().__init__(gamestate, player, agent, parent)
        self.decision_type = 'spawn_worker'
        self.iterations = iterations
        self.limitations = limitations

    def compile_options(self, gamestate, player) -> tuple[dict[str, list], dict]:
        """Checks which meeple are available to spawn from the unemployment area. 
        Works by calling rules._WorkerSpawn.check on each potential candidate.
        Not sure what goes in the references yet"""
        self.available_choices =  {'worker': []}

        # Limit current choice to the faction of previous choice
        if self.limitations.get('faction', None) is None and len(self.decision_in_progress) > 0:
            first_choice = self.decision_in_progress[0]
            first_choice_faction = first_choice[0]
            faction_limit = set(worker_types)
            faction_limit.remove(first_choice_faction)
            faction_limit = list(faction_limit)[0]
            self.limitations['faction'] = faction_limit

        # Scan for candidates
        for wt in worker_types:
            if wt[0] in self.limitations.get('faction', []):
                continue
            if wt[1] in self.limitations.get('industry', []):
                continue   
            check = r._WorkerSpawn.check(gamestate, gamestate.players[wt[0]], wt[1])
            if check.validity:
                self.available_choices['worker'].append(wt)

        self.references = {cand:None for cand in self.available_choices['worker']}
        return self.available_choices, self.references
        

class Test1Context(BaseContext):
    def __init__(self, gamestate: GameState, player: Player, agent, parent: int | None, **kwargs):
        super().__init__(gamestate, player, agent, parent, **kwargs)

    def compile_options(self, gamestate, player) -> tuple[dict[str, list], dict]:
        return ({"Test1":["test1"]}, {})

class Test2Context(BaseContext):
    def __init__(self, gamestate: GameState, player: Player, agent, parent: int | None, **kwargs):
        super().__init__(gamestate, player, agent, parent, **kwargs)

    def compile_options(self, gamestate, player) -> tuple[dict[str, list], dict]:
        return ({"Test2":["test2"]}, {})

                
    

    