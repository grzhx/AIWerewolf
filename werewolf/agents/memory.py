"""Agent记忆管理"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from ..models import GameAction, GameState, Role, ActionType


@dataclass
class AgentMemory:
    """单个玩家的记忆"""
    player_name: str
    role: Role

    # 私密信息
    teammates: list[str] = field(default_factory=list)  # 狼人队友
    check_results: list[tuple[str, str]] = field(default_factory=list)  # (target, faction)
    witch_save_used: bool = False
    witch_poison_used: bool = False

    # 公开信息
    death_records: list[tuple[int, str, str]] = field(default_factory=list)
    speech_records: list[tuple[int, str, str]] = field(default_factory=list)  # (round, name, content)
    vote_records: list[tuple[int, str, str]] = field(default_factory=list)  # (round, voter, target)

    # 推理历史
    reasoning_history: list[str] = field(default_factory=list)

    def add_reasoning(self, reasoning: str):
        self.reasoning_history.append(reasoning)
        # 保留最近10条推理
        if len(self.reasoning_history) > 10:
            self.reasoning_history = self.reasoning_history[-10:]

    def get_private_info(self, state: GameState) -> str:
        lines = [f"你的身份: {self.role.cn_name}"]
        if self.role == Role.WEREWOLF:
            lines.append(f"你的狼人队友: {', '.join(self.teammates)}")
        if self.role == Role.SEER and self.check_results:
            lines.append("你的查验记录:")
            for target, faction in self.check_results:
                lines.append(f"  - {target}: {faction}")
        if self.role == Role.WITCH:
            lines.append(f"解药: {'可用' if state.witch_has_save else '已使用'}")
            lines.append(f"毒药: {'可用' if state.witch_has_poison else '已使用'}")
        return "\n".join(lines)

    def get_public_info(self) -> str:
        lines = []
        if self.death_records:
            lines.append("死亡记录:")
            for rnd, name, cause in self.death_records:
                cause_cn = {"wolf_kill": "狼人击杀", "vote": "投票出局",
                            "poison": "女巫毒杀", "hunter_shot": "猎人射杀"}.get(cause, cause)
                lines.append(f"  第{rnd}轮 - {name} ({cause_cn})")
        if self.speech_records:
            lines.append("最近发言记录:")
            for rnd, name, content in self.speech_records[-14:]:
                lines.append(f"  第{rnd}轮 {name}: {content}")
        if self.vote_records:
            lines.append("最近投票记录:")
            for rnd, voter, target in self.vote_records[-14:]:
                lines.append(f"  第{rnd}轮 {voter} → {target}")
        return "\n".join(lines) if lines else "暂无公开信息"


class MemoryStore:
    """管理所有玩家记忆"""

    def __init__(self):
        self._memories: dict[str, AgentMemory] = {}

    def init_player(self, name: str, role: Role, state: GameState):
        mem = AgentMemory(player_name=name, role=role)
        if role == Role.WEREWOLF:
            mem.teammates = [n for n in state.get_wolf_names() if n != name]
        self._memories[name] = mem

    def get(self, name: str) -> AgentMemory:
        return self._memories[name]

    def update_death(self, round_num: int, name: str, cause: str):
        for mem in self._memories.values():
            mem.death_records.append((round_num, name, cause))

    def update_speech(self, round_num: int, name: str, content: str):
        for mem in self._memories.values():
            mem.speech_records.append((round_num, name, content))

    def update_vote(self, round_num: int, voter: str, target: str):
        for mem in self._memories.values():
            mem.vote_records.append((round_num, voter, target))

    def update_check(self, seer_name: str, target: str, faction: str):
        self._memories[seer_name].check_results.append((target, faction))
