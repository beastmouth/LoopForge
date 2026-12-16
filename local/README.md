# LoopForge Local

> **计划下线（仅限 Local 版）。** LoopForge Local（`loopforge-cli`）已计划下线，后续不再维护（不再新增功能或发布新版本）；自主部署的 **LoopForge 平台版** 不受影响。已发布的 `loopforge-cli` 版本仍可按固定版本安装，平台项目和 LOOP 请通过 [LoopForge MCP](https://github.com/Tencent/LoopForge/blob/main/docs/local/usage.zh-CN.md#通过-mcp-连接-loopforge) 接入。
>
> **Deprecated — planned sunset (Local only).** LoopForge Local (`loopforge-cli`) is planned to be sunset and is no longer actively maintained (no new features or releases are planned); the self-hosted **LoopForge platform** is unaffected. Previously published versions of `loopforge-cli` remain available. To work with platform projects and LOOPs, [connect to LoopForge over MCP](https://github.com/Tencent/LoopForge/blob/main/docs/local/usage.md#connect-to-loopforge-with-mcp).

## 本仓库的改动（beastmouth fork）

相对上游 `Tencent/LoopForge`，本仓库改了两处，都是 Phase 0 的规模判定：Classic 和 Portable 两个 edition。

### 1. Classic：补上三维度判定表和判定审计

**改动点**：上游的 CodeBuddy 版在 Phase 0 用三维度矩阵判定 `size_class`，并把判定依据写入 `workflow-state.json.decisions[]`；Codex、Claude Code、Cursor 三个宿主包里只有一句“按代码改动量、影响模块数、风险等级判定”，没有阈值表。本仓库把矩阵和审计要求补进 `local/.codex/runtime/start-workflow.md`，再用 `python3 scripts/build-classic-hosts.py --write` 重新生成 `.claude/` 和 `.cursor/`。

判定依据由新增的 `runtime/phase0_judge.py` 校验并写入（只依赖 Python 3.8+ 标准库，`.codebuddy`、`.codex`、`.claude`、`.cursor` 四份相同）。Phase 0 判定后运行 `python3 .claude/runtime/phase0_judge.py --state artifacts/<slug>/workflow-state.json --size <size> --rationale '<JSON 三元组数组>'`：脚本核对格式和“最高档等于 size”，通过则写入 `size_class` 和 `decisions[]` 的 `phase0_size_judge` 记录，不通过则报错且文件不变；`size_class` 已有且不同时要加 `--rejudge`（SOLO overflow 重判）。Python 不可用时按 `runtime/start-workflow.md` 的说明手工写入同样的记录。

**阈值**：与 CodeBuddy 版完全一致。

| 维度 | small | medium | large |
|------|-------|--------|-------|
| 代码改动量 | ≤ 2 文件 | 3–10 文件 | > 10 文件 |
| 影响模块数 | 单一模块 | 2–3 个模块 | > 3 个模块或跨业务域 |
| 风险等级 | 无架构变更、无新依赖 | 局部接口调整或少量新依赖 | 架构变更、≥3 新依赖、需新测试套件 |

任一维度命中大→large；否则任一命中中→medium；全部小才是 small。

### 2. Portable：判定标准改成三维度矩阵，判定依据随 init 落盘

**改动点**：上游 Portable 的标准只有一句话（small 为单模块且不超过 3 个文件、无接口/数据/架构影响；medium 为跨模块或约 4–10 个文件；large 为更大范围或涉及接口、数据模型、迁移、架构及高风险发布），没有风险等级的中档和“取最高档”规则，`init --size` 也不记录判定依据。本仓库：

- `local/skills/devflow/references/workflow-contract.md`：一句话标准改为三维度矩阵。文件数沿用 Portable 的 3 / 4–10；模块数和风险等级取自 CodeBuddy 版，风险等级的小档保留 Portable 原有的限制（不涉及接口、数据模型、迁移、架构、高风险发布）。
- `local/skills/devflow/scripts/workflow_state.py`：`init` 新增必填参数 `--size-rationale`（三维度实测值和档位的 JSON 数组），写入 `workflow-state.json.size_rationale`，`status` 也会显示。格式不对或最高档不等于 `--size` 时初始化失败，不创建任何目录。旧状态没有该字段时仍可恢复和校验；SOLO overflow 升级后保留初始判定依据。
- 同步更新 `SKILL.md`、`rules/stages/solo.md`、`references/manual-runtime.md`、`templates/workflow-state.json` 和测试。

**阈值**：

| 维度 | small | medium | large |
|------|-------|--------|-------|
| 代码改动量 | ≤ 3 文件 | 约 4–10 文件 | 更大范围（> 10 文件） |
| 影响模块数 | 单一模块 | 2–3 个模块 | > 3 个模块或跨业务域 |
| 风险等级 | 无接口、数据模型、迁移、架构变更，无新依赖，无高风险发布 | 局部接口调整或少量新依赖 | 架构变更、数据模型或迁移变更、≥ 3 个新依赖、需新测试套件、高风险发布 |

合并规则同 Classic：任一维度命中 large→large；否则任一命中 medium→medium；全部 small 才是 small。

### 如何使用改动后的版本

npm 上已发布的 `loopforge-cli` 不含这些改动，需要从本仓库安装。需要 Node.js 20+ 和 Python 3.8+。同一项目同一宿主只能启用一个 edition。

Classic：

```bash
# 预览将安装哪些文件（只读，不写项目）
node /path/to/LoopForge/local/bin/loopforge.mjs plan claude

# 安装 Classic 工作流到目标项目（claude 可换成 codebuddy、codex、cursor）
node /path/to/LoopForge/local/bin/loopforge.mjs install claude --project-root /path/to/your/project

# 查看安装状态 / 卸载
node /path/to/LoopForge/local/bin/loopforge.mjs status claude --project-root /path/to/your/project
node /path/to/LoopForge/local/bin/loopforge.mjs uninstall claude --project-root /path/to/your/project
```

安装后，在目标项目的 Claude Code 里用 `/start-devflow "<需求>"` 启动。判定表在目标项目的 `.claude/runtime/start-workflow.md` 和 `.claude/commands/start-devflow.md` 里。

Portable：

```bash
# 安装 Portable Agent Skills 到目标项目（claude 可换成 codebuddy、codex、cursor、pi、dsh、hermes）
node /path/to/LoopForge/local/bin/loopforge.mjs skills install claude --project-root /path/to/your/project

# 查看安装状态 / 卸载
node /path/to/LoopForge/local/bin/loopforge.mjs skills status claude --project-root /path/to/your/project
node /path/to/LoopForge/local/bin/loopforge.mjs skills uninstall claude --project-root /path/to/your/project
```

安装后，在目标项目的 Claude Code 里用 `/devflow "<需求>"` 启动。判定矩阵在 `.claude/skills/devflow/references/workflow-contract.md` 里。

修改后重新生成并校验：

```bash
cd local
# Classic：改了 .codex/runtime/start-workflow.md 之后
python3 scripts/build-classic-hosts.py --write
python3 scripts/build-classic-hosts.py --check
python3 -m unittest discover -s tests -p 'test_phase0_judge.py'

# Portable：改完后跑配置校验和测试
python3 skills/devflow/scripts/validate_config.py
python3 -m unittest discover -s skills/devflow/tests -p 'test_*.py'
```

LoopForge 的本地工作流组件，在 CodeBuddy、Codex、Cursor、Claude Code、Pi、DeepSeek Harness 或 Hermes Agent 中使用，无需启动平台。

Local workflows for LoopForge, running inside an existing coding assistant without the platform server.

Requires **Node.js 20+ and Python 3.8+**, plus a supported coding assistant. This npm package installs Local workflows, not the Docker platform.

需要 **Node.js 20+、Python 3.8+** 和受支持的编程助手。此 npm 包安装本地工作流，不安装 Docker 平台。

Classic workflows configure agent execution permissions and hooks. Review the generated configuration before use; only install into projects you trust and back up existing settings. See the [security policy](https://github.com/Tencent/LoopForge/blob/main/SECURITY.md).

Classic 工作流会配置 Agent 执行权限与 Hook。使用前请检查安装配置，仅安装到可信项目，并备份已有设置；权限边界见[安全政策](https://github.com/Tencent/LoopForge/blob/main/SECURITY.zh-CN.md)。

```bash
# Run in the project where you want to install the workflow.
# 在需要使用工作流的目标项目中运行。
# Replace X.Y.Z with the published version for your setup.
# 将 X.Y.Z 替换为与你的环境匹配的已发布版本。
npx -y loopforge-cli@X.Y.Z install claude
npx -y loopforge-cli@X.Y.Z status claude
```

Start with `/start-devflow "<request>"` in Claude Code. Replace `claude` with `codebuddy`, `codex`, or `cursor` when installing for another host; use `skills install pi`, `skills install dsh`, or `skills install hermes` for Portable hosts. DSH uses `/devflow "<request>"` after installing the Skill, and the optional DSH plugin adds `/loopforge` task controls. Hermes loads the project skill after `hermes skills trust .`; its optional native plugin adds the same `/loopforge` controls.

在 Claude Code 中通过 `/start-devflow "<需求>"` 启动。其他宿主的安装命令、入口及 Portable 用法见统一文档。

- [使用指南](https://github.com/Tencent/LoopForge/blob/main/docs/local/usage.zh-CN.md) · [Usage guide](https://github.com/Tencent/LoopForge/blob/main/docs/local/usage.md)
- [Classic / Portable](https://github.com/Tencent/LoopForge/blob/main/docs/local/editions.md)
- [项目首页 / Project](https://github.com/Tencent/LoopForge) · [贡献 / Contributing](https://github.com/Tencent/LoopForge/blob/main/CONTRIBUTING.md)

已有包名 `loopforge-cli`、`devflow-workflow` 和 `loopforge` 命令保持兼容。

Existing package names and commands remain compatible.

Third-party notices are maintained at the repository root. Packaging generates a local notice and includes it with `LICENSE` in npm, Python and release archives. Project policies and release history are shared at the repository root.
