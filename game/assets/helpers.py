import pandas as pd
import os

def positive(num):
    if num <= 0:
        raise ValueError("Value must be positive")

class ClassMethodError(Exception):
    def __init__(self, text: str | None = None):
        message = f"Rules layer attempted an impossible action{': '+text if text else ''}"
        super().__init__(message)

class Config:
    class GameID:
        def __init__(self, config):

            # Read in previously used IDs
            if os.path.exists(os.path.join("training", "data", "game_ids.csv")):
                ids = pd.read_csv(os.path.join("training", "data", "game_ids.csv"))
            else:
                ids = pd.DataFrame(columns=["game_id", "expansion", "player_count", "iterator"])

            # Player Count
            self.player_count = config.player_count

            # Expansions
            exp_count = 0
            for exp_bool in config.expansions.values():
                exp_count += exp_bool
            if exp_count == 0:
                self.expansion = "G"
            elif exp_count == 2:
                self.expansion = "B"
            else:
                if config.expansions["historical_events"] == 1:
                    self.expansion = "H"
                else:
                    self.expansion = "C"

            # Iterator
            self.iterator = int(len(ids[(ids["expansion"] == self.expansion) & (ids["player_count"] == self.player_count)]))

            # Full ID
            self.game_id = f"{self.expansion}_{self.player_count}_{self.iterator}"


        def save(self):
            # Read in previously used IDs
            import os
            import pandas as pd
            if os.path.exists(os.path.join("training", "game_ids.csv")):
                ids = pd.read_csv(os.path.join("training", "game_ids.csv"))
            else:
                ids = pd.DataFrame(columns=["game_id", "expansion", "player_count", "iterator"])

            # Prepare new instance
            id_append = {}
            # Player Count
            id_append["player_count"] = self.player_count
            id_append["expansion"] = self.expansion
            id_append["iterator"] = self.iterator
            id_append["game_id"] = self.game_id

            # Append new ID
            ids = pd.concat([ids, pd.DataFrame([id_append])], axis=0, ignore_index=True)
            ids.to_csv(os.path.join("training", "data", "game_ids.csv"), index=False)


    def __init__(self, config: dict):

        # Validation
        if type(config["player_count"]) != int:
            raise Exception("Invalid datatype passed as player_count (should be int)")
        if type(config["agents"]) != dict:
            raise Exception("Invalid datatype passed as agents (should be dict)")
        if type(config["expansions"]) != dict:
            raise Exception("Invalid datatype passed as expansions (should be dict)")

        self.player_count = config["player_count"]
        self.agents = config["agents"]
        self.expansions = config["expansions"]

        self.game_id = Config.GameID(self)
