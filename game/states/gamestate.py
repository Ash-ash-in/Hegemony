import logging
logger = logging.getLogger(__name__)
import random as rand
from copy import copy, deepcopy
from dataclasses import dataclass

import game.assets.references as refs
from game.states.players import WorkingClass, MiddleClass, Capitalists, PlayerState, NPCState
from game.states.companies import Company, Union
from game.states.workers import Worker
from game.states.legislation import Law, Election


class GameMetadata:
    def __init__(self, game_id: str, player_count: int):
        self.__game_id: str = game_id
        self.__player_count: int = player_count
        self._round: int = 1
        self._phase: str = "Preparation"
        self._turn: int = 1
        self._active_player: str = "Working Class"

    @property
    def game_id(self):
        return self.__game_id
    @property
    def player_count(self):
        return self.__player_count
    @property
    def round(self):
        return self._round
    @property
    def phase(self):
        return self._phase
    @property
    def turn(self):
        return self._turn
    @property
    def active_player(self):
        return self._active_player

    ### Methods ###   
    def next_round(self):
        if self._round >= 5:
            raise ValueError("Round cannot exceed 5")
        self._round += 1
        self._phase = "Preparation"
        self._turn = 1
        self._active_player = "Working Class"

    def next_phase(self):
        i = refs.phases.index(self._phase)
        if i >= 4:
            raise ValueError("Phase cannot go any higher")
        i += 1
        self._phase = refs.phases[i]
        self._turn = 1
        self._active_player = "Working Class"

    def next_turn(self):
        if self._turn >= 5:
            raise ValueError("Turn cannot go any higher")
        self._turn += 1
        self._active_player = "Working Class"

    def next_player(self):
        order = refs.faction_play_order[:self.__player_count]
        i = order.index(self._active_player)
        if self._phase == "Production":
            if self._active_player == order[0]:
                raise ValueError("No more players to go")
            i -= 1
        else:
            if self._active_player == order[-1]:
                raise ValueError("No more players to go")
            i += 1
        self._active_player = order[i]


@dataclass
class GamePlayers:
    working_class: WorkingClass
    middle_class: MiddleClass | None
    capitalists: Capitalists
    state: PlayerState | NPCState

    def fetch(self, faction: str):
        """Get the player state for the common string"""
        return getattr(self, refs.faction_lup[faction])


class GameLaws:
    def __init__(self, laws, proposals):
        self._laws: dict[str, Law] = laws
        self._tariff_level: int = self._laws.get("Foreign Trade").position
        self._proposals: dict[str, int] = proposals # Law, proposal

    @property
    def laws(self) -> dict:
        return self._laws
    @property
    def tariff_level(self) -> int:
        return self._tariff_level
    @property
    def proposals(self) -> dict:
        return self._proposals


@dataclass
class GameElections:
    _election_cubes: dict[str,int]
    _voting_bag: dict[str, int]
    _voting_area: Election

    @property
    def voting_area(self) -> Election:
        return self._voting_area

@dataclass
class GameWorkers:
    # Primary Attributes
    _worker_pool: dict[str, dict[str, Worker]]
    _demonstration: bool = False
    # Secondary Attributes (for lookups)
    _unemployed_workers_: dict[str, list[str]] = {"Working Class": [], "Middle Class": []} # Contains IDs, not worker objects
    _employed_workers_: dict[str, list[str]] = {"Working Class": [], "Middle Class": []} # Contains IDs, not worker objects

    def _fetch_worker(self, id) -> Worker:
        """Returns the worker object with the passed id"""
        fac = "Working Class" if id[:3] == "WC" else "Middle Class"
        worker = self._worker_pool[fac].get(id)
        if worker is None:
            raise IndexError(f"Worker ID {id} does not exist")
        return worker

    def start_demonstration(self) -> str:
        if self.demonstration:
            raise ValueError("Demonstration is already underway")
        self.demonstration = True
        return "Demonstration started"

    def birth_worker(self, id: str) -> str:
        worker = self._fetch_worker(id)        
        self._unemployed_workers_[worker.faction].append(id)
        return worker.birth()

    def employ_worker(self, worker_id: str, company_id: str, commit: bool = True) -> str:
        worker = self._fetch_worker(worker_id)
        if worker_id not in self._unemployed_workers_[worker.faction]:
            raise IndexError("Worker not in unemployed worker area")
        self._unemployed_workers_[worker.faction].remove(worker_id)
        self._employed_workers_[worker.faction].append(worker_id)
        return worker.hire(company_id, commit)

    def kill_worker(self, id: str) -> str:
        worker = self._fetch_worker(id)
        if worker.employed:
            self._employed_workers_[worker.faction].remove(id)
        else:
            self._unemployed_workers_[worker.faction].remove(id)
        return worker.kill()

    def unemploy_worker(self, id: str, ignore_commit: bool = False) -> str:
        worker = self._fetch_worker(id)
        if id not in self._employed_workers_[worker.faction]:
            raise IndexError("Worker not in employed workers")
        self._employed_workers_[worker.faction].remove(id)
        self._unemployed_workers_[worker.faction].append(id)
        if ignore_commit:
            return worker.make_redundant()
        else:
            return worker.fire()

@dataclass
class GameCompanies:
    """Manages the companies as items on the board, not cards.
    Contains all the mutable information that can change. This is
    the state for those objects.
    
    Contains one per card, so duplicate companies exist.
    PPO encoding will shrink down to distinct companies."""
    companies: dict[str, Company] # ID: object
    unions: dict[str, Union] # Healthcare: object
    _founded_: dict[str, list] # faction: [objects]

    def _fetch_company(self, id) -> Company:
        if id not in self.companies:
            raise IndexError(f"Company ID {id} does not exist")
        return self.companies[id]

    def found_company(self, id) -> str:
        company = self._fetch_company(id)
        self._founded_[company._faction].append(id)
        return company.put_in_play()

    def remove_company(self, id) -> str:
        company = self._fetch_company(id)
        faction = company.faction
        if id in self._founded_[faction]:
            self._founded_[faction].remove(id)
        return company.remove_from_play()

    def start_strike(self, id) -> str:
        company = self._fetch_company(id)
        return company.start_strike()

    def end_strike(self, id) -> str:
        company = self._fetch_company(id)
        return company.end_strike()

    def set_wages(self, id, val) -> str:
        company = self._fetch_company(id)
        return company.set_wages(val)

    def automate(self, id) -> str:
        company = self._fetch_company(id)
        return company.automate()

    def change_owner(self, id, old, new) -> str:
        company = self._fetch_company(id)
        self._founded_[old].remove(id)
        self._founded_[new].append(id)
        return company.change_owner(old, new)


@dataclass
class GameCards:
    """Manages the decks for each type of card"""
    _action_cards: dict[str, list[str]]
    _action_discards: dict[str, list[str]]
    _company_cards: dict[str, list[str]]
    _company_discards: dict[str, list[str]]
    _immigration_cards: list[str]
    _immigration_discards: list[str]
    _business_deal_cards: list[str]
    _business_deal_discards: list[str]
    _export_cards: list[str]
    _export_discards: list[str]
    _political_agenda_cards: list[str]
    _political_agenda_discards: list[str]
    _deck_types = ("action", "company", "immigration", "business_deal", "export", "political_agenda")

    def _get_deck(self, deck: str, faction: str | None = None, discards: bool = False) -> list:
        """Returns the list/dict object of the deck/discards with the given name.
        Does not require the leading underscore."""
        if deck not in self._deck_types:
            raise IndexError(f"Deck type {deck} does not exist")
        if deck in ('action', 'company') and faction is None:
            raise AttributeError(f"Drawing from {deck} requires a faction")
        elif deck in ('action', 'company'):
            draw_deck: dict = getattr(self, f"_{deck}_{'discards' if discards else 'cards'}")
            return draw_deck[faction]
        else:
            return getattr(self, f"_{deck}_{'discards' if discards else 'cards'}")

    def draw_card(self, deck: str, faction: str | None = None) -> str:
        """Removes the last card in the deck and returns the card ID string"""
        draw_deck = self._get_deck(deck, faction)
        if len(draw_deck) == 0:
            discard_deck = self._get_deck(deck, faction, True)
            rand.shuffle(discard_deck)
            draw_deck = discard_deck
        card = draw_deck[-1]
        draw_deck.pop()
        return card

    def discard_card(self, id: str, deck: str, faction: str | None) -> None:
        discard_deck = self._get_deck(deck, faction, True)
        discard_deck.append(id)

    def shuffle_all(self):
        for f in self._action_cards:
            rand.shuffle(self._action_cards[f])
            rand.shuffle(self._company_cards[f])
        rand.shuffle(self._immigration_cards)
        rand.shuffle(self._business_deal_cards)
        rand.shuffle(self._export_cards)
        rand.shuffle(self._political_agenda_cards)

@dataclass
class GameResources:
    _food: int
    _luxuries: int
    _healthcare: int
    _education: int
    _influence: int
    _machinery_tokens: int
    _strike_tokens: int
    _storages: int
    _legitimacy_tokens: dict[str, int] # {"Working Class": 20}

    def add(self, resource: str, amount: int, faction: str | None = None) -> str:
        if not hasattr(self, resource):
            raise AttributeError(f"{resource} is not a valid resource")
        v = getattr(self, "_" + resource)
        t = refs.total_resources[resource]

        if resource == "legitimacy_tokens":
            if faction is None:
                raise AttributeError("Must pass faction when changing legitimacy tokens")
            v = v.get(faction)
            t = t.get(faction)
        if amount < 0 and amount * -1 > v:
            raise ValueError(f"Not enough {resource}")
        if v + amount > t:
            raise ValueError(f"Adding {amount} {resource} would exceed maximum possible amount")

        v += amount
        
        if resource == "legitimacy_tokens" and faction is not None:
            self._legitimacy_tokens[faction] = v
        else:
            setattr(self, "_" + resource, v)
        return f"{amount} {faction + " " if faction is not None else ""} {resource} added to pot"

@dataclass
class GameBoard:
    pass

@dataclass
class GameState:
    """
    GameState is the master storage location for all game information. 
    It contains everything that you would need to know to recreate the game at this given position
    Masking needs to take place before this can be passed to an agent
    """

    metadata: GameMetadata
    players: GamePlayers
    laws: GameLaws
    companies: GameCompanies
    workers: GameWorkers
    elections: GameElections
    resources: GameResources
    cards: GameCards