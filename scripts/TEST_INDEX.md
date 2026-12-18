# 测试脚本索引

Hermes 提交回执与断线恢复使用项目 Python 运行 `python -X utf8 -B -m scripts.run_isolated_tests --report <项目主目录下忽略的新绝对目录> scripts.test_hermes_submission scripts.test_hermes_gateway_ledger scripts.test_hermes_gateway_migration scripts.test_hermes_rpc_recovery scripts.test_hermes_gateway scripts.test_hermes_prompt_state`。临时 SQLite、模拟网关与回环 WebSocket 覆盖发送前断线、终态丢回执、快照找回、重启、停止与写入竞态、权限变更、话题轮换、点名清理、退避及预算。按下文 Relay 说明用 `python -X utf8 -B -m unittest scripts.test_relay_gateway.RelaySpawnRaceTests scripts.test_relay_gateway.RelayHandshakeTests scripts.test_relay_gateway.RelayFrameTests scripts.test_relay_dialer.DialerConnectionTests` 检查双向重连。使用包含存储夹具的 Hermes 源码及其 Python 运行 `<Hermes Python> -X utf8 -B scripts/verify_hermes_admission.py --hermes-source <Hermes 源码目录>`，在临时 profile 的真实存储中检查 queued、started、terminal 三阶段幂等、异载荷拒绝与无第二次执行。无需生产网关或模型。

远程会话绑定与凭据维护使用项目 Python 运行 `python -X utf8 -B -m scripts.run_isolated_tests --report <项目主目录下忽略的绝对报告目录> scripts.test_hermes_gateway scripts.test_hermes_gateway_sessions scripts.test_hermes_session_reuse scripts.test_hermes_handoff_scheduling scripts.test_hermes_rpc_recovery scripts.test_hermes_startup`。临时 SQLite 和模拟 Gateway 覆盖按标题与已存 ID 绑定、凭据轮换及撤销、配置变更后刷新、携带 editor 恢复 MCP、停止时定位回滚消息和本地请求兼容性。无需在线节点或模型。

远程执行过程增量读取使用项目 Python 运行 `python -X utf8 -B -m scripts.run_isolated_tests --report <项目主目录下忽略的绝对报告目录> scripts.test_remote_reasoning scripts.test_reasoning_window scripts.test_hermes_rpc_recovery scripts.test_relay_gateway.RelayFrameTests`。临时 SQLite、模拟网关及真实回环 WebSocket 覆盖窗口切换、增量与空轮询、游标失效和重置、旧端兼容、回复归属、拒绝信息脱敏、超时和分块。使用带依赖和存储测试夹具的 Hermes 源码及其解释器运行 `<Hermes Python> -X utf8 -B scripts/verify_remote_transcript.py --hermes-source <Hermes 源码目录>`，在临时 profile 验证七字段白名单、严格类型和范围、方向及会话绑定、工具投影和三阶段 JSON 大小。无需在线网关或模型。

远程历史查询与出站心跳超时使用项目 Python 运行 `python -X utf8 -B -m scripts.run_isolated_tests --report <项目主目录下忽略的绝对报告目录> scripts.test_remote_reasoning scripts.test_config scripts.test_relay_retry.PluginWindowTests scripts.test_relay_plugin.GatewayInvitationConfigTests scripts.test_relay_plugin.VersionTests.test_release_archive_hello_version_matches_engine_version`。使用临时实例、模拟网关与随机回环端口，覆盖 `GROUP_REMOTE_RESUME_TIMEOUT_SECONDS`、`GROUP_REMOTE_EXPORT_TIMEOUT_SECONDS`、Hermes `config.yaml` 中 `platforms.bot-group-relay.extra.ping_timeout_seconds` 的默认值、无效值回退和实际调用传参，核对插件忽略旧超时环境变量、已配对节点与命令行及私聊注册使用平台配置，以及超时退避、重连和插件归档握手。运行环境需具备项目依赖和可写的报告目录。

Windows Codex 代理、宿主 default 的目录映射和工作区修复后的续投使用项目 Python 执行 `-X utf8 -B -m unittest scripts.test_native_runtime scripts.test_project_workspaces scripts.test_workspace_resources scripts.test_codex_project_access scripts.test_message_stale_failure`。临时目录须位于 Git 仓库外。用例使用临时仓库、SQLite、Codex home 和模拟代理。用 `scripts/test_workspace_save_browser.py` 验证切换模式后显示成员页。

项目向导、话题成员和 SOUL 模板回归使用装有 Playwright 的项目 Python 与 Chrome。运行 `scripts/test_project_setup_browser.py` 验证首次提交前重新检查、展开文件差异、保留勾选并完成提交。运行 `scripts/test_thread_members_browser.py --evidence <报告目录>/members` 检查已收口话题的卡片菜单入口、成员列表及增删。运行 `scripts/test_profile_soul_templates_browser.py --evidence <报告目录>/soul` 检查中文和英文关闭按钮及模板引用。使用仓库外临时 Git、隔离数据库或拦截的 HTTP 请求。运行 `-m unittest scripts.test_profile_credentials scripts.test_profile_create` 验证 Hermes 两种凭证定义格式、动态表达式拒绝及创建回滚。

待核对催办与普通点名共存的回归使用 `python -X utf8 -B -m scripts.run_isolated_tests --report <项目主目录下忽略的绝对报告目录> scripts.test_task_resume_recovery scripts.test_task_retry`。用例覆盖旧库恢复、连续重启、未读消息只派发一次、原任务保留待核对以及按原提醒解除。

进程等待恢复和纠偏消息回归使用 `python -X utf8 -B -m scripts.run_isolated_tests --report <项目主目录下忽略的绝对报告目录> scripts.test_hermes_process_waits scripts.test_steer_messages`。隔离 SQLite 和模拟网关验证旧进程退出证据、重启恢复、原唤醒投递、停止后切换会话、工作及话题纠偏、目标已读和其他成员未读。页面验证使用 `node scripts/test_thinking_lifecycle.cjs` 和 `python -X utf8 -B scripts/test_execution_state_browser.py --evidence <隔离报告目录>`，浏览器用例需要 Playwright 和 Chrome。

新建与导入项目的 Git 编辑器配置使用项目 Python 运行 `-X utf8 -B -m unittest scripts.test_project_import_supplement scripts.test_project_setup`。临时项目目录应位于 Git 仓库外。用例验证导入后空消息提交失败、显式消息提交成功、新建项目的成员 worktree 继承配置，以及已有仓库保留自定义编辑器。

双向重连窗口使用项目 Python 运行 `-X utf8 -B -m unittest scripts.test_relay_retry scripts.test_relay_plugin scripts.test_relay_dialer scripts.test_plugin_listen_pairing scripts.test_relay_multiple_engines`。隔离数据库和配对目录、模拟时钟及随机回环端口覆盖 25 次拨号、601 秒固定等待、认证超时和明确拒绝、重启后停拨、私聊恢复、节点页重试和方向切换。运行 `-m scripts.test_relay_direction_browser --evidence <隔离报告目录>` 验证本机停止原因、同方向手动重试和云端私聊提示，节点卡片复用下文的 `test_relay_nodes_browser` 命令。 `scripts.test_relay_retry` 另覆盖适配器退出、工作进程异常退出、独立进程私聊请求、恢复后复用连接，以及已认证链路掉线时的首次原因和耗尽汇总。

方向切换的两个时序用例可单独运行 `-X utf8 -B -m unittest scripts.test_plugin_listen_pairing.FirstJoinTests.test_gateway_direction_roundtrip scripts.test_plugin_listen_pairing.FirstJoinTests.test_gateway_restores_listen_only_pairing`。用例在插件完成出站认证并关闭原监听后模拟端口占用，监听恢复用例在断开原连接前安装认证观察点，配对预览前通过临时证书和 WebSocket Ping/Pong 确认回环监听已就绪。检查组合稳定性时，按上文五模块顺序启动三个独立进程，依次跑完，逐轮保存原始输出。可加 `-W default::ResourceWarning` 检查资源回收。

远程节点删除和双向重连日志使用项目 Python 运行 `-X utf8 -B -m unittest scripts.test_relay_register_contract scripts.test_relay_plugin scripts.test_relay_gateway scripts.test_relay_dialer`，使用临时 SQLite、回环 WebSocket 和合成凭据。覆盖删除与重新配对、权限和执行占用、断开在线节点、旧凭据失效、连续超时去重及拨号耗尽。界面确认、取消和卡片刷新复用 `-m scripts.test_relay_nodes_browser --evidence <隔离报告目录>`（Playwright 和 Chrome）。

引擎状态栏语言回归复用 `scripts/test_ui_language_browser.py --evidence <新证据目录绝对路径>`（项目 Python、Playwright、Chrome、合成路由），覆盖中英文切换时首次连接、已连接、重连和已断开的状态与文字。远程成员离线维护回归用项目 Python 运行 `-X utf8 -B -m scripts.run_isolated_tests --report <项目主目录 reports/tests 下的新绝对目录> scripts.test_hermes_session_reuse scripts.test_relay_gateway`，覆盖离线跳过、在线但无活动链路、上线后继续换证或释放订阅、心跳过期与断链只记录一次。出站拨号使用自带随机回环端点的 `-X utf8 -B -m unittest scripts.test_relay_dialer`。

## 消息界面

### Markdown 正文

在隔离项目的群聊和话题中，用成员选择器插入一次点名，然后粘贴以下内容。分别检查新消息和刷新后载入的历史消息。

````markdown
图里**没有公式文本**，中间标着 `+` 和 `=`。

**三点要收紧：**
1. **第一项**，保留中文标点。
2. **第二项**，保留行内代码 `@user **原文**`。
3. **第三项**，保留换行。

- [示例](https://example.org/)
- <img src=x onerror=alert(1)>
- [无效链接](javascript:alert(1))

```text
@user **原文**
```
````

核对加粗、两类列表、代码和点名显示。代码中的符号保持可见，HTML 显示为文字，只有 HTTPS 示例可点击。选中加粗文字，再加载其他消息，核对选区和原始消息内容。深浅主题各检查一次，窄栏检查时只显示消息列。点名和系统事件回归运行 `node scripts/test_mentions_you.cjs`、`node scripts/test_system_notification.cjs`、`python -B -X utf8 -m scripts.test_member_mentions_browser` 和 `python -B -X utf8 -m scripts.test_mentions_you_browser`。浏览器测试需要 Playwright 和 Chrome。

### 消息控件

远程配置和同名点名联合回归使用 `python -B -X utf8 -m scripts.verify_relay_first_join_network --profile-mentions --browser --lan <本机隔离网卡IPv4> --port <分配端口> --hermes-source <Hermes源码> --evidence <绝对报告目录>`。可传 `--plugin-dir <解包目录>` 核验分发资产。两台临时网关的物理 profile 均为 default；检查大于 1 MiB 的配置双向回读、备份、版本冲突和双向 WSS 环境配置编辑，并验证两种点名顺序的页面显示、收件箱和网关 submission ID。独立界面回归使用 `python -B -X utf8 -m scripts.test_member_mentions_browser`。协议协商、旧插件与掉线处理使用 `python -B -X utf8 -m unittest scripts.test_profile_config scripts.test_relay_multiple_engines`。

以下浏览器用例在安装了 Playwright 和 Chrome 的项目 Python 环境中运行，使用隔离消息数据。

| 控件 | 验证方法 | 验收要点 |
| --- | --- | --- |
| @ 点名与「提到我」徽章 | `node scripts/test_mentions_you.cjs` 和 `python -B -X utf8 scripts/test_mentions_you_browser.py --evidence <报告目录>` | 点名文字加粗、背景透明；本人被点名时显示中英文徽章；撤回、断链及其他成员被点名时不显示本人徽章。 |
| 撤回 | 浏览器手动检查：以用户身份打开有消息的隔离页面，将鼠标移到消息行上，检查按钮尺寸并点击「撤回」，看到确认框后取消。 | 字号 13px，按钮高度至少 28px，左右内边距各 10px。 |
| 停止 | `python -B -X utf8 scripts/test_stop_button_browser.py --evidence <报告目录>` | 按钮留在气泡头部，显示「停止 / Stop」；默认和悬停背景均透明，字号 12px、字重 600，点击区至少 40 × 26px。模拟确认后核对 `POST /stop` 的成员、项目与话题。 |

**中英文界面检查**

`test_ui_language_browser.py` 也在 390px 宽度打开“全部项目”，核对英文标记，点击另一项目并切回中文后，核对“● 当前”仅出现在新选中的项目旁。

桌面通知（req#188 task#352）运行 `env -u PYTHONPATH py -3.10 -X utf8 -B scripts/test_desktop_notifications_browser.py --evidence <报告绝对目录>`：真实 Chrome 合成路由 + Notification 桩验证隐藏/失焦弹通知、聚焦仅原提醒、同会话合并不同会话独立、去重重扫不重弹、拒绝权限不弹、点击聚焦并按会话定位最早未读 @、右下角 @提醒徽标照常，截图写入证据目录。

桌面通知回归同时核对图标解码、同标签替换的 `renotify` 和重复查询去重。运行 `node scripts/test_mention_persistence.cjs` 检查查询重叠时合并补查、首次历史静默和新提及通知。运行 `node scripts/test_mentions.cjs` 使用共享中文词表验证点名选择。原生复验在工作区隔离 Chrome 中授权测试站点通知，切换到另一标签页后最小化窗口，确认页面隐藏且失焦。经 SSE 分两批送入同会话的新提及，检查两次显示事件、相同标签、再次提醒标志及计数。系统横幅需另行观察。
界面中英文切换（req#178 task#333）的提交前静态检查运行 `py -3.10 -X utf8 -B scripts/check_ui_cjk.py`：扫描 frontend 全部 JS 与 index.html 的硬编码中文与 CJK/全角标点，豁免注释、词表、t() 词条 key、data-i18n 属性及元素 fallback、双语语言入口与服务器数据；title/aria-label/placeholder 属性值含 CJK 或全角标点时同元素必须带对应 data-i18n-* 标记，有命中退出码 1。界面中英文切换（req#178 task#333）用项目环境运行 `env -u PYTHONPATH py -3.10 -X utf8 -B scripts/test_ui_language_browser.py --evidence <报告绝对目录>`（Playwright 与 Chrome）。合成路由隔离验证：设置菜单「语言 / Language」双语入口、切换英文后聊天/设置/管理页文案立即跟进、重开记住选择、切回中文恢复、已发送消息原文不变、任务面板与成员管理对照、无消息空态英文、390px 窄屏不溢出、英文模式弹窗/HUD/懒创建路径（项目详情成员 tab、移出成员弹窗、composer 图片按钮）无 CJK 残留、属性层扫描（全部 aria-label/title/placeholder 属性含隐藏元素，豁免服务器数据/协议标记/双语入口）无 CJK 残留、时间线与权限入口（撤回消息半角括号、任务修订事件半角标点、权限 tab 选择器空态英文），截图写入证据目录。vm 用例执行 index.html 内联脚本片段时共用 `scripts/i18n_vm_stub.cjs` 提供的词表桩，与浏览器 zh-CN 行为一致；新增依赖全局 t()/getUILanguage 的片段用例在 ctx 中挂 `ctx.t`、`ctx.window = {t}`、`ctx.getUILanguage`。

远程监听证书并发创建与复用、明文拒绝、错误指纹和旧协议回连保护使用 `python -B -X utf8 -m unittest scripts.test_relay_tls`。原节点从 WS 迁移到 WSS 的登记与网关重连由 `scripts.test_plugin_listen_pairing.FirstJoinTests.test_renewal_command_updates_existing_node_and_waiting_gateway` 覆盖。

自签证书首次配对及指纹持久化使用 `python -B -X utf8 -m unittest scripts.test_plugin_listen_pairing.FirstJoinTests.test_cli_self_signed_first_pairing_requires_trusted_fingerprint scripts.test_plugin_listen_pairing.FirstJoinTests.test_cli_exits_after_pairing_then_gateway_connects_from_disk`。用隔离数据库、临时配对文件和随机回环 WSS 端口验证缺少或传错指纹时的 CLI 提示、仅使用预存指纹配对后网关从磁盘重连，以及旧记录的成员和引擎地址匹配。

同一 Hermes profile 连接多台引擎使用 `python -X utf8 -B -m unittest scripts.test_relay_multiple_engines`。两套临时数据库和引擎进程、随机回环端口、TLS 监听及替身 Hermes 网关验证双向切换、同名会话、并发回信、重连与适配器重启。历史兼容用例读取本地 Git 标签 v0.3.3 和 v0.3.4 的原版插件执行握手与 RPC，需有这两个标签。相关安装与单节点回归见 `scripts.test_relay_installer`、`scripts.test_relay_plugin`、`scripts.test_relay_gateway`、`scripts.test_relay_dialer` 和 `scripts.test_plugin_listen_pairing`。

升级文件清单原子替换：运行 `python -X utf8 -B -m unittest scripts.test_upgrade.ManifestReplaceTest`。使用临时目录和模拟的 Windows 文件占用错误，覆盖占用解除后继续升级、重试耗尽和其他错误保留上一份清单。

远程长历史分块传输使用项目 Python 运行 `python -X utf8 -B -m unittest scripts.test_relay_gateway.RelayFrameTests scripts.test_plugin_listen_pairing.DirectionBDialTests.test_streamed_history_engine_dials`。使用临时数据库、随机回环端口和合成历史，验证两种拨号方向、原会话恢复、完整导出、分片提前到达、连接释放、中断及另开流发送。无需 ECS 或模型。

远端点对点唤醒使用项目 Python 执行 `python -X utf8 -B -m unittest scripts.test_relay_message_wake scripts.test_plugin_listen_pairing.EntryIdentityAndProxyTests`。临时数据库验证撤回、合并排队、投递与已读分离、失败再投，并用文件系统链接核对会话上报的 venv 解释器路径。

远程 Hermes 单文件安装器使用 `python -X utf8 -B -m unittest scripts.test_relay_installer`。从真实插件构建归档和 `install-relay.pyz`，验证资产摘要、文件清单、损坏包拒绝、目标 profile、首次安装、依赖失败、启用失败回滚、重试与配对保留。测试使用临时 profile 和模拟的 Hermes、依赖安装命令；Windows 测试替代 Linux 文件锁和符号链接。发布时另在 Linux ECS 验证实际依赖安装和网关加载。

远程协作根目录使用 `python -X utf8 -B -m unittest scripts.test_remote_workspaces`。在临时 Git 仓库验证共享 master、独立具名 worktree、重复准备、基线未发布、分叉与保留未提交文件，以及远端分支推送并在办公机合并。下文的 `scripts.verify_relay_first_join_network` 使用隔离 bare 仓库验证缺少基线时的话题回复、点对点收发与已读、领取受阻，以及发布基线后同一会话进入 worktree 并领取任务。`scripts.test_relay_nodes_browser` 在 1280px 和 390px 下检查协作根目录标签、输入框和按钮同排占满卡片内容宽度，并验证节点卡的保存、错误回显和不同节点的值。

远程节点换发回归使用 `python -X utf8 -B -m unittest scripts.test_plugin_listen_pairing.FirstJoinTests.test_renewal_command_updates_existing_node_and_waiting_gateway scripts.test_plugin_listen_pairing.FirstJoinTests.test_renewal_is_scoped_and_cancellable`。临时 SQLite 和随机回环端口验证原节点换发、网关恢复、来源限制、取消与重复执行。`python -X utf8 -B -m scripts.test_relay_nodes_browser --evidence <报告目录>` 在 Chrome 核对转发指引、复制内容、取消、完成和清除。

邀请命令与日常连接的交接使用 `python -X utf8 -B -m unittest scripts.test_plugin_listen_pairing.FirstJoinTests.test_cli_exits_after_pairing_then_gateway_connects_from_disk scripts.test_relay_plugin.TicketTests scripts.test_relay_plugin.RelayClientTests`。项目 Python 在隔离 SQLite、临时插件状态目录和随机回环端口验证配对确认后 CLI 退出、重读已保存的引擎地址和凭据、重复命令保留在线连接，以及当前 profile 的 interactive 网关票据。

远程 Hermes 项目成员刷新回归使用 `python -X utf8 -B -m unittest scripts.test_relay_gateway.RelayConnectionSplitTests`。隔离 SQLite 与随机回环端口上的 WebSocket 验证名单在远程应答前返回、远端工作会话的有无、租约释放及离线状态。使用装有 Playwright 和 Chrome 的项目环境运行 `python -X utf8 -B scripts/test_member_name_browser.py`，验证慢节点等待期间可编辑成员，快节点先完成，回填保留输入焦点，失败仅标记对应远程行。

启动依赖与页面重启回归使用项目虚拟环境执行 `python -X utf8 -B -m unittest scripts.test_install scripts.test_posix_compatibility scripts.test_service_restart scripts.test_service scripts.test_windows_bat`。覆盖声明和锁定清单变化、环境标记、缺包或版本不符回执、原实例保持在线、兼容声明自动刷新记录及重新启动。真实 Windows 重启使用临时程序副本、隔离数据库和随机端口。

远程节点旧库升级启动回归使用 `python -X utf8 -B -m unittest scripts.test_service_restart.RestartTests.test_startup_migrates_legacy_relay_before_restoring_switch`。用项目 Python 在随机回环端口启动完整引擎，隔离临时库中预置缺少身份表的旧节点，核验健康接口、节点列表和切换恢复，最后通过管理员接口退出。

### Hermes 项目成员换模

Hermes 项目换模回执、定向提醒与注册默认值覆盖在 `scripts.test_hermes_gateway_sessions`、`scripts.test_discovery` 和 `scripts.test_profile_create`，使用项目 Python 运行 `-m scripts.run_isolated_tests --report <报告绝对目录> <模块...>`。界面用 `python -B scripts/test_project_models_browser.py`（Playwright 和 Chrome）检查桌面和 390px 宽度的项目范围提示。

原生换模回归使用 Hermes 环境的 Python 执行 `-X utf8 -B scripts/verify_hermes_session_reuse_native.py --model-switch --hermes-source <Hermes源码> --mcp-python <项目Python> --evidence <新报告目录>`。测试在独立 home 和 SQLite 中运行真实网关和本机回环模型端点。首轮请求在途时通过项目设置保存 B，连续两次触发长上下文确认，再关闭隔离 profile 的该项确认。四轮共用一个会话，端点依次收到 A、A、A、B，用户提醒数依次为 0、1、1、1。

结果保存在报告目录的 `result.json`。`session` 应在四轮中一致，`models` 是回环端点实收的请求模型，`notices` 是截至该轮发给用户的提醒。桌面与窄屏截图可通过 `test_project_models_browser.py --screenshot <报告目录>/editor.png` 保存。

### 远程 Hermes 首次接入

允许来源 IP 的网络标注使用 `python -X utf8 -B -m unittest scripts.test_ip_allowlist` 验证，覆盖同一来源 IP 按成员匹配入站接口、无连接记录的共享地址，以及公网 IPv4/IPv6。节点卡标签与精确 IP 增删操作由下列浏览器用例验证。

监听地址识别与过滤由 `python -X utf8 -B -m unittest scripts.test_listen_control.ListenApiTests` 验证。模拟具名网卡和 IPv4/IPv6 地址，覆盖 Mihomo 过滤、Hyper-V 保留、局域网及公网标签。用 `python -X utf8 -B -m scripts.test_relay_nodes_browser --evidence <报告目录>` 在 Chrome 检查选项文字、保存的 IP 和实际监听摘要。

合并后复验插件启动、配对确认及连接恢复，在仓库根目录使用项目 Python 运行 `python -X utf8 -B -m unittest scripts.test_relay_plugin scripts.test_plugin_listen_pairing`。将 `TMPDIR`、`TMP`、`TEMP` 指向已分配的测试数据目录，允许本机测试监听。安装包验收另按下文的页面联验运行，并指定实际解包目录。

指定网卡监听动态配置（req#172 task#321）回归在 `scripts.test_listen_control`：单模块运行 `python -X utf8 -B -m unittest scripts.test_listen_control`（临时 SQLite；远程监听用独立高位端口 TEST_PORT=18820 真实 socket 验证，不动主引擎 8180）。覆盖：枚举不含通配/回环/链路本地/组播、校验拒绝 0.0.0.0/::/回环/非本机地址、无来源绑定时允许启用，未绑定来源仅可在有效邀请期间进入首次 WebSocket 握手、真实 TCP 连远程监听地址（绑定来源 200/移除绑定后 403/停用后拒绝连接）、端口占用失败如实报错并回滚配置、模拟进程退出后 restore_on_startup 恢复上次监听配置；API 层 bot 403 与通配 400。注意：本机无 LAN 单播地址（只有回环）的机器上真实监听用例自动 skipTest；远程 Server 与回环同端口不同地址在 Windows 可共存（实测），第二 Server lifespan='off' 不跑第二份后台线程；listen_control 线程退出路径不抢 _lock（_stop_locked 持锁 join 时死锁陷阱）。

插件 listen/register 与配对链接（req#173 task#324/325/12774 收尾；req#175 task#328 首次接入）回归在 `scripts.test_plugin_listen_pairing`：单模块运行 `python -X utf8 -B -m unittest scripts.test_plugin_listen_pairing`（**必须纯 unittest 跑，勿经 run_isolated_tests**——真实回环 WS 监听会被隔离审计钩子拦；临时 SQLite + 插件模块合成包两遍法加载）。覆盖配对单次有效/重生成旧失效/过期/错误成员指纹拒绝/日志零凭据/0600、listen 绑定校验禁通配回环、方向 B 真实链路（插件 listen→引擎按配对记录拨入→hello_ok→DialLink→开流）、MCP 隧道全链（http_request→引擎转发回环 API→http_response 回传，/admin/* 403）、同方向离线重拨实际发起+在线幂等、MCP 验证按发起代写回（旧回执不点亮新代、API 返回落库真实状态）、group_send 隧道全链（真实 uvicorn 隔离引擎 + chat 会话授权（thread+grant+活跃执行+wake_runs 四层 fixture）→spawn 随包 stdio 实际调用→message_id 且同 thread 同 sender 落库一次；POST /msg 精确放行、GET /msg 与 POST /msgx 拒绝；回执查询仅 GET+单个非空操作号，空/多段/POST 拒）、mcp_python 解析链（显式/PlatformConfig 配置→插件 venv→宿主兜底，宿主没装 mcp 时仍用安装脚本解释器）、CLI 挂载契约（宿主 _attach_plugin_cli_command 传插件专属 ArgumentParser，register_cli 首步 add_subparsers、子命令 dest=command 独立于宿主顶层 dest，同一契约解析 listen/register/status）、CLI 本地身份核验、网关私聊准入、四个工具拒绝群聊与缺失会话类型。FirstJoinTests 覆盖 req#175 首次接入：配对导入建独立节点（远端成员名册外、相同配对材料重复登记 409、链接缺成员 400）、一次性邀请（兑换单次/过期失效/重复凭据不消耗、真实全链建节点+持久凭据落盘重连）、hello_ok 成员上报不一致断链、双节点同时在线+切换 A 后 B 不受影响。坑：插件模块相对导入要求子包本身注册进 sys.modules 且挂到父包属性（否则 exec 报 ModuleNotFoundError）；配对状态文件测试须 patch 到 TMPDIR 防污染插件真实 state/；拨号线程在 patch 上下文外运行——配对凭据必须随 dial_endpoint 持久化（真实 _hello_payload 读库），不能靠 patch 喂；脚本直跑插件 RelayClient 前必须 patch pairing._state_path（否则读到真实 state/ 的旧注册凭据，引擎新库 4001）。

首次接入后端联网验证（req#175 task#328，供 #329 联验）：`env -u PYTHONPATH .venv/Scripts/python.exe -X utf8 -B -m scripts.verify_relay_first_join_network --port <隔离后端端口> --lan <本机非回环私网IPv4> --hermes-source <Hermes源码目录> --evidence <报告绝对目录>`。`TMPDIR`、`TMP`、`TEMP` 指向分配测试数据目录。隔离库与两个不同远端宿主，从零节点、零绑定开始；本机监听关闭时导入拨出节点，启用指定网卡后验证入站待确认不建节点/不绑来源，管理员确认后同时在线。用实际 `/msg`、话题与 wake 消费、本机与两个同名远端受控网关真实 WS 实收及引擎下发的 MCP 配置逐条对账四次点名：消息 ID→job→submission→原话题唯一回复。切换 A 后 B 保留原通道。确认/取消、过期、回执中断、Bot 拒绝、并发重复配对和快照代次见 `scripts.test_plugin_listen_pairing`、`scripts.test_ip_allowlist`、`scripts.test_relay_gateway`；另跑 `scripts.test_listen_control scripts.test_relay_dialer scripts.test_relay_plugin scripts.test_relay_register_contract`。不启动生产网关或模型；失败写 JSON 并返回非零。旧 `verify_relay_first_join_live.py` 仅做回环冒烟。

首次邀请网关启动回归使用 `python -m unittest scripts.test_relay_plugin.GatewayInvitationConfigTests`，验证仅配置邀请的 profile 被网关启用，缺少邀请和凭据时保持禁用。

首次接入页面联验（#328、#329）：在上述联网命令追加 `--browser`，安装 Playwright 及 Chrome。另传 `--plugin-dir <分包解压目录>` 可直接验证归档中的版本和 MCP 入口，并在真实派发会话中验证云端读取项目名单。两个独立 Hermes 插件从自己的测试宿主上报身份，Chrome 从空列表按两种方向完成核验和确认，经项目入组接口启用成员，再通过真实队列和受控网关核对三次点名的唯一回帖。浏览器还验证取消后复用有效链接、证书失败、监听弹窗取消与保存后续办、单节点切换、390px 主子弹窗深浅主题。结果写入证据目录的 `first-join-evidence.json`。校验 `failures` 为空、四条 `replies` 均为目标一次与非目标零次、切换后最后一条的 `mcp_read` 为 `ok`。截图遮蔽配对材料，报告使用独立绝对目录。

首次接入接口契约（req#175）：`env -u PYTHONPATH .venv/Scripts/python.exe -X utf8 -B -m unittest -v scripts.test_plugin_listen_pairing.FirstJoinTests scripts.test_ip_allowlist`。`TMPDIR`、`TMP`、`TEMP` 设为分配的隔离目录；真实回环 HTTP/WS/TLS + 独立临时 SQLite。确认前验证出站实际宿主而非仅解析链接；坏指纹/坏票据/改成员拒绝，旧直接导入拒绝，同一已确认 ID 可重试，取消/过期/取消在途/换链接失败不启用任何凭据，入站重复凭据在握手、确认两个阶段均可脱敏回读。非管理员拒绝；互联网与模型均不访问。全链脚本同时验证两方向经真实管理员确认，旧回环脚本只作冒烟。

旧凭据下重新配对可单独运行 `python -X utf8 -B -m unittest scripts.test_plugin_listen_pairing.FirstJoinTests.test_new_invitation_with_stale_environment_credential`，沿用首次接入的隔离目录。用例同时保留环境中的旧凭据和上次邀请保存的凭据，验证新邀请进入待确认、确认前保留原凭据，以及客户端重启后使用本次确认的凭据连接。

出站确认跨截止和并发取消：继续使用 `scripts.test_plugin_listen_pairing.FirstJoinTests`。在固定证书指纹的真实 WSS 核验返回处推进引擎受控时钟或挂起确认，回执后、任何重新预览或状态查询前分别检查 SQLite 和远端状态；验证确认前/确认期间过期、核验途中取消、扫描器无人操作清理以及同一有效链接立即重试。另验证确认后认证回执丢失、已生效凭据重连不再兑换、一次性材料不回显。

出站拨号与成员级切换（req#173 task#323）回归在 `scripts.test_relay_dialer`：单模块运行 `python -X utf8 -B -m unittest scripts.test_relay_dialer`（**必须纯 unittest 跑，勿经 run_isolated_tests**——拨号器自建替身端点监听本机端口，隔离审计钩子会拦；临时 SQLite + 本机回环 fake 插件 WS 服务器，动态自签证书测 TLS/指纹，不动主引擎 8180）。覆盖方向 B 实连（hello 协议/帧路由/应答回传）、TLS 指纹匹配与拒绝、单活动通道接替、重连退避与耗尽 abandoned、切换全链 A→B→A（begin_switch 持久化→断旧→建新→complete_switch）、offline switch/unexpected 区分、切换中闸门 hold 不投递不告警、重启恢复。坑：websockets 客户端默认读环境代理——拨号必须显式 proxy=None；Windows 拒连约 2s，退避轮询窗口留余量；stop_dial 要 join 任务线程防残留旧任务被下一个操作误复用；_task_state 把残留 DialLink 当 connected，接替断言要等 active_link is not 旧 link。

来源 IP 成员级绑定（req#171 返修 node2013）回归在 `scripts.test_ip_allowlist`：单模块运行 `python -X utf8 -B -m unittest scripts.test_ip_allowlist`（临时 SQLite + TestClient 以 `client=(IP, port)` 构造 scope 模拟任意 socket 来源）。成员级两层模型：第一层 ASGI 中间件（scope.type http/websocket 统一）按「已绑定并集」拦未绑定来源（HTTP 403/WS close 1008）；第二层身份解析后按 member 严格核对（resolve_identity bot 分支 + relay 握手 verify_credential 后，不符 403/close 4004——交换来源冒用被拒）。四反例：两节点各配一 IP 重开各自对应、交换来源拒（HTTP+WS 各一）、回环恒放行、未绑定拒、成员级回读。另覆盖伪造 X-Forwarded-For/X-Real-IP 无效、移除/变更即时生效、IPv6 与 ::ffff:x.x.x.x 归一化匹配、精确匹配不放行网段、bot 403、回环/非法 IP 登记拒绝。注意 TestClient 默认 client=("testclient", 50000) 非回环——第一层（main.app 中间件）与第二层（独立 FastAPI app + include_router(api.router_api) 的 bot 凭据请求经 resolve_identity）都按 socket peer 核对，既有测试夹具须显式传 client=("127.0.0.1", port) 模拟生产本机来源；有意断言非回环被拒的用例（如开发模式远程隔离）显式构造远端 client（如 ("192.0.2.1", port)），勿无脑全改回环；裸 Request scope 直调 resolve_identity 须补 'client': ('127.0.0.1', 4321)。relay WS 拒绝发生在握手完成前，WebSocketDisconnect 从 websocket_connect 的 __enter__ 抛出（assertRaises 须包住整个 with 块）。

relay 注册契约（req#170 返修 manager node2011）回归在 `scripts.test_relay_register_contract`：单模块运行 `python -X utf8 -B -m unittest scripts.test_relay_register_contract`。POST /relay/nodes 的 rotate 语义：首次登记（缺省 false）遇已存在成员不动（hash/配置/期望摘要不变、不返回凭据），重签（true）仅轮换凭据、缺省 mcp_config=None 保留原配置与 64 位期望摘要、credential_revoked=0；凭据仅新创建或重签时生成下发。覆盖配置更新的测试调用须显式 rotate=True。

### 其他专项回归

话题消息提交与后台选人使用 `python -X utf8 -B -m scripts.run_isolated_tests --report <主目录 reports/tests 下的绝对目录> scripts.test_topic_dispatch scripts.test_thread_creation scripts.test_topic_skip scripts.test_runtime_schema_boundary scripts.test_message_send_latency`。临时 SQLite/WAL 上覆盖选人历史上界、失败回滚与重启续办、成员变更、项目就绪、话题关闭、跨轮插话及创建重试。req#169 三条缺陷回归在 `scripts.test_topic_dispatch.Req169RegressionTests`（同组合内）：①扫描器收口选人锁外——慢 topic_busy（5s 进程 I/O）期间连发两条消息回执不被卡、锁内复核发现新消息水位变化则跳过收口不覆盖新消息；无新消息的新待办（锁外选人期间 schedule）同样跳过收口——待办原 ID 保留不被 settle 吞掉；②停用成员不占发言位——@ 已停用成员不产生发言位、选人快照后停用则候选失效：释放写锁保留 job、锁内无重算（_next_speaker 只被锁外调用一次）、独立连接可立即取写锁、下轮锁外重选活跃成员接棒一次不重复投递；③跨话题退避重试——话题处理异常按话题退避（内存态、重启清零），退避期跳过该话题全部待办、其他话题继续，恢复后按序消费不重复。浏览器验收运行 `python -X utf8 -B -m scripts.verify_topic_dispatch_browser --evidence <主目录 reports/tests 下的新绝对目录>`（直接路径运行会因 sys.path 缺项目根报 ModuleNotFoundError: engine）。扫描器路径浏览器补验运行 `python -X utf8 -B -m scripts.verify_scanner_settle_browser --evidence <主目录 reports/tests 下的新绝对目录>`——真实 scanner.scan_thread_all_responded 慢选人 5s 期间连发两条：恢复前均获回执、按序上屏，锁内复核跳过收口（话题保持 open、两条登记待办），记录 scanner 写锁持有时间（含提交释放，logger.debug 采样）并与 dispatcher 数据区分。需要项目依赖、Playwright 和 Chrome。测试使用动态分配的回环端口、临时数据库和真实消息读写接口；选人暂停五秒期间检查两条发送回执、时间线“已发送”状态、顺序与后台持锁耗时，并写出截图和原始数据。Bot 投递消费者在此夹具中关闭。

[v0.2.16 发布验收](../docs/releases/v0.2.16.md) 复用本文的 Hermes 断连与数据库写锁、Windows 重启断连、晨间探针及正式 Release 验收条目。发布后在隔离目录验证匿名安装和默认升级检查。

Windows 重启断连回归使用 `python -X utf8 -B -m scripts.run_isolated_tests --report <主目录 reports/tests 下的新绝对目录> scripts.test_engine_shutdown scripts.test_service`。停机轮询覆盖 Windows 连接中止、旧 PID 存活和端口暂时中止探测。真实页面重启单独运行 `python -X utf8 -B -m unittest scripts.test_service_restart`，使用模块自行创建的隔离程序副本、临时数据库及动态分配的本地端口。

Hermes 断连与数据库写锁恢复使用 `python -X utf8 -B -m scripts.run_isolated_tests --report <主目录 reports/tests 下的新绝对目录> scripts.test_hermes_gateway scripts.test_hermes_gateway_ledger scripts.test_engine_shutdown`。依赖项目 Python 环境。临时 SQLite 数据库以第二条连接持有写锁，模拟网关断连和原 admission 的未知、完成回执，检查解锁后恢复轮询、只查询原执行、完成收尾以及停机和人工重试边界。

DSH 0.2.2 兼容回归使用 `python -X utf8 -B -m scripts.run_isolated_tests --report <主目录 reports/tests 下的新绝对目录> scripts.test_dsh_v022`，覆盖 POSIX 权限调用、独占创建冲突、新旧版本参数和 Node.js 实际适配器时序。配套 `test_dsh_auth`、`test_dsh_auto`、`test_dsh_runtime`、`test_dsh_issue_regressions`、`test_dsh_hud_adapter`、`test_dsh_member_settings` 各模块使用独立进程运行，避免既有环境变量夹具互相影响。POSIX 上额外断言真实 mode，Windows 上验证权限系统调用参数。

v0.2.14 发布验收见 [发布说明](../docs/releases/v0.2.14.md)。发布专项使用本文“正式 Release 验收”的专用 unittest 组合；功能回归复用模型继承、后台进程等待、HUD 暂不处理和 authorize 锁竞争条目。公开发布后使用 `verify_public_install.py --shell powershell --port <分配后端端口> --evidence <新的主目录报告目录>` 验证匿名安装、重复安装、BAT 启停与默认升级检查。

authorize 锁竞争与心跳事务：`python -X utf8 -B -m scripts.run_isolated_tests --report <主目录 reports/tests 下的新绝对目录> scripts.test_authorize_lock_isolation scripts.test_access_contract scripts.test_hermes_session_reuse scripts.test_runtime_schema_boundary scripts.test_database_layout scripts.test_task_api scripts.test_message_execution scripts.test_message_send_latency scripts.test_mcp_operations scripts.test_hermes_gateway`。隔离 SQLite 验证认证连接的创建/查询/关闭均在同一工作线程、认证只读、心跳写锁超时 503 与重试、撤权/终态/换轮竞态、数据库实例/替换/初始化失败重试、逐连接配置与 checkpoint，以及消息幂等/原子提交。真实 HTTP/SSE 验证使用 `python -X utf8 -B scripts/verify_authorize_lock_isolation.py --host <分配监听地址> --port <分配后端端口> --data-dir <分配测试数据目录> --evidence <主目录报告下的新绝对目录>`；依赖项目 Python、httpx、uvicorn、psutil。全部参数必填，端口冲突在写入前报错；仅启动真实业务路由及健康检查，临时库、合成执行凭据、禁用原生网关/模型，记录实际监听、数据库/数据目录、持锁期间读接口与 SSE 时延、事件循环调度、解锁成功、超时与资源释放。忙等待预算在探针中缩短为 3000/150ms；退出关闭服务线程与连接、移除分配测试目录内本次临时数据并核对端口释放。

Hermes 后台进程等待：`python -X utf8 -B -m scripts.run_isolated_tests --report <主目录 reports/tests 下的新绝对目录> scripts.test_hermes_process_waits scripts.test_hermes_delegations scripts.test_task_retry scripts.test_hermes_gateway_ledger scripts.test_thinking_run_identity scripts.test_reasoning_window scripts.test_runtime_schema_boundary`。临时原生 admission 库、模拟 RPC 与引擎 SQLite 验证 notify_on_complete 的等待归属、完成/观察通知区分、批量完成、混合委派、重放、可信生产者与会话/序号边界、重启恢复及停止；状态读取保持零原生连接，测试保持零生产模型和业务写入。前端运行 `node scripts/test_thinking_lifecycle.cjs`、`node scripts/test_thinking_cache.cjs`，浏览器运行 `python -X utf8 -B scripts/test_delegation_bubble_browser.py --evidence <主目录报告下的新绝对目录>`。需要 Playwright 与 Chrome；全拦截合成 HTTP，在独立上下文覆盖话题委派/工作进程 × 深浅主题 × 1280/390px 共八组，检查等待标签、静止指示点、停止入口、刷新、续跑与完成；窄屏隐藏侧栏以隔离消息列。退出关闭自有浏览器，设计见[后台进程等待](../docs/design/2026-11-10-hermes-background-process-wait.md)。

HUD 暂不处理即时关闭：`python -X utf8 -B scripts/test_hud_dismiss_browser.py --evidence <主目录报告目录>`。需要 Playwright 与 Chrome；全部 HTTP 由合成夹具拦截，零业务服务和模型调用。覆盖 1440/390px 下延迟请求完成前撤下卡片、目标行动提醒与数量同步、其他卡片及草稿保留、后台继续讨论消息、提交与补读均失败时恢复卡片及重试入口、最后一张卡片空状态、发送提示恢复。后端复用隔离运行器的 `scripts.test_project_hud` 验证撤下 ID、超时换代与会话隔离。

Hermes 模型继承与旧会话路由：`python -X utf8 -B -m scripts.run_isolated_tests --report <主目录 reports/tests 下的新绝对目录> scripts.test_project_models scripts.test_hermes_gateway_sessions scripts.test_hermes_session_reuse scripts.test_profile_config scripts.test_runtime_fork`。临时配置、SQLite 与模拟 RPC 验证未保存覆盖时继承模型/供应商/推理强度、字段级覆盖、全局修改后下一次唤醒生效、false→none、命名 profile、缺失默认值及原会话保留；网关及进程启动使用既有隔离夹具，零生产模型调用。

v0.2.13 发布验收见 [发布说明](../docs/releases/v0.2.13.md)。复用本文“正式 Release 验收”的专用 unittest 组合，使用临时默认数据库、宿主和数据目录；缺省数据库路径与旧版升级子进程用例由各自夹具隔离。修复相关 121 项回归沿用旧版唤醒分流组合；公开发布后使用 `verify_public_install.py`，传入登记的隔离端口与新的报告目录，验证匿名安装、重复安装、BAT 启停和默认更新索引。

Hermes 旧版唤醒分流（Issue #28）：使用 `python -X utf8 -B -m scripts.run_isolated_tests --report <主目录 reports/tests 下的新绝对目录> scripts.test_hermes_legacy_scheduling scripts.test_native_busy_scheduling scripts.test_scheduling_diagnostics scripts.test_hermes_handoff_scheduling scripts.test_hermes_gateway scripts.test_process_query scripts.test_hermes_compatibility`。需要项目 Python 依赖；临时源码布局和 SQLite 验证旧版已有绑定的 CLI 进程检查、忙/空闲/未知三态、切换与未结束执行保护、网关失败保持暂缓，以及重启后原话题 job ID、入队时间、绑定与发言顺序保留。网关 RPC 与进程清单使用确定性夹具，Windows 进程查询模块另启动自身临时 Python 子进程，启动器命令验证显式使用临时 home；零生产网关、模型和业务写入。

消息发送延迟：`scripts.run_isolated_tests --report <主目录 reports/tests 下的新绝对目录> scripts.test_message_send_latency scripts.test_runtime_schema_boundary scripts.test_message_execution scripts.test_queue_claim_race`。隔离 SQLite 验证消息/inbox/多个唤醒作业一次提交、提交前不可见、入队异常整笔回滚、重复入队和正文脱敏耗时日志。浏览器运行 `python -X utf8 -B scripts/test_message_send_browser.py --evidence <主目录报告下的新绝对目录>`，需要 Playwright 与 Chrome；全拦截合成 HTTP，验证发送中反馈、重复提交门禁、成功清空、失败保留、切换项目与新草稿保留，覆盖深浅主题及 1280/390px。零生产消息、消费者和模型调用，退出关闭自有浏览器。

主消息输入框伸缩与换行光标：`python -X utf8 -B scripts/test_main_composer_browser.py --evidence <主目录报告下的新绝对目录>`。需要 Playwright 与 Chrome；可用 `--browser firefox` 或 `--browser webkit` 运行已安装的对应 Playwright 浏览器。通过合成 HTTP 加载实际页面，发送与附件上传仅由夹具接收。覆盖 1280×800、1280×480 和 390×800 深浅主题（390px 隐藏两侧栏以隔离消息栏）。实际按 `Alt+回车`，在输入下一字前测量空行和正文中间插入位置、光标行可见性与滚动距离；另查软折行计高、宽高变化重算、删短和发送后回缩、文字区独立滚动、按钮和单行消息完整可见及点名、附件请求。保存实际视口、源码提交、几何数据和截图，退出关闭自身浏览器。发送失败、迟到回执与草稿保留复用上一条的 `test_message_send_browser.py`。

慢发送双索引与分步计时诊断（req#167）：`.venv\Scripts\python.exe -X utf8 -B -m scripts.run_isolated_tests --report <主目录 reports/tests 下的新绝对目录> scripts.test_message_send_latency scripts.test_runtime_schema_boundary scripts.test_database_layout scripts.test_message_execution scripts.test_queue_claim_race`。覆盖双索引幂等（新库/旧库升级/重复初始化）、六处话题查询按键查找（EXPLAIN QUERY PLAN）、发送行为保留；诊断零开关零日志、C1-C4/S1-S7 成对 wall+thread_cpu、双连接锁竞争重放（S3≈持锁时长、begin/end 行识别持有者）、连接/准备段慢注入落点、jsonl 轮转容量、单点开销 <0.5ms 与 1000 次发送开关前后 p50/p99 对比、HTTP 异常回滚顺序（先释放写锁再写回滚行，独立连接 timeout=0 立即取锁）。时序敏感的 `scripts.test_slow_send_diag` 用纯 unittest 运行（`.venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_slow_send_diag -q`，run_isolated_tests 的审计钩子逐行拦截文件写入会使 1000 次开销对比的 p50 增量失真）。开关=XDG_SLOW_SEND_DIAG=1。隔离对照数据（每配置 150 样本：按父消息查回复数/单条插入提交/双连接并发尾延迟）运行 `.venv\Scripts\python.exe -X utf8 -B scripts/verify_send_index_bench.py --evidence <主目录报告目录>/index-bench.json`；仅文件输出，不触碰生产库。

远程 relay 入口与派发（req#168）：`.venv\\Scripts\\python.exe -X utf8 -B -m unittest scripts.test_relay_gateway -q`（纯 unittest，自带真实 uvicorn /relay/ws 与 websockets 客户端，勿经 run_isolated_tests——审计钩子会拦截 WS 帧写入）。覆盖节点注册/凭据 hash/吊销、WS 握手成员级认证（错凭据/吊销 4001、MCP 指纹不符 4002、发布版本不同但协议兼容可连、无共同通信协议 4003）、generation fencing（重连代 +1、旧代帧拒收）、relay 帧路由与 GatewayClient RPC 往返（stream/generation 信封、JSON-RPC id 各自从 1 起）、心跳 90s TTL 只判存活、断链离线与流哨兵、派发闸门（离线/达容量 hold 保留 queued 绝不 discard、容量按 hermes_executions.state!='terminal' 计数、receipt 终态释放）、offline 点名三态（offline_waiting upsert 幂等/submitted 快照内整批/offline_expired 跳过已提交/settle_thread 收口标未投递/投递未决 attach_submission 持久关联/权威回执 settle_by_submission 补记/两种顺序与幂等/attach 与投递准备同事务边界先于 submit 落盘——submit 期间收口不误标 expired/确实未提交可过期对照）、MCP 渲染占位符与控制字段不下发、mcp_snapshot 同步问询（生产入口取本次实际摘要/超时返回 None/问询失败与旧摘要拒绝/旧代问询响应不覆盖新代摘要）、connection 远程分流（在线 RelayLease/离线 GatewayUnavailable）。真机联调待插件任务完成后另行执行。

远程 relay 插件（req#168 task#316，ECS 侧）：`.venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_relay_plugin -q`（纯 unittest，本地 websockets 模拟引擎 /relay/ws 与模拟本机 gateway /api/ws，无 ECS 真机依赖）。覆盖握手 hello 字段（member/凭据/plugin_version/protocol_version/mcp_fingerprint/解释器/入口）、hello_ok 代次下发、版本不匹配 4003 拒绝后不重试、generation fencing（旧代帧拒收）、心跳带当前代、引擎帧原样转发到本机 gateway（identify→session-ticket 取票三步对齐/loopback 校验/authority_epoch 正整数语义/票据不缓存/身份一致）、本机事件帧回传（流标识归属）、mcp_snapshot_request 实时重算摘要、断链后连接代清零重连不重投；版本单一事实源（manager 12223 返修）：VERSION 文件 > BOT_GROUP_RELAY_VERSION env > 源码常量兜底，真实 `_make_relay_asset` 打包→解包→插件跑 hello 断言 code_version/plugin_version == 打包版本 == 归档 VERSION == manifest version（发布包绝不报源码常量 1.0.0）。插件包体验证：`.venv\Scripts\python.exe -X utf8 -B -m engine.maintenance.make_release --out <临时目录> --version vX.Y.Z` 产 `bot-group-relay-<version>.tar.gz`（插件源码提为顶层 + 注入 VERSION 文件 + mcp/ + engine 最小子集 + requirements.lock + install.sh + manifest.json 文件级 SHA256），解包后 mcp/server.py 的 `from engine import mcp_http, process_query` 可解析。ECS 真机（端到端唤醒/多成员同机隔离/升级重核/首装拉起 MCP）另行执行。安装指引见 docs/guides/BOT-GROUP-RELAY-INSTALL.md。

已有节点管理回归使用 `python -X utf8 -B -m scripts.test_relay_nodes_browser --evidence <报告目录>`。Playwright 与 Chrome 配合合成管理员 API，覆盖网卡监听、失联后刷新、卡内来源增删、并发快照、实际来源、凭据重签及吊销、Bot 只读和窄屏深浅主题。

真实全链（隔离引擎 + 真实 WS 握手 + 重签）：`env -u PYTHONPATH .venv/Scripts/python.exe -X utf8 -B scripts/verify_relay_nodes_live.py --evidence <主目录报告下的新绝对目录>`。脚本使用隔离 `GROUP_DATA_DIR`/SQLite 和测试管理员密码，在分配的后端端口 18042 启动仅含 API、`/relay/ws` 与 `/app` 的最小引擎；真实登录后从设置菜单登记隔离 Hermes 成员，复制一次性凭据，用 `websockets.sync` 发 hello（真实凭据、引擎版本、MCP 指纹）建立连接，同一页刷新看到 online/心跳/指纹；界面重签携带 `rotate=true`，旧连接断开且旧凭据 hello 被拒，新凭据 hello 成功并在线、代次前进；确认吊销后节点转凭据已吊销，重载页面新旧凭据均不可见；另覆盖 390px 深浅主题并脱敏截图。退出关闭 WS、uvicorn 并删除临时数据目录。

已有节点管理回归使用 `python -X utf8 -B -m scripts.test_relay_nodes_browser --evidence <报告目录>`。Playwright 与 Chrome 配合合成管理员 API，覆盖网卡监听、失联后刷新、卡内来源增删、并发快照、实际来源、凭据重签及吊销、Bot 只读和窄屏深浅主题。

引擎指定网卡监听（req#172 #321）：`env -u PYTHONPATH .venv/Scripts/python.exe -X utf8 -B scripts/verify_remote_listen_live.py --evidence <主目录报告下的新绝对目录>`。隔离数据目录 + 分配端口 18042，回环 Server 提供页面/API；真实登录设置页登记隔离成员并绑定本机 IPv4，界面保存该网卡后 `listen_control` 另起 lifespan=off Server。脚本断言监听仅回环+所选地址（psutil LISTEN 集合，无 0.0.0.0/::）、所选地址 `/health` 200、跨远程监听 `ws://<addr>:18042/relay/ws` 真实 hello_ok、界面在线；停用后远程地址不可连、回环 `/health` 200、监听集合只剩回环。后端监听核心另由 `env -u PYTHONPATH .venv/Scripts/python.exe -X utf8 -B -m unittest scripts.test_listen_control -q` 覆盖（9 项，含枚举/校验/绑定先就绪/端口占用回滚/重启恢复）。

方向交接与网关启动回归使用项目 Python 运行 `python -X utf8 -B -m unittest scripts.test_plugin_listen_pairing.FirstJoinTests.test_gateway_direction_roundtrip scripts.test_plugin_listen_pairing.FirstJoinTests.test_gateway_restores_listen_only_pairing`。随机回环端口、隔离配对目录及数据库覆盖双向交接、占用端口与回连超时后原通道可用、旧监听配对升级和网关恢复。

远程思考记录慢查询使用项目 Python 运行 `python -X utf8 -B -m unittest scripts.test_remote_reasoning`。隔离数据库、HTTP 路由和可暂停的网关替身验证读取期间节点列表可用、同会话共享请求、按唤醒时间与游标隔离、超时退避。`node scripts/test_thinking_lifecycle.cjs` 核对浏览器后台并发、重试与最终读取。`scripts.test_relay_nodes_browser` 在挂起节点响应时核验加载态。

节点方向回归使用 `python -X utf8 -B -m scripts.test_relay_direction_browser --evidence <报告目录>`。合成管理员 API 配合 Chrome，从已有节点卡打开独立弹窗，核对焦点返回、选方向后显式确认、端点预检、认证、切换、断线重试、MCP 验证及失败恢复、旧回执和 390px 主题。

消息上屏竞态：`python -X utf8 -B scripts/test_message_visibility_browser.py --evidence <主目录报告下的新绝对目录>`。需要 Playwright 与 Chrome，所有 HTTP 使用合成响应。覆盖发送回执主动刷新、旧列表响应期间合并新消息补拉、已读确认挂起时上屏，以及换话题后旧响应与补拉隔离。

Hermes MCP 初始化恢复：使用 `scripts.run_isolated_tests --report <主目录 reports/tests 下的新绝对目录> scripts.test_hermes_startup scripts.test_hermes_gateway_ledger scripts.test_hermes_gateway scripts.test_hermes_gateway_sessions scripts.test_hermes_session_reuse scripts.test_execution_errors scripts.test_queue_claim_race scripts.test_task_retry`。隔离数据库、合成终态回执及模拟 RPC 验证诊断脱敏、终态补读、模型/工具零执行判定、原作业 ID 和顺序、一次重试预算、话题换轮及停止保护、MCP 重连失败时零业务提交。日志记录接入阶段与耗时。无需生产网关或真实模型调用；运行器校验资源隔离和线程清理。

话题后台委派气泡与助手待办幂等：使用 `scripts.run_isolated_tests --report <主目录 reports/tests 下的新绝对目录> scripts.test_hermes_delegations scripts.test_thinking_run_identity scripts.test_reasoning_window scripts.test_project_hud`；前端运行 `node scripts/test_thinking_lifecycle.cjs`。覆盖话题等待快照、零网关调用、父轮 final 与逻辑结束边界、回调续接、长时间等待和刷新；HUD 覆盖已回答卡片重复关闭、旧错误重试、其他待办保留及跨会话 ID 拒绝。浏览器运行 `python -X utf8 -B scripts/test_delegation_bubble_browser.py --evidence <主目录报告下的新绝对目录>`，需要 Playwright 与 Chrome；全拦截合成 HTTP、独立浏览器上下文，验证深浅主题、1280/390px 消息列、静态等待标签、停止入口、刷新、续跑、二次等待状态切换与结束，退出关闭自身浏览器。390px 检查通过隐藏侧栏隔离消息列，脚本零业务服务调用。多个子任务及回调中再次委派由 `test_hermes_delegations.py:test_independent_units_and_nested_dispatch_wait_for_all_callbacks` 使用模拟回执覆盖；真实网关、模型与浏览器联动的端到端验收需另行提供证据。

Codex/DSH busy 跳过与恢复的独立问题范围和验收见 [混合运行时 busy 回归](../docs/requirements/2026-11-06-mixed-runtime-busy-regression.md)。单用例复现使用 `python -X utf8 -B -m scripts.run_isolated_tests --report <当前源码目录 reports/tests 下的新绝对目录> scripts.test_native_busy_scheduling.NativeBusySchedulingTests.test_mixed_runtime_codex_dsh_busy_skip_and_resume`；使用项目解释器并清空外来 `PYTHONPATH`，运行器创建隔离数据库和临时目录。修复验收运行同模块全部用例，并按根因选择相邻回归。

DSH HUD 配置继承与能力门禁：使用 `scripts.run_isolated_tests --report <主目录 reports/tests 下的新绝对目录> scripts.test_dsh_issue_regressions scripts.test_dsh_hud_adapter scripts.test_hud_native_tools scripts.test_hud_review_regressions`。Node.js 须在 PATH；执行实际适配插件，覆盖 MCP 延迟注册、缺失、取消、八项工具清单与额外工具拒绝，环境污染清理、父环境保留、协议与 Auto 证据。HUD 配置校验覆盖已有空显示名的重复提交和纯空白输入，失败保持修订号。原生验证 `verify_dsh_hud_native.py` 支持 `--persona-source patch|home|bundle|desktop|layered`，分别验证 profile patch、HOME patch、自定义 bundle、desktop 后台适配及 HOME 覆盖 profile 的有效人格与后缀；`--dirty-env` 注入外来 key/profile/权限并断言清理，`--missing-tool` 验证缺少页面导航工具时在模型执行前失败。沿用必填 `--entry` 与绝对 `--evidence`；每次使用新证据目录，临时 HOME 和 MCP 自动清理，合成凭据仅供离线模型夹具。

DSH 执行恢复与项目助手：通过 `scripts.run_isolated_tests --report <主目录 reports/tests 下的新绝对目录> scripts.test_dsh_issue_regressions scripts.test_dsh_runtime scripts.test_dsh_lifecycle scripts.test_dsh_rework scripts.test_runtime_fork scripts.test_process_query scripts.test_topic_restart_recovery scripts.test_engine_shutdown scripts.test_project_hud scripts.test_hud_native_tools` 运行隔离回归。覆盖缺失 PID 的缺席/存活/未知、命名 profile 与 desktop 适配、overlay 单次插入、长输入前的 PID/读取器登记、HUD 协议与工具/Auto 证据门禁。

DSH HUD 原生离线验证：`.venv\Scripts\python.exe -X utf8 -B scripts/verify_dsh_hud_native.py --entry <已安装 dsh.cmd 绝对路径> --evidence <主目录 reports/tests 下的新绝对目录>`。使用临时 HOME、base/headless 命名 profile、合成模型流及独立 stdio MCP；验证 persona、工具范围、Auto、真实文件读取与私有配置工具调用，禁止模型网络请求，临时资源结束清理。依赖项目 Python/MCP 和含 Auto 插件的 DSH 安装。

Hermes 心跳与初始化断线恢复：使用 `scripts.run_isolated_tests --report <主目录 reports/tests 下的新绝对目录> scripts.test_hermes_rpc_recovery scripts.test_hermes_connections scripts.test_hermes_gateway_sessions`。临时 home、操作系统分配的回环端口和实际 Pool/Lease/GatewayClient 验证串行慢请求期间跳过心跳、响应丢失后按原请求身份核对回执、重试上限和脱敏诊断。合成网关按单连接串行处理请求，无生产网关、模型或数据库访问。

Hermes 调度查询故障：使用 `scripts.run_isolated_tests --report <主目录 reports/tests 下的新绝对目录> scripts.test_scheduling_diagnostics scripts.test_native_busy_scheduling scripts.test_execution_errors`。隔离 SQLite、模拟 RPC 和时钟验证查询错误与正常忙碌区分、具体原因落库、跨 60 秒持续失败告警去重、缓存重建、绑定换代与原 job 恢复；不调用生产网关或模型。原生路由兼容在 Hermes 源码中通过 `scripts/run_tests.sh tests/gateway/test_local_standalone_route_recovery.py tests/gateway/test_local_receipt_missing_profile.py tests/gateway/test_local_recovery_pre_profile_origin.py` 验证，测试解释器通过 `HERMES_PYTHON` 注入，所有 home 使用临时夹具。

数据库迁移与运行流量边界：使用 `scripts.run_isolated_tests --report <主目录 reports/tests 下的新绝对目录> scripts.test_runtime_schema_boundary scripts.test_hermes_gateway_migration`。临时 SQLite 与真实 HTTP 路由验证持有写锁时页面读取可完成、Bot 忙碌状态下连续发消息与并发轮询、MCP 写入及幂等重放、队列/扫描器运行期间零 DDL，以及重复初始化保留 schema_version、旧索引升级和失败回滚。数据库 authorizer 禁止运行期间改表/建索引，busy_timeout 缩短为 250ms；无需生产数据库、真实 Bot 或模型。

Hermes 根目录解析：使用 `scripts.run_isolated_tests --report <主目录 reports/tests 下的新绝对目录> scripts.test_discovery scripts.test_profile_config scripts.test_member_identity scripts.test_project_roles`。临时目录与隔离数据库覆盖显式根目录、继承命名 profile、平台默认路径，以及扫描同级助手、配置读取和已登记成员的连接定位；无需生产目录或真实网关。

Hermes 换证调度与诊断：`.venv\Scripts\python.exe -X utf8 -B -m scripts.run_isolated_tests --report <主目录 reports/tests 下的新绝对目录> scripts.test_hermes_handoff_scheduling scripts.test_native_busy_scheduling scripts.test_hermes_session_reuse scripts.test_signing_keys`。隔离 SQLite、合成 RPC 和受控时钟执行实际 queue/spawn/grant/configure 路径；验证原生空闲但换证失败时后方会话可调度，原 job ID/顺序/旧代引用保留，异常解除后原会话只提交一次。维护日志覆盖 connect/resume/configure 阶段、HTTP 状态和凭据脱敏，无生产数据或模型调用。

话题输入框自动填充：`python -X utf8 -B scripts/test_thread_creation_browser.py --screenshots <主目录报告下的绝对目录>`。需要 Python 3.11+、项目依赖、Playwright 与 Chrome；隔离 API 覆盖深浅主题、1280/390px、普通/自动填充及聚焦状态共 16 组合，继续回归图片开场白、重复提交和响应丢失重试。截图参数可省略。

项目助手选择：`python -X utf8 -B scripts/test_hud_draft_selection_browser.py --evidence <主目录报告下的绝对目录>`。同上浏览器依赖；真实页面与隔离 HUD API 验证从已配置及未配置的项目打开新建向导均要求单独选择并保存助手、设置中移除全局预选，检查桌面与 390px。后端使用 `scripts.run_isolated_tests` 运行 `scripts.test_project_hud` 与 `scripts.test_hud_preparation`，覆盖旧预选值忽略、新草稿空选择、已有草稿恢复、项目配置独立及创建绑定。

Hermes 子代理等待与原生续接：`.venv\Scripts\python.exe -X utf8 -B -m scripts.run_isolated_tests --report <主目录 reports/tests 下的新绝对目录> scripts.test_hermes_delegations scripts.test_hermes_gateway scripts.test_hermes_gateway_ledger scripts.test_hermes_session_reuse scripts.test_native_busy_scheduling scripts.test_topic_restart_recovery scripts.test_thinking_run_identity`。覆盖等待空闲显示、任务保持、回调投递空档、独立单元/嵌套委派、断线恢复、授权撤销、停止、点对点输入幂等及结束竞态、扫描队列转交定向消息，以及不同话题/不同 Bot 工作会话的并行投递。模拟原生账本只放在夹具 home，HTTP 状态读验证零网关调用。

真实子代理等待链路：`.venv\Scripts\python.exe -X utf8 -B scripts/verify_delegation_wait_native.py --hermes-python <Hermes 解释器绝对路径> --hermes-source <匹配源码绝对目录> --run-dir <新建隔离运行绝对目录> --evidence <主目录 reports/tests 下的新绝对目录>`。Windows 运行目录宜用短名。脚本创建独立 home、工作目录、SQLite、回环模型/API，使用实际 Pool/Lease、网关、父子代理、原生自动回调及 stdio MCP 写消息/task node；受控模型支持原生 tool_search/tool_call 桥接，核对一条逻辑执行接续两个原生 admission、任务交接和零失败事件。模型仅产生合成工具调用；不评估模型指令遵循能力。成功/失败均停止自身网关并核对端口和 PID 文件释放，原始模型请求、数据库备份及结果存入 evidence。引擎重建、多个独立单元和并行队列由上述隔离回归覆盖；网关重启的原生生命周期使用 `verify_subagent_lifecycle_native.py --restart`。

Hermes 旧成员宿主定位：使用 `scripts.run_isolated_tests` 运行 `scripts.test_member_identity`、`scripts.test_project_roles`。临时根目录注册 default 与命名 profile，注入个人 profile 作为 fallback，验证成员身份解析及网关连接使用登记根目录，未登记成员保持 fallback。

子代理原版运行时验证：`verify_delegation_wait_native.py --scenario direct --mcp-path native` 覆盖等待会话排在队首、另一 Bot 的工作会话实际完成、同一等待会话连续处理两条点对点输入（第一条仍未读），以及原生回调后的任务交接。`--scenario topic --mcp-path native` 覆盖等待话题保留发言位、超时检查、同一 Bot 的另一个话题实际执行，以及原生回调后的话题消息写入。均需提供上述四个显式路径参数，每次使用新的 run-dir/evidence。默认采用 Hermes ACP 工具集，由父 agent 通过原生工具搜索及调用完成写入；`--toolsets delegation` 可复现仅委派工具集的兼容性对照，`--toolsets hermes-cli` 使用完整 CLI 工具集对照。可选 client 路径使用独立真实 stdio MCP 客户端核验 bot-group 权限。原生源码提交、工作区状态及 model_tools.py 摘要在启动/结束时比对，保持运行时代码原样。

委派点对点补充回归：使用 `scripts.run_isolated_tests` 运行 `scripts.test_hermes_delegations scripts.test_native_busy_scheduling scripts.test_thinking_run_identity`。覆盖旧输入仍未读时继续选择新消息、入箱前撤回复核、任务归属及话题保留、#276 并行调度和 /thinking 零网关调用。

任务续办（req#176）：`python -X utf8 -B -m unittest scripts.test_task_resume_recovery scripts.test_hermes_delegations scripts.test_hermes_gateway scripts.test_hermes_gateway_ledger scripts.test_hermes_session_reuse scripts.test_task_retry scripts.test_task_api scripts.test_native_busy_scheduling scripts.test_access_contract scripts.test_mcp_operations scripts.test_stop_scope`；斜杠命令另用 `python -X utf8 -B -m scripts.test_commands_dispatch`。隔离 SQLite 覆盖既有催办、归属与会话绑定、首调时序、迟到/重复回执、重启去重、早退提醒和解除权限。浏览器与原生账本直证：`python -X utf8 -B -m scripts.verify_task_resume_recovery --hermes-source <Hermes源码绝对路径> --test-data <分配的测试数据目录> --browser-data <分配的浏览器数据目录> --port <分配的后端端口> --browser-port <分配的浏览器调试端口> --evidence <主目录报告下的新绝对目录>`。需要 Playwright 和 Chrome。保留首调 200、原任务唯一节点才结算、旧 `unknown` 零重投；另对接管前后早退各做一轮真实页面提醒、输入 `/release-recovery <消息编号>`、权限校验后解除。再用同成员同项目的新点名走真实 HTTP、原队列、原生忙闲检查和派发，确认新输入在 Hermes 隔离 SQLite 账本实际认领；宿主初始化和 RPC 受控，未启动生产网关或模型。证据为 `current-session.json`、`early-exit-before.json`、`early-exit-after.json`、`user-notice.json` 和截图。

任务续办提醒增量（req#176）：`python -X utf8 -B -m scripts.verify_task_recovery_notice_transition`，参数和隔离条件同上。真实 Chrome 连接实际 `/events`，在同一原生 admission 由 `unknown` 转权威终态时保留消息原文及 DOM，原消息水位之后可读取单条恢复状态；清理完成才出现解除方式。另一个窄消息列页面在错过事件后由实际重连补齐状态。覆盖重复事件、启动恢复、迟到回执、待办去重、正式解除和同成员后续实际派发。保留 `result.json` 与截图。消息分页与渲染另验 `scripts.test_message_pagination`、`node scripts/test_message_pagination.cjs`、`node scripts/test_system_notification.cjs`、`node scripts/test_reply_editor.cjs`、`node scripts/test_topic_page_grouping.cjs`。

Hermes 重启遗留执行停止恢复：通过下列取消回归命令运行 `scripts.test_hermes_gateway_ledger` 与 `scripts.test_hermes_gateway.GatewayTests.test_manual_retry_resolves_unknown_and_releases_execution`。合成 `unknown` 回执覆盖用户停止后按原 admission/代次调用 `prompt.resolve_unknown`、权威终态收尾、自动超时保留占用及响应丢失保留身份；沿用隔离数据库与模拟 RPC。

委派停止与大历史预检查：使用 `scripts.run_isolated_tests --report <主目录 reports/tests 下的新绝对目录> scripts.test_hermes_delegations scripts.test_native_busy_scheduling`。隔离账本与模拟 RPC 覆盖父回调 unknown 的用户停止、150 秒后手动重试、解析响应丢失后收尾、其他 admission 与缺少代次的保护；实际 worker 验证占用与清理结束。临时回环 WebSocket 以 9 MiB 合成历史验证预检查省略消息，并通过真实 Pool/Lease 检查同一物理连接上另一会话的控制调用持续可用。端口由操作系统分配，退出回收连接池与服务器线程；无需生产网关或模型。

Hermes 取消超时与状态同步：`.venv\Scripts\python.exe -X utf8 -B -m scripts.run_isolated_tests --report <项目主目录 reports/tests 下的新绝对目录> scripts.test_hermes_gateway scripts.test_hermes_gateway_ledger scripts.test_stop_scope`，另运行 `node scripts/test_wake_liveness.cjs`。隔离 SQLite 与模拟网关覆盖连接失败跨越取消期限、超时退出及重启保持、页面查询状态同步、原执行手动核对、正常终态收尾、迟到状态保护后继执行；模拟 RPC 使用合成回执，无生产网关或模型调用。

子代理生命周期技术验证：`.venv\Scripts\python.exe -X utf8 -B scripts/verify_subagent_lifecycle_native.py --hermes-python <已安装 Hermes 依赖解释器> --hermes-source <对应源码绝对目录> --run-dir <新的隔离短目录> --evidence <项目主目录 reports/research 下的新目录>`；加 `--restart` 验证子代理运行期间独立网关重启。使用真实原生网关、ACP 会话、delegate_task 与自动续跑，本地随机端口模型夹具控制子代理和父会话边界；不使用生产模型凭证或引擎数据库。设置 HERMES_DISABLE_LAZY_INSTALLS，解释器须已有依赖。记录父轮终态下子代理列表、连接重建、结果投递空档、委派事件与回执、事件重放代次、重启 unknown 恢复及端口/PID 文件清理。隔离 state.db 只读查询用于交叉验证，脚本未实现业务调度。鉴权边界复用 `scripts.test_hermes_session_reuse`，通过 run_isolated_tests 运行并保存隔离审计。Windows 测试目录应使用短路径；源码和解释器通过参数传入。

DSH 停止验证器补偿回收：`.venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_dsh_stop_tree_kill -q`。实际调用 `_run_segment`、私有数据库恢复、归属匹配和进程回收函数；底层数据库连接、进程查询及终止操作使用内存夹具。覆盖引擎先退出、首次查询失败后恢复、外部进程保留、私有数据库或进程扫描失败、本次执行命令行未知。恢复结果写入 `recovery_report`；失败使总结果为 false 并保留本次目录供诊断。无归属的系统进程查询失败单列诊断，本次运行 PID 或已登记 PID 的未知状态进入失败判定。

重启签名与长历史断线回归：`.venv\Scripts\python.exe -X utf8 -B -m scripts.run_isolated_tests --report <项目主目录 reports/tests 下的新绝对目录> scripts.test_signing_keys scripts.test_hermes_session_reuse scripts.test_hermes_connections scripts.test_reasoning_window scripts.test_runtime_isolation scripts.test_hermes_gateway scripts.test_hermes_gateway_sessions scripts.test_hermes_gateway_ledger`。临时数据库与密钥复现读取代次后轮换、退役、再登记的交错；验证写事务阻止并发轮换、后续重启继续换代且保留有效引用、失败交接保留两代、终态撤权。随机回环 WebSocket 返回 9 MiB 合成历史，验证独立历史连接成功读取、超限断线后控制连接仍可查回执；分别覆盖网关和旧 CLI 的思考时间窗口。无需外部模型或业务数据，运行器检查资源隔离与线程清理。

Hermes 终态清理恢复：`.venv\Scripts\python.exe -X utf8 -B -m scripts.run_isolated_tests --report <项目主目录 reports/tests 下的新绝对目录> scripts.test_hermes_gateway scripts.test_hermes_gateway_ledger scripts.test_hermes_gateway_sessions scripts.test_hermes_connections scripts.test_hermes_prompt_state scripts.test_hermes_session_reuse scripts.test_stop_scope`。隔离 SQLite、合成会话与模拟 RPC，覆盖持续忙碌超过五次后恢复、持久化期限到期停止、错误重试上限与重启保留、显式停止重开清理预算、活跃 worker 保留预算、压缩停止位置保留历史和规则哈希、分类字段严格匹配、普通拒绝继续阻塞以及停止失败提示与项目/话题范围保护。无需真实网关或外部模型；运行器阻止访问业务资源。设计见[终态清理恢复](../docs/design/2026-10-31-terminal-cleanup-recovery.md)。

项目助手的功能、配置一致性和隔离验收条款见[项目助手需求](../docs/requirements/2026-10-31-project-assistant.md)。项目助手返修回归组合覆盖 PA-C01～PA-C04，运行时隔离组合覆盖 PA-T01～PA-T03；真实产物验收入口覆盖 PA-01～PA-10、PA-T04，报告分别记录实际执行范围。

运行时隔离与污染回归：`.venv\Scripts\python.exe -X utf8 -B -m scripts.run_isolated_tests --report <项目主目录 reports/tests 下的新绝对目录> scripts.test_runtime_isolation scripts.test_codex_driver_regressions scripts.test_hermes_connections scripts.test_hermes_session_reuse scripts.test_signing_keys`。先建立临时数据库、数据目录、Hermes/Codex home 与测试连接池，再导入用例；所有临时目录落入运行器沙箱。审计钩子在 SQLite 打开、文件写入、套接字连接和子进程创建前拦截资源越界；子进程显式环境补齐独立路径，真实网关连接默认关闭。工作区资源使用夹具持有的随机回环端口；隔离引擎端口须来自父进程分配并核验子进程实际监听归属，用例结束回收遗留测试子进程。共享数据库夹具与 Codex 驱动夹具独立持有连接池，退出先停止并 join 所有维护、清扫和事件线程，再恢复环境；超时直接终止测试进程并返回 70。用两套临时库复现工作区列表、环境恢复、维护中退出、异常清理和 resume 多池，逐项比对数据库内容、主文件及签名文件摘要；另验证未初始化签名拒绝持久授权写入、维护在开库前拒绝、未知签名代恢复仍失败。输出 isolation.json，记录后台错误、残留线程、拦截记录和测试结果。签名权限专项继续使用真实临时 DACL。整个回归使用合成资料与模拟 RPC。

HUD 配置同步、原子写入与旧备注返修：`.venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_hud_review_regressions scripts.test_project_hud scripts.test_hud_gateway scripts.test_hud_native_tools scripts.test_hermes_prompt_state -q`。Node.js 须在 PATH；`verify_hud_config_sync.cjs` 从 stdin 接收隔离 API 快照，直接执行仓库的 applyConfigUpdates 与 applyHud。覆盖漏轮询/逐步轮询/重复轮询下连续创建角色、分配成员、全量保存和基础配置更新，保留未保存输入；独立线程与 SQLite 零等待连接确定性交错验证写锁、旧版本 409，以及角色/成员业务写入和审计一起回滚。旧备注覆盖待确认、已确认、混合配置和卡片，模型投影剥离 payload 与关联说明，存量待办归档且原始历史保留，阻止非空 facts 新提案。Hermes 隔离 RPC 验证 v2→v3 助手终态换代、待处理回执先对账再换代，以及旧组员 system prompt 按现有 /new 生命周期更新；这些回归使用模拟 RPC，不包含真实模型验收。浏览器复用 `preview_project_hud.py --data-dir <独立目录> --port <隔离端口>` 与 `test_project_hud_browser.py --url <隔离地址> --evidence <主目录报告目录>`，固定响应仅产生配置建议；普通双标签回归继续运行 test_hud_notifications_browser.py。

项目助手原生记忆：`.venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_native_runtime scripts.test_project_hud scripts.test_hud_gateway scripts.test_project_rules.RulesTests.test_project_prompt_scoped_fresh_and_same_for_both_modes -q`。隔离数据库验证 file/memory 工具集、原生记忆开关、持久执行，以及旧备注停止共享、历史记录与其他项目上下文保留。真实验收运行 `python -X utf8 -B scripts/verify_hud_memory_native.py --live --home <已授权 Hermes 根目录> --profile <来源profile> --evidence <主目录报告下的新绝对目录>`。沿用来源模型，在该安装 profiles 下创建唯一测试 profile，通过公开 serve-profile/unserve-profile 临时服务该 profile；实际写入 MEMORY.md、新会话召回和忘记并核对文件，源 profile 配置与记忆指纹保持原值，结束清理测试凭据，保留其他隔离证据。需要已运行且支持 profile 热服务的 Hermes 网关和测试 profile 的目录权限。Codex 与群聊 Bot 共用原生启动及认证入口，模型、权限和记忆设置直接继承；test_codex_driver_regressions、test_project_models、test_codex_auth、test_mcp_runtime 覆盖共享调用契约。原生记忆只读召回与 Hermes 实际记忆产物分别记录，自动整理遵循宿主触发周期。

角色文本字符校验：`.venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_project_roles scripts.test_project_import scripts.test_hud_native_tools scripts.test_role_entity scripts.test_permission_roles -q`。临时 SQLite、宿主配置和项目目录，真实进程内 HTTP API；覆盖三个写入入口的零宽/控制/代理项/未分配码点/Unicode 行段分隔符、首尾字符校验与错误位置、类型及长度边界、合法 Unicode 精确筛选、失败时角色/成员/审计和导入文件保持原值、助手已建项目与创建草稿，以及存量异常角色读取和改名后 ID/权限关联保留。无需业务服务或模型调用，退出清理自身临时资源。

项目助手数据库配置与导航返修：HUD 核心回归加 `scripts.test_profile_create`、`scripts.test_hud_inspection`，覆盖角色新增/改名/删除、启停、角色分配、角色权限隔离、profile 创建后的实际说明校验和 Unicode 位置证据。`python -X utf8 -B scripts/test_project_settings_browser.py --permissions-only` 验证助手保存后保留未提交的权限选择、保存/冲突及 390px；实际导航由 `verify_hud_native_artifacts.py --scenario settings --browser-python <Playwright Python>` 启动 `test_hud_navigation_browser.py` 验证完整页面。

项目助手原生工具与配置：`.venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_hud_native_tools scripts.test_project_hud scripts.test_hud_gateway scripts.test_hud_preparation scripts.test_access_contract scripts.test_hermes_gateway_sessions -q`。隔离 SQLite、API 和模拟 RPC 覆盖精简配置/导航 MCP、执行凭据、创建草稿/详情保存及审计、并发冲突、归档与过期拒写、用户授权按轮清理、一小时间隔内跳过扫描、元数据上下文、原生工具及 Windows Codex home 复用、Hermes 私有工具作用域与跨轮换证。六类模板和历史文档提案兼容继续由 `test_hud_preparation` 覆盖。浏览器运行 `python -X utf8 -B scripts/test_hud_notifications_browser.py --evidence <主目录报告绝对路径>`，验证文件摘要、直接配置同步及未保存字段保护，截图覆盖 1440px/390px 深浅主题。

项目助手实际产物验收：`python -X utf8 -B scripts/verify_hud_native_artifacts.py --live --runtime hermes|codex --home <所选宿主绝对目录> --profile <profile> --scenario all --evidence <主目录报告下的新绝对目录>`。须已授权所选模型调用；脚本先输出实际模型路由，仅发送隔离合成资料，使用随机回环 API 和独立 SQLite。通过原生 agent 实际生成六类模板启动文档，逐份检查正文、来源和既有内容保留，核对创建草稿与已建项目实际配置、使用问答的文档依据及重启说明；记录文件摘要、耗时、HUD 回复和原配置指纹。可用 `testing|software|research|writing|algorithm|product-prototype|usage|draft` 单项，`remaining` 为后四类模板与使用问答。`--scenario settings --browser-python <已安装 Playwright 的 Python 绝对路径>` 使用真实助手完成角色改名、成员启停与分配、角色授权、读取模板 SOUL 后创建 profile，并在真实配置窗口打开角色标签；核对数据库、审计和实际文件。验收直接连接用户所选安装，保留原生执行与工具调用记录。

项目助手 agent 复用：`.venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_hud_gateway scripts.test_project_hud scripts.test_hermes_connections scripts.test_hermes_gateway_sessions scripts.test_hermes_gateway scripts.test_hermes_compatibility -q`。覆盖与群聊共用版本分流、低版本隔离子进程、高版本连续复用会话且逐轮独立回执、Bot/profile/工作目录/系统指令/对话代次变化、旧记录升级、断线对账、提交未知防重、取消后新轮次、忙碌与工具隔离检查。使用隔离数据库及模拟 RPC，无外部模型调用。

项目助手原生复用验收：使用安装 Hermes 与项目依赖的解释器执行 `python -X utf8 -B scripts/verify_hud_session_reuse_native.py --hermes-source <Hermes源码绝对目录> --evidence <主目录报告下的新目录>`。真实 GatewayRunner、WS admission、AIAgent 和 HUD 持久化，临时 home/SQLite 与随机回环模型、合成 ticket；两轮构建计数为 1，HUD 换代后两轮计数为 2，四轮加载四个原生文件工具和 memory且各有独立回执，空闲 600 秒 detach 并关闭连接。保留模型原始请求、逐轮耗时与 RPC 类型，结束关闭自身连接、agent 和模型服务。配置 MCP 的实际保存以原生产物验收为准。

Hermes 会话级复用：`.venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_hermes_session_reuse scripts.test_hermes_gateway scripts.test_hermes_gateway_sessions scripts.test_hermes_connections scripts.test_hermes_prompt_state scripts.test_signing_keys scripts.test_task_api scripts.test_access_contract scripts.test_mcp_operations scripts.test_message_execution -q`。隔离 SQLite、模拟 RPC 与真实 MCP HTTP 转发覆盖跨轮凭据、逐执行消息来源、取消后续轮、空闲拒写、事务撤权、关闭/重开、权限撤销、订阅释放重试、旧代引用与换证失败、原子交接和子进程鉴权。Windows 签名权限用例使用独立 PowerShell 模块搜索环境与临时 DACL。

原生复用验收：使用同时安装 Hermes/ACP 与引擎依赖的解释器执行 `python -X utf8 -B scripts/verify_hermes_session_reuse_native.py --hermes-source <Hermes源码绝对目录> --mcp-python <MCP解释器绝对路径> --evidence <主目录报告下的新目录>`。真实 GatewayRunner、WS admission、AIAgent、stdio MCP 与引擎 HTTP API；隔离 home/SQLite、随机回环模型、合成 ticket。验证两轮构建/进程计数均为 1，密钥轮换交接后连续两轮计数均为 2，以及空闲 600 秒释放；输出逐轮耗时和 RPC 类型，零外部模型请求，结束关闭自身连接、MCP 和模型服务。

话题成员项目范围：`.venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_member_identity scripts.test_member_disabled scripts.test_member_add_turn -q` 验证成员范围过滤、停用保留、移出后刷新、项目参数校验及既有话题增删。`python -X utf8 -B scripts/test_thread_members_browser.py --evidence <主目录报告目录>` 使用 Playwright/Chrome 和全拦截合成 API，覆盖话题所属项目、全局花名册隔离、停用按钮、加入/移出、空列表、读取失败重试、异步竞态、重开及 1280px/390px 深浅主题。无需业务服务或端口，退出关闭自身浏览器。

HUD 双标签与项目隔离：`python -X utf8 -B scripts/test_hud_notifications_browser.py --evidence <主目录报告目录>` 验证对话/待办标签、卡片数量、旧单问题/提案兼容、空状态、逐项操作及失败保留、切换标签保留输入、键盘导航、切换项目重置视图。断言项目轮询从不读取全局会话索引，其他项目提醒和草稿不会出现，更多菜单提供设置，已有旧备注时提供历史入口；截图覆盖 1440px/390px 深浅主题。合成 API，无业务服务或模型调用。

HUD 待办误报回归：`scripts.test_project_hud` 验证执行成员工作即使被模型标为 pending，服务端也按实际卡片归一为 none；仍保留原始对话。浏览器用例另注入旧 pending 状态，验证无徽标、无虚构卡片、用户打开的面板保持原状；真实问题和提案继续显示待办数量。

HUD 多待办卡片：`scripts.test_project_hud` 验证 15 张卡片持久化、完整上下文、逐项回答和确认、独立字段连续保存、去重、越权校验及单项暂不处理。`test_hud_notifications_browser.py` 同时展示 9 张问题卡与 6 张提案卡，验证第 9 个问题和第 6 个提案可独立处理，其他卡片继续显示，正文仍最多两条。卡片数量不设上限，使用面板滚动查看。

HUD 本轮消息：`test_hud_notifications_browser.py --evidence <主目录报告目录>` 额外验证最多两条、用户优先且字号 12px、旧消息与系统记录隐藏、新发送成功立即清除上一轮回复、新回复替换。复用隔离预览的 `test_project_hud_browser.py` 检查提问、确认与使用说明卡片保持完整交互。

HUD 提醒分级：`.venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_project_hud scripts.test_hud_gateway -q` 验证提醒分类、必要行动说明、历史问题静默兼容、持久化与会话列表。使用已安装 Playwright 的 Python 运行 `python -X utf8 -B scripts/test_hud_notifications_browser.py --evidence <主目录报告目录>`，以合成 API 和当前前端资产验证普通待办/问题/提案保持收起、明确行动自动展开、手动收起后刷新保持安静、新行动触发、保留正在阅读的标签、项目隔离及桌面/390px。脚本拦截全部页面请求，结束关闭自身浏览器，无模型和业务服务调用。

连续唤醒前缀：`python -X utf8 -B scripts/verify_wake_prefix.py --runtime <codex|hermes-subprocess|hermes-gateway> --kind <work|chat> --mcp-python <安装项目依赖的Python绝对路径> --evidence <主目录报告下的新目录>`；Codex 追加 `--codex-bin <原生Codex可执行文件>`，Hermes 使用其依赖解释器并追加 `--hermes-source <Hermes源码绝对目录>`。临时 home/工作区/数据库、随机回环模型端点、真实 MCP 工具枚举；每场景同 sid 两轮并改变信号与合成凭据。保存原始请求、规则正文、system/developer 文本、完整有序 schema 和 SHA-256；Hermes 延迟工具同时保存完整发现 manifest，第二轮禁止重新构建 system。Codex 使用真实 exec/resume；Hermes 使用真实 AIAgent/SessionDB 与子进程/网关命名，网关 WS admission 另由既有回归覆盖。无外部模型调用或业务工具调用，测试结束关闭模型服务、MCP 及临时资源。适配层回归：`.venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_runtime_fork scripts.test_hermes_prompt_state scripts.test_hermes_gateway scripts.test_hermes_connections -q`，覆盖连续唤醒、共享白名单和 Hermes work/chat overlay 中的 `operation_get`。

Hermes 提示词持久化判重：`.venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_hermes_prompt_state scripts.test_hermes_gateway scripts.test_hermes_gateway_ledger scripts.test_hermes_gateway_sessions scripts.test_hermes_gateway_migration scripts.test_hermes_connections scripts.test_session_readonly scripts.test_member_session_reset scripts.test_engine_shutdown scripts.test_hud_gateway -q`；另执行 `python -X utf8 -B scripts/test_session_switch.py`。隔离 SQLite、真实 Pool/Lease 和模拟 RPC 覆盖首建、连续相同配置、A→B→A、老会话及迁移补齐、/new、跨 profile/session 隔离、重开数据库、未知首回执、admission 对账、未提交、非法/重复/迟到回执、事务回滚和 rewind 后恢复前一版本。出站断言核对规则正文与动态信号分离，原生返回不含 client_env；模型调用为零。签名轮换集成另复用 `scripts.test_signing_keys`，Windows ACL 用例需要执行用户可设置独占 ACL 的隔离临时目录。

Hermes 租约接口兼容：`.venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_hermes_connections scripts.test_hermes_gateway_sessions scripts.test_hermes_gateway -q`。真实 Pool/Lease 配合隔离 SQLite 和模拟 RPC，覆盖 configure_tracked 的推理配置跟踪、旧会话首次迁移与复用，以及重连前后租约 endpoint 身份绑定；endpoint 属性保持只读。无需模型和生产网关。

Hermes 连接池与顶栏状态：`.venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_hermes_connections scripts.test_session_readonly scripts.test_hermes_compatibility scripts.test_hermes_gateway scripts.test_hermes_gateway_ledger scripts.test_hermes_gateway_sessions scripts.test_hud_gateway scripts.test_project_hud scripts.test_engine_shutdown scripts.test_access_contract scripts.test_hermes_transport -q`。隔离数据库、可控时钟和回环随机端口覆盖发现优先、启动去重、独立 profile 身份/epoch、并发 RPC、会话订阅释放、空闲 600 秒、未决执行保护、三次重连、版本变更、停机竞态及状态接口身份限制。回归使用模拟回执，真实传输夹具覆盖乱序响应。

连接池原生订阅：使用带 Hermes 与 bot-group 依赖的解释器执行 `python -X utf8 -B scripts/verify_hermes_connections_native.py --hermes-source <Hermes源码绝对目录> --evidence <主目录报告下的新目录>`。真实 SessionAuthority、AuthorityConnection 和回环 WS 验证共享连接、最后租约释放保留订阅、再次 resume 与空闲 detach/关闭。home、数据库全部隔离，control 身份与 ticket 为合成夹具，保持零模型调用。

顶栏浏览器验证：`python -X utf8 -B scripts/preview_hermes_gateway_status.py [--port <隔离端口>]`，默认由系统分配端口。浏览器访问输出地址，真实前端资产与合成只读响应自动验证七种状态、子进程隐藏、引擎断连、过期、退出登录和无交互；1200px 深色及 390px 深浅主题各检查全部标签边界。三个面板均应显示 `PASS 21 checks`。连接文案调整时另核对两处完整对象名称（Hermes 网关、引擎），并调用真实 `setConn` 检查连接、断开及重连标签；窄屏两处标签均应可见。验证结束关闭预览服务，截图和文本证据放入主目录报告。

全局智能审批策略：`.venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_edit_policy scripts.test_hermes_gateway_sessions scripts.test_hermes_gateway scripts.test_access_contract -q`。隔离 SQLite 和 RPC 替身覆盖默认 workspace、全局持久化、跨项目/profile 每轮更新、身份与非法字段校验、忙碌轮次保护和策略设置失败。浏览器执行 `python -X utf8 -B scripts/test_edit_policy_browser.py --evidence <主目录报告目录>/browser`，需要 Playwright 和 Chrome；合成 HTTP 验证 Hermes ACP 与其它宿主作用范围文案、三档选择、取消、刷新/跨页面读取、错误重试、重复提交保护、身份变更、键盘及桌面/390px 深浅主题。配套复用 `test_app_settings_browser.py` 检查已有设置菜单。

网页 Hermes 授权：`python -X utf8 -B -m unittest scripts.test_hermes_approvals scripts.test_hermes_gateway scripts.test_hermes_gateway_ledger scripts.test_hermes_gateway_sessions scripts.test_access_contract -q`。隔离 SQLite 和 RPC 替身覆盖用户/Bot 身份、项目/话题范围、轮次、非法选项、终态、重复提交、Hermes 先处理、过期快照和回执丢失。浏览器运行 `python -X utf8 -B scripts/test_hermes_approvals_browser.py --evidence <主目录报告目录>/browser`，需要 Playwright 与 Chrome；合成 HTTP 覆盖刷新恢复、话题切换、深浅主题、窄屏、纯文本显示、范围确认、提交禁用及错误提示。

原生审批队列：使用带 Hermes 及 bot-group 依赖的解释器运行 `python -X utf8 -B scripts/verify_hermes_approvals_native.py --hermes-source <Hermes 源码目录> --evidence <主目录报告下的新目录>`。所有 home/数据库创建于新报告目录，WebSocket 使用随机回环端口。真实 Hermes waiter、pending controls、RPC handler 与 bot-group 客户端验证允许、拒绝、原生先处理及重复处理；ticket 为合成传输夹具，测试保持零模型调用和零命令执行。该用例验证审批桥接，不覆盖生产身份票据及模型触发策略。

跨平台兼容：`.venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_posix_compatibility scripts.test_install scripts.test_mcp_lock scripts.test_directory_picker scripts.test_process_query scripts.test_process_tree scripts.test_project_hud scripts.test_release_upgrade scripts.test_bootstrap -q`。隔离目录/模拟进程覆盖目标解释器 marker 求值、安装版本漂移、POSIX Python/Hermes 名称及 profile 范围、进程树保护、macOS/Linux 目录窗口命令与取消/失败、HUD 依赖错误、ZIP shell 权限和 LF。设置 `BASH_TEST_BIN` 为 Bash 可执行路径可验证升级脚本的含空格路径、参数及退出码；未配置时仅跳过该项。真实 Windows 子进程用例需要进程查询和终止权限，macOS 原生窗口与整机安装仍需对应平台验证。

升级反馈：`python -X utf8 -B scripts/test_app_upgrade_browser.py --evidence <主目录报告目录>/upgrade-browser`，需要 Playwright 与 Chrome。合成 HTTP 隔离升级操作，覆盖两个入口的慢响应、提交中即时提示、500 通用错误、503 具体原因、关闭弹窗后保留错误与允许重试、轮询错误及恢复、响应丢失续查和成功刷新；检查桌面、390px 及深浅主题。

项目助手引导与实测依据：`.venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_hud_inspection scripts.test_project_hud scripts.test_hud_gateway -q`。隔离目录覆盖关键文档优先读取、扫描限额、失效链接、仓库范围、Git 远程缺失与凭据隐藏、CodeGraph 未初始化/过期/失败、角色不可见字符的字段/位置/码点证据、系统指令分离、当前值来源与重复提案消除。浏览器复用 `test_project_hud_browser.py --url <隔离地址> --evidence <报告目录>` 检查配置保存位置、当前内容与建议内容对照、配置确认及窄屏可读性。

助手提案与资源读取回归：复用上述三个模块。隔离 SQLite 验证待处理提案阻止回答/执行入口超时换代、普通解释及历史截断后仍传递完整八项提案、确认/暂不处理后重新计时、旧提案 ID 与补充处理期间确认的 409、新提案替换及无提案时正常重置。资源覆盖共享目录归并、逐成员独立目录、部分资源缺失、目录未分配的 unknown、与页面 GET 返回的持久配置一致、项目隔离及只读查询。浏览器回归另核对“暂不处理”请求携带当前提案 ID，服务数据与端口由预览参数注入。

提案浏览器续接：先用 `scripts/preview_project_hud.py --data-dir <隔离目录> --port <分配端口>` 启动固定响应预览，再运行 `node scripts/test_hud_proposal_browser.cjs --url <隔离预览地址> --evidence <主目录报告目录>`。Node 须可解析 `playwright`，可通过 `NODE_PATH` 注入现有依赖路径，或设置 `PLAYWRIGHT_MODULE` 为已有 Playwright 模块目录，并已安装 Chrome。覆盖待办标签中的提案追问、刷新恢复、桌面/390px 展示、暂不处理传入当前 ID 及提案解除。脚本仅访问该预览，退出关闭本次浏览器；预览由启动者停止。

真实引导回复：在下述 `verify_hud_gateway.py --live` 命令追加 `--scenario explain|conflict`，验证解释资料位置时直接回答、文档声明与 Git/CodeGraph 检测冲突时保留缺口。每次使用新的 evidence 文件，只发送合成项目资料；同时校验会话专用系统指令、四个原生文件工具、单次提交及结果格式，实际措辞另行审阅。明确修改配置的实际保存使用 `verify_hud_native_artifacts.py`。

HUD 普通回复兼容：`.venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_project_hud scripts.test_hud_gateway -q`。隔离数据库验证普通中文回复保存为对话且保持项目配置与共享资料原值；同时覆盖 JSON/围栏提案解析、空输出、损坏结构、越权字段和超长正文校验，复用提案确认回归。

HUD 更多菜单提供“设置”，存在旧备注时附加“历史备注”。复用 `test_project_hud_browser.py` 的隔离浏览器回归，向导草稿检查保留输入与模板状态，移除通过项目切换入口恢复草稿的步骤。

HUD 网关分流：`.venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_project_hud scripts.test_hud_gateway scripts.test_hermes_gateway_sessions scripts.test_hermes_gateway -q`。覆盖群聊共用运行时判定、新版网关错误保持网关路径、旧版公开 CLI、原生文件工具及私有配置 MCP、推理事件过滤、断线复用 admission、提交回执未知时停止重复提交、超时按 generation 中断及终态核对。使用隔离数据库和模拟公开 RPC。

HUD 真实网关验证：`.venv\Scripts\python.exe -X utf8 -B scripts/verify_hud_gateway.py --live --home <已授权宿主绝对目录> --profile <profile> --expected-model <模型> --expected-provider <服务商> --expected-host <服务域名> --evidence <新的绝对JSON路径>`。核对配置路由后复用群聊网关连接，在独立维护会话中发送一次合成项目说明，验证四个原生文件工具、单次提交、完成回执，并记录推理事件数。宿主配置保持原状，验证会话作为证据保留；须已授权模型服务与合成发送范围。将 `--live` 替换为 `--inspect-only` 时只核验本机公开会话接口和文件工具，省略模型提交；每次使用唯一会话标题。私有配置 MCP 使用单独的实际产物脚本验收。

HUD 实时进度：`.venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_project_hud -q` 覆盖 Codex 子进程退出前推理回调、虚拟环境变量隔离、进度更新不改变配置修订、旧调用隔离与结束清理。`test_project_hud_browser.py --url <隔离预览地址> --evidence <主目录报告路径>` 增加同修订号最新摘要更新、单行末尾定位、秒数变化、刷新恢复、390px 深浅主题及错误后停止更新；截图 `hud-progress-mobile-*.png` 和 `hud-progress-error.png`。推理内容使用合成回调，真实模型流式能力单独核验。

向导助手贴靠：复用 `test_project_hud_browser.py --url <隔离预览地址> --evidence <主目录报告路径>`，检查 1440、1400、1390、853、390px 深浅主题，验证右侧空间至少 300px 时与向导相隔 8px、等高，空间不足时恢复浮层；展开/收起保持向导尺寸和草稿，Escape 保留向导，关闭后恢复全局位置。截图为 `hud-wizard-<宽度>-<主题>.png`，同时回归项目详情贴靠及刷新恢复。

HUD 设置分区：检查两个卡片分别包含 AI 选择及复选框、空闲时间及说明；取消和保存位于卡片外。浏览器核对卡片边界及控件可见，取消返回对话；保持只读验证，不提交配置。

SOUL 模板入口范围：仅项目创建向导传入模板、项目详情传入项目时显示。创建页入口归入“更多设置 → 个人指令”，与正文同组折叠，引用填入同一编辑框，标签标明宿主对应内容。HUD 新建 profile、全局 profile 编辑隐藏整个模板工具栏；全局编辑即使已选中项目也不继承模板上下文。浏览器检查入口可见性、折叠及引用；无上下文回归断言见 test_profile_soul_templates_browser.py；test_profile_create_browser.py 验证 Hermes/Codex 桌面及 390px 深浅主题下模板按钮与提示同一行、垂直居中且无横向溢出、标题与模型间距及标签可读性。

HUD 设置与标题：在隔离预览打开设置，检查字段组间距、选择器下的“新建 profile”和“刷新可选 Bot”、与弹窗一致的 15px 主题色复选框；修改空闲时间后取消，再次打开应恢复已保存值。取消与保存并排，设置页隐藏顶部返回入口。验证新建入口可打开及取消、刷新后设置仍可操作，默认“项目助手”名称与状态分别采用 13px/600、12px/400 及次级文字色。正式页面使用独立标签页只读核对，不保存配置或启动模型。

Windows Hermes 0.22.x 启动器：`.venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_hermes_compatibility scripts.test_hermes_transport scripts.test_execution_errors scripts.test_install scripts.test_session_readonly scripts.test_hermes_gateway -q`，配套执行 `.venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_runtime_fork -k spawn -k xdg -k ephemeral -k runtime_session_id -q`。临时 home、源码声明、SQLite 和本机 Python 构造纯转发/base64 启动器；覆盖自动探测、固定 argv、源码归属、静态诊断、LOCALAPPDATA/配置 home 兜底、gateway ensure 前缀及拒绝控制流/额外参数/未解析变量/相对路径/损坏载荷。真实 Python 子进程验证多行、中文、引号与 shell 字符完整传递，网关及网络行为用替身隔离；`HERMES_TRANSPORT_EVIDENCE_DIR` 可注入报告目录保存合成接收记录。

项目详情列表高度：分别打开成员与目录、角色、项目权限，核对列表使用剩余高度及底部操作可见；对比顶栏、窗口、标签栏和顶部操作区坐标保持一致。使用独立浏览器标签页只读检查，保留原页面输入。

AGENTS.md 编辑框高度：浏览器打开项目详情的 AGENTS.md 标签，核对编辑框使用剩余高度、保存按钮可见；对比修改前后顶栏、窗口和标签栏的坐标及尺寸保持一致。验证只读界面，不提交项目文档。

只读会话与旧 subprocess 隔离：`.venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_session_readonly scripts.test_execution_errors scripts.test_task_retry scripts.test_abnormal_exit scripts.test_member_identity scripts.test_member_session_reset scripts.test_hermes_gateway scripts.test_hermes_gateway_sessions -q`。使用临时 SQLite/home 与模拟 control/RPC，覆盖已有绑定直接读取、网关缺失和存活标题查询、multiplexer 发现、异常降级及工作区 GET 200/null、查询期间 Bot/绑定/目录保持、旧版只读数据库和创建路径保留 ensure。旧 subprocess 用例显式关闭 gateway；任务重试继承异常退出夹具的开关。网关发现夹具只模拟回环地址，外部进程启动由断言阻断。

HUD 与网关整合回归：运行 `.venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_project_hud scripts.test_hermes_compatibility scripts.test_hermes_gateway scripts.test_engine_shutdown scripts.test_project_setup_history -q`。未知执行停机用例使用隔离数据库，覆盖没有现场账本的干净工作区。HUD 预览必须指定 `--data-dir` 和 `--port`，浏览器回归必须指定 `--url` 与 `--evidence`。

HUD 场景布局：`test_project_hud_browser.py` 验证五个详情标签等高且坐标稳定、对话/选择/确认/使用说明切换、正文及用户回答可见、选项点击即发送并消失、刷新恢复消息、更多入口、历史说明与自由追问。使用说明另覆盖 390px 深浅主题。`scripts.test_project_hud` 验证 guide 持久化、后续上下文、步骤格式边界及问题优先级。截图包含 `hud-conversation.png`、`hud-confirmation.png`、`hud-guide.png`、`hud-guide-mobile-*.png` 和 `hud-with-project-detail.png`。

HUD 与项目详情协作：`test_project_hud_browser.py` 覆盖详情打开后切换标签、填写未保存字段、展开 HUD、选择和输入、返回详情、窄屏发送及 Escape、无顶栏活动项目时的 HUD 上下文和关闭后恢复。几何断言检查详情位置尺寸不变、HUD 右侧贴靠同高、详情高度变化后同步以及收起回到原位，并验证右侧空间不足时的回退。截图 `hud-with-project-detail.png` 保留两者同时打开的状态。

HUD 开放式提问回归：`scripts.test_project_hud` 验证模型省略选项时的归一化及回答入库；`test_project_hud_browser.py` 额外覆盖已有无选项记录的渲染、文字输入和发送可用性，截图保存为 `hud-free-text.png`。

HUD 真实模型验证：明确授权后运行 `scripts/verify_project_hud_live.py --live --hermes-home <已授权宿主目录> --expected-provider <服务商> --expected-host <服务域名> --expected-model <模型> --evidence <新的报告文件.json>`。执行前精确核对配置的服务商、域名和模型；五轮仅使用合成调研/软件/空项目及模板，验证可选问题、自定义目录用途提案、确认后超时接续、资源阶段提问和空项目引导。结束核对原宿主配置摘要、群会话表为空及临时目录清理。网络或模型行为失败保留已完成轮次证据。

项目维护 HUD：`.venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_project_hud -q` 使用隔离 SQLite、临时宿主与模型替身，覆盖身份边界、逐项目启用、模板上下文、问题/自由回答、超时换代、修订冲突、提案确认、阶段切换、成功回执绑定、共享事实及临时运行配置清理。以 `scripts/preview_project_hud.py --data-dir <独立空目录> --port <独立端口>` 启动固定响应预览；使用带 Playwright 的 Python 运行 `scripts/test_project_hud_browser.py --url http://127.0.0.1:<端口> --evidence <主目录报告路径>`，覆盖桌面、390px 深浅主题、选择加补充、刷新恢复、向导草稿恢复及 Escape 焦点。预览有专用测试重置接口，仅用于该隔离实例。真实模型联调须明确模型服务和发送资料范围，独立记录宿主兼容性与实际提问质量。
公开安装三入口：`verify_public_install.py` 在 `start.bat` 重启后核验健康与资源归属，再调用桌面对应的 `tools/service.py start`，确认复用相同实例并打开页面；随后验证默认升级查询及 `stop.bat` 释放端口。使用分配的隔离端口和 test-data 目录。

Hermes 重启接管：设置 `GW_PROBE_DATA` 为分配测试数据根，运行 `.venv\Scripts\python.exe -X utf8 -B scripts/verify_gateway_restart_live.py --backend <分配后端 origin> --evidence <主目录报告下的新绝对路径>`。程序安装须通过 `tools/install.py check`；复用隔离安装及已配置测试模型，两话题各通过真实 task_queue MCP 读消息、专用 MCP 等待并发送一次消息。真实引擎分别执行 UI 重启、运行超过 150 秒后的脚本重启与快捷方式健康复用；核验原 admission/submission/截止时间、原 MCP 凭据、PID、消息单次落库和终态撤销。home、密钥及数据库位于分配 test-data，报告保存脱敏回执/历史；退出停止本次引擎和网关。调用真实模型，需已有隔离模型配置。单元回归使用 gateway、gateway_ledger、engine_shutdown、access_contract、browser_resources 模块，覆盖关闭期间并发连接、总预算、终态清理、同 session 后继身份、网关连接阻塞时引擎就绪，以及长任务断线后继续查询原 admission。

Hermes 配置刷新与真实模型：设置 `GW_PROBE_DATA` 为分配测试数据根，运行 `.venv\Scripts\python.exe -X utf8 -B scripts/verify_gateway_refresh_live.py --live --evidence <主目录报告下的新绝对路径>`。复用 task-250 隔离测试安装及模型凭证，在新 home/workspace 核验官方 resume 后 toolsets、max_turns、checkpoints、terminal 策略修改/删除和 editor MCP 冻结边界；策略证据只读隔离 state.db 并仅输出非敏感字段。四轮真实模型验证同 sid 规则缓存、新 sid 规则修改/删除、SOUL/记忆及工具描述刷新，并检查模型实际取得的 tool_search 结果。`--live` 调用已配置模型；仅核验策略时以 `--policy-only` 替换。结束通过官方 stop 停止本次网关并核验端口释放，原始回执/历史与结果放报告目录。

两代执行签名：`.venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_signing_keys scripts.test_access_contract scripts.test_mcp_runtime scripts.test_hermes_gateway scripts.test_hermes_gateway_ledger scripts.test_hermes_gateway_migration -q`。隔离 SQLite 与 secrets 目录，覆盖首次生成、环境密钥迁移、两次轮换、逐执行终态撤销、旧代通用凭据拒绝、代次与身份匹配、Codex 与旧版 Hermes CLI 当前代兼容、损坏/缺失/写失败/提交失败恢复、Windows ACL 或 POSIX 权限、停机前预检。原生执行覆盖身份/运行时不符、记录缺失、结束后多路由撤销，以及回复确认后扫描器停止重投。执行身份和验签使用同一密钥快照，签发使用已登记代次。

旧版 Hermes 鉴权闭环：`.venv\Scripts\python.exe -X utf8 -B scripts/test_mcp_message_execution.py`。临时 SQLite、签名目录及动态回环端口中启动真实 stdio MCP；持久代次签名绑定 `runtime=hermes` 执行，验证读取、回复前已读门禁、发送、执行归属、确认已读、收件箱清空及结束后 401。测试使用合成消息、临时凭据，结束清理进程和数据；调用链覆盖 MCP 与 HTTP API，模型推理无需参与。

真实进程签名延续：`.venv\Scripts\python.exe -X utf8 -B scripts/verify_signing_restarts.py --url <分配后端 origin> --data-root <分配测试数据根> --evidence <主目录报告下的新绝对路径>`。三个独立 API 进程使用同一隔离账本和 secrets 文件；模拟旧版环境密钥迁移，同 profile 两话题凭据跨两次进程重启，A 终态后多路由 401、B 继续有效，最后只退役旧代。测试只启动 API，不启动模型/派发队列；真实网关执行接管另行验收。检查实际 PID、数据库、数据目录和端口释放，隔离密钥留测试数据根，报告不含凭据。

Hermes 保留名称：`.venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_hermes_profile_names scripts.test_profile_create scripts.test_discovery scripts.test_member_identity scripts.test_execution_errors -q`。使用临时宿主与 SQLite，验证创建前拒绝、注册及旧 Bot ID 入组校验、扫描与已登记外部候选过滤、历史文件和登记保留、default 别名及 Codex 同名隔离、运行失败的配置分类与明确提示。保留名规则集中在 `engine/hermes_profile_names.py`，升级 Hermes 时核对 `hermes_cli/profiles.py` 的 `_RESERVED_NAMES` 与 default 例外。

DSH 宿主发现与 HOME 校验：`.venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_discovery -q`（含 dsh 分支）。隔离 `DSH_HOME` 假目录，覆盖 `_scan_dsh` 扫 `profiles/<name>/cordis.patch.yml`（三级定位：进程 DSH_HOME → Windows HKCU\Environment → ~/.dsh）、`register_bot` 白名单加 dsh、`validate_dsh_home`（目录存在/可访问/profile 可用，错误逐项指明并保留已填路径）、`candidate_available` dsh 分支（删除 patch 判失效、保留成员与历史）。Hermes/Codex 既有扫描顺序、去重与绑定保持基线一致，用户级注册表发现仅用于 DSH 分支。

DSH 成员配置读写与 persona 挂载：`.venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_dsh_profile_config -q`。隔离 `DSH_HOME` 假目录（`profiles/<name>/cordis.patch.yml` + `.env` + `AGENTS.md` + `.group-engine-description`），覆盖 7 字段回读一致（描述/人格/指令/.env/模型/提供商/推理强度）、仅写变更字段+未知条目/字段保留、revision 并发冲突 409、动态表达式（`!!js`）只读容忍/保存拒绝、A&B/星号合法文本不误拒、清空字段继承原生 profile、备份、凭据脱敏（sk-/bearer/api_key 各分支），以及 `profile_config` 分派 dsh 成员走 `dsh_profile_config`。字段映射已按 dsh 0.2.1-rc.5 实装源码收敛：persona→`system-prompt.personaPrefix`、model/provider/reasoningEffort→`agent-default-model`、instructions→`DSH_HOME/AGENTS.md`（dsh-agent-instructions 加载用户全局指令链）、description→`profiles/<name>/.group-engine-description` 侧边文件（DSH 无原生描述字段）。真实 persona 加载验证：`python -X utf8 -B scripts/verify_dsh_persona_save.py --exe <DSH桌面exe绝对路径> --cli <desktop-host cli.js asar内路径> --source-home <源DSH_HOME绝对路径> --test-directory <分配隔离目录> --evidence <绝对证据路径>`，用 dsh_profile_config.save 写入 personaPrefix 后隔离原生 DSH 运行（不手写 --patch），核验 persona_hit=true。

DSH 认证与凭据接入：`.venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_dsh_auth -q`。隔离 `DSH_HOME` 假目录（`cordis.patch.yml` + `.env` + `.credentials.yaml`），覆盖账号路由（恢复 credentials/authorization/deepseek-account 三项）、API-key `.env` 路由（保持 deepseek-account 关闭、无 credentials 服务）、API-key 界面原生凭据路由（显式恢复 credentials、deepseek-account 关闭）、provider/model 一起解析、认证失败识别（MISSING_CREDENTIAL/AUTH/final 文本）、凭据脱敏，以及 overlay 按 id 合并（deepseek-account 唯一条目、accountId 保留、最终 disabled 明确）与 copy_credentials 的结构化 DACL fail-closed。copy_credentials 用可信进程身份（进程令牌 SID）+ win32security 结构化读 DACL（主体 SID + 访问掩码）核验：拒绝宽泛 SID（Everyone/Users/Authenticated Users/Guests/ANONYMOUS）与其他具体用户 SID，允许 OS 级主体（SYSTEM/Administrators/Owner Rights），核验当前用户读权限；icacls 返回码/身份缺失/无 DACL/不可解析（乱码 ACL）/其他用户显式读取 ACE 均 AuthSyncError 中止，写后目录核验成功但文件读回失败或文件 ACL 校验失败时清理副本（清理失败亦显式报错）。另含 credential_sources 只读来源核验（`.credentials.yaml` 账号文件存在性 + API-key 条目键路径 + `.env`/进程环境的 DEEPSEEK_API_KEY 存在性，仅报告存在/缺失不输出值）。账号路由真实调用验证：`python -X utf8 -B scripts/verify_dsh_auth_account.py --exe <DSH桌面exe绝对路径> --cli <desktop-host cli.js asar内路径> --source-home <源DSH_HOME绝对路径> --test-directory <分配隔离目录> --evidence <绝对证据路径>`，用 dsh_auth.overlay_entries + copy_credentials 生成 overlay/受限副本后隔离原生 DSH 运行，核验账号路由 DSH_NATIVE_OK + overlay 合并唯一 + 原文件不变，证据含 credential_sources 只读来源核验。API-key 路由真实调用验证：`python -X utf8 -B scripts/verify_dsh_auth_apikey.py --exe <DSH桌面exe绝对路径> --cli <desktop-host cli.js asar内路径> --account-home <账号DSH_HOME> --account-profile <账号profile> --api-key-file <凭据来源文件> --api-key-name <键名> --api-provider deepseek-official --api-model deepseek-flash --api-base-url <显式baseURL或空> --test-directory <分配隔离目录> --evidence <绝对证据路径>`。独立账号 profile + API profile + 凭据来源文件/键名 + provider/baseURL/model 均参数注入（source_binding 记录来源证据），在隔离目录建 API 调用 profile（`provider: deepseek-official` + `llm-deepseek` 适配器 `@deepseek-ai/dsh-llm-deepseek-api-key`，baseURL 为显式参数或 DSH 适配器原生默认 `https://api.deepseek.com/anthropic`），分别经 `.env` 注入与界面保存凭据（`.credentials.yaml` refs 写 key 正文）验证实际调用；敏感副本写前限权（restrict_dir/copy_credentials）、失败分类（missing_credential/auth/init）、账号↔API-key 四段切换序列（account→apikey-env→apikey-native→account）与三来源成功 passed 判定（账号+两 API-key 均 DSH_NATIVE_OK；401 根因单列 diagnosis_ok，不并入 passed；非全项成功非零退出；切换为实际执行序列（账号路由 DSH_NATIVE_OK + 两 API-key 路由实际调用），成功判定=exit0/未超时/有效 final/无失败）；失败归因区分 missing_credential/auth/init，不把任意失败归因 key-invalid，原配置哈希保持一致、仅脱敏结果。三态合成判定回归：`.venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_verify_dsh_auth_apikey -q`（assess 成功/全失败/单路失败/路由错漏/漏切回五态 + 切回序列 account→apikey→apikey→account（含切回 account 第四段 resolve+run_dsh）+ 失败归因区分（missing_credential/auth/init，不归因 key-invalid）+ 显式 profile 配置读取（不跨 profiles 混取、不取无关插件 baseURL）+ overlay 按 id 取三服务 disabled 顶层）。

DSH 协作执行接入（runtime + headless + 事件 + 会话）：`.venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_dsh_runtime -q`。mock 隔离库覆盖 dsh_save_session/dsh_new 的 generation 守卫（首建 INSERT、同代 UPDATE、/new 后旧运行迟到回写拒）、dsh_session_id 逐行 runtime 校验 + existing_session_id dsh 显式分流（有效绑定返回原生 id、无/空/异种绑定返回 None 且不落 Hermes fallback，防刷新 500）、dsh_reasoning 事件契约（thinking→reasoning、tool_call→tool_calls、final→finished、group_send tool_result→reply_message_id、迟到读 after_id）与 native_runtime.dsh 命令（runtime_entry + --session-id 续跑 + --patch 必须在 --json 之前 + stdin 提示词 `-`）/dsh_overlay（认证控制覆盖 + 项目级覆盖 + persona 保留 + MCP insert）。六类失败判读（验收 5）在 test_execution_errors.test_dsh_six_way_failure_differentiation：wake._dsh_failure_detail（缺 final/损坏 JSON 计数/classify_auth_error 三分类并入）+ execution_errors.classify 区分 missing_credential/init/refused/cancelled/corrupt/incomplete，init 优先于缺 final（可行动因）。真实 spawn 验证：`python -X utf8 -B scripts/verify_dsh_spawn.py --entry <dsh.cmd绝对路径> --source-home <源DSH_HOME> --test-directory <分配隔离目录> --evidence <绝对证据路径>`，两轮 headless（首建 DSH_NATIVE_OK + 同一 --session-id 续跑召回标记）+ session 绑定落隔离库读回 + dsh_version 读 app.asar 头 package.json 版本（0.2.1-rc.5）+ 负向损坏 overlay 真实启动失败归因 init + 原配置哈希不变。get_reasoning DSH 分流（req#140 task#274）在 test_codex_driver_regressions.test_reasoning_dsh_routing_skips_hermes_compression / test_reasoning_dsh_no_native_session_id_still_reads_events：GET /reasoning 对 runtime='dsh' 走 dsh_reasoning.read（不落 Hermes compression_tip），有/无原生会话 ID 均按执行记录读 dsh_run_events，运行中不假报完成。

DSH 命令与生命周期（task 267）：`.venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_dsh_lifecycle -q`。mock 隔离库覆盖 /stop 进程定位（_find_codex_processes 扩展 runtime IN ('codex','dsh')：活进程走 _native_procs、重启后走命令行身份 _matches_dsh_execution 靠 overlay 目录标签 _dsh_spawn_tag）、/steer dsh 能力拦截（进入 Hermes 执行查询前返回不支持、不落 steer 账本、命令留痕）、/stop 全流程（进程树 kill + inbox 追回 + job 取消 + 任务释放 + dsh 跳过 hermes 软删 + 未死透保留占用）、/help 菜单与后端一致（dsh/Codex 不支持运行中纠偏标注）。真实闭环验证：`python -X utf8 -B scripts/verify_dsh_lifecycle.py --entry <dsh.cmd绝对路径> --source-home <源DSH_HOME> --test-directory <分配隔离目录> --evidence <绝对证据路径> [--segment business|stop|new|marker|tools|all]`，隔离引擎（真实 engine.main.app uvicorn 线程 + 白名单环境）+ 真实 DSH + 真实引擎 MCP：group_send 业务闭环（出站消息落库 + dsh_run_events tool_call/reply_message_id）、AGENTS.md 项目指令标记召回、运行中 /stop 真实进程树终止、/steer 能力不支持、/new 会话重置审计，原配置哈希不变。五段独立数据目录，单段短于单次唤醒，可独立复跑。

DSH 停止清理验证（task 272）：`python -X utf8 -B scripts/verify_dsh_stop_tree.py --entry <dsh.cmd绝对路径> --source-home <源DSH_HOME> --test-directory <分配隔离目录> --evidence <绝对证据路径> --host 127.0.0.1 --port <分配端口> [--node <node可执行>] [--segment stop|restart|all]`。隔离 HOME 副本（复制前 restrict_dir 限权）+ 独立引擎子进程（python -m engine.main）+ 真实 DSH：运行中持续轮询后代进程树并集（process_tree.snapshot + 逐 PID 记 parent+name），/stop 后**独立存活核验**——根用 snapshot 独立核验（root_gone 不看 find_bot_processes 空，finder 返回 None 记 finder_unknown_after 并 fail）、后代逐 PID 核验退出；注入合成 spawner MCP 工具（node .cjs，`tools/call` 工具 body `spawn` 长活子进程 + 落 `{pid, call_id}` JSON），**实际观察断言** `spawner_child_observed`（子进程 PID ∈ 停止前目标后代树，未观察/外来 PID 判 spawned 是假阳性 fail）；受保护对照=引擎 PID + 自身 PID + 另一已绑定 bot（dsh-bot-2，独立 config_root 副本 + 真实 DSH 执行 group_list_members 工具循环，`other_bot_alive` 在 /stop @dsh-bot 后仍存活）；restart 用独立引擎进程重启（旧引擎 PID 退出 → 原 DSH 存活 → 新引擎 PID 变更经命令行身份 `_matches_dsh_execution` + `_dsh_spawn_tag` 恢复定位后 /stop）；host/port 必填注入 + 启动前占用检查 + 启动后 /health + group.db 核验；finally 统一回收 + rmtree 重试 + `cleanup_ok` 核验（删除失败显式报告）。异常进程回收：外层资源 registry（`_ResourceRegistry` 随启动/发现登记 PID→name，capture 返回前异常也能取得）+ `_kill_registered` 按登记身份核验（已退出跳过、PID 复用 identity_mismatch 拒杀、taskkill returncode 非 0 记 kill_failed、杀后核验 killed/still_alive），`kill_report`/`kill_ok` 纳入总 passed。源 DSH home 配置哈希不变。mock 回归：`.venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_dsh_stop_tree_kill -q`（capture 中途异常仍回收 / taskkill rc=1 / PID 复用拒杀 / 已退出跳过 / still_alive / kill_ok 判定）。

DSH 智能审批 Auto（task 268）：`.venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_dsh_auto -q`。mock 隔离库覆盖 overlay insert（auto-review 插件 + 受控适配插件）、适配插件源码与 stderr 证据解析（session/created preset=auto + tools/pre-execute 计数）、插件检测与旧开关无效由 `scripts.test_dsh_member_settings` 覆盖、审计落库（审查尝试 vs 工具主体执行独立计数）、auto_unavailable 失败分类。真实闭环验证：`python -X utf8 -B scripts/verify_dsh_auto.py --entry <dsh.cmd绝对路径> --source-home <源DSH_HOME> --test-directory <分配隔离目录> --evidence <绝对证据路径> [--segment allow|fail|resume|all]`：allow=session/created 切 auto（preset=auto 证据）+ 工具调用经审查 allow 后执行（审查尝试/工具主体执行独立计数）；fail=适配插件 set 失败 → 引擎判 auto_unavailable 阻止继续；resume=第二轮 --session-id 续跑重新切 auto + 审计逐轮落库。bot config_root 用源 home 隔离拷贝（DACL 限权），检测绑定安装中的 Auto 插件，不碰真实 DSH home。

DSH 后端返修（task 269，F1/F3/F4/F5/F8/F10）：`.venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_dsh_rework -q`。覆盖 F1（ProfileConfigEdit 接受 persona 无 soul）、F3（项目覆盖 provider 后认证路由一致：deepseek-account disabled）、F4（dsh_overlay 保留 insert 无 id 插件与 !!js 动态表达式、persona 不丢失；返修补 deepseek-account 动态 config 保留 + 重复 agent-default-model 项目覆盖落在末位 + 认证控制应用到所有同 id 条目——重复 deepseek-account/credentials 全部收敛到最终启停/副本路径，不被后项覆盖）、F5（项目 reasoning_effort 映射原生 reasoningEffort）、F8（桌面 bundled dsh.cmd 经卸载注册表发现）、F10（`_dsh_effective_exit` 区分协议失败：exit 0 缺 final/坏 JSON → -1）。真实验证：`python -X utf8 -B scripts/verify_dsh_rework.py --test-directory <分配隔离目录> --evidence <绝对证据路径> [--segment f8|f10|all]`：f8=真实注册表/文件系统定位 bundled dsh.cmd（无需 DSH_BIN/PATH）；f10=隔离引擎 + fake dsh（exit 0 无 final）→ wake_runs.exit_code=-1 + 执行错误落库。真实 DSH overlay.yml 加载 + PUT 回读：`python -X utf8 -B scripts/verify_dsh_rework_live.py --entry <dsh.cmd绝对路径> --source-home <源DSH_HOME> --test-directory <分配隔离目录> --evidence <绝对证据路径> [--segment put|overlay|all]`：put=真实 HTTP PUT 保存 persona（无 soul）回读一致；overlay=真实 DSH --patch overlay.yml（!!js 原生求值产出 persona 指令命中 + 本地 insert 插件写入 marker + exit0 + 源凭据 hash 未改 + 清理核验）。回归：Hermes/Codex 扫描/配置保存/运行/停止照常（test_discovery/test_profile_config/test_profile_create/test_codex_driver_regressions 等基线不变）。

DSH Auto 返修（task 271，F2/F6/F7 + 三层补验）：`.venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_dsh_auto -q`（新增 F2/F6/F7 用例）。F2：适配插件 tools/pre-execute 在 current≠auto 时阻断（不 next）——源码断言 `preset !== "auto"` 分支 return 无 next()；F6：stderr 证据累积状态行（`[auto-enable] state preset=.. preexec=.. review=.. blocked=..`），引擎 `_dsh_err_reader` 读取线程内**流式维护 `dsh_auto_state_lines`**（独立于 40 行诊断尾部滚动），`preset_evidence` 读流式状态行而非截断尾部——state 行后跟 41 条普通日志仍判 confirmed + preexec=41；F7：适配插件 inject llm + llm/stream 拦截 REVIEW_POLICY 前缀累计 review（实际审查请求），audit review_count 读 `evidence['review_count']`（回退 preexec）；blocked_count 独立计数（不再 tool_calls-completed 反推）。三层补验（真实 DSH + 隔离夹具）：`python -X utf8 -B scripts/verify_dsh_auto_layers.py --entry <dsh.cmd绝对路径> --source-home <源DSH_HOME> --test-directory <分配隔离目录> --evidence <绝对证据路径> [--node <node可执行>] [--segment review-allow|review-deny|review-rejected|review-exception|review-abort|adapter-block|policy-never|cancel-probe|approval-cancelled|all]`。审查层夹具拦截 llm/stream 识别 Auto 审查请求（system 以 REVIEW_POLICY 开头）返回固定 allow/deny/throw/aborted；审批层夹具拦截 approval/request 返回 rejected/unavailable、policy-never 经 `ctx.approval.setPolicy(agent,"never")`；取证层 marker MCP 工具写文件 marker——allow 阳性对照写入、其余路径 marker 缺失（工具主体未进入）。`_pass` 门禁（exit==0 + tool_call 非空）排除崩溃/无调用误判。审批层 cancelled 两时序（请求前/等待中）改**主动调用夹具** cancel-probe 段：tools/pre-execute 内主动调用原生 `ctx.approval.request({agent,toolName,callId,signal:controller.signal})`——请求前 abort（decide signal?.aborted→cancelled）+ answerer 进入后 abort（decide abort 事件→cancelled），就绪屏障 + 超时清理，保留原生 asked/decided 审计。audit review_count 只在 review 字段缺失时回退 preexec（review=0 是合法值，不 or 短路）。

Hermes 刷新出站载荷：设置 `GW_PROBE_DATA` 为分配测试数据根，运行 `.venv\Scripts\python.exe -X utf8 -B scripts/verify_gateway_refresh_payload.py --url <分配后端 origin> --evidence <主目录报告下的新绝对路径>`。复用隔离安装记录选择 Hermes 解释器，在全新 home/workspace 中经官方 gateway ensure 和 RPC 执行八轮会话；本地推理夹具保存实际 HTTP messages/tools，并请求原生 tool_search 获取 MCP 描述。AGENTS 修改/删除后同 sid 保留缓存，通过真实引擎 `session_adapter.switch_session` 在同话题更新绑定与 generation，再分别验证新 sid 命中新规则及移除旧规则；同时检查工具描述修改与删除、reasoning 默认刷新/删除、引擎覆盖持久化与删除 reset、reset 后原生选择保留、SOUL/记忆续会话稳定和新会话刷新。该证据验证真实网关出站载荷与引擎绑定，真实模型生成另行验收。使用合成凭据，结束停止本次网关和 HTTP 夹具；原始载荷与结果写报告目录。

Hermes 引擎 reasoning 归属：`.venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_hermes_gateway_sessions scripts.test_hermes_gateway -q`。覆盖每次 admission 的 MCP 更新、显式推理覆盖、数据库连接重开后删除覆盖的单次 reset、其他会话/项目隔离、原生选择保留、失败 pin 不登记及 reset 失败保留重试记录，以及网关取消、清理和执行归属回归。

执行异常分类：`.venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_execution_errors scripts.test_task_retry scripts.test_abnormal_exit -q`。使用隔离 SQLite 与合成 JSONL，覆盖模型容量已满提示、终态失败优先于工具输出、最后一条有效失败事件、普通 error 回退、未知错误、Hermes 专用提示与完整脱敏诊断保留；正常退出未交接时使用独立原因及三次失败汇总、已交接保持成功、引擎超时优先与真实运行时错误分类。

MCP 离线重试与回执：`.venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_mcp_operations scripts.test_task_api scripts.test_access_contract scripts.test_message_execution scripts.test_inbox_seen_gate scripts.test_task_brief scripts.test_requirement_lifecycle -q`。覆盖连接失败 1/2/4/8 秒退避、最多 5 次与 30 秒总预算、读超时/5xx 只查证、原操作 ID 复用、并发去重、业务与回执同事务、提交前异常回滚、外部副作用结果未知、成员撤权和后继执行隔离。

真实离线窗口：`.venv\Scripts\python.exe -X utf8 -B scripts/verify_mcp_retry.py --url <分配后端 origin> --data-root <分配测试数据根绝对路径> --evidence <主目录报告下的新绝对路径>`。参数缺失或端口冲突时提前失败；在测试数据根建立临时库，仅启动 API 路由，禁止 worker 调用模型。保持同一 stdio MCP 会话，停止并重新启动同地址的隔离 API；再强制 API 在提交后、回复前退出，验证旧 MCP 查到持久回执、重复 ID 返回相同结果、需求/任务节点/话题开场不重复。报告记录实际数据库、地址、各次服务 PID 与资源释放。正常退出清除临时库、停止本次子进程；异常强杀后的残留由报告中的归属信息核对。

脚本可移植性：`.venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_probe_config scripts.test_gw_probe_gates -q`。覆盖仓库迁移到含空格/中文的目录、显式测试数据根、源码配置缺失提前失败、回环地址与端口校验。`probe_config.py` 提供公共配置校验；纯模拟夹具的地址只用于解析与断言。

真实探针运行配置：运行 `gw_probe.py`、`gw_stop_probe.py`、`gw_recovery_probe.py`、`gw_mcp_probe.py`、`gw_ownership_probe.py` 和 `verify_hermes_gateway_adapter.py` 前，必须设置 `GW_PROBE_DATA` 为当前工作区分配的测试数据根绝对路径。`GW_PROBE_ROOT` 可指定隔离源码父目录（默认仓库内 `.probe-worktrees`），`GW_EVIDENCE_DIR` 可指定证据目录。ownership 探针使用当前 Python 解释器，scratch 位于本次运行的测试数据子目录；可选 `GW_OBSERVER_URL=http://127.0.0.1:<授权观察端口>` 仅用于显式授权的心跳观察，未配置时报告 skipped。网关自身的日志心跳隔离门禁保持启用。

Hermes 旧接口专项：设置 `HERMES_TEST_SOURCE` 为已安装 Hermes 源码的绝对路径，使用含对应依赖的 Python 运行 `test_hermes_embed_entry.py`、`test_hermes_session_restore.py`、`test_hermes_steer_delivery.py` 或 `test_session_binding.py`。缺少源码配置时，在创建隔离 home 前报错。

/steer 网关传输（req#136 #261）：`.venv\Scripts\python.exe -X utf8 -B scripts/test_hermes_gateway_steer.py`（纯 stdlib + mock 隔离网关）。覆盖目标定位（project+profile+kind+COALESCE(thread_id,0) 唯一 running 执行；无 → target_ended；多 → pending_verify 身份歧义，不取最大 generation）、回执映射（queued → 保持 delivering 非 inserted；rejected+delivered:False → undelivered 且按 hermes_executions.state 补原因；rejected 缺 delivered → pending_verify；stale_generation → target_ended；unsupported_control/execution_not_ready → undelivered 能力边界；permission_denied/GatewayTransportError → pending_verify）与消费证据观察 observe_session（delivering 操作匹配 OUT-OF-BAND marker + 正文 + timestamp≥run_started_at → report_consumed(inserted)；旧历史/重复正文不误归因、观察传输失败不改账本）。账本回归复用 `test_steer_ledger.py`、命令分发复用 `test_commands_dispatch.py`。真实网关链路（实际插入 + 行为改变 + 隔离/竞态）：设置 `GW_PROBE_DATA` 为当前工作区测试数据根后，`.venv\Scripts\python.exe -X utf8 -B scripts/verify_gateway_steer_live.py --backend http://127.0.0.1:<分配后端端口> --evidence <绝对证据目录>`（先 `--preflight-only` 核对 worktree/install/model）；隔离真实网关 + 运行中模型执行，验证 /steer 投递 → inserted 消费证据 → 目标 assistant 行为改变 → 资源释放，见设计 docs/design/2026-10-30-steer-transport.md。

现场浏览器与安装验证：`verify_release_install.py` 必须传 `--port <分配后端端口> --debug-port <分配浏览器端口>` 以及原有目录/解释器参数；`verify_release_browser.py --url http://127.0.0.1:<分配后端端口> --debug-port <分配浏览器端口> --profile <分配浏览器目录> --report-dir <报告目录>` 核验实际监听。`verify_zindex.py --url <隔离服务origin> --project <测试项目ID>` 使用可选 `PROBE_ADMIN_PASSWORD`；`verify_hide_chain.py --url <隔离服务origin> --database <隔离数据库绝对路径>` 先核对服务 `/health` 的实际数据库，再执行测试及清理。`verify_directory_picker_live.py --port <授权隔离端口>` 或 `--isolated` 显式选择目标。所有现场地址由调用方提供，禁止将生产地址作为默认值。

数据库目录布局与 WAL 生命周期：`.venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_database_layout scripts.test_config scripts.test_install scripts.test_service scripts.test_upgrade scripts.test_app_upgrade scripts.test_legacy_release_upgrade scripts.test_release_upgrade -q`。覆盖默认 `data/group.db`、旧根目录库一次迁移、附件与自定义路径保留、源库损坏、目标冲突、活动引擎/事务阻断、中断恢复、升级绑定回滚、旧界面升级器兼容，以及空闲连接保留 WAL 文件时的写入与检查点行为。所有迁移用例使用临时目录和隔离数据库。

迁移必要性与 `.env` 数据目录：上述 `test_database_layout`、`test_config`、`test_service` 还覆盖显式新库配合根目录缺失/空文件/有效旧库的跳过与保留、完成记录与中断恢复、迁移源消失后禁止创建空库、重复启动、根目录 `.env` 的两种数据目录键及相对路径、命令行/环境优先级、数据目录配置覆盖和子进程目录绑定。启动过程的外部进程以 mock 隔离；配置和 SQLite 均使用临时目录。

Hermes 会话绑定与清理重试：`.venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_hermes_gateway scripts.test_hermes_gateway_ledger scripts.test_hermes_gateway_migration scripts.test_stop_scope scripts.test_engine_shutdown -q`。覆盖首次绑定的零/单/多候选、已有 ID 绑定复用、执行终态与清理分离（`active()` 只看 `state!='terminal'`、terminal 即释放占用并撤销凭据、`cleanup_pending` 归会话禁用）、清理退避重试五次上限（1/2/4/8 秒）与 `retry_count`/`next_retry_at`/`cleanup_deadline` 持久化、清理最终期限 `cleanup_deadline` 到期转 `cleanup_failed`、耗尽转 `cleanup_failed` 停止自动循环、恢复只续剩余额度、短暂失败恢复、迟到清理按 `started_at` 精确匹配不误删后继执行、manual 态停止自动 reconcile、取消 RPC 超时 min(默认,剩余预算)（仅取消/对账时生效，非取消运行保持默认 30s 轮询）、老库清理字段补齐与唯一索引收紧迁移（宽口径→窄口径、数据保留），以及原有取消和优雅停止边界。使用隔离数据库与模拟网关回执。

引擎重启本地收尾与启动接管（#257）：`.venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_engine_shutdown scripts.test_hermes_gateway scripts.test_hermes_gateway_ledger scripts.test_access_contract scripts.test_stop_scope scripts.test_browser_resources scripts.test_mcp_operations -q`。覆盖停派发写工具明确未受理（503 + `X-Group-Not-Accepted:1`，管理查询/心跳保留）、gateway 托管未终态执行不取消/不等终态/不阻塞引擎退出、本地收尾有界关闭全部 viewer 连接（5 秒总预算，覆盖挂住 RPC 与并发建立）、浏览器资源保留未终态执行、停机 worker 断线不误记 uncertain、启动 `recover()` 接回原任务不重新提交。真实验证：同 bot 多话题跨连续两次引擎重启，核验执行持续、原 admission、凭据两代延续、旧 MCP 恢复与业务无重复；命令与隔离资源见 node 1419 交接记录，证据落 `reports/tests/unreleased/2026-10-28-257/`。

启动脚本与桌面入口边界：`.venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_windows_bat scripts.test_service scripts.test_service_restart scripts.test_desktop scripts.test_engine_shutdown scripts.test_hermes_gateway scripts.test_hermes_gateway_ledger -q`。真实 CMD 验证 `start.bat` 调用完整优雅重启；隔离服务验证再次执行脚本更换实例并释放旧 PID、桌面启动命令复用实例、停止失败阻断新服务启动。Hermes WS 用例覆盖等待 terminal 及 MCP 清理、超时调用官方取消链路、终态未确认时保留引擎与执行占用。

启动依赖与错误保留：`.venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_install scripts.test_mcp_lock scripts.test_windows_bat scripts.test_service -q`。核验所有直接依赖均有兼容锁定版本、网关 WebSocket 客户端可导入，以及真实 CMD 启动失败等待确认后保留原退出码。依赖声明更新后先用 `tools/install.py repair` 校验本机依赖并刷新安装记录，再运行 `tools/install.py check`。

网关正式适配：`.venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_hermes_gateway scripts.test_hermes_gateway_ledger scripts.test_hermes_gateway_migration scripts.test_hermes_gateway_sessions scripts.test_hermes_compatibility scripts.test_access_contract scripts.test_reasoning_window scripts.test_session_binding scripts.test_session_switch scripts.test_member_session_reset scripts.test_codex_session_mapping scripts.test_hermes_transport scripts.test_topic_restart_recovery scripts.test_stop_scope scripts.test_engine_shutdown scripts.test_codex_driver_regressions -q`。覆盖持久 admission、取消竞态、终态凭据撤销、项目/话题隔离、MCP 心跳、重启防重复投递、停止占用、每轮 admission 会话策略刷新（显式模型/推理覆盖、删除参数不覆盖、工作目录迁移、editor_mcp 空 manifest 再注入新 spec 重发现工具描述）和现有运行时回归。真实验证：`.venv\Scripts\python.exe -X utf8 -B scripts/verify_hermes_gateway_adapter.py --evidence <主目录报告目录下的新绝对路径>`，复用 task-250 隔离安装的模型配置和凭证，在全新 home/工作目录中只调用官方 CLI/control/WS，完成原生 smart 配置、workspace_session、两轮临时 MCP 更新、重连回执、旧会话导出/导入、真实 task_queue 回复/已读/终态清理、取消及历史保留、官方历史读取和 /new。结束时只停止本次隔离网关；证据 `result.json`。契约见 [Hermes 网关执行适配](../docs/engineering/HERMES-GATEWAY.md)。

任务链与三层结构提示：`.venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_prompt_entry_points scripts.test_project_templates scripts.test_template_role_rename scripts.test_product_prototype_template scripts.test_algorithm_template scripts.test_testing_template scripts.test_flow -q`，随后运行 `.venv\Scripts\python.exe -X utf8 -B scripts/test_mcp_handshake.py`。覆盖 work/chat 公共定义（含 req#178 #332 成员发言段逐字且两版各含一次）、六类模板预览与落盘中的完整任务链及返修路径、角色替换、同一任务的实际节点流转，以及两种模式真实 MCP 暴露的第一个接手人说明。使用隔离 SQLite、项目和宿主配置；这些检查验证提示与工具契约，真实模型的自主拆解行为需在隔离场景另行验收。

模板管理支持（req#141 task#275）：`.venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_template_management_support scripts.test_prompt_entry_points scripts.test_project_templates scripts.test_template_role_rename scripts.test_product_prototype_template scripts.test_algorithm_template scripts.test_testing_template -q`。验证六模板 manifest roles[].responsibilities 仅追加管理支持职责（13 角色原职责与 permissions 保留）、六模板 AGENTS.md.tmpl「管理支持行为」四段逐字一致且位于指定流程章节之前、第 3 条引用原审查段不重复列四要素、审查段覆盖「问题位置、依据、预期与实际、影响」（只补缺项）、wake.py WORK 第 5 条与 CHAT 第 6 条 L2 括号替换为重复返修话题触发提示词，以及 software 渲染落盘含新职责与行为段。使用隔离 SQLite、项目与宿主配置；管理行为被模型实际遵循的程度另行隔离行为验收。

Hermes 兼容：`.venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_hermes_compatibility scripts.test_execution_errors scripts.test_install scripts.test_hermes_transport scripts.test_runtime_fork -q`。覆盖新旧 ID、入口与源码身份、静态能力（req#185 #348：网关布局只确认网关入口、不再误报缺七方法，legacy 动态导出按本模块绑定名识别/确实缺失/无法确认三态）、导入错误、配置提示、多行传输及 Codex 隔离。对 v0.21.1 `cdf4c765` 和 v0.21.3 `afc3b7c6f3` 的真实源码分别执行 `.venv\Scripts\python.exe -X utf8 -B scripts/verify_hermes_compatibility.py --source <源码目录>`；脚本在临时 home/SQLite 与独立子进程中检查创建、恢复、标题迁移、历史保留、`/new`、generation、压缩续接、失效绑定及重启恢复。源码只读，使用本地已取得的对应提交，报告保存到项目主目录。契约见 [Hermes 兼容性](../docs/engineering/HERMES-COMPATIBILITY.md)。

网关停止语义（#251）：`python -B scripts/gw_stop_probe.py --scenarios s1,s2,s3,s4,s5,s6`（真实网关；隔离 home + 随机回环端口）。场景：S1 queued→`prompt.cancel`、S2 started→`session.interrupt`（先证 `prompt.cancel` 抛 `stale_generation`）、S3 提交后立即 cancel 的 queued→started 竞态、S4 取消与自然完成竞态、S5 两会话隔离（A 中断不影响 B `completed`）、S6 不取消的自然完成对照。`prompt.cancel` 必须同时传 `session_id`（只传 `admission_id` 报 invalid_params）。`--preflight-only` 只跑隔离校验、不启动网关。归属判定与清理单测：`python -B -m unittest scripts.test_gw_probe_gates`（109 项，含 600s 慢启动上界 `+600 owned` / `+601 unknown` 临界用例，以及 `force=True` 下 foreign/unknown 仍 refused、`--yes` 仅在归属通过后追加 3 项）。证据落主目录 `reports/research/hermes-gateway/evidence-2026-10-28-task251/`。

网关恢复与幂等（#252）：`python -B scripts/gw_recovery_probe.py --scenarios r1,r3,r4,r5,r6`（真实网关；r5 会停掉并重新拉起网关观察 epoch 变化；r6 断链后固定等 45s 再重连）。R1 同 `submission_id`+同 payload 命中同一 admission；R2 同 id 异 payload → `admission_conflict`；R3 回执丢失→重连（**必须重新取 ticket**，复用旧 ticket 会被 403）→`session.resume`→同 id 重提命中同一 admission→终态对账；R4 断线前已 started 的重连恢复；R5 `authority_epoch` 变化后旧 admission 的 receipt/cancel 边界（因果未区分：旧 admission 的 interrupted 可能由 stop `--yes` 写入，不能据此判断 `recover_session_inputs` 语义）；R6 迟到回执：提交后立即读一次→断链 45s→重连 resume→迟到回执应为 `terminal` 且重复查询一致（实测 queued→terminal/completed）。遗留期未知时禁止自动重提。网关在有活跃会话时默认拒绝 stop，脚本清理用 `stop_instance(..., force=True)` 加 `--yes`。证据落 `reports/research/hermes-gateway/evidence-2026-10-28-task252/`。

网关 MCP 注入（#253，组件层）：`python -B scripts/gw_mcp_probe.py`（全量；`--only m1,m2,m4,m3,m5` 分段复跑）。自建测试 MCP（`scripts/probe_mcp_server.py`，stdio）+ 隔离测试引擎（`scripts/probe_test_engine.py`，127.0.0.1 随机端口 + `test-data/task-253/probe-engine.db`）。M1 清洁基线（`info.mcp_servers` 必须存在且为空）；M2 固定配置（顶层 `mcp_servers` 写入→重启→会话可见→模型调用工具回执含隔离引擎 port/db）；M4 反向②（非空时 `check_mcp_empty` 必须报 `not empty (1 entries)`）；M3 反向①（父环境 `HERMES_MANAGED_DIR` 不继承、managed MCP 不出现）；M5 editor_mcp（`session.mutate` 必填 `expected_generation`，spec `env` 为 `[{name,value}]`，仅 `source="acp"` 会话可用；A/B 两会话隔离、A2 换列表、A3 改 schema、C3 新会话生效）。网关 authority 端口按需挂载 dashboard，`/api/mcp/servers` 的 401 来自 `auth_middleware`（`hermes_cli/web_server.py:444-462`）对 `/api/*` 的 token 校验（`_has_valid_session_token`，292-303），缺本地 ticket 即 401，不是路由缺失；`_require_token`（318-340）只服务少数敏感路由。证据落 `reports/research/hermes-gateway/evidence-2026-10-28-task253/`。

真实隔离 task_queue 归属/并发/凭据（#253，E1-E9）：`python -B scripts/gw_ownership_probe.py`（`--only e5,e7` 或 `--only e9` 分段复跑）。引擎以隔离 `GROUP_DB`/`GROUP_DATA_DIR`/`GROUP_ENGINE_KEY` + 内核分配端口启动（每次运行 `ownership/run-<HHMMSS>/engine/group.db`，不复用旧库）；MCP 配置直接取 `wake._mcp_server_config()`，overlay 取 `mcp_runtime.hermes_overlay()`，拉起真实 `mcp/server.py`；E9 由隔离网关显式注入 managed overlay、真实模型调用 `group_read_inbox`。E1 数据/执行上下文；E2 配置字段；E3 读分流；E4 写落点；E5 写路径 403（跨 thread/项目、work→topic、chat 调 work-only、非成员）与读路径不校验执行 thread（200 + 他话题数据，限制项）；E6 chat 26/work 30 工具；E7 同 profile work/A/B 三执行并发不串台；E8 执行凭据 ended/superseded/重启孤儿收尸/密钥轮换 401/重绑；E9 网关加载 managed overlay 并返回隔离库话题数据。证据落 `reports/research/hermes-gateway/evidence-2026-10-28-task253-ownership/`，报告 `reports/tests/unreleased/2026-10-28-253/REPORT.md`。

安装运行时探测（CODEX_HOME）：`.venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_install -q`（35 项）。`DetectRuntimeCodexHomeTest` 显式控制进程环境，覆盖 CODEX_HOME 设置/未设置、Windows 候选 `codex.exe`/`.cmd`/`.bat` 的存在与缺失、PATH 回退、非 Windows 只认裸 `codex`，以及 `do_check` 启动检查经 `detect_runtime` 的调用路径。`e48560e` 之前 CODEX_HOME 非空即抛 NameError，该组用例在修复前 RED、修复后 GREEN；用例 patch `CODEX_HOME` 而非依赖运行环境，避免像既有检查用例那样受本机 Codex 安装影响。

Hermes 兼容性配套回归：设置 `HERMES_TEST_SOURCE` 为本机 Hermes 源码根，运行 `.venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_maintenance_namespace scripts.test_slash_injection_review scripts.test_service -q`，验证实际会话 API 与维护模块双向导入、会话控制和安装/启动入口共存。

v0.1.6 发布验收说明见 [v0.1.6](../docs/releases/v0.1.6.md)。本版组合执行需求恢复、正式 Release 验收，以及设置菜单和服务重启浏览器回归；报告保存到主目录 `reports/tests/v0.1.6/2026-10-27-release/`。

需求恢复与空唤醒：`.venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_requirement_recovery scripts.test_scan_requirements scripts.test_decompose_state_machine scripts.test_decompose_finalize scripts.test_requirement_lifecycle scripts.test_requirement_gate scripts.test_requirement_gate_reason scripts.test_message_injection scripts.test_task_retry scripts.test_queue_claim_race -q`。使用独立 SQLite 和模型投递记录器，覆盖 blocked 子任务连续扫描及显式恢复、部分拆解续作上下文、有效租约与拆解完成、来源撤回、授权/成员/项目门禁、负责人配置协调、存量队列取消、消息/任务合并保留及领取期间状态变化。生产数据及真实模型调用保持隔离；报告记录被测提交与实际命令。契约见 [需求恢复](../docs/engineering/REQUIREMENT-RECOVERY.md)。

Hermes 原生忙闲预检查（req#142 成果 1 task#276）：`.venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_native_busy_scheduling scripts.test_queue_claim_race scripts.test_stop_scope scripts.test_hermes_gateway scripts.test_hermes_gateway_ledger scripts.test_hermes_gateway_sessions scripts.test_session_binding scripts.test_session_switch scripts.test_member_session_reset scripts.test_topic_restart_recovery scripts.test_recipient_need_reply scripts.test_topic_skip -q`。隔离 SQLite + 确定性网关/进程夹具（不触达真实网关与进程），覆盖：原生 busy 且引擎表缺记录时后方空闲会话获得投递、A 保留原 ID 等待解除 busy 后恢复、terminal 引擎记录下新原生执行仍判 busy、同 Bot 独立 work/chat 与不同 Bot 继续推进（FIFO 跳过 busy）、投递 attach 才发现 busy 回写观察缓存（生产更新路径，不手工清缓存）后同一 TTL 窗口零重投、观察租约 finally 释放（成功/失败/未知分支）、真实 Pool/Lease 集成契约（Lease.rpc 登记订阅、timeout 为传输层显式参数不进 wire、GatewayTransportError 经 pool.failed 关闭死传输并越 retry_at 重连、GatewayRefusal 保留共享连接）、查询失败只暂缓对应会话且退避从失败完成时起算（5s 超时晚于 3s 首档退避）、绑定代次切换使空闲缓存失效、Hermes 原生忙时 Codex/DSH 就绪任务获得投递及 codex/dsh 忙时跳过与空闲恢复。真机层（验收 7）：`GW_PROBE_DATA=<当前工作区 test-data> GW_PROBE_ROOT=<仓库>/.probe-worktrees PYTHONPATH= .venv\Scripts\python.exe -X utf8 -B scripts/verify_native_busy_live.py --backend http://127.0.0.1:<引擎分配回环端口> --evidence <主目录报告目录下的新绝对路径> --hermes-python <带 delegate_task 的 Hermes 安装 python> --hermes-source <该 Hermes 源码目录> --hermes-bin <该 Hermes bin\hermes.exe>`。真实异步子任务完成回调驱动 Hermes 自发续跑（真实网关+模型+隔离引擎）：受控 busy_wait 窗口内核对原生 running 无引擎记录、B 投递 A 保留原 ID、释放后 A 恢复投递原 ID，终局引擎 2 条 completed（spawn+恢复，续跑零记录），结束三方核验资源清理；busy_wait 经 scripts/native_busy_mcp_wrapper.py 并入 task_queue 服务器（不增改编辑器 MCP 列表）；B 投递为记录层。要点：run 目录短名（Windows 260 路径限制）、acp 工具集含 delegation、恢复投递注入 HERMES_BIN、恢复记录终态对账滞后需等待。

/thinking 本地执行快照：`.venv\Scripts\python.exe -X utf8 -B -m scripts.run_isolated_tests --report <项目主目录 reports/tests 下的新绝对目录> scripts.test_thinking_run_identity scripts.test_reasoning_window scripts.test_native_busy_scheduling`。隔离数据库覆盖 200 个 Hermes 历史绑定下的真实 HTTP 路由：网关连接调用为零、状态查询不发布 thinking.changed、保留引擎活动执行；模拟原生运行与排队两种载荷均保持本地快照。既有用例核验 PID、项目、话题、执行代次和推理结束窗口，调度预检查另行回归。前端继续运行 `node scripts/test_thinking_lifecycle.cjs` 与 `node scripts/test_thinking_cache.cjs`。原生观察专用测试及载荷脚本已随功能撤回，真机探针 verify_native_busy_live.py 保留调度验证的 7 项门禁。

页面复用：`.venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_service scripts.test_ui_presence scripts.test_service_restart scripts.test_desktop scripts.test_app_upgrade -q`。覆盖管理员权限、同源登记门禁、回环地址归并、远端隔离、连接关闭、占位释放/过期、浏览器失败重试及维护启动。运行 `python -X utf8 -B scripts/test_ui_presence_browser.py` 验证真实 Chrome、`tools/service.py start` 与临时桌面快捷方式的首次打开、快速重复、登录页、后台页、刷新、多页面和全部关闭后重新打开；隔离服务端口与数据目录，浏览器打开请求使用记录器，实际焦点切换受浏览器策略限制。

桌面图标：`.venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_desktop -q`。验证 ICO 七种尺寸、资源被发布清单收录，以及临时桌面中已有快捷方式从默认图标更新为安装目录内 ICO，保持启动参数、自定义数据目录及多实例共存。

成员识别与交接规则：复用 `.venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_prompt_entry_points scripts.test_project_templates scripts.test_template_role_rename scripts.test_product_prototype_template scripts.test_algorithm_template scripts.test_testing_template scripts.test_project_setup_history -q`。验证 work/chat 静态提示词组成、六类模板预览与落盘、角色替换及初始化历史恢复。人工核对成员识别条款仅包含信息不足时查询和交接前取得有效 profile 与角色信息两项要求；六类模板保留职责与交接标准。上述检查覆盖规则与生成链路，模型实际调用行为另行隔离验证。

启动、桌面入口与自动刷新：`.venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_service scripts.test_desktop scripts.test_install scripts.test_service_restart scripts.test_app_upgrade scripts.test_app_upgrade_integration -q`。覆盖 BAT 冷启动与再次优雅重启、桌面入口复用同一实例、健康后打开配置地址、失败/维护流程保持浏览器调用次数、实例身份与数据目录隔离、真实 Windows `.lnk` 创建/幂等/多实例及特殊字符路径。桌面验证全部使用临时目录与惰性启动替身。Chrome 回归使用 `python -X utf8 -B scripts/test_service_restart_browser.py --evidence <主目录报告目录>/restart-browser` 和 `python -X utf8 -B scripts/test_app_upgrade_browser.py --evidence <主目录报告目录>/upgrade-browser`；验证新实例门槛、刷新续查、成功自动刷新一次、失败保留页面及升级窗口 390px 深浅主题。设计见 [启动与刷新](../docs/design/2026-10-26-startup-ui.md)。

执行状态提示：`python -X utf8 -B scripts/test_execution_state_browser.py --evidence <主目录报告目录>/execution-state-browser`。真实 Chrome + 合成 HTTP，验证 manual/查询失败时只显示事实标签（「停止请求已发送，结束状态确认超时」「执行状态查询失败」）、停止入口保留、叫停失败提示「停止失败：原因」、确认超时一次性提示、取消中标签，以及桌面/390px 深浅主题无溢出；不新增查询入口。

成员候选识别：`.venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_discovery scripts.test_profile_create scripts.test_codex_driver_regressions scripts.test_member_identity -q`。使用隔离配置与 SQLite，覆盖浏览器配置误识别、空或无效配置、仅会话文件、独立认证 home、嵌套 home、根配置与外部命名 profile、删除后刷新过滤、读取失败隔离，以及历史 Bot 登记保留。两处选择列表的端到端验证复用 `scripts/test_profile_create_browser.py`。

DSH profile 创建：`.venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_dsh_profile_create scripts.test_profile_create -q`，隔离 HOME/SQLite 验证独立目录、模型和账号路由继承、个人指令、同名拒绝、幂等重试、默认设置、源文件保持、失败回滚、运行入口检查、HUD 说明核验和延迟入组。`python -X utf8 -B scripts/test_dsh_host_browser.py --evidence <主目录报告路径>` 使用真实 Chrome + 合成 HTTP，覆盖标识逐字输入、初始为空、来源/宿主切换保留、统一表单、失败修改重试、扫描为空/异常、创建载荷、既有成员绑定失效提示和桌面/390px 深浅主题。共用表单继续运行 `test_profile_create_browser.py`。Python 需安装项目依赖与 Playwright，使用已安装 Chrome。

创建模型与供应商：`.venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_profile_provider_pair scripts.test_profile_create scripts.test_dsh_profile_create scripts.test_hud_native_tools -q`，隔离验证来源预览权限、扫描边界与错误脱敏、Hermes 标量来源、可选字段、两项留空与单项覆盖、默认主 profile 继承、实际落盘、DSH 重复条目取末项及运行 overlay 的供应商。浏览器复用 `test_dsh_host_browser.py` 与 `test_profile_create_browser.py`，覆盖初始空白、切换来源保持空白、创建页省去来源预览请求、空 headless 留空提交、更多设置默认收起、Codex 隐藏、手填值保留、跨宿主草稿、Hermes 真实接口落盘，以及桌面/390px 深浅主题。

DSH 原生新 profile 配置验证：`python -X utf8 -B scripts/verify_dsh_profile_create_native.py --entry <已安装dsh入口绝对路径> --evidence <主目录报告路径>`。使用临时 HOME/SQLite 和合成来源，经真实创建 API 后调用原生 `--profile <新标识> --dump-config`，检查 headless、模型与供应商覆盖和人格正文；零模型调用，退出清理临时资源，原生组合配置留在报告目录。需 Python 3.11+、项目依赖和可执行 DSH 入口。

DSH 成员编辑：`python -X utf8 -B scripts/test_dsh_member_config_browser.py --evidence <报告目录>`。真实 Chrome + 合成 HTTP 验证三个页签、移除字段和控件、项目范围、保存失败、revision 冲突、插件状态及 390px 深浅主题。`verify_dsh_plugin_status.py --evidence <载荷路径>` 生成状态供浏览器 `--plugins-json` 复验。需项目依赖、Playwright 与 Chrome。共用成员编辑回归运行 `test_profile_soul_templates_browser.py --evidence <报告目录>`，覆盖 Hermes/Codex 项目模板与编辑；来源配置预览 POST 按只读请求记录。证据目录默认位于项目 `reports/tests/development/profile-soul-templates`，可通过参数替换。

DSH 成员字段移除与强制 Auto：`.venv/Scripts/python.exe -X utf8 -B -m unittest scripts.test_dsh_member_settings scripts.test_dsh_profile_config scripts.test_dsh_auto scripts.test_dsh_rework scripts.test_profile_config -q`。验证旧字段拒绝、原文件保留、修订范围、插件存在/缺失、旧开关无效及安装索引损坏。`python -X utf8 -B scripts/verify_dsh_auto_config.py --entry <DSH入口绝对路径> --evidence <主目录报告路径>` 在临时 HOME 调用原生 `--dump-config` 验证强制启用覆盖禁用项及适配插件组合。零模型请求，入口与证据目录必填，退出清理临时资源。

后台重启诊断：`.venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_service_restart scripts.test_service scripts.test_install -q`。隔离 Windows 程序目录、数据和端口，验证失败安装检查的 stdout/stderr 写入重启日志且旧实例保留，随后连续两次正常重启；配套覆盖安装就绪检查与依赖核验。手动更新依赖声明后，先运行 `tools/install.py repair` 并确认 `tools/install.py check` 通过，再手动重启生产实例。

Profile 模型凭证与执行异常：`.venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_profile_credentials scripts.test_profile_create scripts.test_execution_errors scripts.test_profile_config scripts.test_task_retry scripts.test_wake_pid_watch scripts.test_hermes_transport scripts.test_stop_scope -q`。覆盖静态 provider 扫描且源码未执行、默认/指定来源、自定义 key_env、多个 key 与地址、渠道排除、不兼容回滚；真实子进程 stderr、分类、脱敏、持久化去重、话题父消息、主动停止及重试。补充回归运行 `scripts.test_codex_driver_regressions scripts.test_wmic_free_wake scripts.test_engine_shutdown`，覆盖 Codex 过期凭证、实际唤醒链路及停机。浏览器运行 `scripts/test_profile_create_browser.py --evidence <主目录报告目录>/browser`，验证默认来源创建、无认证勾选框、桌面异常消息刷新恢复，以及创建对话框 390px 深浅主题。使用隔离目录、数据库和合成凭证；Hermes 安装版本升级后先检查静态适配器兼容性。

正式 Release 验收：从干净提交构建八项发布资产（含远程插件和单文件安装器），核对 Git 跟踪文件、包内外清单、VERSION 与摘要；运行 `.venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_public_installer scripts.test_release_upgrade scripts.test_legacy_release_upgrade scripts.test_windows_bat.BatBytesTests -q`。公开发布后运行 `.venv\Scripts\python.exe -X utf8 -B scripts/verify_public_install.py --shell powershell --port <隔离空闲端口> --evidence <主目录报告目录>/public-install`，验证匿名下载、真实依赖安装、重复安装、BAT 启停、HTTP 页面及默认升级检查。此验收关闭真实桌面快捷方式生成，浏览器调用由记录器接收。报告记录发布提交、tag、八项资产摘要、退出码与实例清理结果；最新发布说明见 [v1.0.4](../docs/releases/v1.0.4.md)。

维护模块与 Hermes 共存：设置 `HERMES_TEST_SOURCE` 为已安装 Hermes 源码根，运行 `.venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_maintenance_namespace scripts.test_app_updates scripts.test_app_upgrade scripts.test_slash_injection_review -q`。覆盖同一进程内两种导入顺序、真实 SessionDB 创建/恢复/新建、更新检查和重启模块共存，以及基础 Python CLI、发布清单和独立 bootstrap 资产。`test_app_upgrade_integration` 另从提交 `1ac85a2d4fccc751343c940c3312f660314bd67d` 构造旧 tools 包安装，验证旧 API/助手迁移至 engine.maintenance、就绪失败回滚及成功后重启；配套运行 `test_service_restart`、`test_engine_shutdown`、`test_legacy_release_upgrade`。安装/发布回归沿用 `test_install`、`test_bootstrap`、`test_mcp_lock`、`test_release_upgrade`、`test_upgrade`、`test_public_installer`、`test_windows_bat`、`test_service`、`test_identity_repair`。入口位于 `tools/`，实现由 `engine.maintenance` 导入。

Windows 进程查询：`.venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_process_query scripts.test_wmic_free_wake scripts.test_is_chat_process scripts.test_codex_driver_regressions scripts.test_slash_injection_review scripts.test_mcp_lock -q`。覆盖 WMIC 缺失、进程退出与 PID 复用、候选权限失败、Unicode/空格参数、精确 profile/session 匹配、Codex 执行上下文、日志限频及恢复。`test_wmic_free_wake` 使用确定性 Hermes 替身及真实 Windows 启动器、队列、SQLite、stdio MCP、HTTP API，验证 inbox 门禁、显式 @user 回复和已读确认；设置 `PROCESS_QUERY_EVIDENCE_DIR` 为主目录报告路径可保存链路证据。配套回归使用 `test_topic_skip`、`test_topic_restart_recovery`、`test_stop_scope`、`test_engine_shutdown`、`test_wake_pid_watch`、`test_hermes_transport`；真实通用 MCP 契约运行 `.venv\Scripts\python.exe -X utf8 -B scripts/test_mcp_e2e.py`。所有运行资源均隔离，真实模型调用和目标电脑验收单独记录。

`test_process_tree` 的真实 Windows 用例需要测试进程具备终止其子进程树的权限。执行器沙箱禁止 taskkill 时，按执行器审批流程取得所需权限后运行原测试。`test_topic_skip` 的启动用例使用独立 Hermes home、managed/data 目录及绝对项目路径。设置 `HERMES_TEST_SOURCE` 为已安装 Hermes 源码根可启用 `test_slash_injection_review` 的真实 SessionDB 用例，其数据库仍位于临时目录。

项目成员移出：`.venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_project_member_removal scripts.test_member_disabled scripts.test_access_contract scripts.test_queue_claim_race -q`。隔离 SQLite/HTTP 验证管理员权限、职责与运行阻塞、提交前再次校验、事务回滚、话题推进、收件箱及队列清理、跨项目隔离、历史与目录保留、重新加入授权重置。`python -X utf8 -B scripts/test_project_member_removal_browser.py --evidence <主目录报告目录>` 验证更多菜单、键盘、1280px/390px 深浅主题、取消、处理入口、冲突/失败重试、刷新和重新加入；profile 入口复用 `test_project_models_browser.py` 与 `test_codex_config_browser.py`。

项目详情角色删除提示：`python -X utf8 -B scripts/test_member_switch_browser.py --evidence <主目录报告目录>` 验证职责缺员与 AGENTS.md 协作流程调整提示、取消时保持角色且发送零次删除请求、确定后发送一次删除请求，并保存 390px 确认框截图；保留已有成员数限制、启停、改名和权限提示回归。

未入组候选过滤与成员卡片：复用 `test_profile_create_browser.py --evidence <主目录报告目录>`，验证选择列表隐藏当前项目成员、刷新后继续过滤并保留选择、批量加入部分成功后移除成功成员，以及创建 profile 和新项目向导选择。检查详情窗口与新建项目向导的圆角成员卡片、名字与宿主 / profile 的两行布局，覆盖 1280px / 390px 深浅主题并保存截图；同时验证向导移除角色的协作流程调整提示、取消保留及确认后移除。

网关探针（req#132 #250）：设置 `GW_PROBE_DATA` 后运行 `python -B scripts/gw_probe.py`。源码 worktree 位于 `.probe-worktrees/hermes-v0225`（v0.22.5 `bf0203a7`），持久数据位于显式分配的 `<test-data>/task-250/gw-probe-home` 和 `hermes-pm-store`。通过官方 `ensure_gateway_runtime` 启动随机回环端口，走 `/api/ws`、`hermes-gateway-v1`、control socket ticket（purpose=interactive），验证 authority、create（source=tool）、detach/resume、submit/receipt 及真实结果。生产配置、数据和进程保持原样。

启动门禁要求环境白名单、显式顶层空 MCP 映射（YAML 安全解析，重复键/缺失/null/列表/非空映射拒绝）、残留网关归属校验。解释器来自 `HERMES_HOME/installs/<install_id>/facts.json` 的 `packages.venv.environment`；多 install 用 `GW_PROBE_INSTALL` 显式选择。双自检核对 CLI Install directory、源码提交和 ruamel 版本；PM 自身 runtime 与旧 launcher 均不作为依赖入口。create/resume 必须显式返回空 `info.mcp_servers` 列表。心跳计数必须可信且增量为零；空 home 的缺失日志记 `no-mcp-log`，不可读或不一致按未知处理。`--preflight-only` 执行启动前检查（可能停止已确认归属的残留实例），不启动新网关。

停前归属校验覆盖 preflight 与 finally：核对 `gateway.pid` 的 pid/home/argv/start_time、Win32 CommandLine/CreationDate 和日志窗口。日志选择与 start_time 最接近的 Auto-started，窗口从该行至下一次 Auto-started；同时排除时间早于窗口起点的 inbound/stop。旧实例事件即使位于启动前 60 秒内也排除。Auto-started 与 start_time 的绝对偏差超过 5 秒判 foreign；无法解析的日志只作诊断计数；缺日志、缺启动记录、非法 start_time 或证据不足判 unknown。owned 允许 stop；foreign/unknown 保留实例并拒绝 stop；absent 与已退出且状态明确 stopped 的 stale 允许幂等 stop。字段缺失按 unknown。正常完成和可捕获异常清理本次实例，并记录 stop-after 的 PID 存活、端口监听、pid 文件情况；已死进程的残留 pid 文件记 `pid_file_stale=true`。清理状态为 clean/failed/unknown，unknown 保留原退出码并明确记录。

退出码：0=门禁通过且 completed；2=authority 失败；3=查询超时；4=终态非 completed；5=MCP 隔离失败或未知；6=preflight 拒绝；7=resume 会话不匹配；8=心跳门禁失败；9=明确清理残留；10=实例归属不一致。证据默认保存于 `reports/research/hermes-gateway/`（`GW_EVIDENCE_DIR` 可覆盖），包含 commit、分支、源码摘要、工作区状态、实际解释器/home/runtime 和释放结果。真实集成验证使用真实网关回执；复跑从干净提交执行。清理测试目录前先释放进程，源码 worktree 使用 `git worktree remove`。

门禁回归：`python -B -m unittest scripts.test_gw_probe_gates`（103 项）。覆盖 MCP/config/心跳严格判定、退出及清理三态、安装记录与双自检、三方归属五态、refused 不调用停止子进程、日志窗口与取证接线。日志回归包含近邻旧实例 inbound/stop、无 inbound、启动偏差 ±5 秒边界、缺启动记录、非法时间、不可解析诊断和下一实例窗口上界。单元测试验证判定逻辑，真实网关闭环证据独立记录。设计依据见 [Hermes 网关迁移](../docs/design/2026-10-27-hermes-gateway-migration.md) 与 [v0.22.5 调用表](../docs/design/2026-10-27-hermes-gateway-v0225-call-table.md)。

Web 升级：`.venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_app_upgrade scripts.test_app_upgrade_integration scripts.test_app_updates scripts.test_service_restart scripts.test_release_upgrade scripts.test_upgrade -q`。覆盖管理员鉴权、固定版本、重复提交与重启互斥、虚拟环境外升级进程，以及隔离 Windows 实例的真实 API→下载校验→备份→升级→启动；就绪失败及新服务启动失败时恢复旧程序与数据并启动。安装依赖使用受控夹具，其余安装目录、SQLite、端口和进程独立于生产。`python -X utf8 -B scripts/test_app_upgrade_browser.py --evidence <主目录报告目录>` 覆盖关于手动检查、两个升级确认入口、取消、提交响应丢失、刷新续查、失败/成功与 390px 深浅主题；配套 `test_app_settings_browser.py` 回归检查周期和设置菜单。

旧版原入口升级兼容：`.venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_legacy_release_upgrade scripts.test_release_upgrade scripts.test_upgrade -q`。从 Git 提交 `098867cdef323f41b2d5f030900aff92aa6b9b52` 读取 v0.1.1 的真实升级器与依赖，在独立 Python 进程中升级新构建源码包；覆盖旧路径安装/就绪子进程、回滚鉴权环境加载、依赖/迁移/就绪失败恢复、清单与用户数据保留。需本地保留该发布提交；下载使用 file URL，停机与数据库迁移边界隔离，安装夹具记录参数与退出码。

维护工具迁移与版本识别：`.venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_app_updates scripts.test_install scripts.test_bootstrap scripts.test_service scripts.test_service_restart scripts.test_release_upgrade scripts.test_upgrade scripts.test_public_installer scripts.test_windows_bat scripts.test_mcp_lock scripts.test_identity_repair -q`。覆盖真实临时 Git 的 tag/提交距离/dirty/worktree、Release VERSION、源码父目录隔离、旧 scripts 布局到 tools 的升级及失败回滚、文件清单、启动入口和安装环境。运行工具位于 `tools/`，测试与测试支持保留在本目录。

手工拆解凭据与鉴权测试隔离：`.venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_task_api scripts.test_access_contract scripts.test_codex_driver_regressions scripts.test_hermes_transport scripts.test_requirement_lifecycle scripts.test_task_brief -q`。同进程串联验证健康接口鉴权与后续 Bot 启动，覆盖缺省/null/空凭据生成、非法类型拒绝、跨成员修订、已有空锁恢复、发布及完成提交。真实手工 stdio MCP 链路运行 `.venv\Scripts\python.exe -X utf8 -B scripts/test_mcp_e2e.py`；自动执行和手工成员分别使用隔离凭据。

自定义数据目录升级：`.venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_release_upgrade scripts.test_config scripts.test_upgrade -q`。使用隔离发布包、真实环境变量和临时数据库，覆盖程序目录内外的自定义数据目录、成功升级、失败回滚、数据库/附件/配置保留，以及依赖子进程继承目录。网络、生产停机与真实依赖安装使用模拟边界。

Codex 新建执行配置与入组双提醒：`.venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_profile_create scripts.test_codex_sandbox_notice scripts.test_discovery scripts.test_codex_project_access -q`。覆盖默认/来源创建统一 `on-request + auto_review + workspace-write`、Windows 实现选择、命名配置覆盖、来源只读、重试、两条路径目录授权，以及已有 Bot 只提醒并保留审批/沙箱设置。`python -X utf8 -B scripts/test_profile_create_browser.py --evidence <报告目录>` 检查双提醒、单独智能审批提醒、切换与刷新、可直接加入、创建规则文案和窄屏布局。Windows 原生探针：`.venv\Scripts\python.exe -X utf8 -B scripts/verify_codex_profile_sandbox.py --evidence <全新报告子目录>`，使用已安装 Codex CLI、Git 和 PowerShell，在隔离 home/仓库内验证生成配置下的沙箱命令启动、文件读取和 Git 状态；无需认证和模型调用，命令原始输出保存在 `commands.json`。嵌套受限宿主可能返回 `no home dir`，此时需在允许启动子沙箱的宿主运行；探针保持现有 Bot 配置原样。

Codex 入组沙箱提示与对话框校验：`.venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_codex_sandbox_notice scripts.test_discovery scripts.test_codex_project_access -q`，使用临时配置与 SQLite 验证独立 home、命名继承、缺省/异常/完全访问、读取不写配置及提示后正常加入。`python -X utf8 -B scripts/test_profile_create_browser.py --evidence <报告目录>` 使用已安装 Playwright 的 Python 和 Chrome，覆盖中文/保留 Profile 标识的红色错误、修正清除、必填与端口校验、服务端错误、沙箱提醒后直接加入、切换候选、刷新、390px 深浅主题。`python -X utf8 -B scripts/test_alert_dialog.py` 回归通用弹窗队列与焦点。受限环境将 TEMP/TMP 指向已授权的隔离临时目录。

测试项目模板及三类角色参考：`.venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_testing_template scripts.test_algorithm_template scripts.test_product_prototype_template scripts.test_project_templates scripts.test_project_import_supplement scripts.test_project_setup_history scripts.test_project_setup scripts.test_template_role_rename scripts.test_release_upgrade.ReleaseUpgradeTests.test_source_archive_keeps_public_docs_and_template_resources_only -q`。使用仓库外临时 Git/SQLite/宿主，覆盖三角色授权、用例评审返修、产品失败保留与报告验收、PRD/原型/用例/脚本索引、15 个骨架文件、角色改名、两种目录模式、导入保留与 doc 复用、历史恢复、源码包及最新参考。浏览器使用 `python -X utf8 -B scripts/test_project_templates_browser.py --evidence <报告目录>/browser.json --screenshot <报告目录>/wizard.png`，覆盖六类模板、三类新模板完整创建刷新、角色参考复制下载和 390px 窄屏。受限环境设置仓库外已授权 TEMP/TMP，结果与截图保存到项目主目录 reports/tests。

算法研发模板：`.venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_algorithm_template scripts.test_project_templates scripts.test_project_import_supplement scripts.test_project_setup_history scripts.test_project_setup scripts.test_template_role_rename scripts.test_release_upgrade.ReleaseUpgradeTests.test_source_archive_keeps_public_docs_and_template_resources_only -q`。使用隔离 SQLite、Git、宿主与项目目录，覆盖四角色授权、返修复审、角色改名、shared/worktree、11 个骨架文件、用户管理工程布局、方案内实验计划、报告 Git 排除、导入保护和旧 doc 目录复用、历史模板恢复及源码包资源。`python -X utf8 -B scripts/test_project_templates_browser.py --evidence <报告目录>/browser.json --screenshot <报告目录>/wizard.png` 使用已安装 Playwright 的 Python 与 Chrome，覆盖五类模板参考、算法四角色创建、刷新、复制下载和 390px 窄屏。受限环境将 TEMP/TMP 指向仓库外已授权的隔离临时目录。

公开安装入口：`.venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_public_installer scripts.test_bootstrap scripts.test_release_upgrade scripts.test_windows_bat -q`。覆盖真实 PowerShell 5.1 执行、Python 探测、固定版本与摘要、失败退出及环境恢复、发布资产和默认升级源；下载使用隔离夹具。公开发布后还须从 README 命令经匿名 HTTPS 下载，在空白目录完成真实依赖安装、BAT 启停、HTTP 页面和默认升级检查，并把证据保存在主目录 `reports/tests/`。

公开端到端：`python -X utf8 -B scripts/verify_public_install.py --shell powershell --port <隔离端口> --evidence <新的报告目录>`，CMD 入口使用 `--shell cmd`。从 README 读取用户命令，真实匿名下载正式 Release、创建 venv、安装依赖、同版本重装、空 Python PATH 下 BAT 启停、HTTP 及默认升级查询；脚本隔离实例、数据和运行时目录并在结束时清理测试服务。运行目录必须为空，避开生产端口 8180。

Codex 进程探针 `spike_codex_mcp_residual.py`、`spike_codex_wait_semantics.py` 从 `CODEX_BIN` 或 `PATH` 定位可执行文件。`--help` 可检查参数入口；`--live` 会调用真实模型。目录选择器浏览器回归使用通用 `developer` 用户目录夹具。

访问控制回归：`.venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_access_contract scripts.test_requirement_lifecycle -q`。覆盖所有业务路由匿名拒绝、成员凭据绑定、管理员边界、项目/话题/收件箱/心跳范围、Unicode 密码、登录限流、SSE cookie 和终态任务门禁。均使用隔离 SQLite。

浏览器认证回归：`python -X utf8 -B scripts/test_access_browser.py`。使用已安装 Playwright 与 Chrome 的 Python，启动独立 API 验证中文密码登录、真实 SSE、刷新后重连、cookie 范围与退出；不启动生产队列。受限环境可将 `TEMP/TMP` 指向已授权临时目录。

发布卫生回归：`.venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_release_upgrade.ReleaseUpgradeTests.test_source_archive_keeps_public_docs_and_template_resources_only -q`，覆盖备份、临时、补丁残留及内部资料的归档排除，以及软件和产品原型模板资源的保留。

本索引记录可复用用例、运行条件和命令。执行结果、日志、截图与现场证据写入**项目主目录** `reports/tests/`，技术调研放在 `reports/research/`；worktree 使用引擎注入的“项目主目录”拼接对应路径。需求、设计与工程文档随当前工作区提交，审查和验收结论写入任务节点。技术契约见 [文档索引](../docs/INDEX.md) 和 [存放约定](../docs/guides/DOCUMENT-STORAGE.md)。

## 运行约定

- 按改动范围选择相关用例，先核对脚本的依赖、临时目录、端口、进程和宿主访问范围。使用临时 SQLite、测试 profile 和隔离服务，生产实例保持独立。
- Python 通常使用项目 `.venv` 的 Python 3.11+。浏览器脚本另外需要 Playwright 与其可用浏览器；MCP 脚本需要项目 MCP 依赖。平台或可选宿主依赖缺失时记录具体跳过原因。
- Git 初始化/worktree 测试将 `TEMP`、`TMP` 指向仓库外的独立临时目录，避免被当前仓库的父目录检测干扰。进程树测试只允许终止其自身创建的进程。
- `verify_*` 和 `spike_*` 先阅读脚本参数与 `--help`；真实模型、认证复用、交互桌面或运行实例探针需明确授权后执行。单元测试和隔离浏览器通过分别记录。
- 脚本的 `--evidence`、`--screenshot`、`--screenshot-dir` 等输出参数使用主目录测试报告绝对路径。短期缓存可用分配的测试数据目录，留档时归入测试报告。

```powershell
# 替换模块名运行相关 Python 回归
.venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_project_rules scripts.test_project_templates -q
# Node VM 回归
node scripts/test_member_loading.cjs
# 浏览器脚本使用已安装 Playwright 的解释器
python -X utf8 -B scripts/test_project_templates_browser.py
```

## Python 单元与隔离集成

资源配置布局与角色权限提示：`python scripts/test_project_settings_browser.py --permissions-only` 覆盖新增授权、取消未保存的新增授权、撤销已保存授权、保存冲突及 390px；`python scripts/test_project_setup_browser.py --permissions-only` 覆盖向导新增/减少权限、生效提示及角色删除/取消；省略参数继续完整设置和向导流程。`python scripts/test_member_switch_browser.py --evidence <报告目录>` 覆盖角色恢复勾选、删除确认和 390px 深浅主题。资源弹窗补查标签间距 7px、状态提示上方 12px、操作区上方 18px、按钮间距 8px，以及长路径、保存反馈、关闭重开与刷新。

场景模板执行请求入口：复用 `.venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_project_templates scripts.test_template_role_rename scripts.test_product_prototype_template scripts.test_algorithm_template scripts.test_testing_template scripts.test_project_import_supplement scripts.test_project_setup_history -q`。覆盖六类模板生成、角色变量替换、预览与落盘一致、shared/worktree、角色授权和历史快照；人工核对执行请求、已有任务续做、接收成员转交、话题规划及 work 执行条款与各模板原流程一致。以上验证范围为模板与接口，模型实际遵循另行通过隔离行为场景验证。

调研、写作和产品原型 worktree 说明：`.venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_project_templates scripts.test_template_role_rename scripts.test_product_prototype_template -q`。使用仓库外临时目录及隔离 Git/SQLite，覆盖三类项目的阶段分支、实际角色名称、审查与合并交接、预览到落盘及初始化快照，并回归软件模板和共享目录模式。

软件 UI 规范：`.venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_project_templates scripts.test_template_role_rename scripts.test_project_import_supplement scripts.test_project_setup scripts.test_project_rules -q`。使用隔离数据库、项目目录与宿主配置，覆盖 `docs/ui-spec/UI-SPEC.md` 生成、角色替换、Git 初始化及 worktree 文件同步、导入补齐和已有规范保留、旧 `doc/` 复用，以及 work/chat 项目路径注入。

唤醒提示词与项目规则：`.venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_project_rules scripts.test_prompt_entry_points scripts.test_workspace_resources scripts.test_codex_project_access -q`。验证共享目录和 worktree 的规则加载、主目录与当前目录及资源注入、项目隔离、静态规则组合，以及独立工作区的共享报告目录授权；目录分类和报告位置由项目规则维护。

提示词与角色参考文案：复用 `.venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_prompt_entry_points scripts.test_flow scripts.test_project_templates scripts.test_template_role_rename scripts.test_product_prototype_template scripts.test_algorithm_template scripts.test_testing_template scripts.test_template_management_support -q`，验证提示词组合、任务流转及六类模板生成；运行 `.venv\Scripts\python.exe -X utf8 -B scripts/test_mcp_handshake.py` 核验实际注册的工具说明与参数。人工检查直接提示、角色参考和启动阅读指令中的冗余规则来源声明，核对具体职责与参数要求；Bot 唤醒后的实际阅读行为单独验收。

真实规则加载：`.venv\Scripts\python.exe -X utf8 -B scripts/verify_prompt_rules_live.py --live --hermes-home <已授权的Hermes主目录> --evidence <主目录报告目录>/prompt-live.json`。复用明确选定的 Ollama Cloud 凭证与模型，使用临时数据库、项目、宿主 home 和随机 API 端口；保留文件读取工具，在同一话题连续唤醒三次，每次最长 240 秒。证据记录原始调用、规则令牌、角色与业务结果、已读状态及原配置指纹。输出路径须为新的绝对路径；模型或工具执行失败保留诊断，已有生产会话保持原状。

Codex 文件认证：`test_codex_auth.py` 使用临时 home 和合成 JWT 验证有效期、按需复制、401 补查、主账户缺失/过期、不同账户、原子写失败、并发检查与原生更新保留；`test_codex_driver_regressions.py` 验证启动前同步及每次执行只补查一次；`test_profile_create.py` 验证默认继承主账户与旧客户端兼容。命令：`.venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_codex_auth scripts.test_profile_create scripts.test_codex_driver_regressions -q`。浏览器回归：`python -X utf8 -B scripts/test_profile_create_browser.py`，使用已安装 Playwright 的 Python 和 Chrome，覆盖 Codex 认证选项移除及 Hermes 原行为。

安装目录回归：`test_config.py` 与 `test_install.py` 验证全新安装默认在程序根目录创建并读取 `.env`、数据路径一致、重复安装保留配置，以及显式数据目录和命令行的优先级。使用临时目录和模拟启动，运行命令：`.venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_config scripts.test_install -q`。

MCP API 与运行时配置：`test_task_api.py` 验证成员/项目/执行校验、参数白名单、管理员边界和数据库无关的客户端；`test_mcp_runtime.py` 验证临时覆盖隔离、配置优先级、清理及 Codex 参数。运行 `.venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_task_api scripts.test_mcp_runtime scripts.test_hermes_transport -q`。设置 `HERMES_TEST_SOURCE` 为 Hermes 源码目录、`HERMES_TEST_PYTHON` 为其解释器绝对路径可运行原生配置加载用例；只读取宿主代码，配置使用临时目录，无模型调用。`test_mcp_e2e.py` 使用真实 MCP 与隔离 HTTP 服务验证任务完整流程及运行中数据库位置变更。

执行凭据与事务边界：`test_task_api.py` 覆盖绑定凭据省略上下文、CHAT/WORK 边界、执行过期、请求校验与写入间撤权、拆解凭据跨成员复用及话题修订入口；`test_access_contract.py` 和 `test_mcp_runtime.py` 验证签名凭据注入。`test_mcp_e2e.py` 同时验证自动执行凭据与手工成员凭据，运行 `.venv\Scripts\python.exe -X utf8 -B scripts/test_mcp_e2e.py`。

附件权限与本地图片话题：`.venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_image_attachments scripts.test_thread_creation -q`，覆盖撤销成员资格、项目归档/移除、免密码图片话题、附件绑定及幂等重试。`python -X utf8 -B scripts/test_image_browser.py` 使用隔离 API 和真实 Chrome 验证图片话题创建、刷新持久化、发送、预览与跨项目草稿隔离。

维护请求鉴权：`.venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_upgrade.SafeStopTest -q`，覆盖 `.env` 密码与进程环境优先级、带鉴权健康检查/停机、实例路径匹配、端口拒绝连接及退出失败。网络与退出动作使用隔离夹具。

以下名称均位于 `scripts/`，可用 `scripts.<不含 .py 的文件名>` 传给 unittest；独立脚本的额外参数以源码为准。

软件模板规则调整复用 `scripts.test_project_templates` 与 `scripts.test_template_role_rename`，覆盖 shared/worktree 预览与落盘一致、角色替换和模板快照；命令为 `.venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_project_templates scripts.test_template_role_rename -q`。新建项目 Git 基线与成员工作区使用隔离用例 `scripts.test_project_setup` 验证，覆盖 docs 需求设计入库、reports 两类报告排除及主目录授权。协作回归使用 `test_flow.py`、`test_requirement_gate.py`、`test_review_control_regressions.py`、`test_prompt_entry_points.py`。

产品原型模板：`.venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_product_prototype_template scripts.test_project_templates scripts.test_template_role_rename scripts.test_project_import_supplement scripts.test_project_setup_history scripts.test_project_setup -q`。使用仓库外临时 SQLite/Git/宿主目录，覆盖四角色授权、UX 返修复审与负责人关闭、两种目录模式、角色改名、docs/materials/ui-spec/outputs 分类及版本化、references 目录生成、模板资源与清单一致且无遗留空目录、默认 UI 规范及跨目录引用、doc 复用与既有设计资料保护、创建导入和历史模板恢复。`python -X utf8 -B scripts/test_project_templates_browser.py --evidence <测试报告绝对路径> --screenshot <测试截图绝对路径>` 使用 Playwright 与 Chrome，覆盖五类模板参考、产品原型和算法研发四角色创建及分类目录生成、刷新后参考、复制下载和窄屏。

| 范围 | 用例 |
| --- | --- |
| 配置、认证、安装 | `test_config.py`、`test_config_cli.py`、`test_config_cross_process.py`、`test_auth_status.py`、`test_install.py`、`test_bootstrap.py`、`test_mcp_lock.py` |
| 发布、升级与服务 | `test_release_upgrade.py`、`test_upgrade.py`、`test_service.py`、`test_service_restart.py`、`test_windows_bat.py`、`test_engine_shutdown.py`、`test_process_tree.py` |
| 项目创建、导入和模板 | `test_project_readiness.py`、`test_project_import.py`、`test_project_import_supplement.py`、`test_project_initialization.py`、`test_project_setup.py`、`test_project_setup_history.py`、`test_project_templates.py`、`test_project_templates_live_dispatch.py`、`test_import_agents_edit.py`、`test_template_role_rename.py` |
| 项目身份与生命周期 | `test_project_lifecycle.py`、`test_project_removal.py`、`test_project_members_migration.py`、`test_work_project_identity.py`、`test_project_owner.py`、`test_pm_bot_id_migration.py`、`test_sb_bot_id_migration.py`、`test_builtin_user_migration.py` |
| 角色与授权 | `test_project_permissions.py`、`test_project_roles.py`、`test_permission_roles.py`、`test_role_entity.py`、`test_expected_role_gate.py` |
| 工作区、资源和规则 | `test_project_workspaces.py`、`test_workspace_resources.py`、`test_project_rules.py`、`test_agents_md.py`、`test_directory_list.py`、`test_directory_picker.py` |
| 成员与配置 | `test_discovery.py`、`test_member_identity.py`、`test_identity_repair.py`、`test_member_disabled.py`、`test_profile_create.py`、`test_profile_config.py`、`test_codex_profile_config.py`、`test_codex_project_access.py`、`test_project_models.py` |
| 需求、拆解与门禁 | `test_requirement_fields.py`、`test_requirement_gate.py`、`test_requirement_gate_reason.py`、`test_req_archive.py`、`test_decompose_chat.py`、`test_decompose_finalize.py`、`test_decompose_stale_after_done.py`、`test_decompose_state_machine.py` |
| 任务、交接与并发 | `test_flow.py`、`test_task_brief.py`、`test_task_history.py`、`test_task_retry.py`、`test_admin_task_ops.py`、`test_group_task_update_credential.py`、`test_review_control_regressions.py`、`test_review_regressions.py` |
| 消息投递与读取 | `test_group_send_thread_id.py`、`test_empty_sender.py`、`test_read_inbox_batch.py`、`test_inbox_seen_gate.py`、`test_need_reply_nullable.py`、`test_recipient_need_reply.py`、`test_reply_project.py`、`test_retract.py`、`test_retract_visibility.py`、`test_mention_scope.py`、`test_self_mention.py`、`test_speak_read_granularity.py` |
| 消息注入、执行与分页 | `test_message_injection.py`、`test_message_degrade_pagination.py`、`test_message_execution.py`、`test_message_pagination.py`、`test_message_stale_failure.py`、`test_signal_prefix.py`、`test_prompt_entry_points.py`、`test_hermes_transport.py` |
| 话题与轮次 | `test_thread_creation.py`、`test_chat_isolation.py`、`test_topic_boundary_regressions.py`、`test_topic_restart_recovery.py`、`test_topic_skip.py`、`test_topic_unread.py`、`test_member_add_turn.py`、`test_skip_turn.py`、`test_turn_timeout_active.py`、`test_p2p_stale.py` |
| 扫描、队列与进程 | `test_scan_order.py`、`test_scan_requirements.py`、`test_requirement_recovery.py`、`test_queue_claim_race.py`、`test_abnormal_exit.py`、`test_pids_alive.py`、`test_wake_pid_watch.py`、`test_wake_index_migration.py`、`test_is_chat_process.py`、`test_runtime_fork.py` |
| 会话、命令与宿主 | `test_session_binding.py`、`test_session_switch.py`、`test_binding_column_order.py`、`test_member_session_reset.py`、`test_codex_session_mapping.py`、`test_codex_driver_regressions.py`、`test_commands_dispatch.py`、`test_stop_scope.py`、`test_steer_ledger.py`、`test_slash_injection_review.py` |
| 可选 Hermes 集成 | `test_hermes_embed_entry.py`、`test_hermes_session_restore.py`、`test_hermes_steer_delivery.py`；先核对脚本中的宿主依赖和运行边界 |
| 思考、图片与浏览器资源 | `test_active_entries_session.py`、`test_reasoning_window.py`、`test_thinking_run_identity.py`、`test_image_attachments.py`、`test_background_storage.py`、`test_browser_resources.py`、`test_browser_harness_integration.py` |
| 前端静态契约 | `test_gate_reason_frontend.py` |

## Node VM 回归

使用 `node scripts/<文件名>` 运行，测试数据由脚本构造。

| 范围 | 用例 |
| --- | --- |
| 项目与成员 | `test_project_views.cjs`、`test_member_loading.cjs`、`test_member_labels.cjs`、`test_member_mentions.cjs` |
| 需求与任务 | `test_empty_requirements.cjs`、`test_requirement_details.cjs`、`test_task_history.cjs` |
| 消息与话题 | `test_composer_limit.cjs`、`test_reply_editor.cjs`、`test_message_pagination.cjs`、`test_mentions.cjs`、`test_mention_persistence.cjs`、`test_topic_page_grouping.cjs`、`test_topic_unread.cjs`、`test_hidden_topics.cjs`、`test_system_notification.cjs` |
| 思考与命令 | `test_direct_thinking_order.cjs`、`test_thinking_lifecycle.cjs`、`test_thinking_cache.cjs`、`test_wake_liveness.cjs`、`test_command_controls.cjs`、`test_command_feedback.cjs` |

## 浏览器回归

思考气泡折叠与聊天阅读位置：`node scripts/test_thinking_lifecycle.cjs` 覆盖新增分段、旧缓存以及同一话题轮次合并后的展开状态。`python -X utf8 -B scripts/test_delegation_bubble_browser.py --evidence <报告绝对目录>` 使用 Playwright 和 Chrome，在隔离的群聊及话题消息列验证点击和键盘切换、刷新恢复、长内容保持收起、距底部 32px 时消息位置保持以及贴底跟随。

引擎日志：`.venv\Scripts\python.exe -X utf8 -B -m scripts.run_isolated_tests --report <项目主目录 reports/tests 下的绝对目录> scripts.test_engine_logs scripts.test_app_updates`，验证日志缺失/空内容、中文、末尾字节和行数限制、轮转、无缓存、管理员/成员/匿名权限和读取错误。`python -X utf8 -B scripts/test_app_settings_browser.py --evidence <报告绝对目录>` 使用 Playwright 与 Chrome，所有接口由合成路由隔离，覆盖日志自动刷新/暂停/手动重试、滚动位置、纯文本、空内容、关闭与退出停止刷新、桌面和 390px 深浅主题，并回归原有设置功能。

使用 `python -X utf8 -B scripts/<文件名>`。脚本通过合成 HTTP 或隔离服务验证真实 DOM、交互和刷新，先确认解释器的 Playwright/浏览器依赖。

| 范围 | 用例 |
| --- | --- |
| 项目与模板 | `test_project_entry_browser.py`、`test_project_import_browser.py`、`test_project_setup_browser.py`、`test_project_templates_browser.py`、`test_project_settings_browser.py`、`test_project_history_browser.py`、`test_project_removal_browser.py`、`test_project_menu_loading_browser.py`、`test_workspace_save_browser.py` |
| 成员、角色与配置 | `test_profile_create_browser.py`、`test_dsh_host_browser.py`、`test_dsh_member_config_browser.py`、`test_profile_soul_templates_browser.py`、`test_codex_config_browser.py`、`test_project_models_browser.py`、`test_member_name_browser.py`、`test_member_role_dropdown_browser.py`、`test_member_mentions_browser.py` |
| 消息与需求 | `test_message_navigation_browser.py`、`test_requirement_details_browser.py`、`test_thread_creation_browser.py`、`test_image_browser.py` |
| 外观和控件 | `test_alert_dialog.py`、`test_appearance_browser.py`、`test_background_storage_browser.py`、`test_directory_picker_browser.py`、`test_fixed_controls_browser.py`、`test_thinking_cache_browser.py`、`test_thinking_compaction_browser.py`、`test_execution_state_browser.py`、`test_service_restart_browser.py` |

## MCP 协议与专项探针

MCP 独立入口：`test_mcp_handshake.py`、`test_mcp_e2e.py`、`test_mcp_message_execution.py`。先核对其临时数据库和执行模式，使用已安装 MCP SDK 的解释器直接运行。

| 类型 | 脚本与运行条件 |
| --- | --- |
| 合成页面与任务专项 | `verify_message_selection.py`、`verify_hide_chain.py`、`verify_task_history.py`、`verify_zindex.py`；阅读夹具和参数后运行 |
| 安装与发布专项 | `verify_release_install.py`、`verify_release_browser.py`；使用隔离程序/数据目录、独立服务及端口，覆盖安装升级和恢复 |
| 项目迁移 | `verify_project_readiness_migration.py`；指定源数据库只读检查和临时副本，证据输出到测试报告 |
| 本地原生运行时 | `verify_project_model_resume.py`；临时 home 与本地模拟服务；`verify_directory_picker_native.py`、`verify_directory_picker_live.py` 需要交互桌面，后者优先使用 `--isolated` |
| 真实模型，显式启用 | `verify_codex_driver_live.py`、`verify_project_templates_live.py`、`spike_codex_developer_instructions.py`、`spike_codex_subprocess.py`、`spike_codex_wait_semantics.py`、`spike_codex_mcp_residual.py`；阅读参数，明确授权后用 `--live`，记录认证复用与额度消耗范围 |

模板真机探针额外要求绝对 `--evidence` 输出路径，以及对应场景的 `--codex-home` / `--hermes-home` 认证来源；可用 `--hermes-bin` 指定原生入口。先明确来源认证复用与模型出站范围，再执行 `--live`。示例中的目录由操作者填写项目主目录及获准的宿主 home。

测试支持模块：`project_test_support.py`、`background_test_support.py`、`unified_test_support.py`。它们供测试导入，维护时同步检查相关调用方。

`test_background_storage_browser.py` 同时检查设置菜单收起后，背景弹窗在加载、上传和恢复默认完成时保持位于右侧设置按钮下方。设置菜单图标调整后，复用 `test_app_settings_browser.py` 与 `test_service_restart_browser.py`，检查桌面和 390px 深浅主题截图：每项图标 16px、文字间距 10px，主题图标跟随切换，重启中及失败恢复后图标保留，键盘与禁用状态可辨识。

## 维护

独立 profile 与共用列表：`.venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_profile_create scripts.test_discovery -q` 验证独立创建和重试、显式入组后的目录授权、旧 project 调用兼容、非法项目与鉴权。`python -X utf8 -B scripts/test_profile_create_browser.py --evidence <主目录报告路径>` 使用临时宿主、SQLite/Git 与真实 API，覆盖两处列表、选择保留、创建失败和丢响应重试、部分入组失败、取消保留、SOUL、最终确认及刷新；配套运行 `test_profile_soul_templates_browser.py` 与 `test_member_name_browser.py`。

应用设置与消息确认：`.venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_app_updates scripts.test_message_execution scripts.test_inbox_seen_gate scripts.test_message_degrade_pagination scripts.test_read_inbox_batch scripts.test_group_send_thread_id -q`。覆盖正式版索引/未知版本/失败重试/管理员鉴权，以及 MCP→HTTP 读取重入、空分页 pending、发送失败、发送成功仍 pending、确认失败与成功清除。

撤回可见性（req#189 #351）：`.venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_retract_visibility scripts.test_topic_dispatch scripts.test_retract scripts.test_message_degrade_pagination scripts.test_relay_message_wake -q`。覆盖先发后撤再读：group_get_thread（GET /thread）与 group_read_inbox（GET /inbox，work/chat 两路径）均不返回已撤回原文；未读计数同步扣除、分页 has_more 不再空转；撤回同事务把 pending 收件箱行置 seen；唤醒注入快照（_snapshot_pending）不含已撤回消息；存量已撤回记录即使残留 pending 行也不可读；未撤回消息读取回归与 append-only 红线（只写 retract_by/retract_at）。话题派发空投递：@ 边与普通发言位（turn_parent 空）两条路径，建位/续用/撤回释放/出队闸门共用 `_root_turn_viable` 按轮次来源判定（threads.round_origin：'progress' 正常推进/'user' 用户开启/空串存量；首轮看开场消息+本轮用户消息）——单条点名/普通消息选人前或排队后撤回、历史残留经扫描、bot 开场撤回均零投递且发言位释放；正常第 2 轮推进、混合有效点名、撤回后新消息照常接棒不误伤；撤回候选限消息所属话题且普通发言位释放须同轮（撤回旧轮开场不清新轮发言位）；收口恢复只认可见用户消息待办（撤回重排不重开话题）；候选下一轮推进不套用旧轮来源（恢复后实质回复照常进入下一轮）。

`python -X utf8 -B scripts/test_app_settings_browser.py --evidence <主目录报告路径>` 验证打开/刷新、12 小时计时、休眠后补查、并发去重、安静重试、未知版本、菜单/主题/背景与 390px 深浅主题。`test_member_switch_browser.py --evidence <主目录报告路径>` 验证启停等待/缓存/失败恢复/键盘和角色删除、改名、权限提示。`test_project_setup_browser.py --role-notices-only` 验证向导角色提示、规则审阅、隔离 Git/SQLite 提交和刷新恢复；省略参数继续完整套件。复用 `test_user_display_name_browser.py` 与 `test_service_restart_browser.py --evidence <报告目录>` 验证称呼持久化，以及重启请求已受理后断线、补查超时、首次请求丢失、同号补交、旧回执与新实例校验。浏览器解释器为 Python 3.10 时可在测试启动器中用 `sys.modules['tomllib']=tomli` 提供兼容，后端使用项目 Python 3.11。

用户显示称呼：`test_user_display_name.py` 使用隔离 SQLite 和真实 API 验证持久化、旧值保留、身份隔离和输入校验；运行 `.venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_user_display_name -q`。`test_user_display_name_browser.py` 使用已安装 Playwright 的 Python 和 Chrome，验证右上角设置、刷新及独立浏览器上下文、保存失败恢复和窄屏布局；运行 `python -X utf8 -B scripts/test_user_display_name_browser.py`，称呼读写转接隔离 API，其余页面接口使用测试数据。

新增或重命名脚本时更新所属分类、运行条件与命令。用 `rg --files scripts -g 'test_*' -g 'verify_*' -g 'spike_*'` 核对当前文件集合。完整 unittest discovery 会收集可选环境用例，按任务范围执行相关集合即可。测试报告记录被测提交、实际命令、结果、跳过原因和遗留问题。

HUD 运行目录与聊天关闭待办：使用 `.venv\Scripts\python.exe -X utf8 -B -m scripts.run_isolated_tests --report <项目主目录 reports/tests 下的新绝对目录> scripts.test_project_hud scripts.test_hud_gateway`。隔离数据目录和模拟运行时覆盖 `runtime/hud/drafts`、`runtime/hud/turn-*`、项目根目录保持与临时目录清理；验证聊天关闭指定问题/提案、其他待办保留、配置保持、历史记录、非法/越域 ID 原子拒绝，以及最后一项关闭后的 idle/none 和列表状态。浏览器复用 `test_hud_notifications_browser.py --evidence <报告目录>`，核对聊天后待办 1→0 和提醒消除。

晨间发送卡顿只读探针（req#159 task#302）：`PYTHONPATH= .venv\Scripts\python.exe -X utf8 -B -m unittest scripts.test_morning_send_probe -q`（46 项：CLI/盘符/目标根归属定位/typeperf-wevtutil 解析/事件三态/正序有界分页突发不丢/启动基线分离/最旧批升频/engine.log 尾随/容量写前预算/启动统一退出边界/PID 复用负增量防护/零触碰静态+行为/退出清理/完整运行路径：重定位归属统一 pick_owned、路径段边界防兄弟目录、exit 真实字节预算（newline 精确）、partial 页先落盘、预满输出显式失败/PID 失效控制流：失效统一清 pid 强制重定位复核（foreign 替代拒绝/owned 替代复核恢复/PID 复用重定位/三阈值独立判定 connect+route+total 各 5000/3000/5000 >= 触发任一命中记一条异常 trigger 全命中项/三态结论枚举 no_samples·samples_no_anomaly·anomaly_captured/等于阈值触发/命令行阈值生效/11542+11670 回放））。真实运行：`PYTHONPATH= .venv\Scripts\python.exe -X utf8 -B scripts/morning_send_probe.py --project-root <项目主目录> --output-dir <输出目录> --window <秒>`（默认 1800；--engine-pid 可注入覆盖自动定位；输出目录必填，不可创建/无写权限 exit 2）。零触碰：不读环境变量/配置/.env/group.db，不调 find_bot_processes；盘符从主目录推导；引擎定位 process_query psutil 列表匹配 python/pythonw -m engine.main（多候选按 LISTENING/CPU 排序全部落盘）。采样：引擎 PID 1s（UserMode/KernelModeTime 增量+RSS）、磁盘计数器 10s（typeperf LogicalDisk 队列长度+平均传输秒，失败按错误码落盘降级）、全进程快照 30s（RM10000/AppX603 升频 1s，停止 5min 恢复）、事件轮询 5s 四通道三态双时间戳正序分页（/rd:false 批 30 上限 10 批，游标只到已返回记录）；引擎定位按 cwd 路径段边界归属（owned 优先，foreign/unreadable 保留证据绝不采样，启动与重定位共用 pick_owned）；exit 汇总同受总字节预算（放不下 stderr+exit 1）；PID 复用 create_time 基线防负增量（connect_ms≥5000ms 记异常，未复现正常退出）。容量：单文件 10MB 轮转/每日每流 3 个/总 100MB 写前行字节预算（预留 exit 汇总空间）达限保留证据停止；输出不可写 exit 2、运行异常 exit 1、容量停止受控 exit 0；只管理 probe- 前缀文件；启动写运行标记，正常/异常落 exit 日志。
