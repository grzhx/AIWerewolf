"""统一行动接口：验证与执行"""

from __future__ import annotations

from collections import Counter

from .models import ActionType, GameAction, GameState, Phase, Role


class ActionHandler:

    @staticmethod
    def validate(state: GameState, action: GameAction) -> str | None:
        """验证行动合法性，返回None表示合法，否则返回错误信息"""
        player = state.players.get(action.player_name)
        if not player:
            return f"玩家 {action.player_name} 不存在"
        if not player.alive:
            return f"玩家 {action.player_name} 已死亡"

        validators = {
            ActionType.KILL: ActionHandler._validate_kill,
            ActionType.CHECK: ActionHandler._validate_check,
            ActionType.SAVE: ActionHandler._validate_save,
            ActionType.POISON: ActionHandler._validate_poison,
            ActionType.SHOOT: ActionHandler._validate_shoot,
            ActionType.SPEAK: ActionHandler._validate_speak,
            ActionType.VOTE: ActionHandler._validate_vote,
            ActionType.NO_ACTION: lambda s, a: None,
        }
        validator = validators.get(action.action_type)
        if not validator:
            return f"未知行动类型: {action.action_type}"
        return validator(state, action)

    @staticmethod
    def execute(state: GameState, action: GameAction) -> str | None:
        """执行行动，返回结果描述"""
        error = ActionHandler.validate(state, action)
        if error:
            return f"[非法行动] {error}"

        state.action_log.append(action)

        executors = {
            ActionType.KILL: ActionHandler._exec_kill,
            ActionType.CHECK: ActionHandler._exec_check,
            ActionType.SAVE: ActionHandler._exec_save,
            ActionType.POISON: ActionHandler._exec_poison,
            ActionType.SHOOT: ActionHandler._exec_shoot,
            ActionType.SPEAK: ActionHandler._exec_speak,
            ActionType.VOTE: ActionHandler._exec_vote,
            ActionType.NO_ACTION: lambda s, a: None,
        }
        return executors[action.action_type](state, action)

    # ---- 验证函数 ----

    @staticmethod
    def _validate_kill(state: GameState, action: GameAction) -> str | None:
        if state.players[action.player_name].role != Role.WEREWOLF:
            return "只有狼人可以执行击杀"
        if action.target and action.target not in state.alive_names:
            return f"目标 {action.target} 不在存活玩家中"
        if action.target and state.players[action.target].role == Role.WEREWOLF:
            return "不能击杀同伴狼人"
        return None

    @staticmethod
    def _validate_check(state: GameState, action: GameAction) -> str | None:
        if state.players[action.player_name].role != Role.SEER:
            return "只有预言家可以查验"
        if not action.target or action.target not in state.alive_names:
            return f"无效的查验目标"
        if action.target == action.player_name:
            return "不能查验自己"
        return None

    @staticmethod
    def _validate_save(state: GameState, action: GameAction) -> str | None:
        if state.players[action.player_name].role != Role.WITCH:
            return "只有女巫可以使用解药"
        if not state.witch_has_save:
            return "解药已用完"
        return None

    @staticmethod
    def _validate_poison(state: GameState, action: GameAction) -> str | None:
        if state.players[action.player_name].role != Role.WITCH:
            return "只有女巫可以使用毒药"
        if not state.witch_has_poison:
            return "毒药已用完"
        if not action.target or action.target not in state.alive_names:
            return f"无效的毒药目标"
        return None

    @staticmethod
    def _validate_shoot(state: GameState, action: GameAction) -> str | None:
        if state.players[action.player_name].role != Role.HUNTER:
            return "只有猎人可以开枪"
        if not action.target or action.target not in state.alive_names:
            return f"无效的射击目标"
        if action.target == action.player_name:
            return "不能射击自己"
        return None

    @staticmethod
    def _validate_speak(state: GameState, action: GameAction) -> str | None:
        if not action.content:
            return "发言内容不能为空"
        return None

    @staticmethod
    def _validate_vote(state: GameState, action: GameAction) -> str | None:
        if not action.target or action.target not in state.alive_names:
            return f"无效的投票目标"
        if action.target == action.player_name:
            return "不能投票给自己"
        return None

    # ---- 执行函数 ----

    @staticmethod
    def _exec_kill(state: GameState, action: GameAction) -> str:
        if action.target:
            state.night_result.wolf_votes[action.player_name] = action.target
        return f"{action.player_name} 投票击杀 {action.target}"

    @staticmethod
    def _exec_check(state: GameState, action: GameAction) -> str:
        target = state.players[action.target]
        faction = "狼人" if target.role == Role.WEREWOLF else "好人"
        return f"查验结果: {action.target} 是 {faction}"

    @staticmethod
    def _exec_save(state: GameState, action: GameAction) -> str:
        state.night_result.saved_by_witch = True
        state.witch_has_save = False
        return "女巫使用了解药"

    @staticmethod
    def _exec_poison(state: GameState, action: GameAction) -> str:
        state.night_result.poisoned_by_witch = action.target
        state.witch_has_poison = False
        return f"女巫对 {action.target} 使用了毒药"

    @staticmethod
    def _exec_shoot(state: GameState, action: GameAction) -> str:
        target = state.players[action.target]
        target.alive = False
        state.death_log.append((state.round_num, action.target, "hunter_shot"))
        return f"猎人射杀了 {action.target}"

    @staticmethod
    def _exec_speak(state: GameState, action: GameAction) -> str:
        return f"{action.player_name}: {action.content}"

    @staticmethod
    def _exec_vote(state: GameState, action: GameAction) -> str:
        return f"{action.player_name} 投票给 {action.target}"
