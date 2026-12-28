import logging
logger = logging.getLogger(__name__)
from dataclasses import dataclass
import random
import itertools
from typing import Any
import pandas as pd
import os

ROOT = os.getcwd()

import game.assets.references as refs
from game.states.companies import Company

@dataclass (frozen=True)
class ImmigrationCard:
    id: str
    WorkingClass: tuple[str,str]
    MiddleClass: tuple[str,str] 

@dataclass (frozen=True)
class ExportCard:
    id: str
    food: tuple[tuple[int, int], tuple[int, int]]
    healthcare: tuple[tuple[int, int], tuple[int, int]]
    luxuries: tuple[tuple[int, int], tuple[int, int]]
    education: tuple[tuple[int, int], tuple[int, int]]

@dataclass (frozen=True)
class PoliticalAgendaCard:
    id: str
    policies: dict[int,int]

@dataclass (frozen=True)
class BusinessDealCard:
    id: str
    goods: dict[str, int]
    # Example {"Luxuries": 8, "Food": 10}
    cost: int
    tariffs: dict[str, int] # Dependant on the position of law 6
    # Example: {"A":18,"B":10,"C":0}


@dataclass (frozen=True)
class ActionCard:
    ac_id: str
    flow_id: str
    faction: str
    title: str
    instruction: str
    requirement: None | dict[str, list[int]] # {"Immigration", [1, 2]}

### Card Decks ###

def build_immigration_cards() -> dict[str, ImmigrationCard]:    
    immigration_cards = {}
    im_gen = itertools.count()
    for industry in refs.industries:
        for i in range(3):
            id = "IM" + str(next(im_gen))
            immigration_cards[id] = ImmigrationCard(
                id,
                ('Working Class', industry),
                ('Middle Class', 'Unskilled')
            )
            immigration_cards[id] = ImmigrationCard(
                id,
                ('Working Class', 'Unskilled'),
                ('Middle Class', industry)
            )

    if len(immigration_cards) != 25:
        raise Exception("Incorrect number of immigration cards created")
    
    return immigration_cards

def build_export_cards() -> dict[str, ExportCard]:
    export_cards = {}
    ex_gen = itertools.count()
    
    # Temporary function
    logger.warning("Temporary export cards in use")
    for i in range(16):
        id = "EX" + str(next(ex_gen))
        export_cards[id] = ExportCard(
                id,
                ((random.randint(1,4), random.randrange(10,51,5)),(random.randint(3,9), random.randrange(35,81,5))),
                ((random.randint(1,4), random.randrange(10,51,5)),(random.randint(3,9), random.randrange(35,81,5))),
                ((random.randint(1,4), random.randrange(10,51,5)),(random.randint(3,9), random.randrange(35,81,5))),
                ((random.randint(1,4), random.randrange(10,51,5)),(random.randint(3,9), random.randrange(35,81,5)))
            )

    if len(export_cards) != 16:
        raise Exception("Incorrect number of export cards created")

    return export_cards

def build_political_agenda_cards() -> dict[str, PoliticalAgendaCard]:
    cards = {}
    pa_gen = itertools.count()

    # Temporary Process
    logger.warning("Temporary political agenda cards used")
    for i in range(10):
        pols = {}
        for j in range(5):
            pols[j+1] = random.randint(1,4) 
        cards[id] = PoliticalAgendaCard("PA" + str(next(pa_gen)), pols)

    if len(cards) != 10:
        raise Exception("Incorrect number of poltical agenda cards created")

    return cards

def build_business_deal_cards() -> dict[str, BusinessDealCard]:
    cards = {}
    bd_gen = itertools.count()

    # Temporary function
    logger.warning("Temporary business deal cards used")
    for c in range(20):
        id = "BD" + str(next(bd_gen))
        price = random.randrange(20,101,5)
        tariff = random.randrange(4,21,2)
        prod = random.randint(1,3)
        if prod == 1:
            goods = {"Food": random.randint(3,12)}
        elif prod == 2:
            goods = {"Luxuries": random.randint(3,12)}
        else:
            goods = {"Food": random.randint(3,12), "Luxuries": random.randint(3,12)}
        cards[id] = BusinessDealCard(
            id,
            goods,
            price,
            {"A": tariff * 2, "B": tariff, "C": 0}
        )

    return cards

def build_action_cards() -> tuple[dict[str, ActionCard], dict[str,dict[str, ActionCard]]]:
    logger.warning("Temporary action cards in use")
    ac_gen = itertools.count()
    ac = {}
    fac = {f:{} for f in refs.faction_play_order}
    for f in refs.faction_play_order:
        for i in range(30):
            id = "AC" + str(next(ac_gen))
            ac[id] = ActionCard(
                id, 
                "AF" + id[2:], 
                f,
                f"Test_{id}", 
                "Temporary Desc", 
                None
            )
            fac[ac[id].faction][id] = ac[id]
    return ac, fac

def build_companies() -> tuple[dict[str, ActionCard], dict[str,dict[str, ActionCard]]]:
    """
    reads in a csv to create Company objects.
    These are stored as:
    dict[str: list[object]]
    company_deck: 'Working Class'[object]
    """
    # Import
    card_df = pd.read_csv(os.path.join(ROOT, "game", "assets", "company_cards.csv"))
    comp_df = pd.read_csv(os.path.join(ROOT, "game", "assets", "companies.csv"))
    df = pd.merge(
        card_df, 
        comp_df, 
        "left", 
        "comp_id"
        )

    # Build Deck
    faction_deck = {f: {} for f in refs.faction_play_order}
    card_deck = {}
    for _, row in df.iterrows():

        # Wages
        if pd.isnull(row['L1']):
            wages = None
        else: 
            wages = {'L1': row['L1'], 'L2': row['L2'], 'L3': row['L3']}
        
        # Worker requirements
        slots = []
        if not pd.isnull(row['Class1']):
            slots.append({"faction":row['Class1'], "skill": row['Skill1']})
        if not pd.isnull(row['Class2']):
            slots.append({"faction":row['Class2'], "skill": row['Skill2']})
        if not pd.isnull(row['Class3']):
            slots.append({"faction":row['Class3'], "skill": row['Skill3']})  
        comp = Company(
            str(row['CardID']),
            str(row['CompID']),
            row['Name'], 
            row['Owner'], 
            row['Industry'], 
            row['Cost'], 
            row['Base Production'],
            0 if pd.isnull(row['Upgrade Value']) else row['Upgrade Value'],
            wages,
            "L2" if wages else None,
            slots
            )
        faction_deck[comp.faction][comp.card_id] = comp
        card_deck[comp.card_id] = comp
    return card_deck, faction_deck

ac, fac = build_action_cards()
cc, fcc = build_companies()

card_lookup: dict[str, dict[str, Any]] = {
    "action": ac,
    "company": cc,
    "immigration": build_immigration_cards(),
    "business_deal": build_business_deal_cards(),
    "export": build_export_cards(),
    "political_agenda": build_political_agenda_cards()
}
faction_card_lookup = {}
for f in refs.faction_play_order:
    faction_card_lookup["action"] = {f: fac[f]},
    faction_card_lookup["company"] = {f: fcc[f]}
