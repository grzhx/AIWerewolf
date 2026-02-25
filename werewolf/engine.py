"""游戏引擎：状态机驱动游戏流程"""

from __future__ import annotations

import asyncio
import random
from collections import Counter
from typing import Any

from .models import (
    ActionType, GameAction, GameState, NightResult, Phase, Player, Role,
)
from .actions import ActionHandler
from .agents.graph import AgentManager
from .agents.memory import MemoryStore


class GameEngine:
    def __init__(self, game_cfg: dict[str, Any], agent_manager: AgentManager, memory_store: MemoryStore):
        self.state = GameState()
        self.agent_manager = agent_manager
        self.memory_store = memory_store
        self._init_players(game_cfg)

    def _init_players(self, game_cfg: dict[str, Any]):
        players_cfg = game_cfg["players"]
        roles_cfg = game_cfg["roles"]
        self.state.win_condition = game_cfg.get("win_condition", "slaughter_side")

        # 构建角色列表并随机分配
        role_list: list[Role] = []
        for role_name, count in roles_cfg.items():
            role_list.extend([Role(role_name)] * count)
        random.shuffle(role_list)

        for pcfg, role in zip(players_cfg, role_list):
            name = pcfg["name"]
            provider = pcfg.get("provider", "default")
            self.state.players[name] = Player(name=name, role=role, provider=provider)
            self.memory_store.init_player(name, role, self.state)

        self._print("=== 角色分配 ===")
        for p in self.state.players.values():
            self._print(f"  {p.name}: {p.role.cn_name}")
        self._print("")

    @staticmethod
    def _print(msg: str):
        print(msg)

    def _check_winner(self) -> str | None:
        wolves = self.state.alive_wolves
        gods = self.state.alive_gods
        villagers = self.state.alive_villagers

        if not wolves:
            return "good"

        if self.state.win_condition == "slaughter_side":
            if not gods or not villagers:
                return "wolf"
        else:  # slaughter_city
            good_count = len(gods) + len(villagers)
            if len(wolves) >= good_count:
                return "wolf"

        return None

    async def run(self):
        """运行完整游戏"""
        while self.state.winner is None:
            await self._night_phase()
            if self.state.winner:
                break
            await self._day_phase()

        faction_cn = "狼人阵营" if self.state.winner == "wolf" else "好人阵营"
        self._print(f"\n{'='*40}")
        self._print(f"游戏结束！{faction_cn}获胜！")
        self._print(f"{'='*40}")
        self._print("\n最终玩家状态:")
        for p in self.state.players.values():
            status = "存活" if p.alive else "死亡"
            self._print(f"  {p.name}: {p.role.cn_name} ({status})")

    async def _night_phase(self):
        self._print(f"\n{'='*40}")
        self._print(f"第{self.state.round_num}轮 - 夜晚降临")
        self._print(f"{'='*40}")

        self.state.night_result = NightResult()

        # 狼人行动
        await self._wolf_phase()
        # 预言家行动
        await self._seer_phase()
        # 女巫行动
        await self._witch_phase()

    async def _wolf_phase(self):
        self.state.phase = Phase.NIGHT_WEREWOLF
        wolves = self.state.alive_wolves
        if not wolves:
            return

        self._print("\n--- 狼人行动 ---")
        for wolf in wolves:
            action = await self.agent_manager.get_action(self.state, wolf.name, Phase.NIGHT_WEREWOLF)
            result = ActionHandler.execute(self.state, action)
            self._print(f"  [狼人] {result}")

        # 统计狼人投票
        if self.state.night_result.wolf_votes:
            votes = list(self.state.night_result.wolf_votes.values())
            counter = Counter(votes)
            target = counter.most_common(1)[0][0]
            self.state.night_result.killed_by_wolves = target
            self._print(f"  狼人决定击杀: {target}")

    async def _seer_phase(self):
        self.state.phase = Phase.NIGHT_SEER
        seers = [p for p in self.state.alive_players if p.role == Role.SEER]
        if not seers:
            return

        self._print("\n--- 预言家行动 ---")
        seer = seers[0]
        action = await self.agent_manager.get_action(self.state, seer.name, Phase.NIGHT_SEER)
        result = ActionHandler.execute(self.state, action)
        self._print(f"  [预言家] {result}")

        if action.target:
            faction = "狼人" if self.state.players[action.target].role == Role.WEREWOLF else "好人"
            self.memory_store.update_check(seer.name, action.target, faction)

    async def _witch_phase(self):
        self.state.phase = Phase.NIGHT_WITCH
        witches = [p for p in self.state.alive_players if p.role == Role.WITCH]
        if not witches:
            return

        witch = witches[0]
        if not self.state.witch_has_save and not self.state.witch_has_poison:
            return

        self._print("\n--- 女巫行动 ---")
        action = await self.agent_manager.get_action(self.state, witch.name, Phase.NIGHT_WITCH)
        result = ActionHandler.execute(self.state, action)
        if result:
            self._print(f"  [女巫] {result}")
        else:
            self._print(f"  [女巫] 选择不使用药水")

    async def _day_phase(self):
        self._print(f"\n{'='*40}")
        self._print(f"第{self.state.round_num}轮 - 天亮了")
        self._print(f"{'='*40}")

        # 宣布夜晚死亡
        deaths = self.state.night_result.actual_deaths
        self.state.phase = Phase.DAY_ANNOUNCE
        if deaths:
            self._print("\n--- 昨晚死亡公告 ---")
            for name in deaths:
                self.state.players[name].alive = False
                cause = "wolf_kill"
                if name == self.state.night_result.poisoned_by_witch:
                    cause = "poison"
                self.state.death_log.append((self.state.round_num, name, cause))
                self.memory_store.update_death(self.state.round_num, name, cause)
                self._print(f"  {name} 死亡")

                # 猎人死亡触发开枪
                if self.state.players[name].role == Role.HUNTER:
                    await self._hunter_shoot(name, Phase.DAY_HUNTER)
        else:
            self._print("\n昨晚是平安夜，无人死亡。")

        # 检查胜利
        self.state.winner = self._check_winner()
        if self.state.winner:
            return

        # 讨论发言
        await self._speech_phase()

        # 投票
        voted_out = await self._vote_phase()

        if voted_out:
            # 遗言
            self.state.phase = Phase.DAY_FAREWELL
            self._print(f"\n--- {voted_out} 的遗言 ---")
            if self.state.players[voted_out].alive:
                action = await self.agent_manager.get_action(self.state, voted_out, Phase.DAY_SPEECH)
                if action.content:
                    self._print(f"  {voted_out}: {action.content}")
                    self.memory_store.update_speech(self.state.round_num, voted_out, f"[遗言]{action.content}")

            # 执行放逐
            self.state.players[voted_out].alive = False
            self.state.death_log.append((self.state.round_num, voted_out, "vote"))
            self.memory_store.update_death(self.state.round_num, voted_out, "vote")

            # 猎人被投出触发开枪
            if self.state.players[voted_out].role == Role.HUNTER:
                await self._hunter_shoot(voted_out, Phase.DAY_VOTE_HUNTER)

        # 检查胜利
        self.state.winner = self._check_winner()
        self.state.round_num += 1

    async def _hunter_shoot(self, hunter_name: str, phase: Phase):
        self.state.phase = phase
        self._print(f"\n--- 猎人 {hunter_name} 发动技能 ---")
        action = await self.agent_manager.get_action(self.state, hunter_name, phase)
        # 猎人已死但仍可开枪，临时标记存活以通过验证
        self.state.players[hunter_name].alive = True
        result = ActionHandler.execute(self.state, action)
        self.state.players[hunter_name].alive = False
        if result:
            self._print(f"  {result}")
            if action.target:
                self.memory_store.update_death(self.state.round_num, action.target, "hunter_shot")

    async def _speech_phase(self):
        self.state.phase = Phase.DAY_SPEECH
        self.state.randomize_speech_order()
        self._print("\n--- 讨论发言 ---")
        for name in self.state.speech_order:
            if not self.state.players[name].alive:
                continue
            action = await self.agent_manager.get_action(self.state, name, Phase.DAY_SPEECH)
            result = ActionHandler.execute(self.state, action)
            self._print(f"  {result}")
            if action.content:
                self.memory_store.update_speech(self.state.round_num, name, action.content)

    async def _vote_phase(self) -> str | None:
        self.state.phase = Phase.DAY_VOTE
        self._print("\n--- 投票阶段 ---")
        votes: dict[str, str] = {}
        for p in self.state.alive_players:
            action = await self.agent_manager.get_action(self.state, p.name, Phase.DAY_VOTE)
            ActionHandler.execute(self.state, action)
            if action.target:
                votes[p.name] = action.target
                self._print(f"  {p.name} → {action.target}")
                self.memory_store.update_vote(self.state.round_num, p.name, action.target)

        if not votes:
            self._print("  无人投票")
            return None

        counter = Counter(votes.values())
        most_common = counter.most_common()
        # 平票则无人出局
        if len(most_common) > 1 and most_common[0][1] == most_common[1][1]:
            self._print(f"\n投票平局，无人出局。")
            return None

        voted_out = most_common[0][0]
        self._print(f"\n{voted_out} 被投票出局（{most_common[0][1]}票）")
        return voted_out
