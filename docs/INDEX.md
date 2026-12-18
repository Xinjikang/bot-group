# 项目文档索引

远程 Hermes 可从空节点列表按两个方向配对。部署与排障见 [ECS 插件安装指南](guides/BOT-GROUP-RELAY-INSTALL.md)，协议与身份确认见 [接入设计](design/2026-11-18-remote-hermes-adapter.md)，双节点派发和安装包验证见 [首次接入测试](../scripts/TEST_INDEX.md#远程-hermes-首次接入)。

同一个 Hermes profile 同时连接多个 Bot-group 的配对、会话隔离与回信验收见[多引擎接入需求](requirements/2026-11-25-hermes-multiple-engines.md)。
跨发布版本的握手、可选能力和旧端升级边界见[远程通信协议版本设计](design/2026-11-25-relay-protocol-compatibility.md)。

成员发言规则和中英文界面切换见[需求](requirements/2026-11-25-member-speech-ui-i18n.md)与[设计](design/2026-11-25-member-speech-ui-i18n.md)。消息的 [Markdown 验证方法](../scripts/TEST_INDEX.md#markdown-正文)与[渲染范围](engineering/FRONTEND-REFRESH.md#消息正文渲染)单独列出。@ 点名、撤回按钮和思考气泡停止按钮的样式见 [UI 规范](ui-spec/UI-SPEC.md)，验证方法见[消息界面测试](../scripts/TEST_INDEX.md#消息界面)。

DSH 0.2.2 启动和凭据权限修复见 [兼容设计](design/2026-11-14-dsh-v022-compatibility.md)，版本变更见 [v0.2.15](releases/v0.2.15.md)。

清晨首条消息卡顿的现场证据、取连接四段分解三档方案与清晨窗口探针设计见 [清晨卡顿探针设计](design/2026-11-12-morning-probe-design.md)；11-17 下午复现后的检测口径最小增补（三阈值、触发原因、结论三态、两例回归）见 [探针检测口径增补](design/2026-11-17-probe-detection-patch.md)；三次现场后收敛的引擎内分步计时与写事务起止埋点方案（定位 prepare 落点与锁持有者）见 [慢发送引擎内分步计时方案](design/2026-11-18-slow-send-instrumentation.md)；发送回执与选人/唤醒拆分的评估（短写事务硬约束、每话题顺序、崩溃幂等、验证场景）见 [发送路径异步拆分评估](design/2026-11-18-async-send-split.md)。

全站事件循环阻塞的根因、认证数据库段线程隔离、心跳写入迁移与 WAL 实例初始化见 [authorize 阻塞修复](design/2026-11-10-authorize-lock-isolation.md)，已实现的线程边界、事务与响应契约见 [认证数据库隔离](engineering/AUTHORIZE-LOCK-ISOLATION.md)。

Hermes 后台终端进程的完成通知、原任务持续等待与界面状态见 [后台进程等待](design/2026-11-10-hermes-background-process-wait.md)。

Hermes 成员界面继承值与实际唤醒参数的一致性、覆盖记录缺省和旧会话模型更新见 [模型继承](design/2026-11-09-hermes-model-inheritance.md)。

Hermes 旧版已有会话绑定的唤醒状态分流、执行保护及原话题队列恢复见 [旧版状态分流](design/2026-11-09-hermes-legacy-state-routing.md) 和 [兼容契约](engineering/HERMES-COMPATIBILITY.md)。

消息发送的单事务持久化、阶段耗时日志与发送中反馈见 [发送延迟设计](design/2026-11-06-message-send-latency.md) 和 [发送工程契约](engineering/MESSAGE-SEND.md)。主消息输入框的自动伸缩、限高和换行光标验收见 [主消息输入框设计](design/2026-11-21-main-message-composer.md)。

Hermes MCP 初始化失败的原始诊断、阶段日志及一次受限队列恢复见 [MCP 初始化恢复](design/2026-11-06-mcp-startup-recovery.md)。

Codex/DSH busy 跳过与恢复回归失败的独立范围、复现方法与验收标准见 [混合运行时 busy 回归](requirements/2026-11-06-mixed-runtime-busy-regression.md)。

话题子代理后台任务的持续气泡展示与项目助手已处理待办的幂等关闭见 [后台状态与待办幂等](design/2026-11-05-topic-background-status.md)。

DSH 缺失 PID 恢复、命名 profile 与 desktop 后台适配、项目助手接入见 [执行恢复与 HUD](design/2026-11-04-dsh-execution-recovery-hud.md)。

Hermes 慢 RPC 与心跳互斥、初始化回执恢复及断线诊断见 [心跳与初始化恢复](design/2026-11-04-hermes-rpc-heartbeat.md)。

Hermes 旧路由故障、工作会话恢复与调度查询失败的诊断见 [会话恢复与调度故障](design/2026-11-04-session-routing-recovery.md)。

数据库启动迁移、运行期连接边界与并发验收见 [数据库初始化与运行流量](design/2026-11-04-runtime-schema-boundary.md)。

Hermes 子代理等待、原生回调续接、任务归属与点对点调度见 [子代理等待设计](design/2026-11-03-delegation-wait.md)。

DSH 成员编辑的三个页签、接口字段移除及插件检测后强制 Auto 审批见 [成员设置设计](design/2026-11-02-dsh-member-settings.md)。

全局 Hermes 文件编辑审批的三档选择、持久化与每轮应用规则见 [全局审批策略设计](design/2026-10-30-global-edit-policy.md)。

项目维护 HUD 的独立会话、提问与创建向导联动见 [设计](design/2026-10-27-project-maintenance-hud.md) 和 [工程契约](engineering/PROJECT-HUD.md)。

项目助手的实际配置检查、文档依据与修改前后确认见 [引导设计](design/2026-10-29-project-assistant-guidance.md)。

项目助手的新建与详情配置、六类模板资料、原生执行/记忆、配置一致性及测试隔离的范围与验收见 [需求](requirements/2026-10-31-project-assistant.md)，方案见 [准备能力设计](design/2026-10-31-project-assistant-preparation.md) 与 [工程契约](engineering/PROJECT-HUD.md)。

项目助手使用所选 Hermes/Codex 的原生文件能力、单一配置工具及一小时后台检查，执行与产物验收见 [原生工具设计](design/2026-10-31-project-assistant-native-tools.md)。

Hermes 网关版的官方接口、原生审批、临时 MCP、会话迁移与执行恢复见 [Hermes 网关执行适配](engineering/HERMES-GATEWAY.md)。

Hermes 停止后的空闲等待、压缩历史保护与显式清理重试见 [终态清理恢复](design/2026-10-31-terminal-cleanup-recovery.md)。

Hermes WS 连接复用、业务空闲回收和顶栏全局状态见 [连接复用与状态设计](design/2026-10-30-hermes-gateway-connections.md)。

Hermes 网关会话级资源复用（agent 跨轮复用、消除每轮重建）见 [会话复用设计](design/2026-10-30-hermes-gateway-session-reuse.md)。

Hermes 系统层与用户层规则判重、admission 记账及旧会话补齐见 [提示词持久化判重](design/2026-10-30-hermes-prompt-dedup.md)。

Codex 与 Hermes 连续唤醒的规则正文、原生系统文本和工具 schema 哈希验证见 [前缀验证设计](design/2026-10-30-wake-prefix-verification.md)。共享工具白名单包含 `operation_get`，同时覆盖 Codex 与 Hermes 子进程。

网页授权卡片的范围、身份校验及双端处理规则见 [Hermes 授权卡片设计](design/2026-10-29-hermes-approvals.md)。

Hermes 新旧会话接口、安装定位和兼容提示见 [Hermes 兼容性](engineering/HERMES-COMPATIBILITY.md) 与 [设计依据](design/2026-10-27-hermes-compatibility.md)。

当前正式版本为 [v1.0.4](releases/v1.0.4.md)，新增[桌面点名提醒](design/2026-12-18-chat-message-notification.md)，修复[消息撤回后的读取与派发](design/2026-12-18-message-retract-visibility.md)。

历史版本见 [v1.0.3](releases/v1.0.3.md)、[v1.0.2](releases/v1.0.2.md)、[v1.0.1](releases/v1.0.1.md)、[v1.0.0](releases/v1.0.0.md)、[v0.3.10](releases/v0.3.10.md)、[v0.3.9](releases/v0.3.9.md)、[v0.3.8](releases/v0.3.8.md)、[v0.3.7](releases/v0.3.7.md)、[v0.3.6](releases/v0.3.6.md)、[v0.3.5](releases/v0.3.5.md)、 [v0.3.4](releases/v0.3.4.md)、 [v0.3.3](releases/v0.3.3.md)、 [v0.3.2](releases/v0.3.2.md)、 [v0.3.1](releases/v0.3.1.md)、[v0.3.0](releases/v0.3.0.md)、[v0.2.16](releases/v0.2.16.md)、[v0.2.15](releases/v0.2.15.md)、[v0.2.14](releases/v0.2.14.md)、[v0.2.13](releases/v0.2.13.md)、[v0.2.12](releases/v0.2.12.md)、[v0.2.11](releases/v0.2.11.md)、[v0.2.10](releases/v0.2.10.md)、[v0.2.9](releases/v0.2.9.md)、[v0.2.8](releases/v0.2.8.md)、[v0.2.7](releases/v0.2.7.md)、[v0.2.6](releases/v0.2.6.md)、[v0.2.5](releases/v0.2.5.md)、[v0.2.4](releases/v0.2.4.md)、[v0.2.3](releases/v0.2.3.md)、[v0.2.2](releases/v0.2.2.md)、[v0.2.1](releases/v0.2.1.md)、[v0.2.0](releases/v0.2.0.md)、[v0.1.9](releases/v0.1.9.md)、[v0.1.8](releases/v0.1.8.md)、[v0.1.7](releases/v0.1.7.md)、[v0.1.6](releases/v0.1.6.md)、[v0.1.5](releases/v0.1.5.md)、[v0.1.4](releases/v0.1.4.md)、[v0.1.3](releases/v0.1.3.md)、[v0.1.2](releases/v0.1.2.md)。

需求超时拆解、部分任务恢复和队列空唤醒抑制见 [需求恢复契约](engineering/REQUIREMENT-RECOVERY.md) 与 [设计依据](design/2026-10-27-requirement-recovery.md)。

Profile 凭证继承与异常可见性见 [设计依据](design/2026-10-25-profile-credentials-errors.md)、[创建 profile](engineering/PROFILE-CREATE.md) 和 [执行异常反馈](engineering/EXECUTION-ERRORS.md)。

DSH 的统一创建表单、独立标识、配置继承及发布回滚见 [DSH 独立 profile 创建](design/2026-11-02-dsh-profile-create.md)。

Hermes/DSH 成对填写模型与供应商、来源带入和 Codex 界面规则见 [模型供应商字段组](design/2026-11-02-profile-provider-pair.md)。

成员候选的配置识别、失效登记过滤与历史保留规则见 [成员候选识别](engineering/PROFILE-CREATE.md#成员候选识别)。

项目成员更多菜单、移出与状态保留契约见 [项目成员移除](engineering/PROJECT-MEMBER-REMOVAL.md)。

访问认证、成员凭据及需求终态门禁见 [访问控制契约](engineering/ACCESS-CONTROL.md)。

当前系统说明从 [ENGINEERING.md](engineering/ENGINEERING.md) 开始，源码安装从 [RELEASE-GUIDE.md](guides/RELEASE-GUIDE.md) 开始。本索引收录版本化需求、设计、工程和使用文档，文件名中的日期用于定位专题。

## 需求与设计

启动入口、桌面快捷方式、页面复用和重启/升级后的自动刷新见 [启动与刷新设计](design/2026-10-26-startup-ui.md)。

桌面快捷方式的四顶点三棱锥图形、多尺寸资源与安装引用见 [桌面图标](ui-spec/DESKTOP-ICON.md)。

| 文档 | 内容 |
| --- | --- |
| [文档目录要求](requirements/DOCUMENT-LAYOUT.md) | 分类、Git、报告与存量资料整理 |
| [协作基础需求](requirements/REQUIREMENTS-V2.md) | 项目中心、话题与上下文 |
| [脚手架与模板](requirements/PROJECT-SCAFFOLD-DESIGN.md) | 创建导入、身份角色、文件与初始化 |
| [安装与升级需求](requirements/RELEASE-INSTALL-DESIGN-2026-10-16.md) | 安装、启停、配置与文件保护 |
| [产品原型模板需求](requirements/2026-10-20-product-prototype.md) | 四角色、UX、交互原型和成果目录 |
| [算法研发模板需求](requirements/2026-10-21-algorithm-template.md) | 四角色、算法方案、实验复现和报告交付 |
| [测试项目模板需求](requirements/2026-10-21-testing-template.md) | PRD 与原型、三角色、用例脚本联动及报告交付 |
| [MCP API 需求](requirements/2026-10-20-mcp-api-runtime.md) / [配置设计](design/2026-10-20-mcp-config-scope.md) | 运行时配置及身份隔离 |
| [角色名称字符校验](requirements/2026-10-31-role-name-validation.md) | 不可见字符过滤、按名称筛选与派单 |
| [协作设计依据](design/DESIGN-NOTES.md) / [配置职责](design/PROJECT-CONFIG-INVENTORY-2026-09-23.md) | 会话、持久知识和配置边界 |
| [Codex 驱动设计](design/CODEX-DRIVER-DESIGN-2026-09-29.md) | 宿主、Bot 与项目成员分层 |
| [DeepSeek Harness 接入需求](requirements/2026-10-31-dsh-integration.md) / [设计](design/2026-10-31-dsh-integration.md) | dsh 第三运行时、headless 接入、认证与会话契约 |
| [DSH 刷新与会话误判修复](requirements/2026-11-01-dsh-refresh-fix.md) | 新增 DSH 成员刷新 500 及会话异种绑定误判 |
| [队列饥饿与自发执行状态修复](requirements/2026-11-02-wake-busy-observation.md) / [设计](design/2026-11-02-wake-busy-observation.md) | 网关原生忙闲预检查、按会话保序调度与 /thinking 自发执行展示 |
| [进程查询兼容性](design/2026-10-25-process-query.md) | Windows 进程探测、三态保护与依赖交付 |
| [维护代码命名空间](design/2026-10-25-maintenance-namespace.md) | Hermes 包共存、命令入口与独立安装器 |
| [常驻执行后端方案](design/SERVE-RESIDENT-SOLUTION-2026-10-08.md) | 方案与实施前验证条件 |
| [网关取消与清理方案](design/2026-10-28-hermes-gateway-cancel-cleanup.md) | 执行终态与清理分离、取消有界、清理可恢复 |
| [规则维护边界](design/bot-group-copy-edit-checklist.md) | 提示词、AGENTS、角色参考及成员查询职责 |
| [模板管理支持职责与重复返修触发](design/2026-11-02-template-management-support.md) | 六模板角色职责增量、管理行为正文、审查要求去重及 L2 话题触发提示词 |
| [维护经验](PITFALLS.md) | 调度、身份、前端与生命周期边界 |

## 工程与运行

数据库、签名、宿主 home、连接池后台线程和受控测试入口见 [运行时测试隔离](engineering/TEST-RUNTIME-ISOLATION.md)。

| 文档 | 内容 |
| --- | --- |
| [工程说明](engineering/ENGINEERING.md) | 子系统、身份、数据、接口、调度、授权和生命周期 |
| [进程查询](engineering/PROCESS-QUERY.md) | Hermes、Codex、MCP 共享查询接口及部署验证 |
| [发布指南](guides/RELEASE-GUIDE.md) | 安装、配置、正式 Release 升级与恢复 |
| [Web 升级](engineering/WEB-UPGRADE.md) | 关于检查、升级确认、独立进程与失败恢复 |
| [部署边界](guides/DEPLOY.md) | 本机身份信任、反代与外部访问 |
| [服务重启](engineering/SERVICE-RESTART-2026-10-17.md) | 页面入口、120 秒排空、进程树收尾、脚本与回执 |
| [浏览器生命周期](engineering/BROWSER-LIFECYCLE-2026-10-16.md) | 资源登记、归属、IPC 回收及验证 |
| [停机隔离](engineering/SHUTDOWN-ISOLATION-FIX-2026-10-17.md) | 实例绑定、升级回滚隔离与停机失败处理 |
| [Windows BAT](engineering/WINDOWS-BAT-COMPATIBILITY-2026-10-17.md) | 编码、换行、参数和退出码 |
| [测试索引](../scripts/TEST_INDEX.md) | Python、Node、Chromium、MCP 及现场探针入口 |
| [维护工具](../tools/README.md) | 安装、发布、升级、服务启停与身份修复 |
| [维护模块](engineering/MAINTENANCE-MODULES.md) | engine.maintenance 导入、旧布局升级与宿主隔离 |
| [升级清单](engineering/UPGRADE-MANIFEST-SEMANTICS-2026-10-17.md) | 文件归属、冲突保护及恢复 |
| [临时目录污染](engineering/HERMES-TMP-PATH-INVESTIGATION-2026-10-17.md) | Windows 环境变量边界与处理方法 |
| [重复拆解边界](engineering/REQ97-DUPLICATE-DECOMPOSE-ROOTCAUSE-2026-09-30.md) | 并发控制及现行授权依据 |

## 消息、调度与宿主

| 文档 | 内容 |
| --- | --- |
| [MCP 接入与契约](../mcp/README.md) | Codex/Hermes 成员接入、配置示例、群聊工具与任务权限 |
| [消息注入](design/MESSAGE-INJECTION-DESIGN-2026-09-27.md) | pending 快照、正文注入、预算降级与分页 |
| [多行参数传输](engineering/HERMES-ARGUMENT-TRANSPORT-2026-10-17.md) | Windows Hermes 原生入口 |
| [消息执行归属](engineering/BOT-MESSAGE-EXECUTION.md) | 消息与具体运行的关联 |
| [斜杠命令](design/SLASH-COMMAND-DESIGN-2026-09-27.md) | 会话重置、停止、纠偏与分层回执 |
| [steer 网关纠偏接入](design/2026-10-30-steer-transport.md) | /steer 运行中纠偏的网关 session.steer 传输通道与回执映射 |
| [Codex 配置目录](guides/CODEX-PROFILE-HOMES.md) | 独立 home、发现、入组与目录授权 |
| [Codex 内联指令](engineering/REQ100-INLINE-INSTRUCTIONS-IMPLEMENTATION-2026-10-08.md) | 首次及续会话的协作规则、项目信息与命令预算 |
| [任务说明契约](engineering/TASK-BRIEF-CONTRACT.md) | 发布、依赖、交接与领取门禁 |
| [需求拆解](design/DECOMPOSE-AUTH-REDESIGN-2026-10-11.md) | 项目授权、拆解占用、幂等及完成提交 |
| [需求字段](engineering/REQ99-REQUIREMENT-FIELDS-2026-09-30.md) / [拆解门禁](engineering/REQ99-DECOMPOSITION-GATE-2026-10-08.md) | 字段、来源校验、未决事项和事务 |
| [chat/work 工具边界](engineering/REQ98-CHAT-TASK-GUARD-2026-09-30.md) | 讨论、拆解与执行工具权限 |

## 项目、团队与工作区

| 文档 | 内容 |
| --- | --- |
| [项目配置](engineering/PROJECT-CONFIGURATION.md) | 项目身份、角色、权限、目录、规则同步 |
| [接入与就绪](engineering/REQ101-PROJECT-ENTRY-2026-10-10.md) / [导入接口](engineering/REQ102-PROJECT-IMPORT-2026-10-10.md) | 稳定身份、就绪状态、目录与团队登记 |
| [新建与导入向导](engineering/PROJECT-SETUP-WIZARD-2026-10-14.md) | 七步交互、预览与提交 |
| [向导清理与迁移](engineering/PROJECT-SETUP-CLEANUP-2026-10-15.md) | 普通目录、历史结构化配置和恢复边界 |
| [导入基础交互](engineering/IMPORT-WIZARD-2026-10-13.md) | 导入与团队配置 |
| [导入模板补充](engineering/IMPORT-TEMPLATE-SUPPLEMENT-2026-10-14.md) | 模板补文件 |
| [规则编辑](engineering/IMPORT-AGENTS-EDITOR-2026-10-14.md) | 向导内 AGENTS 编辑 |
| [场景模板](engineering/REQ104-SCENARIO-TEMPLATES-2026-10-10.md) | 软件研发、产品调研、内容写作、产品原型设计、算法研发和测试项目模板 |
| [产品原型模板](engineering/PRODUCT-PROTOTYPE-TEMPLATE.md) | 四角色分工、研究与设计、HTML 原型、评审返修和用户验收 |
| [算法研发模板](engineering/ALGORITHM-TEMPLATE.md) | 文献、算法方案与实验计划、用户管理工程目录、实验记录和最终报告 |
| [测试项目模板](engineering/TESTING-TEMPLATE.md) | 产品依据、用例脚本映射与维护、独立测试报告及角色参考 |
| [模板工程基线](guides/TEMPLATE-ENGINEERING-BASELINE-2026-10-13.md) | 生成文件及工程约定 |
| [文档与测试报告](guides/DOCUMENT-STORAGE.md) | docs 分类、Git 版本管理、主目录共享报告与工作区交接 |
| [模板测试夹具](guides/TEMPLATE-TEST-FIXTURES.md) | 隔离测试和模板验证入口 |
| [软件角色](guides/SOFTWARE-ROLES-2026-10-14.md) / [模板负责人](engineering/TEMPLATE-OWNER-ROLES-2026-10-16.md) / [调研负责人](engineering/RESEARCH-PROJECT-OWNER-2026-10-16.md) | 模板分工和负责人边界；版本以模板 manifest 为准 |
| [工作区资源](engineering/WORKSPACE-RESOURCES-2026-10-14.md) / [资源入口](engineering/WORKSPACE-RESOURCE-ENTRY-2026-10-15.md) | 服务端口、浏览器与测试数据目录 |
| [项目移除](engineering/PROJECT-REMOVAL-2026-10-14.md) | 逻辑移除、占用检查和重新导入 |
| [目录选择](engineering/DIRECTORY-PICKER.md) | 网页目录导航及权限 |
| [Profile 编辑](engineering/PROFILE-EDITOR.md) / [Profile 创建](engineering/PROFILE-CREATE.md) | 双宿主配置、备份、冲突与入组 |
| [统一模型编辑](engineering/UNIFIED-MODEL-EDITOR.md) / [项目模型](engineering/PROJECT-MEMBER-MODELS-2026-10-11.md) | 项目覆盖与全局配置、Hermes 下次唤醒换模、失败提醒与重试。[四轮原生回归](../scripts/TEST_INDEX.md#hermes-项目成员换模) |

## 前端交互与内容

应用设置、自动更新检查、角色影响提示与成员启停见 [应用设置](engineering/APP-SETTINGS.md)。

| 文档 | 内容 |
| --- | --- |
| [前端模块](../frontend/README.md) | SPA 模块与验证入口 |
| [UI 规范](ui-spec/UI-SPEC.md) | 本项目主题变量、布局、组件状态与验证要求 |
| [刷新范围](engineering/FRONTEND-REFRESH.md) / [固定控件](engineering/FIXED-PANEL-CONTROLS.md) | 增量渲染、选区、草稿与滚动 |
| [消息导航](engineering/MESSAGE-NAVIGATION.md) | @ 提醒、跳转与已读持久化 |
| [缓存与背景](engineering/BROWSER-CACHE-LIFECYCLE-2026-10-17.md) | 推理缓存期限/预算、服务端背景 |
| [连接灯](engineering/CONNECTION-INDICATOR-2026-10-17.md) / [气泡颜色](engineering/BUBBLE-COLOR-2026-10-17.md) | 连接状态与主题 |
| [图片附件](engineering/IMAGE-ATTACHMENTS.md) | 上传、保存、读取和预览 |
| [话题创建幂等](engineering/THREAD-CREATION-IDEMPOTENCY-2026-10-14.md) | 重复请求、刷新和恢复 |
| [需求详情](engineering/REQ99-REQUIREMENT-DETAILS-2026-10-08.md) | 需求展示与操作 |
| [成员卡片](engineering/MEMBER-CARD-LAYOUT-2026-10-15.md) / [角色下拉](engineering/MEMBER-ROLE-DROPDOWN-2026-10-15.md) / [负责人展示](engineering/PROJECT-OWNER-ROLE-UI-2026-10-15.md) | 项目成员界面 |
| [空消息状态](engineering/MESSAGE-EMPTY-STATE-2026-10-15.md) / [错误弹窗](engineering/ALERT-DIALOG.md) | 空态与失败反馈 |

## 维护约定

新专题登记到本索引，调整行为时同步更新对应技术契约。需求在 `requirements/`，方案在 `design/`，UI 规范在 `ui-spec/`，工程契约在 `engineering/`，使用维护说明在 `guides/`。维护经验见 [PITFALLS.md](PITFALLS.md)。审查与验收结论写入任务节点，执行证据写入项目主目录测试报告，具体位置见 [存放约定](guides/DOCUMENT-STORAGE.md)。
