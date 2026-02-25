"""OpenAI兼容LLM客户端"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Any

from openai import AsyncOpenAI


@dataclass
class LLMConfig:
    api_key: str
    base_url: str
    model: str
    temperature: float = 0.7
    max_tokens: int = 1024


class LLMClient:
    def __init__(self, config: LLMConfig):
        self.config = config
        self.client = AsyncOpenAI(
            api_key=config.api_key,
            base_url=config.base_url,
        )

    async def chat(self, messages: list[dict[str, str]]) -> str:
        resp = await self.client.chat.completions.create(
            model=self.config.model,
            messages=messages,
            temperature=self.config.temperature,
            max_tokens=self.config.max_tokens,
        )
        return resp.choices[0].message.content or ""


class LLMClientManager:
    def __init__(self, providers_cfg: dict[str, Any]):
        self._clients: dict[str, LLMClient] = {}
        for name, cfg in providers_cfg.items():
            self._clients[name] = LLMClient(LLMConfig(
                api_key=cfg["api_key"],
                base_url=cfg.get("base_url", "https://api.openai.com/v1"),
                model=cfg.get("model", "gpt-4o-mini"),
                temperature=cfg.get("temperature", 0.7),
                max_tokens=cfg.get("max_tokens", 1024),
            ))

    def get(self, provider: str) -> LLMClient:
        if provider not in self._clients:
            raise KeyError(f"LLM provider '{provider}' 未配置")
        return self._clients[provider]
