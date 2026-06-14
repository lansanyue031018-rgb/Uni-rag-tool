# hermes-vecmen-rag-task-files

这是用于推进 `hermes-vecmem / hermes-vecmen` 模块化 RAG 改造的任务文件集。

本版本已补充“Agent 接入层 / MCP 外壳模块化”设计：RAG 核心服务不直接绑定 Hermes、UniVA、OpenClaw 或某一种 MCP 传输方式，而是通过可配置的 Interface Adapter / Agent Connector 层对外暴露能力。

## 文件

- `agent.md`：项目开发代理总指令。
- `skill.md`：后续 Agent 继续开发时使用的技能说明。
- `specs/*.md`：每个阶段与模块的功能 spec。
- `specs/16-interface-adapter-spec.md`：多 Agent 接入层与 API 外壳模块化 spec。
- `specs/17-agent-connector-spec.md`：Hermes / UniVA / OpenClaw / Generic MCP 等连接器 spec。

## 使用方式

建议把这些文件复制到本地项目根目录：

```txt
hermes-vecmem/
├─ agent.md
├─ skill.md
└─ specs/
```

然后按 `specs/15-phase-plan.md` 阶段推进。当前建议先完成 RAG Core，再做 Interface Adapter，再接具体 Agent。
