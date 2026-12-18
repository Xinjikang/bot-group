# 消息撤回可见性缺陷修复设计

日期：2026-12-18
需求编号：189
范围：engine/（后端，引擎撤回链路与收件箱读取）

## 1. 缺陷现象与证据

修复前，消息撤回后，Bot 仍可通过 `group_get_thread`（话题历史）与 `group_read_inbox`（收件箱）读取原文，已排队的任务也可能继续唤醒成员。

## 2. 根因（代码查证，已确认）

1. **撤回只标消息、不处理收件箱**：`POST /message/{id}/retract`（engine/api.py:2731）只执行 `UPDATE messages SET retract_by/retract_at` 并发布 message.retracted 事件，不处理 inbox 表中该消息已投递的 pending 行。
2. **话题历史读取不过滤**：`GET /thread`（engine/api.py:2468，group_get_thread 走的路径）2478 行按 thread_id 直接 `SELECT * FROM messages`，无 retract_by 过滤——bot 读话题历史必然拿到已撤回消息的原文（本次事故的实际读取路径）。
3. **收件箱读取不过滤**：`GET /inbox`（engine/api.py:2316）主查询（2400-2411 行）与未读计数查询（2427-2436 行）的 WHERE 无 `m.retract_by IS NULL` 条件。
4. 已带过滤的路径（保留不动）：唤醒注入快照 `wake._snapshot_pending`（engine/wake.py:514/523）、消息列表读取（engine/api.py:2622，/messages 类路径）、扫描器（engine/scanner.py:108）、hermes_delegations.py:361。

## 3. 修复方案

1. **读取层过滤**：`GET /thread` 消息查询与 `GET /inbox` 主查询、两个未读计数查询补 `AND m.retract_by IS NULL`——已撤回消息不再从话题历史与收件箱返回，未读计数同步扣除。
2. **撤回链路清理**：post_message_retract 在标记消息的同一写事务内，将该消息所有 status='pending' 的 inbox 行置为 seen（撤回即视为无需处理，与「发言即已读」语义一致），堵住存量 pending 行。
3. **注入路径复核**：确认唤醒注入正文的实际来源；wake._snapshot_pending 已有过滤，若实测仍能注入已撤回消息，须定位注入链中未过滤的路径并补上过滤（待复核项，修复时以实际代码路径为准）。

## 4. 边界与约束

- 已注入 bot 会话上下文（Hermes 会话历史）的原文无法收回，属既有能力边界；本修复保证撤回后**后续读取与注入**不再出现原文。
- 前端历史接口（/messages 类）已有 retract_by 过滤（api.py:2622），本修复不动前端。
- messages 表 append-only 红线不变：撤回仍只写 retract_by/retract_at 标记列，绝不 UPDATE content。
- 撤回消息的附件与已读标记不改变。

## 5. 验收要点

1. 撤回一条话题消息后，bot 调用 group_get_thread 与 group_read_inbox 均不再返回该消息（原文不可见）——本次事故复现路径（group_get_thread 读话题历史）列为必测项。
2. 撤回后 bot 被新唤醒时，注入正文不含该消息。
3. 撤回后 pending 未读计数减少，不再产生「已撤回消息」相关的唤醒或空转。
4. 撤回点对点消息与话题消息两条路径均生效。
5. 未撤回消息的收发、读取、唤醒行为与改动前一致（回归）。
6. 前端刷新后该消息从话题历史消失（既有行为保持）。
