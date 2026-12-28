import logging
logger = logging.getLogger(__name__)
from dataclasses import dataclass, field
import game.assets.classes as c

# ---------- References ----------- #
# Concepts
faction_play_order = ["Working Class", "Middle Class", "Capitalists", "State"]
faction_instantiate_order = ["Working Class", "Capitalists", "Middle Class", "State"]
factions_with_population = ["Working Class", "Middle Class"]
faction_lup = {
    "Working Class": "working_class",
    "Middle Class": "middle_class",
    "Capitalists": "capitalists",
    "State": "state"
}
phases = ['Preparation','Action','Production','Elections','Scoring']
industries = {'Healthcare': 'Healthcare','Education': 'Education','Luxury': 'Luxuries','Agriculture': 'Food','Media': 'Influence'}
skills = list(industries.keys()) + ['Unskilled']
worker_types = []
for fac in factions_with_population:
    for skill in skills:
        worker_types.append((fac, skill))

total_resources = {
    # Generic Resources
    "food": 24,
    "luxuries": 26,
    "healthcare": 26,
    "education": 26,
    "influence": 35,
    # Faction Specific Resources
    "machinery_tokens": 6,
    "strike_tokens": 7,
    "storages": 6,
    "legitimacy_tokens": {
        "Working Class": 6,
        "Middle Class": 6,
        "Capitalists": 6
    }
}
total_election_cubes = {
    "Working Class": 25,
    "Middle Class": 25,
    "Capitalists": 25
}