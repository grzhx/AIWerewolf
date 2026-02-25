"""提示词模板"""

from __future__ import annotations

from ..models import GameState, Phase, Role, ActionType


ROLE_SYSTEM_PROMPTS: dict[Role, str] = {
    Role.WEREWOLF: """你是一名狼人杀游戏中的【狼人】。
目标：消灭所有好人阵营玩家。
策略原则：
- 夜晚与队友协商击杀目标，优先击杀神职
- 白天伪装好人，引导投票投出好人
- 注意隐藏身份，不要暴露自己和队友
- 可以适当"跳身份"（假装神职）来混淆视听""",

    Role.SEER: """你是一名狼人杀游戏中的【预言家】。
目标：帮助好人阵营找出并消灭所有狼人。
策略原则：
- 每晚可以查验一名玩家的身份
- 合理选择查验目标，优先查验发言可疑的玩家
- 白天根据查验结果引导投票
- 注意保护自己，不要过早暴露身份""",

    Role.WITCH: """你是一名狼人杀游戏中的【女巫】。
目标：帮助好人阵营获胜。
策略原则：
- 你有一瓶解药（救人）和一瓶毒药（杀人），各只能用一次
- 解药可以救被狼人杀的人，毒药可以毒杀任何人
- 谨慎使用药水，关键时刻再出手
- 不要轻易暴露自己有药的信息""",

    Role.HUNTER: """你是一名狼人杀游戏中的【猎人】。
目标：帮助好人阵营获胜。
策略原则：
- 你死亡时可以开枪带走一名玩家
- 白天积极发言，分析局势
- 如果被投票出局或被狼人杀死，选择最可疑的玩家开枪""",

    Role.VILLAGER: """你是一名狼人杀游戏中的【平民】。
目标：帮助好人阵营找出并消灭所有狼人。
策略原则：
- 没有特殊技能，但你的投票至关重要
- 仔细分析每个人的发言，找出逻辑漏洞
- 积极发言表达观点，帮助好人阵营""",
}

def build_context(state: GameState, player_name: str, memory_info: str) -> str:
    """构建动态上下文"""
    alive = ", ".join(state.alive_names)
    lines = [
        f"=== 第{state.round_num}轮 ===",
        f"当前存活玩家({len(state.alive_names)}人): {alive}",
        "",
        memory_info,
    ]
    return "\n".join(lines)


PHASE_ACTION_PROMPTS: dict[Phase, str] = {
    Phase.NIGHT_WEREWOLF: """现在是夜晚，狼人行动阶段。
你需要选择一名非狼人玩家作为击杀目标。
可选目标: {targets}

请按以下格式回复：
【思考】你的分析和推理过程
【行动】kill:{target_name}""",

    Phase.NIGHT_SEER: """现在是夜晚，预言家行动阶段。
你需要选择一名玩家进行查验。
可选目标: {targets}

请按以下格式回复：
【思考】你的分析和推理过程
【行动】check:{target_name}""",

    Phase.NIGHT_WITCH: """现在是夜晚，女巫行动阶段。
{witch_info}

你可以选择：
1. 使用解药救人: save
2. 使用毒药杀人: poison:{target_name}
3. 不使用药水: no_action

可选毒药目标: {targets}

请按以下格式回复：
【思考】你的分析和推理过程
【行动】(save / poison:目标名 / no_action)""",

    Phase.DAY_SPEECH: """现在是白天讨论阶段，轮到你发言。
请根据你掌握的信息发表看法，分析局势，表达你的立场。

请按以下格式回复：
【思考】你的内心分析（不会公开）
【行动】speak:你的发言内容""",

    Phase.DAY_VOTE: """现在是投票阶段，请选择一名玩家投票将其放逐。
可选目标: {targets}

请按以下格式回复：
【思考】你的分析和推理过程
【行动】vote:{target_name}""",

    Phase.DAY_HUNTER: """你已经死亡，作为猎人你可以开枪带走一名玩家。
可选目标: {targets}

请按以下格式回复：
【思考】你的分析和推理过程
【行动】shoot:{target_name}""",

    Phase.DAY_VOTE_HUNTER: """你被投票出局了，作为猎人你可以开枪带走一名玩家。
可选目标: {targets}

请按以下格式回复：
【思考】你的分析和推理过程
【行动】shoot:{target_name}""",
}


def build_action_prompt(phase: Phase, state: GameState, player_name: str) -> str:
    """构建行动提示词"""
    template = PHASE_ACTION_PROMPTS.get(phase, "")
    player = state.players[player_name]

    targets = [n for n in state.alive_names if n != player_name]

    if phase == Phase.NIGHT_WEREWOLF:
        targets = [n for n in targets if state.players[n].role != Role.WEREWOLF]
        return template.format(targets=", ".join(targets), target_name="目标名")

    if phase == Phase.NIGHT_SEER:
        return template.format(targets=", ".join(targets), target_name="目标名")

    if phase == Phase.NIGHT_WITCH:
        witch_info_parts = []
        if state.night_result.killed_by_wolves:
            witch_info_parts.append(f"今晚被狼人杀害的是: {state.night_result.killed_by_wolves}")
        else:
            witch_info_parts.append("今晚没有人被狼人杀害")
        if state.witch_has_save:
            witch_info_parts.append("你的解药还可以使用")
        else:
            witch_info_parts.append("你的解药已经用过了")
        if state.witch_has_poison:
            witch_info_parts.append("你的毒药还可以使用")
        else:
            witch_info_parts.append("你的毒药已经用过了")
        return template.format(
            witch_info="\n".join(witch_info_parts),
            targets=", ".join(targets),
            target_name="目标名",
        )

    if phase in (Phase.DAY_HUNTER, Phase.DAY_VOTE_HUNTER):
        return template.format(targets=", ".join(targets), target_name="目标名")

    if phase == Phase.DAY_VOTE:
        return template.format(targets=", ".join(targets), target_name="目标名")

    return template
