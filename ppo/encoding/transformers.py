import os
import pandas as pd

ROOT = os.getcwd()

card_lookup = pd.read_csv(os.path.join(ROOT, "game", "assets", "company_cards.csv"))
def get_company_from_card(card_id: int) -> str:
    return str(card_lookup[card_lookup["card_id"] == card_id]["comp_id"].iloc[0])

