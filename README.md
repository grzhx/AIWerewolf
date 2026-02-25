# AI 狼人杀

用 LLM 驱动的全自动狼人杀游戏。每个玩家由独立的 AI Agent 扮演，拥有各自的记忆、身份认知和策略推理能力。基于 LangGraph 构建 Agent 决策图，支持任意 OpenAI 兼容 API。

## 快速开始

```bash
pip install -r requirements.txt
```

编辑 `config.yaml`，填入你的 LLM API 配置：

```yaml
llm:
  providers:
    default:
      api_key: "sk-your-api-key"
      base_url: "https://api.openai.com/v1"
      model: "gpt-4o-mini"
      temperature: 0.7
      max_tokens: 1024
```

运行游戏：

```bash
python main.py                  # 使用默认 config.yaml
python main.py my_config.yaml   # 指定配置文件
```

## 配置说明

### 玩家与角色

`game.players` 定义玩家列表，每个玩家可指定不同的 LLM provider（实现不同模型对战）：

```yaml
game:
  players:
    - name: "Alice"
      provider: "default"
    - name: "Bob"
      provider: "claude"    # 使用另一个 provider
```

`game.roles` 定义角色分配数量，总数必须等于玩家数：

| 角色 | 键名 | 说明 |
|------|------|------|
| 狼人 | `werewolf` | 夜晚协商击杀，白天伪装 |
| 预言家 | `seer` | 每晚查验一名玩家身份 |
| 女巫 | `witch` | 一瓶解药 + 一瓶毒药，各用一次 |
| 猎人 | `hunter` | 死亡时可开枪带走一人 |
| 平民 | `villager` | 通过发言和投票贡献 |

约束：≥6 人、≥2 狼人、≥2 神职、≥2 平民。

### 胜利条件

- `slaughter_side`（屠边）：狼人杀光所有神职或所有平民即胜；好人杀光所有狼人即胜
- `slaughter_city`（屠城）：狼人数量 ≥ 好人数量即胜

## 游戏流程

```
夜晚
  ├─ 狼人投票选择击杀目标
  ├─ 预言家查验一名玩家
  └─ 女巫决定用药（解药/毒药/不用）

白天
  ├─ 公布昨晚死亡（猎人死亡则触发开枪）
  ├─ 存活玩家随机顺序发言
  ├─ 投票放逐（平票则无人出局）
  ├─ 被放逐者遗言
  └─ 猎人被放逐则触发开枪
```

## Agent 架构

每个 Agent 使用 LangGraph 构建三节点决策图：

```
think（LLM调用）→ act（解析响应）→ validate（验证合法性）
                                         │
                                    失败且重试<2 → 回到 think
                                    失败且重试≥2 → fallback 随机合法行动
```

LLM 输出格式采用 CoT（Chain of Thought）：

```
【思考】分析当前局势...
【行动】vote:玩家3
```

每个 Agent 拥有独立记忆：
- 私密信息：身份、狼人队友、查验结果、药水状态
- 公开信息：死亡记录、发言记录、投票记录
- 推理历史：最近 10 条思考过程

## 日志系统

每局游戏自动在 `logs/<时间戳>/` 下生成完整对话日志：

```
logs/20250225_143000/
  ├─ full_log.json      # 所有对话的结构化 JSON
  ├─ full_log.txt       # 人类可读的文本版本
  ├─ 玩家1.json         # 按玩家分文件
  ├─ 玩家2.json
  └─ ...
```

每条记录包含：发送给 LLM 的完整提示词、LLM 原始输出、解析后的行动、思考过程、重试次数、是否 fallback。

## 项目结构

```
AIWerewolf/
├── config.yaml              # LLM API 配置 + 游戏设置
├── requirements.txt         # 依赖
├── main.py                  # CLI 入口
├── werewolf/
│   ├── models.py            # 枚举、数据模型
│   ├── engine.py            # 游戏引擎（状态机）
│   ├── actions.py           # 行动验证与执行
│   ├── config.py            # YAML 配置加载
│   ├── logger.py            # 对话日志系统
│   └── agents/
│       ├── llm.py           # OpenAI 兼容 LLM 客户端
│       ├── memory.py        # Agent 记忆管理
│       ├── prompts.py       # 提示词模板
│       └── graph.py         # LangGraph Agent 图
```

## 依赖

- Python 3.10+
- [LangGraph](https://github.com/langchain-ai/langgraph) — Agent 决策图
- [OpenAI Python SDK](https://github.com/openai/openai-python) — LLM 调用（兼容任意 OpenAI API 格式的服务）
- [PyYAML](https://pyyaml.org/) — 配置文件解析
