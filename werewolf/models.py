"""数据模型：枚举、数据类"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


class Role(Enum):
    WEREWOLF = "werewolf"
    SEER = "seer"
    WITCH = "witch"
    HUNTER = "hunter"
    VILLAGER = "villager"

    @property
    def faction(self) -> str:
        return "wolf" if self == Role.WEREWOLF else "good"

    @property
    def cn_name(self) -> str:
        return {
            Role.WEREWOLF: "狼人",
            Role.SEER: "预言家",
            Role.WITCH: "女巫",
            Role.HUNTER: "猎人",
            Role.VILLAGER: "平民",
        }[self]


class Phase(Enum):
    NIGHT_WEREWOLF = "night_werewolf"
    NIGHT_SEER = "night_seer"
    NIGHT_WITCH = "night_witch"
    DAY_ANNOUNCE = "day_announce"
    DAY_HUNTER = "day_hunter"
    DAY_SPEECH = "day_speech"
    DAY_VOTE = "day_vote"
    DAY_FAREWELL = "day_farewell"
    DAY_VOTE_HUNTER = "day_vote_hunter"
    GAME_OVER = "game_over"


class ActionType(Enum):
    KILL = "kill"
    CHECK = "check"
    SAVE = "save"
    POISON = "poison"
    SHOOT = "shoot"
    SPEAK = "speak"
    VOTE = "vote"
    NO_ACTION = "no_action"


@dataclass
class Player:
    name: str
    role: Role
    alive: bool = True
    provider: str = "default"

    @property
    def faction(self) -> str:
        return self.role.faction


@dataclass
class GameAction:
    player_name: str
    action_type: ActionType
    target: Optional[str] = None
    content: Optional[str] = None  # 发言内容
    reasoning: Optional[str] = None  # LLM思考过程


@dataclass
class NightResult:
    killed_by_wolves: Optional[str] = None
    saved_by_witch: bool = False
    poisoned_by_witch: Optional[str] = None
    wolf_votes: dict[str, str] = field(default_factory=dict)

    @property
    def actual_deaths(self) -> list[str]:
        deaths = []
        if self.killed_by_wolves and not self.saved_by_witch:
            deaths.append(self.killed_by_wolves)
        if self.poisoned_by_witch:
            deaths.append(self.poisoned_by_witch)
        return deaths


@dataclass
class GameState:
    players: dict[str, Player] = field(default_factory=dict)
    phase: Phase = Phase.NIGHT_WEREWOLF
    round_num: int = 1
    night_result: NightResult = field(default_factory=NightResult)
    action_log: list[GameAction] = field(default_factory=list)
    death_log: list[tuple[int, str, str]] = field(default_factory=list)  # (round, name, cause)
    speech_order: list[str] = field(default_factory=list)
    winner: Optional[str] = None  # "wolf" / "good" / None
    witch_has_save: bool = True
    witch_has_poison: bool = True
    win_condition: str = "slaughter_side"

    @property
    def alive_players(self) -> list[Player]:
        return [p for p in self.players.values() if p.alive]

    @property
    def alive_names(self) -> list[str]:
        return [p.name for p in self.alive_players]

    @property
    def alive_wolves(self) -> list[Player]:
        return [p for p in self.alive_players if p.role == Role.WEREWOLF]

    @property
    def alive_gods(self) -> list[Player]:
        return [p for p in self.alive_players if p.role.faction == "good" and p.role != Role.VILLAGER]

    @property
    def alive_villagers(self) -> list[Player]:
        return [p for p in self.alive_players if p.role == Role.VILLAGER]

    def get_wolf_names(self) -> list[str]:
        return [p.name for p in self.players.values() if p.role == Role.WEREWOLF]

    def randomize_speech_order(self):
        self.speech_order = list(self.alive_names)
        random.shuffle(self.speech_order)
