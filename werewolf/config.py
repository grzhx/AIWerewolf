"""YAML配置加载与验证"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml


def load_config(path: str = "config.yaml") -> dict[str, Any]:
    with open(path, "r", encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    _validate(cfg)
    return cfg


def _validate(cfg: dict[str, Any]):
    # LLM providers
    providers = cfg.get("llm", {}).get("providers", {})
    if not providers:
        raise ValueError("至少需要配置一个LLM provider")

    game = cfg.get("game", {})
    players = game.get("players", [])
    roles = game.get("roles", {})

    total_roles = sum(roles.values())
    if len(players) != total_roles:
        raise ValueError(f"玩家数({len(players)})与角色总数({total_roles})不匹配")
    if len(players) < 6:
        raise ValueError("至少需要6名玩家")
    if roles.get("werewolf", 0) < 2:
        raise ValueError("至少需要2个狼人")

    god_count = sum(v for k, v in roles.items() if k not in ("werewolf", "villager"))
    if god_count < 2:
        raise ValueError("至少需要2个神职")
    if roles.get("villager", 0) < 2:
        raise ValueError("至少需要2个平民")

    # 验证provider引用
    for p in players:
        prov = p.get("provider", "default")
        if prov not in providers:
            raise ValueError(f"玩家 {p['name']} 引用了不存在的provider: {prov}")

    win_cond = game.get("win_condition", "slaughter_side")
    if win_cond not in ("slaughter_side", "slaughter_city"):
        raise ValueError(f"无效的胜利条件: {win_cond}")
