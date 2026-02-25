"""AI狼人杀 - CLI入口"""

import asyncio
import sys

from werewolf.config import load_config
from werewolf.agents.llm import LLMClientManager
from werewolf.agents.memory import MemoryStore
from werewolf.agents.graph import AgentManager
from werewolf.engine import GameEngine
from werewolf.logger import GameLogger


async def main():
    config_path = sys.argv[1] if len(sys.argv) > 1 else "config.yaml"

    print("加载配置...")
    try:
        cfg = load_config(config_path)
    except (FileNotFoundError, ValueError) as e:
        print(f"配置错误: {e}")
        sys.exit(1)

    print("初始化LLM客户端...")
    llm_manager = LLMClientManager(cfg["llm"]["providers"])

    print("初始化游戏...")
    logger = GameLogger()
    memory_store = MemoryStore()
    agent_manager = AgentManager(llm_manager, memory_store, logger=logger)
    engine = GameEngine(cfg["game"], agent_manager, memory_store)

    print("游戏开始！\n")
    try:
        await engine.run()
    finally:
        logger.save()


if __name__ == "__main__":
    asyncio.run(main())
