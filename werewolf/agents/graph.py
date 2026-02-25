"""LangGraph Agent图"""

from __future__ import annotations

import random
import re
from typing import Any, TypedDict

from langgraph.graph import StateGraph, END

from ..models import ActionType, GameAction, GameState, Phase, Role
from ..logger import ConversationRecord, GameLogger
from .llm import LLMClient, LLMClientManager
from .memory import AgentMemory, MemoryStore
from .prompts import ROLE_SYSTEM_PROMPTS, build_context, build_action_prompt


class AgentState(TypedDict):
    messages: list[dict[str, str]]
    raw_response: str
    action_type: str
    action_target: str
    action_content: str
    reasoning: str
    valid: bool
    retry_count: int
    error: str


def _parse_response(text: str) -> tuple[str, str, str, str]:
    """解析LLM响应，返回 (reasoning, action_type, target, content)"""
    reasoning = ""
    think_match = re.search(r"【思考】(.*?)(?=【行动】|$)", text, re.DOTALL)
    if think_match:
        reasoning = think_match.group(1).strip()

    act_match = re.search(r"【行动】\s*(.*)", text, re.DOTALL)
    if not act_match:
        return reasoning, "", "", ""

    act_str = act_match.group(1).strip().split("\n")[0].strip()

    if ":" in act_str:
        parts = act_str.split(":", 1)
        action_type = parts[0].strip().lower()
        rest = parts[1].strip()
    elif "：" in act_str:
        parts = act_str.split("：", 1)
        action_type = parts[0].strip().lower()
        rest = parts[1].strip()
    else:
        action_type = act_str.strip().lower()
        rest = ""

    if action_type == "speak":
        return reasoning, action_type, "", rest
    return reasoning, action_type, rest, ""

ACTION_TYPE_MAP = {
    "kill": ActionType.KILL,
    "check": ActionType.CHECK,
    "save": ActionType.SAVE,
    "poison": ActionType.POISON,
    "shoot": ActionType.SHOOT,
    "speak": ActionType.SPEAK,
    "vote": ActionType.VOTE,
    "no_action": ActionType.NO_ACTION,
}


def _build_graph(llm_client: LLMClient):
    """构建三节点Agent图: think → act → validate"""

    async def think_node(state: AgentState) -> dict:
        messages = state["messages"]
        response = await llm_client.chat(messages)
        return {"raw_response": response}

    def act_node(state: AgentState) -> dict:
        reasoning, action_type, target, content = _parse_response(state["raw_response"])
        return {
            "reasoning": reasoning,
            "action_type": action_type,
            "action_target": target,
            "action_content": content,
        }

    def validate_node(state: AgentState) -> dict:
        action_type = state["action_type"]
        if action_type in ACTION_TYPE_MAP:
            return {"valid": True, "error": ""}
        return {
            "valid": False,
            "error": f"无法解析行动类型: '{action_type}'",
            "retry_count": state["retry_count"] + 1,
        }

    def should_retry(state: AgentState) -> str:
        if state["valid"]:
            return END
        if state["retry_count"] >= 2:
            return END
        return "think"

    graph = StateGraph(AgentState)
    graph.add_node("think", think_node)
    graph.add_node("act", act_node)
    graph.add_node("validate", validate_node)
    graph.set_entry_point("think")
    graph.add_edge("think", "act")
    graph.add_edge("act", "validate")
    graph.add_conditional_edges("validate", should_retry)

    return graph.compile()


class AgentManager:
    """管理所有玩家的Agent"""

    def __init__(self, llm_manager: LLMClientManager, memory_store: MemoryStore,
                 logger: GameLogger | None = None):
        self.llm_manager = llm_manager
        self.memory_store = memory_store
        self.logger = logger
        self._graphs: dict[str, Any] = {}

    def _get_graph(self, provider: str):
        if provider not in self._graphs:
            client = self.llm_manager.get(provider)
            self._graphs[provider] = _build_graph(client)
        return self._graphs[provider]

    async def get_action(
        self, state: GameState, player_name: str, phase: Phase
    ) -> GameAction:
        player = state.players[player_name]
        memory = self.memory_store.get(player_name)

        system_prompt = ROLE_SYSTEM_PROMPTS[player.role]
        context = build_context(
            state, player_name,
            memory.get_private_info(state) + "\n\n" + memory.get_public_info(),
        )
        action_prompt = build_action_prompt(phase, state, player_name)

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": context + "\n\n" + action_prompt},
        ]

        graph = self._get_graph(player.provider)
        result = await graph.ainvoke({
            "messages": messages,
            "raw_response": "",
            "action_type": "",
            "action_target": "",
            "action_content": "",
            "reasoning": "",
            "valid": False,
            "retry_count": 0,
            "error": "",
        })

        if result["valid"] and result["action_type"] in ACTION_TYPE_MAP:
            at = ACTION_TYPE_MAP[result["action_type"]]
            action = GameAction(
                player_name=player_name,
                action_type=at,
                target=result["action_target"] or None,
                content=result["action_content"] or None,
                reasoning=result["reasoning"],
            )
            if result["reasoning"]:
                memory.add_reasoning(result["reasoning"])

            # 记录对话日志
            if self.logger:
                parsed = f"{result['action_type']}"
                if result["action_target"]:
                    parsed += f":{result['action_target']}"
                if result["action_content"]:
                    parsed += f":{result['action_content'][:100]}"
                self.logger.record(ConversationRecord(
                    player_name=player_name,
                    phase=phase.value,
                    round_num=state.round_num,
                    messages=messages,
                    raw_response=result["raw_response"],
                    parsed_action=parsed,
                    reasoning=result["reasoning"],
                    retry_count=result["retry_count"],
                ))

            return action

        # fallback: 随机合法行动
        fallback = self._fallback_action(state, player_name, phase)

        # 记录fallback日志
        if self.logger:
            self.logger.record(ConversationRecord(
                player_name=player_name,
                phase=phase.value,
                round_num=state.round_num,
                messages=messages,
                raw_response=result.get("raw_response", ""),
                parsed_action=f"FALLBACK:{fallback.action_type.value}:{fallback.target or ''}",
                reasoning="",
                is_fallback=True,
                retry_count=result.get("retry_count", 0),
            ))

        return fallback

    def _fallback_action(
        self, state: GameState, player_name: str, phase: Phase
    ) -> GameAction:
        player = state.players[player_name]
        targets = [n for n in state.alive_names if n != player_name]

        if phase == Phase.NIGHT_WEREWOLF:
            wolf_targets = [n for n in targets if state.players[n].role != Role.WEREWOLF]
            return GameAction(player_name, ActionType.KILL, random.choice(wolf_targets) if wolf_targets else None)
        if phase == Phase.NIGHT_SEER:
            return GameAction(player_name, ActionType.CHECK, random.choice(targets) if targets else None)
        if phase == Phase.NIGHT_WITCH:
            return GameAction(player_name, ActionType.NO_ACTION)
        if phase in (Phase.DAY_HUNTER, Phase.DAY_VOTE_HUNTER):
            return GameAction(player_name, ActionType.SHOOT, random.choice(targets) if targets else None)
        if phase == Phase.DAY_SPEECH:
            return GameAction(player_name, ActionType.SPEAK, content="我暂时没有更多信息，先观察一下。")
        if phase == Phase.DAY_VOTE:
            return GameAction(player_name, ActionType.VOTE, random.choice(targets) if targets else None)
        return GameAction(player_name, ActionType.NO_ACTION)
