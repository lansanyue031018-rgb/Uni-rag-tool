# CHANGELOG

## 2026-06-13 — interface-adapter-modular update

新增与修改：

- 明确 MCP 不是唯一外壳，而是 Interface Gateway 下的一类 transport / protocol。
- 新增 `specs/16-interface-adapter-spec.md`。
- 新增 `specs/17-agent-connector-spec.md`。
- 修改 `agent.md`，加入 Hermes / UniVA / OpenClaw / Generic MCP / REST 多接入模块要求。
- 修改 `skill.md`，加入 Agent 接入层开发约定和禁止事项。
- 修改 `specs/01-architecture-spec.md`，加入 Interface Gateway。
- 重写 `specs/12-mcp-service-spec.md` 为 MCP / Agent 外壳模块 spec。
- 修改 `specs/13-module-registry-webui-spec.md`，加入接入层 WebUI 配置。
- 修改 `specs/15-phase-plan.md`，新增 Interface Gateway 与具体 Agent 接入验证阶段。
