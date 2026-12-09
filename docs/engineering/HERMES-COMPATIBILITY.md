# Hermes 会话兼容

引擎按实际接口检查 Hermes 会话能力。旧版 CLI 已验证的源码基线为 v0.21.1 (`cdf4c765213d7f4f7562f642e2b2df00d42c8ffd`) 和 v0.21.3 (`afc3b7c6f3`)；网关版已实测 v0.22.5 (`bf0203a794a07aac3ff764972ab9087baa4e4f4e`)。其他构建需满足对应接口契约，完整可用性仍需隔离验证。

`hermes_runtime.gateway_source()` 按 `gateway_runtime_cli.py` 与 `gateway_chat_startup.py` 源码布局识别网关路径，连接时继续校验协议及所需能力。旧版继续由 CLI 子进程执行，使用 `hermes_overlay` 注入每次执行的 MCP 配置与凭据；网关版使用官方会话级 MCP 和 admission 回执，详见 [网关执行适配](HERMES-GATEWAY.md)。版本字符串用于诊断。

已有 `runtime='hermes'` 绑定的唤醒状态检查复用相同能力分流。旧版在读取原生查询缓存与获取网关连接前返回 CLI 进程检查；按 profile、引擎会话名和原生会话 ID 匹配，空闲、忙碌和未知状态继续保持三态语义。会话切换、未结束网关执行及待清理状态继续保护原归属。网关版查询失败继续暂缓该会话。设计与恢复边界见 [旧版状态分流](../design/2026-11-09-hermes-legacy-state-routing.md)。

## 入口与源码

`engine.hermes_runtime` 供安装检查、唤醒和会话适配共用。入口按 `HERMES_BIN`、`HERMES_HOME/bin`、该 home 下源码虚拟环境、PATH、默认安装目录顺序选择。Windows 默认安装目录覆盖 `%LOCALAPPDATA%/hermes` 的 bin 启动器与 `hermes-agent/venv/Scripts/hermes.exe`。

Windows 支持纯转发 CMD/BAT，以及 Hermes 0.22.x 安装器生成的单条 `"<绝对python.exe>" -I -c "import base64; exec(base64.b64decode('<载荷>'))" %*`。入口定位函数保留带固定参数的启动器路径，`command()` 将其展开为 Python EXE、`-I`、`-c` 和原始载荷组成的 argv；唤醒与 gateway 共用该前缀，以 `shell=False` 原生传参。解析仅验证包装语法、目标路径和 base64/UTF-8 编码，安装检查保持静态。额外命令、控制流、未解析变量、相对目标及任意其他固定参数会返回配置错误。源码定位对纯转发包装使用实际目标，对固定参数启动器使用安装器发布的 bin 所属目录。

从实际入口附近识别含 `hermes_state.py` 和 `hermes_state_registry.py` 的源码目录，支持源码虚拟环境与根目录 bin 布局。`HERMES_HOME/hermes-agent` 存在时，识别结果必须与其一致。运行中已导入的 Hermes 状态模块也必须属于同一源码；更换安装后重启引擎。

`HERMES_HOME` 表示引擎管理的 Hermes 根目录，命名成员的数据库位于其 `profiles/<name>/state.db`。profile 范围的 home 保持 CLI 管理模式。配置显式入口时同时配置对应的 home，避免默认目录归属歧义。

## 能力与会话

安装与启动检查静态读取源码声明，输出源码路径、版本、ID 模式、接入模式（`mode`：`gateway`/`legacy`）及兼容状态，保持数据库和源码执行隔离（只读：不导入源码、不创建 profile 或会话数据库、不启动网关）。执行前检查实际导入来源、`hermes_state_registry.acquire` 与 SessionDB 的 `create_session`、`get_session`、`set_session_title`、`resolve_session_by_title`、`delete_session_if_empty`、`get_compression_tip`、`close`。

网关布局（`hermes_cli/gateway_runtime_cli.py` 与 `gateway_chat_startup.py` 齐备）按网关入口判定：会话读写经网关协议，安装自检只确认入口布局，不再静态核对 SessionDB 七方法；实时连通性与协议能力在连接时校验，静态通过不兜底放行。该布局下报告 `mode: "gateway"`、`session_check: "gateway"` 并附区分安装检测与实时连通性的说明。

旧版（legacy）布局保留七方法静态核对，并区分三态：SessionDB 为动态导出（模块级绑定、别名导入、`__getattr__`、映射表）时静态无法确认方法，报告 `session_check: "dynamic"` 不判缺失，实际接口仍由执行前导入校验；未定义 SessionDB 且无动态导出按确实缺失报准确原因；源码读不了或解析失败按「无法确认」报告。

新版调用 `hermes_state_ids.new_session_id()`。该模块文件缺失的旧版采用其 CLI 原有的时间戳加六位 UUID 十六进制格式。模块存在时的内部依赖、语法或接口异常会明确失败。数据库创建、标题设置和失败清理由原生 SessionDB 执行。

已绑定会话继续用真实 session_id；标题仅用于旧会话首次迁移。`/new`、generation、失效绑定检查及压缩续接保持既有行为。

## MCP 注入

旧版 CLI 的每次执行登记在 `wake_runs`，`runtime='hermes'`。引擎通过 `hermes_overlay` 注入当前代签名凭据；HTTP 鉴权按 `(session, started_at)` 查找活动执行，并核对成员、项目、话题和当前签名代次。该路径与 Codex 本地执行共用校验，执行结束、身份不符、记录缺失或签名代次轮换后返回 401。网关执行优先按 `hermes_executions` 校验，终态和跨重启代次契约见 [网关执行适配](HERMES-GATEWAY.md)。

旧版 CLI 回复链路的验收覆盖持久密钥初始化后的 MCP 读消息、`group_send`、`group_mark_seen` 和结束撤销。完整交付需要核对消息落库和原收件箱状态。

固定 MCP 写在 `HERMES_HOME/config.yaml` 顶层 `mcp_servers`（`{name: {command, args, env}}`），网关启动时加载，会话快照 `info.mcp_servers` 列出已加载名称。该字段缺失或类型异常按「未知」处理，不能当作空列表。

会话级 MCP 走 `session.mutate` 的 `editor_mcp` 操作，必填 `session_id`、`request_id`、`expected_revision`、`expected_generation`、`operation`、`payload={"mcp_servers":[spec…]}`。`spec` 为 ACP `McpServerStdio`，`env` 必须写成 `[{name, value}]` 列表。该操作只对 `policy.source == "acp"` 的会话开放；`session.create(source="tool"|"cli")` 的会话调用返回 `invalid_params`。

编辑器 MCP 的明文列表只保留在网关进程内，落盘与回执只有 fingerprint，网关重启后不恢复，客户端需重新注入。工具清单在 admission 起始冻结：同一会话再次更新且工具 schema 未变时复用既有连接（进程内环境变量不刷新）；schema 变化后新会话首次执行才会加载新清单。需要「换地址或换凭据立即生效」时，重建会话或重启网关。

网关 authority 端口按需挂载 dashboard：`GatewayDashboardMount.ensure()` 在首个非 ws 请求时导入 `hermes_cli.web_server.app` 并绑定监听状态（`gateway/run_api.py:38-83`），随后以 `_configure_auth_gate(bound_host, False, None, None)` 和 `withhold_session_token = True` 启用认证门。`/api/mcp/servers` 注册在 dashboard 的 `web_routers/mcp.py`，不带本地 ticket 的请求由 `auth_middleware` 在 `/api/*` 上返回 401（`hermes_cli/web_server.py:444-462`），其校验函数为 `_has_valid_session_token`（292-303）；`_require_token`（318-340）只被少数敏感路由显式调用，不是全局门。回环模式 `auth_required` 为假时这条 token 门生效。因此 401 表示缺少 dashboard 认证凭据，不是该端口没有配置路由。配置写入需带本地 ticket 走 dashboard，或离线修改 config 后重启网关。

验证：`python -B scripts/gw_mcp_probe.py` 覆盖清洁基线、固定配置、两项反向隔离与会话级注入，详见 [测试索引](../../scripts/TEST_INDEX.md) 与 `reports/research/hermes-gateway/evidence-2026-10-28-task253/`。

## 故障处理

- 旧版已有绑定持续提示 `transport_error`：更新包含旧版状态分流修复的 bot-group 后手动重启引擎、刷新页面。仍有效的 queued 作业按原 ID 和顺序恢复调度，保留话题发言位、会话及绑定代次；运行中的 CLI 或未知进程状态继续等待。安装或更换 Hermes 后重启引擎，重新核对实际入口和源码归属。
- `HermesCompatibilityError`：检查日志中的缺失模块或接口，更新或修复 Hermes 后重启引擎。
- `HermesConfigurationError`：统一 `HERMES_BIN` 与 `HERMES_HOME` 指向的安装；修正后重启引擎。
- 两类异常均归为 `configuration`，聊天给出对应操作提示，具体路径与模块详情保留在诊断日志。

Hermes 检查结果单独报告，服务本体与 Codex 保持可用。静态检查通过后，运行期仍会验证实际导入依赖；版本字符串用于诊断，完整可用性以实际接口和隔离运行结果为准。

## 验证

运行 `scripts.test_hermes_compatibility`、`scripts.test_execution_errors`、`scripts.test_install`、`scripts.test_hermes_transport` 和 `scripts.test_runtime_fork`。对每份真实源码运行 `scripts/verify_hermes_compatibility.py --source <源码目录>`，使用临时 home 和数据库验证创建、恢复、标题迁移、历史保留、`/new`、压缩续接、失效绑定和独立进程重启恢复。详见 [测试索引](../../scripts/TEST_INDEX.md)。
