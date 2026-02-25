"""游戏日志系统：记录所有Agent对话"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any


@dataclass
class ConversationRecord:
    """一次LLM对话记录"""
    player_name: str
    phase: str
    round_num: int
    messages: list[dict[str, str]]  # 发送给LLM的完整消息
    raw_response: str               # LLM原始输出
    parsed_action: str              # 解析后的行动
    reasoning: str                  # 思考过程
    is_fallback: bool = False       # 是否为fallback行动
    retry_count: int = 0


class GameLogger:
    """记录一局游戏中所有Agent对话"""

    def __init__(self, log_dir: str = "logs"):
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.log_path = Path(log_dir) / timestamp
        self.log_path.mkdir(parents=True, exist_ok=True)
        self._records: list[ConversationRecord] = []
        self._player_records: dict[str, list[ConversationRecord]] = {}

    def record(self, rec: ConversationRecord):
        self._records.append(rec)
        self._player_records.setdefault(rec.player_name, []).append(rec)

    def save(self):
        """保存所有日志到文件"""
        # 保存完整日志
        all_path = self.log_path / "full_log.json"
        all_path.write_text(
            json.dumps(
                [self._serialize(r) for r in self._records],
                ensure_ascii=False, indent=2,
            ),
            encoding="utf-8",
        )

        # 按玩家保存
        for name, records in self._player_records.items():
            safe_name = name.replace(" ", "_")
            player_path = self.log_path / f"{safe_name}.json"
            player_path.write_text(
                json.dumps(
                    [self._serialize(r) for r in records],
                    ensure_ascii=False, indent=2,
                ),
                encoding="utf-8",
            )

        # 保存可读文本版本
        self._save_readable()

        print(f"\n日志已保存到: {self.log_path}")

    def _save_readable(self):
        """保存人类可读的文本日志"""
        txt_path = self.log_path / "full_log.txt"
        lines: list[str] = []
        for rec in self._records:
            lines.append(f"{'='*60}")
            lines.append(f"第{rec.round_num}轮 | {rec.phase} | {rec.player_name}")
            if rec.is_fallback:
                lines.append("[FALLBACK - LLM解析失败，使用随机行动]")
            if rec.retry_count > 0:
                lines.append(f"[重试次数: {rec.retry_count}]")
            lines.append(f"{'='*60}")
            lines.append("")

            for msg in rec.messages:
                role = msg["role"].upper()
                lines.append(f"--- {role} ---")
                lines.append(msg["content"])
                lines.append("")

            lines.append("--- LLM输出 ---")
            lines.append(rec.raw_response)
            lines.append("")

            lines.append(f"--- 解析结果 ---")
            lines.append(f"行动: {rec.parsed_action}")
            if rec.reasoning:
                lines.append(f"思考: {rec.reasoning}")
            lines.append("")
            lines.append("")

        txt_path.write_text("\n".join(lines), encoding="utf-8")

    @staticmethod
    def _serialize(rec: ConversationRecord) -> dict[str, Any]:
        return {
            "player_name": rec.player_name,
            "phase": rec.phase,
            "round_num": rec.round_num,
            "messages": rec.messages,
            "raw_response": rec.raw_response,
            "parsed_action": rec.parsed_action,
            "reasoning": rec.reasoning,
            "is_fallback": rec.is_fallback,
            "retry_count": rec.retry_count,
        }
