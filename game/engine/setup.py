"""
Contains the setup functions that build the initial gamestates.

Sits above all other files in states/

Called by engine
"""

import logging
logger = logging.getLogger(__name__)
import os
import pandas as pd
import itertools

from game.states.companies import Company, Union
from game.states.workers import Worker
from game.states.legislation import Law, Election
import game.assets.cards as ca
import game.states.players as p
import game.states.gamestate as gs
import game.assets.references as refs

ROOT = os.getcwd()

### Players ###

def setup_gameplayers(player_count: int) -> gs.GamePlayers:
    return gs.GamePlayers(
        p.WorkingClass(),
        p.MiddleClass() if player_count > 2 else None,
        p.Capitalists(),
        p.PlayerState() if player_count > 3 else p.NPCState()
    )

### Laws ###

def build_laws() -> dict:
    laws = {
        "Fiscal Policy": Law(1, "Fiscal Policy", 3),
        "Labour Market": Law(2, "Labour Market", 2),
        "Taxation": Law(3, "Taxation", 1),
        "Healthcare and Benefits": Law(4, "Healthcare and Benefits", 2),
        "Education": Law(5, "Education", 3),
        "Foreign Trade": Law(6, "Foreign Trade", 2),
        "Immigration": Law(7, "Immigration", 2)
    }
    return laws

def setup_gamelaws() -> gs.GameLaws:
    laws = build_laws()
    return gs.GameLaws(
        laws,
        {l: None for l in laws}
    )

def setup_gameelections(player_count: int) -> gs.GameElections:
    return gs.GameElections(
        {f: a - 8 for f, a in refs.total_election_cubes.items()},
        {f: 8 for f in refs.faction_instantiate_order[:player_count]},
        Election({},{})
    )

### Resources ###
def setup_gameresources(player_count) -> gs.GameResources:
    """This does not deal resources to players"""
    return gs.GameResources(*refs.total_resources.values())

### Companies ###

def build_unions() -> dict[str, Union]:
    unions = {}
    for ind in refs.industries:
        unions[ind] = Union(ind, None)
    return unions

def setup_gamecompanies(comp_deck: dict) -> gs.GameCompanies:
    return gs.GameCompanies(
        comp_deck,
        build_unions(),
        {f:[] for f in refs.industries}
    )

### Workers ###

def build_worker_pool() -> list[Worker]:
    WC = []
    MC = []
    worker_gen = itertools.count()

    ## Working Class ##
    # Skilled
    for skill in refs.industries:
        for i in range(5):
            WC.append(Worker(
                "WC" + str(next(worker_gen)),
                'Working Class',
                skill,
            ))   
    # Unskilled            
    for i in range(23):
        WC.append(Worker(
            "WC" + str(next(worker_gen)),
            'Working Class',
            'Unskilled'
        ))   
    # Check
    if len(WC) != 48:
        raise Exception("Incorrect Number of Working Class Workers made")            
    
    ## Middle Class ##
    # Skilled
    for skill in refs.industries:
        for i in range(5): 
            MC.append(Worker(
                "MC" + str(next(worker_gen)),
                'Middle Class',
                skill
            ))
    # Unskilled            
    for i in range(17):
        MC.append(Worker(
            "MC" + str(next(worker_gen)),
            'Middle Class',
            'Unskilled'
        ))
    # Check
    if len(MC) != 42:
        raise Exception("Incorrect Number of Middle Class Workers made")            

    return WC + MC

def setup_gameworkers() -> gs.GameWorkers:
    workers = build_worker_pool()
    pool = {"Working Class": {}, "Middle Class": {}}
    for w in workers:
        if w.id[:3] == "WC":
            pool["Working Class"][w.id] = w
        elif w.id[:3] == "MC":
            pool["Middle Class"][w.id] = w
        else:
            raise ValueError(f"Worker ID {w.id} not recognised")
    return gs.GameWorkers(pool)



def setup_gamecards() -> gs.GameCards:
    faction_discards = {f:[] for f in refs.faction_play_order}
    return gs.GameCards(
        {f: list(ca.faction_card_lookup["action"][f]) for f in refs.faction_play_order},
        faction_discards,
        {f: list(ca.faction_card_lookup["company"][f]) for f in refs.faction_play_order},
        faction_discards,
        list(ca.card_lookup["immigration"]),
        [],
        list(ca.card_lookup["business_deal"]),
        [],
        list(ca.card_lookup["export"]),
        [],
        list(ca.card_lookup["political_agenda"]),
        []
    )


def setup_gamestate(game_id: str, player_count: int) -> gs.GameState:

    gamestate = gs.GameState(
        gs.GameMetadata(game_id, player_count),
        setup_gameplayers(player_count),
        setup_gamelaws(),
        setup_gamecompanies(ca.card_lookup["company"]),
        setup_gameworkers(),
        setup_gameelections(player_count),
        setup_gameresources(player_count),
        setup_gamecards()
    )
    return gamestate


