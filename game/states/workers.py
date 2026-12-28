class Worker:

    def __init__(self, id: str, faction: str, skill: str):
        self.__id = id
        self.__faction = faction
        self.__skill = skill
        self._in_play: bool = False
        self._employed: bool = False
        self._company_id: str | None = None
        self._committed: bool = False

    def __repr__(self) -> str:
        return f"{self.__faction} {self.__skill} worker"

    def check(self):
        return {
            'faction': self.__faction,
            'skill': self.__skill
        }

    @property
    def id(self) -> str:
        return self.__id
    @property
    def faction(self) -> str:
        return self.__faction
    @property
    def skill(self) -> str:
        return self.__skill
    @property
    def in_play(self) -> bool:
        return self._in_play
    @property
    def employed(self) -> bool:
        return self._employed
    @property
    def committed(self) -> bool:
        return self._committed
    @property
    def employer(self) -> str:
        if self._company_id is None:
            raise ValueError("Worker has no employer")
        return self._company_id

    # Validity Checks
    def _is_alive(self):
        if self._in_play:
            raise ValueError("Worker already in play")
    def _is_employed(self):
        if self._employed or self._company_id is not None:
            raise ValueError("Worker already hired")
    def _is_unemployed(self):
        if not self._employed or self._company_id is None:
            raise ValueError("Worker already hired")
    def _not_committed(self):
        if self._committed:
            raise ValueError("Worker is committed")

    # Transformations
    def birth(self) -> str:
        self._is_alive()
        self._in_play = True
        return f"{repr(self).capitalize()} spawned"

    def kill(self) -> str:
        self._is_alive()
        self._in_play = False
        self._employed = False
        self._company_id = None
        self._committed = False
        return f"{repr(self).capitalize()} removed"

    def hire(self, comp_id: str, commit: bool) -> str:
        self._is_alive()
        self._is_unemployed()
        self._employed = True
        self._company_id = comp_id
        if commit:
            self._committed = True
        return f"{repr(self).capitalize()} hired"


    def fire(self) -> str:
        """When selling companies use make_redundant() instead"""
        self._is_alive()
        self._is_employed()
        self._not_committed()
        self._employed = False
        self._company_id = None
        self._committed = False
        return f"{repr(self).capitalize()} fired"

    def make_redundant(self) -> str:
        self._is_alive()
        self._is_employed()
        self._employed = False
        self._company_id = None
        self._committed = False
        return f"{repr(self).capitalize()} made redundant"


    def commit(self) -> str:
        self._is_alive()
        self._is_employed()
        self._not_committed()
        self._committed = True
        return f"{repr(self).capitalize()} committed"

    def uncommit(self) -> str:
        self._is_alive()
        self._is_employed()
        if self._committed:
            raise ValueError("Worker is already committed")
        self._committed = True
        return f"{repr(self).capitalize()} uncommitted"