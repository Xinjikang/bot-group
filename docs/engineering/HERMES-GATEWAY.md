# Hermes 网关执行适配

MCP 初始化失败恢复使用现有终态结果与 `session.mutate editor_mcp`：明确未执行模型及工具的失败至多恢复一次，沿用原 wake job ID 和队列顺序，恢复前验证 task_queue 出现在重连回执中。详细边界见 [MCP 初始化恢复](../design/2026-11-06-mcp-startup-recovery.md)。Hermes 源码及内部连接期限保持宿主契约。

原生状态查询仅用于网关版 Hermes；旧版已有绑定沿用 CLI 进程检查，切换及执行账本保护继续生效，详见 [旧版状态分流](../design/2026-11-09-hermes-legacy-state-routing.md)。网关原生状态查询失败与正常忙碌分别记录。排队 job 保留具体错误码；持续至少三次且跨越 60 秒失败生成一次去重告警，任务与 job 保持可重试。恢复和绑定换代清理旧诊断。兼容边界和人工恢复步骤见 [会话恢复与调度故障](../design/2026-11-04-session-routing-recovery.md)。

## 子代理等待

`process_manage` 的退出结果有时只带状态和工具调用 ID。引擎用同一调用 ID 对应的单个操作定位进程，支持直接调用和 `tool_call` 包装。启动恢复和定期扫描可复核已有的进程等待，限定原会话、执行开始时间、已登记的进程句柄和匹配的执行终态回执，原子结算已退出的进程。其余进程与委派继续按各自的回执结算。缺少结束证据时保留占用，执行状态接口从持久账本恢复停止入口。

`terminal` / `process_manage` 的结构化 `notify_on_complete=true` 回执也建立后台等待，以 `process:<原生进程 ID>` 保存到同一等待账本。工作和话题会话显示“后台进程正在执行”，混合等待显示“后台任务正在执行”。父轮次结束保留逻辑执行，完成回调收尾后才进入任务退出检查。进程状态、显式关闭通知及回调映射的协议见 [后台进程等待](../design/2026-11-10-hermes-background-process-wait.md)。

进程回调发现限定原生 session、原执行 admission 之后的序号、`automation:` principal 与结构化自动通知身份，继续通过公开回执结算。观察通知保持等待，完成通知在回调 terminal 后结算对应进程；`hermes_background_callbacks` 在启动建表并持久保存多进程映射。恢复时保留原执行身份，HTTP 查询只返回本地 `background_kind`。任务取消、当前归属与重试预算遵循现有规则。

结构化 `delegate_task` 后台派发回执把逻辑执行置为 `waiting_delegation`。原生父轮次终态保持当前任务及话题发言位；话题气泡显示“子代理正在执行后台任务”，工作会话清除该轮思考显示。原生回调 admission 自动归入同一个 `execution_id`。全部委派回调处理完毕后进行逻辑执行收尾，回调工具写入继续校验当前任务/话题归属。相关表为 `hermes_delegation_cycles`、`hermes_delegations`、`hermes_native_turns` 和 `hermes_delegation_inputs`。

正常等待跨过普通 `execution_deadline` 后继续保留归属，异常恢复依据明确的失效事实或用户停止。话题气泡按逻辑执行生命周期持续采集，后台等待与主 agent 续跑使用同一执行标识。维护与验收分别遵循设计中的[正常委派等待与超时](../design/2026-11-03-delegation-wait.md#正常委派等待与超时)和[思考展示边界](../design/2026-11-03-delegation-wait.md#思考展示边界)。

恢复线程通过原执行 home 下的只读 `state.db/session_admissions` 查找已知委派的原生回调身份，再用 `prompt.receipt(include_result=True)` 对账。原生账本查询限时并与 HTTP 状态读路径分离；字段不兼容或读取失败保留未知执行并使用既有恢复期限。该本地适配契约已核对 Hermes `0431192d69d4afd2443a7da15bb9e129a424414c`，升级时运行原生验证脚本。

等待中的工作会话可以接收实际定向未读消息，持久保存输入 ID 并幂等提交；候选选择跳过当前执行已入箱的消息，入箱事务重新检查执行归属、消息未读状态及撤回状态。成员授权撤销、任务移交或话题发言位变化终止旧写入资格，后台协调停止旧委派及原生执行。其他会话沿用 #276 的跳过忙会话调度。设计与边界见 [子代理等待](../design/2026-11-03-delegation-wait.md)。

用户停止时，委派取消分支对当前父回调 admission 的 `unknown` 状态调用 `prompt.resolve_unknown`，携带快照中的 admission ID 和执行代次。随后重新确认会话空闲，并读取原 admission 的权威回执完成收尾。150 秒取消确认期限后的显式手动重试使用同一路径，保持原身份和截止时间；响应丢失后继续查询原回执。其他 admission、缺少执行代次及非用户停止保持占用待核实。子委派结果的 `unknown` 仍交给原生回调处理。

调度忙闲预检查使用 `session.resume(omit_messages=True)`，只获取控制状态，避免完整历史超过共享控制连接的 8 MiB 接收上限。查询继续经过 Pool/Lease，保留共享连接、订阅和失败退避契约。

## 接口与版本

网关断连时，回执核对线程向本地账本记录执行结果待确认。SQLite 返回 `BUSY` 或 `LOCKED` 时，线程回滚本次事务，退避后重试这次写入。锁释放后按原执行身份和原截止时间继续核对。网关回报 `unknown` 时保留执行占用，匹配的终态回执触发收尾。引擎重启后从持久化账本接管未结束的执行。

`engine/hermes_gateway*.py` 使用公开 CLI `hermes gateway ensure --json`、本地 control 协议的 `session-ticket` 和 `/api/ws` 的 `hermes-gateway-v1`。执行与控制使用线协议，委派恢复另使用上节的只读账本发现；Hermes 源码保持独立。运行时核验 profile、协议、安装提交身份，以及 `durable-admission-v1`、`acp-session-mcp-v1` 能力。v0.22.5 验证基线为 `bf0203a794a07aac3ff764972ab9087baa4e4f4e`。

网关版采用独立执行路径；旧版 Hermes 和 Codex 保留现有运行时。安装来源由 `HERMES_BIN`、`HERMES_HOME` 和已有安装定位规则确定。

## 连接复用与状态

连接租约公开只读 `endpoint`，直接转发到该租约绑定的底层客户端。配置跟踪与旧会话迁移通过 `endpoint.profile_id` 取得身份；池重连后，旧租约继续引用原连接的 endpoint，新租约引用新连接。

`engine/hermes_connections.py` 按 profile 维护 WS 和使用租约。业务优先通过 control identify 发现现有网关，发现、票据与握手共用 5 秒预算；所有候选 control 端点均缺失时才调用官方 `gateway ensure`。启动按根宿主与启动命令串行合并，失败结果保留 5 秒。身份、权限、协议与版本错误保留明确失败。安装身份取实际源码的 install-stamp 提交或 Git HEAD，运行实例提交必须一致；版本变化显示需要重启。control 的 epoch 属于启动 profile，`runtime.describe` 返回票据 profile 的独立正整数 epoch，并校验 profile、instance 和能力。

同一 profile 的租约共享物理 WS，RPC 按请求 ID 分发，会话事件按 session ID 分发。租约 RPC 持有 entry 互斥锁，维护线程无法立即取得锁时跳过本次心跳，避免串行服务端把 ping 排在慢请求后导致误断线。轮次租约释放后保留订阅；会话撤权或业务空闲回收时调用 `session.detach`。后续轮次在同一订阅内恢复会话。事件队列有界，思考增量为辅助信息；RPC 回执和持久执行账本保持独立。执行阶段的连接传输失败交由原账本核对 admission/submission，连接池只重连传输。

业务空闲 600 秒、租约为空、执行账本与助手均无未决记录时先释放订阅，再关闭 WS。心跳间隔 20 秒，页面状态读取及只读查询保持业务空闲计时；运行中、取消中、结果未知和待清理记录保护连接。意外断线最多自动重连 3 次，后台重连只发现现有实例；新业务请求可以再次尝试连接。引擎退出停止连接池并通过集中连接注册表有界关闭 WS。

管理员接口 `GET /system/hermes-gateway` 被动读取全局模式和池状态，返回 `mode`、`state`、`updated_at`，设置 `Cache-Control: no-store`。浏览器每 3 秒读取，单次请求上限 4 秒，结果超过 15 秒或引擎失联显示状态未知。子进程模式隐藏顶栏状态；空闲释放显示待连接。设计与验证范围见 [连接复用与状态设计](../design/2026-10-30-hermes-gateway-connections.md) 和测试索引。

## 换证等待与诊断

签名换证失败且 `pending_generation` 存在时，保留原授权与待交接状态，将该绑定写入短期忙碌缓存，再把原 job 退回 queued。原生会话即使空闲，缓存有效期内也会跳过该候选，让其他独立会话获得投递机会；期满后重新核实，换证成功后沿用原会话和 job 继续派发。换证成功取决于网关及配置恢复，永久性错误需要诊断和管理员处置。普通 busy 重试保持原 ID、原顺序及既有失败计数语义。

换证派发与后台维护警告记录操作阶段、profile、project、引擎会话、原生 session ID、home、签名代、异常类型、HTTP 状态及脱敏原因。后台维护分别标记 connect、resume、configure 或 detach，以区分连接故障、远端恢复失败和本地授权校验。维护诊断只记录运行身份及经过脱敏的错误信息。

远程成员离线期间，后台保留待换证和待释放的授权记录。成员恢复在线且引擎持有活动 relay 连接后，下一轮维护继续处理。节点由在线转为离线时记录一次 INFO，包含成员、连接代及断开原因。心跳过期与连接关闭同时发生时共用这一状态变更。

## 会话、MCP 和原生审批

新会话使用 `source=acp`，首次通过 `session.mutate editor_mcp` 注入会话级 task_queue。配置指纹按 profile/session/project 持久化。后续相同配置通过 `session.resume(editor=...)` 恢复私有传输参数，保留原生 agent 与 MCP 连接。推理强度按指定值变化更新，工作目录和编辑策略按会话快照比较。实际工具发现和调用由 Hermes 原生机制完成。

复用会话时，引擎在 `prompt.submit` 前比较目标模型、供应商与上次确认生效的值。两者有差异时发送 `session.mutate` 的 `model` 操作。成功回执更新缓存；待确认或模型解析失败时沿用原模型，下次唤醒重试。旧版缓存会在升级后的首次唤醒重新核验。详见[项目模型契约](PROJECT-MEMBER-MODELS-2026-10-11.md)。

初始化的 describe/list/resume/create/mutate 在池租约传输失败后允许一次被动重连和一次原参数重试。create/mutate 保留原 request ID；mutation 同时保留 payload、revision 和 execution generation，由原生持久回执去重及检查状态。明确拒绝和第二次失败向上返回。配置后的快照若已 running/pending，提交前退回调度等待。prompt 提交继续走持久执行账本。断线日志记录连接标识、方法、耗时、关闭码及心跳阶段，省略远端关闭文本和请求内容。设计与验证范围见 [心跳与初始化恢复](../design/2026-11-04-hermes-rpc-heartbeat.md)。

默认 ACP 工具集可通过 `tool_search` / `tool_call` 延迟发现并调用 task_queue 工具。判断工具可用性需核对实际搜索、调用及服务端写入结果。原生委派验收默认保留 ACP 工具集，裁剪为仅 `delegation` 的配置用于兼容性对照，具体边界见委派等待设计。

`hermes_session_grants` 保存会话授权、当前签名代、待交接代和撤权释放状态。`session_token` 签名绑定 profile/project/thread_id/session/session_id/generation，类型参与签名；MCP 上下文跨轮固定。消息和任务在服务端定位唯一非终态执行，取消中、人工核对态及空闲会话拒绝写入；消息和任务事务再次校验授权与执行身份。会话回执按稳定身份查询，消息来源仍按每轮 started_at 记账。浏览器资源目录使用会话身份生成，每轮资源记录关联当前执行。

关闭话题、移除或停用成员、撤销项目权限、归档或移除项目、切换会话绑定时撤销对应授权。绑定、成员及话题变更通过数据库触发器持久化撤权，权限变更与授权更新处于同一事务。后台每 3 秒重试待释放订阅；撤权即时生效，网关暂时不可用时保留释放待办。重新授权使用递增绑定 generation，旧凭据持续失效。设计见[会话资源复用](../design/2026-10-30-hermes-gateway-session-reuse.md)。

危险命令审批采用 Hermes 原生 `approvals.mode: smart`，配置由管理员在 Hermes 中维护。ACP 编辑策略由右上角“设置 → 智能审批策略”全局选择 `ask`、`workspace_session` 或 `session`，默认 `workspace_session`。所有项目与 Hermes ACP Bot 每轮执行前读取全局设置，策略不同时调用官方 `session.mutate edit_policy` 更新。运行中与待审批轮次保留原策略。工作区、临时目录及敏感路径判断沿用 Hermes 原生实现；Codex 和旧版 Hermes CLI 保留各自机制。存储、接口和验证见 [全局审批策略](../design/2026-10-30-global-edit-policy.md)。

### 网页处理授权

网关托管执行中的普通命令、文件编辑授权显示在消息区“需要你授权”卡片中。卡片列出 Bot、项目、话题、操作内容和原因，按 Hermes 提供的范围显示“仅允许这一次”“拒绝”“本会话允许”“长期允许”；后两项需要确认后续授权范围。密码、sudo、澄清及旧版 CLI 交互仍在 Hermes 中处理。授权规则由 Hermes 配置决定，网页处理入口保持原有审批策略。

`engine/hermes_approvals.py` 使用 `hermes_executions` 的宿主、session ID、generation 确定归属。执行观察器每轮通过 `session.resume(omit_messages=true)` 读取 `prompts` 中的普通 approval，并将快照保存到 `hermes_approval_snapshots`。执行终态移除卡片；快照超过 15 秒、查询失败、取消中或轮次变化时禁用操作。浏览器约每 3 秒查询，重新打开页面恢复待处理卡片；在 Hermes 先处理的请求随下一次同步移除。

`GET /hermes-approvals` 支持 project/thread_id 过滤；`POST /hermes-approvals/{execution_id}` 接收 prompt_id、generation、choice，禁止额外字段。两个接口均限管理员用户，Bot 凭据无法查看或代批。服务端串行处理同一执行，提交前通过已有网关重新读取原生快照，复核执行状态和选项后调用 `approval.respond`。原生端以精确请求 ID 和 generation 判定重复或过期；结果为 resolved/already_resolved。断线或回执丢失显示结果未确认，后续只查询状态，自动重发关闭。

设计依据见 [Hermes 授权卡片](../design/2026-10-29-hermes-approvals.md)。验证入口见测试索引中的“网页 Hermes 授权”；原生验证使用隔离队列和真实 RPC handler，传输 ticket 为合成夹具，模型与实际命令执行另行验证。

旧 CLI 会话通过官方 `session.export` 和 `session.mutate import` 建立确定 ID 的 ACP 副本，原会话完整保留，映射记录在 `hermes_session_migrations`。活动会话先等待终态。`/new` 使用 `session.create`，绑定 generation 按现有流程递增。本地恢复、标题查找和思考记录分别使用 `session.resume`、`session.list`、`session.export`。压缩后的逻辑会话由 Hermes 解析。

远程 Relay 会话按标题或已存 ID 绑定、轮换凭据、撤销订阅及刷新配置时，通过 `session.resume(omit_messages=true)` 获取状态快照。配置未变时同时传入 `editor` 恢复私有 MCP 传输。引擎依赖快照中的运行状态、待处理请求、会话信息、版本和订阅 ID，省去历史正文传输。本地会话沿用原有请求参数。停止工作任务时定位回滚消息、核对执行中追加指令的消费记录仍需完整正文。

远程执行过程由 `engine/remote_reasoning.py` 直接分页调用 `session.transcript`，接口缺失时使用 `session.resume(omit_messages=true)` 和 `session.export`。窗口、兼容与日志字段见[增量读取设计](../design/2026-12-10-remote-transcript.md)。

思考记录导出使用独立只读连接，响应上限为 64 MiB；控制连接继续使用 8 MiB 上限。超限导出明确返回读取错误，其连接关闭与业务提交、回执查询连接隔离；历史内容、思考窗口和原生会话保持原有语义。

已有绑定按持久化 session ID 恢复。首次绑定时调用官方 `session.list title=...`；v0.22.5 的原生标题解析返回零个或一个结果。适配器对多候选响应返回 `ambiguous_session_title`，保留原会话及绑定状态；管理员核对标题归属后重试。空结果按原有流程创建会话，唯一结果写入 ID 绑定。

只读状态查询 `existing_session_id()` 优先读取已有绑定；缺少绑定时以 `read_only=True` 解析标题。网关模式从连接池取得只读租约，通过本地 control `identify` 发现已运行的实例，校验 profile、协议、实例身份与回环地址，再调用 `session.list`，完成后释放租约。命名 profile 可查询承载它的根目录 multiplexer；发现过程保持目录与进程状态。查询中的网关传输、拒绝、配置和超时异常降级为 `None`。旧版模式使用 SQLite `mode=ro` 查询已有 state.db。创建与执行路径按上述发现优先契约取得业务租约。工作区 GET 对查询层抛出的已知数据库、系统和网关异常返回 `work_session_exists=null`，成员视图仍可读取。

旧 subprocess 路径的执行错误、任务重试、异常退出和成员身份测试显式 mock `hermes_gateway.enabled()` 为 `False`；任务重试复用异常退出夹具。网关查询另用隔离数据库、临时 home 和模拟 control/RPC 回执验证，测试分支由夹具确定。

## 执行与恢复

`hermes_executions` 在 `prompt.submit` 前提交执行身份、submission ID、会话/profile 身份及固定截止时间；回执到达后保存 admission ID、generation 和 authority epoch。引擎重启恢复原记录，并继续查询 `prompt.receipt`。已登记远端执行的投递作业保持已投递状态。

queued 执行通过 `prompt.cancel` 取消；started 执行通过携带 generation 的 `session.interrupt` 取消。只有对应 admission 的 terminal 回执才能结束执行。中断 ACK、WebSocket 断开和查看客户端退出均保留占用。用户停止工作执行时，经原生 `rewind` 回退本次指令；目标消息限定本次执行，回退目标和请求 ID 持久化后重试。

引擎优雅停止/重启先关闭新任务入口：停派发期间新的写工具请求（`/msg`、`/thread`、`/thread/task-update`、`/inbox/seen`、`/task-tools/{operation}`、撤回）明确未受理，返回 503 且带 `X-Group-Not-Accepted:1`；管理查询（GET）与心跳保留。本地执行（Codex/旧 CLI）等待自然结束，默认 120 秒，超时终止；Hermes gateway 托管执行不取消、不等 bot 终态——本地收尾有界关闭全部 viewer 连接（硬超时 5 秒，覆盖挂住 RPC 与并发建立中的连接），保留未终态执行与浏览器资源，停机期间 worker 断线不误记 uncertain。引擎退出后重启，`recover()` 接回原任务：对账 bot 状态（`prompt.receipt` 查询原 admission），已结束收尾、没结束继续跟踪，沿用原 admission/submission，首次回执缺失时按下文条件恢复。远端接管异步进行，不阻塞引擎就绪。`start.bat` / `start.sh` 只有确认旧引擎进程退出和端口释放后才启动新引擎；快捷方式复用健康实例不经过停机。停机取消使用 `shutdown` 原因、保留会话历史，仅作用于本地执行；gateway 托管执行跨重启继续运行。

终态结束本轮写入资格，保留会话凭据、MCP 配置及订阅；完成浏览器资源和引擎记录收尾后解除会话清理禁用。MCP 心跳使用自身 PID，仅有活跃执行时更新思考状态，凭据校验约束项目、话题和 inbox 类型。停机按 `session + started_at` 精确区分网关托管执行与本地执行，包含已终态但尚待清理的网关记录；同 session 的后继本地执行继续遵循本地收尾流程。停止失败时重新开放 viewer 连接和执行跟踪。

执行终态与清理完成是两个独立状态机。终态回执落库即释放执行占用，历史逐执行凭据同时失效：`active()` 只看 `state != 'terminal'`，`cleanup_pending` 不算占用（不进入 busy 判定）；同一逻辑会话仍受「清理禁用」约束，清理恢复后才可复用，其他独立会话可运行。清理待办（`cleanup_pending=1`）按退避序列重试（1/2/4/8 秒）最多 5 次；`retry_count`、`next_retry_at` 与 `cleanup_deadline` 持久化，清理最终期限（`cleanup_deadline`）到期即转 `cleanup_failed` 停止重试。耗尽（重试 5 次或期限到期）转 `cleanup_failed`（`detail` 标记）并停止自动循环，保留 `cleanup_pending=1` 与会话禁用，仅人工明确重试才开启新预算。引擎启动恢复只续剩余额度，已耗尽或期限已过不自动重试；恢复沿用原 admission 与取消原因。取消有界：`cancel_deadline`=首次 cancel+30s、`reconcile_deadline`=首次 cancel+150s，超时转 `manual` 停止自动循环；单次 RPC 超时=min(默认 30s, 剩余预算)（仅取消/对账时生效，正常轮询保持默认 30s，不因 reconcile_deadline 过期而打断长时间运行执行）。清理走引擎自身 GatewayClient（ensure+ticket），非 run.token 执行凭据，撤销凭据不影响清理重试。清理登记按 execution_id/started_at 精确匹配，不按 session 删除，避免迟到清理误删后继执行。

### 首次回执缺失与断线恢复

`prompt.receipt` 以 admission ID 查询。首次发送前，执行身份、注入点名关联和 `hermes_pending_submissions` 在同一个事务中落盘。暂存表记录最终文本、网关实例、机器人、绑定代次、连接类型和补投次数。正文可能含用户输入及规则，按业务库敏感数据保护。取得准入 ID、停止、转人工或终态时，触发器在同一事务中移除暂存行。旧执行缺少暂存行时仅允许只读找回。

1. 恢复连接后以 `session.resume(omit_messages=true)` 获取快照。已有准入 ID 时直查原回执。缺少 ID 时先匹配 `pending[].input_id == submission_id` 并验证唯一性、会话和 profile。
2. 未命中且会话空闲时，核对原网关实例、profile、连接类型和 `durable-admission-v1`，复核授权、绑定代次、话题轮次和任务归属。全部通过才按原 `session_id + submission_id + text` 调用 `prompt.submit`。引擎沿用原执行和作业，后到消息留给后续调度。Hermes 按认证主体、目标会话和请求 ID 去重，载荷冲突时暂停核对。幂等依赖同一原生身份及准入记录留存，网关实例变化时禁止补投。
3. 找回的准入 ID 先落库，再用 `prompt.receipt(include_result=true)` 获取完整回执。查询断线后继续只读查询。原有委派、点名、规则确认、终态清理和队列推进按原执行处理。
4. 首次确认沿用 150 秒绝对期限，最多补投 4 次，重启沿用剩余额度。查询、离线和传输失败由工作线程按 1、2、4、8、15 秒封顶退避。两种 Relay 连接方向握手成功均唤醒对应成员的等待线程。终态清理阶段的离线等待受原清理期限约束，离线本身不消耗清理失败次数。
5. 已准入的任务沿用原执行期限。无执行期限的会话在连续失去状态 300 秒后转人工，正常排队或执行回执重置连续失联计时。停止意图与 WebSocket 写入按执行互斥，停止落库后仅查找原准入并按原停止流程处理。已发出的请求仍可能完成。缺少 ID 且快照中也找不到原输入时，停止后无法凭公开接口查询已结束的输入，保留占用供人工核对。
6. 首次提交明确被参数或权限检查拒绝时按 `not_submitted` 本地收尾。恢复过程中的身份冲突、绑定失效、参数或权限拒绝、重试额度耗尽均保留原执行供人工核对。运维人员应核实原执行的 submission、admission 和终态，避免重复派发。

## 空闲唤醒的 reasoning 覆盖

`configure_tracked()` 将引擎已成功设置的 reasoning 保存到业务库 settings，键由 profile 身份和 session ID 派生，并受 project 隔离。每次唤醒比较 UI 显式参数，变化时设置 reasoning；显式参数删除后，存在记录的会话通过官方 `reasoning/effort:null` 重置一次，成功即删除记录。RPC 失败保留记录，下次唤醒继续处理。没有引擎覆盖记录的会话保留原生 reasoning 选择；清除完成后的原生选择也保持有效。默认配置在新 viewer 的空闲 resume 路径刷新，持续附着的同一 viewer 重复 resume 会跳过该刷新。

记录自启用该跟踪机制后建立。升级前已有的 pin 缺少引擎归属记录时，维护者需明确设置一次项目 reasoning 后再清空，或在 Hermes 使用原生 reasoning reset；引擎保持未知归属的原生会话选择。

AGENTS.md、SOUL 和记忆通过用户主动 `/new` 刷新。v0.22.5 在同 sid 的 resume 中复用已保存的 system prompt；文件修改或删除后，新 sid 读取当前内容。引擎在原话题更新会话绑定并递增 generation，原会话历史保留。出站载荷夹具、真实模型生成和引擎 `/new` 绑定切换分别记录证据。

引擎协作规则采用[两层持久化判重](../design/2026-10-30-hermes-prompt-dedup.md)。`hermes_prompt_state` 按 `(profile_id, session_id)` 保存系统层初始 `system_hash` 和用户层最新受理 `user_hash`；有用户层记录时以它为比较依据，配置 A→B→A 会再次补充 A。首次创建与 `/new` 创建时注入当前项目规则并记录系统层哈希；既有和迁移会话保持未知系统层哈希，首次向用户消息补齐后记用户层。哈希只覆盖规则正文，动态唤醒信号保持独立。

`hermes_prompt_updates` 在 `ledger.prepare` 提交前保存本轮候选哈希。`apply_receipt` 校验 profile/session/admission 与执行代数后，在同一事务中处理 queued/started/terminal 回执和用户层哈希；unknown 回执继续等待对账。更新按持久序号投影，重复、迟到回执保持幂等。首回执丢失且 admission ID 未知时保留执行占用，按上述恢复流程找回原准入，超出预算转人工核对；可取得原 admission 的后续回执时继续原执行对账。明确未提交时保留旧哈希，停止后的原生 rewind 成功时撤销对应更新。状态写入失败与执行回执一起回滚。

空闲会话通过新的 viewer 恢复时，profile 配置派生的 max_turns、checkpoints 和 terminal 字段重新计算；删除配置恢复原生默认值，显式选择的 cwd/workspace 保持。普通 CLI 会话的配置派生 toolsets 随配置刷新。editor MCP 会话的工具集随 editor manifest 冻结；引擎仅在会话配置变化或凭据交接时通过 editor_mcp mutation 更新，普通轮次由原生 admission 检查工具描述变化。

固定配置的连续唤醒验证使用 `scripts/verify_wake_prefix.py`，保存模型实际请求中的 system/developer 文本、工具 schema 和 SHA-256。Hermes 延迟加载工具时额外记录完整 MCP manifest；配置与凭据的传输对象不作为 schema 哈希输入。共享 `_MCP_TOOLS` 包含只读对账工具 `operation_get`，Codex `enabled_tools` 和 Hermes 子进程 `tools.include` 同步使用该列表。验证边界见[前缀验证设计](../design/2026-10-30-wake-prefix-verification.md)。

`verify_gateway_refresh_live.py` 在隔离 home 中通过公开协议执行配置刷新和模型调用。配置字段以只读的已提交 policy 回执核验；规则与工具描述以模型最终回答及实际 tool_search 结果核验。policy 回执证明派生值变化，max_turns 耗尽和 checkpoint 文件生成属于独立运行行为验证。

## 根目录解析

宿主发现、旧成员登记和配置编辑共用 `hermes_runtime.config_root()` 解析环境中的 Hermes 根目录。`HERMES_HOME` 指向 `根目录/profiles/<名称>` 时还原为根目录，扫描结果包含 default 和其他有效的同级 profile；显式根目录继续生效，未配置时使用平台默认根目录。此解析保持环境变量高于 `.env` 的加载顺序，已登记成员的连接继续使用其保存的宿主目录。

## 停止后的清理恢复

成员的 Hermes home 使用成员绑定 Bot 的 `config_root` 与宿主 profile 组合，覆盖旧 profile 名称句柄及 `bot-*` 句柄。调用进程继承个人 profile 的 `HERMES_HOME` 时，已登记成员仍定位到登记的宿主根目录；未登记成员沿用显式 fallback。

用户已明确停止且网关回执为 `unknown` 时，使用 `prompt.resolve_unknown` 按原 admission 和 execution_generation 确认遗留执行。网关校验代次并返回终态，已有捕获结果由网关保留；引擎校验终态回执后再释放占用并清理。自动超时、普通断线及缺少代次的未知执行继续保留占用。接口拒绝或响应丢失按原有有界确认流程处理，后续重试先查询原回执。

取消意图、回执及传输异常更新后的执行状态同步到 `/thinking` 使用的内存快照，按 session 和 started_at 匹配当前执行。取消确认期限到达后，worker 在建立连接前退出；连接或查询异常跨过期限时，同步 `manual` 后退出。页面沿用「停止请求已发送，结束状态确认超时」提示。服务重启保留 `manual`，停止自动查询。用户再次点击停止可对原 admission 发起一次显式核对（每个 RPC 最长 30 秒），原取消期限与执行身份保持；取得终态后进入正常清理，其余结果保持占用并结束本次核对。

终态 admission 的 runner 仍忙时，清理每三秒等待一次，受原有五分钟绝对期限约束；普通错误保留五次重试上限。期限、下次重试时间和错误次数跨重启保留。管理员再次执行停止可为耗尽的终态清理开启新预算；已有 worker 继续使用原预算，服务重启保持自动重试上限。

原生明确以 `invalid_params`、`target_message_id` 和 `compacted:` 标记停止位置已压缩时，清理保留当前历史与已受理的规则哈希，记录 `rewind_target_compacted; transcript preserved` 并释放清理待办。其他拒绝继续保留清理门禁。实现与边界见[终态清理恢复](../design/2026-10-31-terminal-cleanup-recovery.md)。

## 签名密钥与凭据生命周期

会话授权登记在 SQLite 写事务取得锁后读取签名代次，并在同一事务内保存引用。入口预检读取的代次仅用于确认签名服务已初始化；登记时重新读取当前代，避免在轮换和退役完成后写入已失效的旧引用。

服务启动在恢复执行和启动 worker 前初始化 `config.data_dir()/secrets/bot-signing.key`。文件保存当前代和最多一个退役代，目录和临时文件均受权限保护：POSIX 为目录 0700、文件 0600，Windows 使用当前运行账户的独占受保护 DACL。密钥与签名凭据禁止进入源码包、Git、普通诊断报告及数据库；数据库仅保存初始化标记、代次及密钥摘要用于恢复一致性检查。

首次生成或导入 `GROUP_ENGINE_KEY` 为第 1 代，当次保持该代。后续启动在退役代没有活动执行和有效会话引用时轮换；存在引用时保留两代。逐执行凭据按执行记录的 `signing_generation` 签发，会话凭据按授权记录签发。重启后后台仅为空闲会话换证；更新前保存 pending_generation，成功配置并记录交接后解除旧代引用。失败保留两代与待交接状态，下一轮派发须先成功完成交接。文件更新使用受限临时文件、fsync 与原子替换，跨进程文件锁和数据库写事务串行化轮换、执行登记和退役。已写文件但数据库提交失败时，下一次启动保留文件中的有效代次继续恢复。

验签纯函数接收密钥集合并返回命中代次；HTTP 身份解析共用一次密钥快照。通用成员凭据只接受当前代。历史网关执行凭据必须匹配账本中的成员、项目、话题、执行类型及签发代次，终态返回 401。新网关会话凭据独立校验绑定与授权，终态后保留授权且空闲写入返回 409；撤权后返回 401。当前代 Codex 和旧版 Hermes CLI 执行按其有效 `wake_runs` 身份验证，要求运行时为 `codex` 或 `hermes`、执行尚未结束且成员/项目/话题一致；旧代用于已登记未终态的 Hermes 网关执行及尚未交接的有效会话。旧代的执行引用和会话引用均解除后退役，当前代始终保留。

服务重启入口与源码升级流程在请求旧服务退出前执行只读预检。首次升级有在途 Hermes 执行且缺少可迁移的环境密钥时，预检拒绝停机；管理员保留旧进程，等待执行结束后重试。已初始化但文件缺失、格式损坏、代次缺失或摘要不符时，恢复失败并阻断派发，保留文件与执行记录；管理员从同一实例的受控备份恢复匹配密钥，禁止自动生成替代文件。采用尚未包含预检的历史升级器时，应先运行新源码中的预检，确认成功后再安排停机。直接 Python 入口读取进程环境中的 `GROUP_ENGINE_KEY`；服务脚本会先加载实例 `.env`。

`verify_signing_restarts.py` 验证独立 HTTP 进程跨两次重启的凭据延续与撤销。该证据使用隔离执行账本；真实网关的 admission 恢复和重复派发检查随完整重启接管场景验收。

## MCP 请求结果对账

`engine/mcp_http.py` 为 MCP HTTP 调用提供 30 秒总预算。连接建立失败或明确的 `503 + X-Group-Not-Accepted: 1` 按 1/2/4/8 秒退避，最多发送 5 次。耗尽返回 `engine_offline`。读取超时、写出后断线、一般 5xx 和重定向进入结果查证；写操作按原 `operation_id` 查询 `/mcp-operations/{operation_id}`，查证也受同一总预算约束。查询仍无法确认时返回 `operation_unknown`，携带操作 ID。FastMCP 同步工具运行于已有事件循环时，传输在独立线程的事件循环中执行，预算内的请求与等待可取消。

任务 API、发消息、建话题、话题任务修订和已读确认使用 `X-Group-Operation-Id`。客户端为一次调用生成 ID；同一 MCP 进程内，结果未知的相同请求继续查证原 ID。确认完成后释放本地记录，后续显式调用视为新操作。`operation_get(operation_id)` 提供只读查证；结果未知时由维护者核对原业务记录与外部副作用，再决定后续动作。MCP 进程自身退出会失去本地请求映射，错误中的操作 ID 和引擎持久回执仍可用于查证；自动恢复范围限定为原 MCP 进程及仍有效的执行凭据。

引擎先持久登记 `unknown` 预留，再在同一 SQLite 事务内提交业务变更和 `completed` 回执。原业务连接通过请求上下文共享事务；局部提交释放 savepoint，最外层提交决定持久化，事件在提交后发布。相同成员/执行/ID 的并发请求与重放返回原结果或 `unknown`；相同 ID 的不同请求内容返回 409。预留后进程异常且业务事务尚未提交时回滚业务并保留 `unknown`；涉及外部副作用的操作继续保留未知状态，自动重放保持关闭。回执随业务库备份，保留到管理员按数据维护策略处理，自动过期删除保持关闭。

回执按成员和签名执行身份隔离，查询及重复请求继续检查成员资格、项目/话题范围和执行有效性。后继执行拥有独立的回执空间，终态或过期凭据无法取得原结果。旧 MCP 进程可在引擎重启后继续使用原 `GROUP_ENGINE_URL`；凭据延续仍由原执行的有效性决定。

上述行为使用隔离 API 进程和真实 stdio MCP 验证。执行完整网关恢复场景时还需覆盖模型、网关及引擎三方生命周期。升级启用时重启引擎以加载 schema 和 API，并重新加载持有旧 MCP 进程的宿主；网关持有的 MCP 需按项目运行约定重启网关。

## 远端点对点消息投递

提交提示前，引擎重新读取有效的点对点消息，把本批收件箱记录与执行 ID 一起保存。执行待确认、运行中或成功完成时，扫描器跳过已交付的消息。执行失败后可重试。成员通过已读工具确认处理，逾期未读仍走原超时流程。已排队的消息全部撤回后，缺少其他可执行工作的唤醒在派发前取消。

## 验证与启用

测试方法见 `scripts/TEST_INDEX.md` 的“网关正式适配”。真实验证使用独立 Hermes home、随机本地 HTTP 端口和隔离引擎数据库，覆盖原生审批配置、两轮 MCP 凭据刷新、回复/已读、取消/回退、重连、历史导出和 `/new`。引擎重启恢复、未知执行占用和旧版/Codex 兼容由相关回归覆盖。原始回执保存在主目录 `reports/tests/`。

部署时先安装引擎依赖，再选择对应 Hermes 安装。按项目运行约定，由管理员重启引擎；Hermes 升级后重启对应网关，使 endpoint 的 code SHA 与安装一致。生产升级与启动验证单独记录。

## 后续范围（话题收束，主人 9092 定）

基于现有网关实现推进的两项遗留工作：

1. **更多斜杠命令**：补齐引擎侧入口与原生能力对接，含 `/steer` 传输通道接入，也含后续原生命令接入范围的梳理。现状 `COMMAND_REGISTRY` 已有 `/new`（session_adapter.switch_session，已接通）、`/stop`（stop.stop_profile，已接通网关执行路径——`hermes_gateway.cancel` 走原生 `prompt.cancel`/`session.interrupt`，本地子进程路径才走 taskkill）、`/steer`（账本层已就绪，传输通道未接入，`#145` 技术障碍）、`/help`（渲染命令表）。`/steer` 只是其中尚未接通的一条，不据此把整项缩成 `/steer`；具体命令清单留给设计确定。
2. **消息工具简化**：统一梳理话题和工作群的注入、回复投递、已读确认；保留 need_reply、合法跳过（null/pass）、DFS 顺序、失败后待处理语义。editor_mcp 解决了身份传递，简化按交互收益独立决定。三处明确方向：
   - **final_response（重新定位，主人 9098 + bot-36 9100 定）**：不是「砍消息工具的替代」，而是「引擎统一接收 bot 正常产出的最终回复并投递、确认已处理消息」的兜底机制——解决 bot 漏调 send/seen 导致的回复未落库、pending 未清、重复唤醒。保留 need_reply 与明确的回复/合法跳过意图；投递成功且语义校验通过才确认本轮对应消息，失败或中断保留待处理。现状引擎未实现（仅测试脚本 mock 字段），属待落地候选。
   - **search_message（新增，主人 9098 提）**：受项目与消息可见范围约束的历史检索，支持关键词及必要筛选、分页，返回消息 ID 与原文出处，供引用与追溯；只读，已读确认仍由处理流程负责。解决 reviewer-02（周岚）绕开引擎自写脚本查消息的问题。现状引擎不存在，属新增。
   - **group_progress（过程消息，主人 9103 + bot-36 9104 定）**：bot 在话题处理任务过程中先发一句预告/进度（「我准备查什么」「当前查到哪里」），显示在当前话题，归属由引擎绑定本次执行。发送后保留发言位、bot 继续处理；不替当前 bot 确认已读、不清其 pending、不记表态或跳过、不释放发言位、不推进 DFS、不因过程消息单独唤醒其他 bot；正文中的 @ 仅作展示不产生调度。过程消息正式进入聊天记录，下一个 bot 正常轮到时会连同其他待处理消息一起读到。正式结果仍由 final_response 或正式发言路径完成投递、确认与交棒。解决 bot 中途发消息即被取消发言位、后续工作做不了的问题。现状引擎不存在，属新增；是否自动隐藏/删除属后续展示设计。实现约束（reviewer-02 9106 + bot-36 9107/9109）：①硬要求是过程消息不执行正式发言的已读确认、清发言位和 DFS 推进，也不因过程消息单独唤醒其他 bot（router.py:737-748「发言即清」写事务：bot 发言时把本人 id≤当前消息 ID 的 pending 全标 seen + `_clear_turn` 清发言位）；身份与权限校验保留，数据库事务可继续用于保证过程消息自身写入一致性；过程消息正式落聊天记录、供下一位注入读取。接口形态（独立接口 vs /msg 内明确区分 progress 的分支）留给实现设计，不锁死。②「不占发言位」= 保留当前已有发言位，不新增、不释放、不转交，现有超时与停止规则继续适用。③范围首期限定 chat 话题场景，work 侧同类能力留给设计单独评估。
