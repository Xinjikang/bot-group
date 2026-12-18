"""串行队列 worker + 看门狗。

- 队列 worker：轮询 wake_jobs 表 queued 状态，逐个 deliver（发唤醒信号），标记 done/failed。
- 串行语义：同 profile 同 kind 在 queued/running 时不重复入队（partial unique index 保证），
  所以同一 profile 同 kind 同时只有一个 job 在跑。
- 看门狗：running 超过 3600s 的 job 标记 killed（防 deliver 卡死；kill 不碰 inbox）。

唤醒是 fire-and-forget（API server / subprocess 都是发完即返回），bot 进程由 gateway
管理，引擎不持有进程句柄。bot 是否真正干完活，由 scanner 的「挂死重投」兜底。
"""

from __future__ import annotations

import json
import logging
import time

from . import db, wake

logger = logging.getLogger(__name__)

WATCHDOG_TIMEOUT_SECONDS = 3600  # 量纲=排空时长，可配置
CHAT_CONTEXT_SECONDS = 600  # chat 执行上下文窗口（防误开工运行时校验事实源）。
# 此窗口约等于一次话题讨论的执行时长（读取话题、思考、回复，分钟级），
# 不是看门狗的排空时长。3600 会把 work/chat 并行变成互斥一小时（进过话题的 bot 一小时内
# 领不了活），阻碍 work/chat 并行执行。600s 为保守上限：多数讨论几分钟内
# 完成，真有长讨论（超10分钟仍在跑）时宁可漏挡一次误开工（还有工具集/信号层兜底），
# 不可误锁一小时的活。


def _mark(conn, job_id: int, status: str, detail: str = "", exit_code=None) -> None:
    conn.execute(
        "UPDATE wake_jobs SET status=?, detail=?, exit_code=?, ended_at=? WHERE id=? AND status='running'",
        (status, detail, exit_code, db.now_iso(), job_id),
    )
    conn.commit()


def _profile_disabled(conn, project: str, profile: str) -> bool:
    """未加入、停用或删除的成员均不能投递。"""
    from .router import _profile_active
    return not _profile_active(conn, project, profile)


def _discard_queued(conn, job_id: int, detail: str) -> None:
    conn.execute(
        "UPDATE wake_jobs SET status='done',detail=?,ended_at=? WHERE id=? AND status='queued'",
        (detail, db.now_iso(), job_id),
    )
    conn.commit()


def _relay_node_gate(conn, candidate) -> tuple[str, list[int]]:
    """req#168 节点闸门：远程 relay 成员的派发前置判定。

    返回 (status, mention_ids)：
    - 'go'：非远程节点，或在线且未达并发上限——原判定链继续。
    - 'hold'：节点离线或达并发上限——continue 保留 queued（绝不 _discard_queued，
      活不能丢）。离线且发言位仍有效时对快照内点名 upsert offline_waiting。
    - 'expire'：离线且发言位已失效——从未提交的点名标 offline_expired，
      原判定链继续（superseded topic turn 丢弃是正确的，活已由点名记录承担）。

    容量按 hermes_executions.state != 'terminal' 计数、receipt 终态释放（首版成员级）。
    """
    from . import relay
    from . import wake as wake_module
    node = relay.read_node(conn, candidate["profile"], include_removed=True)
    if node is None:
        return "go", []
    if node['removed']:
        return "removed", []
    # req#173 切换状态机：切换中暂停派发——不投递、不记 offline_waiting、
    # 不标 expired、不触发任务重试/告警（动作驱动，恢复派发由切换完成清除
    # 切换态触发）。切换期间同一条点名最多执行一次：hold 保留 queued，
    # 切换完成后闸门放行投递。
    if node["switch_state"] == "switching":
        return "hold", []
    mention_ids = [m["message_id"] for m in
                   wake_module._snapshot_pending(conn, candidate["profile"], candidate["kind"],
                                                 candidate["thread_id"], candidate["project"])]
    online = relay.is_online(conn, candidate["profile"])
    if online and not relay.at_capacity(conn, candidate["profile"]):
        return "go", mention_ids
    if not online:
        if candidate["kind"] == "chat" and candidate["thread_id"] is not None:
            thread = conn.execute(
                "SELECT status,turn_profile,project,members FROM threads WHERE id=?",
                (candidate["thread_id"],)).fetchone()
            valid_turn = (thread is not None and thread["status"] == "open"
                          and thread["turn_profile"] == candidate["profile"]
                          and thread["project"] == candidate["project"]
                          and candidate["profile"] in json.loads(thread["members"] or "[]"))
            if valid_turn:
                # 发言位仍有效：窄口径记「等待成员上线」，唯一键幂等只显示一条
                for message_id in mention_ids:
                    relay.upsert_offline_mention(conn, message_id=message_id,
                                                 member=candidate["profile"],
                                                 project=candidate["project"],
                                                 thread_id=candidate["thread_id"])
                return "hold", mention_ids
            # 发言位已失效：从未提交的点名标 expired，活交给原判定链丢弃
            relay.expire_mentions(conn, member=candidate["profile"], message_ids=mention_ids)
            return "expire", mention_ids
        # 离线点对点派活：保留 queued，等成员上线（不做 adapter outbox）
        return "hold", mention_ids
    # 在线但达并发上限：保留 queued（首版成员级可判忙闲）
    return "hold", mention_ids


def process_one(conn) -> bool:
    """取一个 queued job 并 deliver。返回是否处理了 job。"""
    from . import project_readiness, relay
    job = None
    for candidate in conn.execute("SELECT * FROM wake_jobs WHERE status='queued' ORDER BY id").fetchall():
        # 停用者不投递（规格 27.3 第 6 点 + req#27 按项目维度）：存量 job 也不许
        # 把已停用的 bot 叫醒。丢弃不投递、留审计（不改任何业务数据）。
        if _profile_disabled(conn, candidate["project"], candidate["profile"]):
            _discard_queued(conn, candidate["id"], "profile disabled")
            continue
        if not project_readiness.is_ready(conn, candidate['project']):
            continue
        # req#168 节点闸门：远程 relay 成员离线/达并发上限 → hold 保留 queued
        #（绝不 _discard_queued）；离线且发言位仍有效记 offline_waiting。
        gate, mention_ids = _relay_node_gate(conn, candidate)
        if gate == "removed":
            _discard_queued(conn, candidate["id"], "remote node deleted")
            continue
        if gate == "hold":
            continue
        if candidate["kind"] == "chat" and candidate["thread_id"] is not None:
            thread = conn.execute("SELECT status,turn_profile,project,members,round,turn_parent_id FROM threads WHERE id=?", (candidate["thread_id"],)).fetchone()
            if thread is None or thread["status"] != "open" or (
                thread["turn_profile"] != candidate["profile"] or
                thread["project"] != candidate["project"] or
                candidate["profile"] not in json.loads(thread["members"] or '[]')
            ):
                _discard_queued(conn, candidate["id"], "superseded topic turn")
                continue
            # req#189 返修：投递前核对发言位有效性——@ 边看父消息未撤回，普通
            # 发言位看该轮次仍有可见用户输入。失效则本次不投递，条件释放发言位
            # 并重排。仅作废失效锚点，不按空快照吞掉正常发言轮次。
            if thread["turn_parent_id"] is not None:
                prow = conn.execute("SELECT retract_by FROM messages WHERE id=?",
                                    (thread["turn_parent_id"],)).fetchone()
                stale_turn = prow is None or prow["retract_by"]
            else:
                from . import router as _router
                stale_turn = not _router._root_turn_viable(conn, candidate["thread_id"], thread["round"])
            if stale_turn:
                from . import router as _router
                from . import topic_dispatch as _topic_dispatch
                _router._release_turn(conn, candidate["thread_id"], candidate["profile"],
                                      parent_id=thread["turn_parent_id"], round_no=thread["round"])
                _topic_dispatch.schedule(conn, candidate["thread_id"], None)
                _topic_dispatch.changed.set()
                _discard_queued(conn, candidate["id"], "turn parent retracted")
                continue
            if candidate["trigger"].startswith("recover:chat:"):
                parent = thread["turn_parent_id"]
                expected = f"recover:chat:{thread['round']}:{parent if parent is not None else 'root'}"
                if candidate["trigger"] != expected:
                    _discard_queued(conn, candidate["id"], "superseded topic recovery")
                    continue
        if candidate['detail'] == 'workspace_wait':
            from fastapi import HTTPException
            from .project_workspaces import launch_directory
            try:
                launch_directory(conn, candidate['project'], candidate['profile'])
            except HTTPException:
                continue
        from . import hermes_delegations, hermes_gateway, hermes_task_recovery
        if hermes_task_recovery.holds_wake(conn, candidate):
            continue
        remote_message = candidate['kind'] == 'work' and (
            bool(mention_ids) or (candidate['trigger'] in ('@msg', 'scan:group')
                                  and relay.read_node(conn, candidate['profile']) is not None))
        recovery = None if remote_message else hermes_task_recovery.candidate(conn, candidate)
        if recovery is not None:
            # Keep the original wake until the session appends a task node.
            # A blocked B session is skipped without occupying other members' jobs.
            if hermes_task_recovery.reserve(conn, candidate, recovery):
                hermes_gateway._start_worker(recovery[0]['execution_id'])
                return True
            continue
        direct_wait = (candidate['kind'] == 'work'
                       and hermes_delegations.direct_wait(conn, candidate['profile'], candidate['project'],
                                                         candidate['trigger_msg_id']))
        if not direct_wait:
            busy = wake.session_busy(candidate["profile"], candidate["kind"], candidate["thread_id"], candidate["project"])
            from . import scheduling_diagnostics
            scheduling_diagnostics.record(conn, candidate)
            if busy:
                continue
        if candidate['kind'] == 'chat' and wake.topic_busy(conn, candidate['thread_id'], candidate['project']):
            continue
        job = candidate
        break
    if job is None:
        return False

    # Recheck topic eligibility inside the atomic claim; session_busy may have
    # yielded while another connection advanced the turn or removed a member.
    cur = conn.execute(
        "UPDATE wake_jobs SET status='running', started_at=? WHERE id=? AND status='queued' "
        "AND EXISTS (SELECT 1 FROM projects p WHERE p.name=wake_jobs.project AND p.archived=0 AND p.readiness_status='ready') "
        f"AND (profile='{db.BUILTIN_USER_PROFILE}' OR EXISTS (SELECT 1 FROM project_members pm JOIN members m ON m.profile=pm.profile "
        "WHERE pm.project=wake_jobs.project AND pm.profile=wake_jobs.profile AND pm.active=1)) "
        "AND (kind!='chat' OR thread_id IS NULL OR EXISTS ("
        "SELECT 1 FROM threads t WHERE t.id=wake_jobs.thread_id AND t.status='open' "
        "AND t.turn_profile=wake_jobs.profile AND t.project=wake_jobs.project "
        "AND EXISTS (SELECT 1 FROM json_each(t.members) m WHERE m.value=wake_jobs.profile) "
        "AND (wake_jobs.trigger NOT LIKE 'recover:chat:%' OR wake_jobs.trigger="
        "'recover:chat:' || t.round || ':' || COALESCE(t.turn_parent_id,'root'))))",
        (db.now_iso(), job["id"]),
    )
    if cur.rowcount == 0:
        if not project_readiness.is_ready(conn, job['project']):
            conn.commit()
            return False
        # The UPDATE holds the write transaction until stale queued work is
        # retired. Already claimed/cancelled rows retain their existing state.
        _discard_queued(conn, job["id"], "superseded topic turn")
        return False
    if job["trigger"].startswith("recover:chat:"):
        # Waiting for the old process (or an uncertain process query) must not
        # consume the recovered bot's response window.
        conn.execute("UPDATE threads SET turn_wake_at=? WHERE id=?", (db.now_iso(), job["thread_id"]))
    conn.commit()

    try:
        # thread_id/project 列（schema 迁移同批）——列未存在时 .keys 容错
        _keys = job.keys()
        _tid = job["thread_id"] if "thread_id" in _keys else None
        _proj = job["project"] if "project" in _keys else "xjk"
        # req#82：need_reply 不再经信号全局后缀透传（已废弃），trigger_msg_id 只做
        # 注入正文里的触发消息标注；回复要求由注入正文逐条按 effective_need_reply 承载。
        _trigger_msg_id = job["trigger_msg_id"]
        from . import task_retry
        task_id = (int(job['trigger'].split(':')[-1])
                   if not direct_wait and not remote_message and job['trigger'].startswith('retry:task:') else None)
        bound_task = (task_retry.select_task(conn, job['profile'], _proj, task_id)
                      if job['kind'] == 'work' and not direct_wait and not remote_message else None)
        if not direct_wait and not remote_message and job['kind'] == 'work' and (job['trigger'] == 'scan:task' or job['trigger'].startswith('retry:task:')) and bound_task is None:
            _mark(conn, job['id'], 'cancelled', 'No published complete task remains eligible')
            return True
        if job['kind'] == 'work' and job['trigger'] in ('scan:req', '@msg', 'scan:group') and bound_task is None:
            pending = wake._snapshot_pending(conn, job['profile'], 'work', _tid, _proj)
            if not pending and not wake._requirement_signal(conn, job['profile'], 'work', _proj):
                _mark(conn, job['id'], 'cancelled', 'No actionable requirement, unread message or eligible task remains')
                return True
        result = wake.deliver(job["profile"], job["kind"], thread_id=_tid, project=_proj,
                              trigger_msg_id=_trigger_msg_id, job_id=job['id'], task_id=task_id or bound_task)
        current = conn.execute('SELECT status FROM wake_jobs WHERE id=?', (job['id'],)).fetchone()
        if current is None or current['status'] == 'cancelled':
            return True
        if result.get('workspace_wait'):
            conn.execute("UPDATE wake_jobs SET status='queued', started_at=NULL, detail='workspace_wait' "
                         "WHERE id=? AND status='running'", (job['id'],))
            conn.commit()
        elif result.get("busy"):
            conn.execute("UPDATE wake_jobs SET status='queued',started_at=NULL WHERE id=?", (job["id"],))
            conn.commit()
        elif result.get("ok"):
            # chat 唤醒投递成功：记执行上下文窗口（防误开工运行时校验的事实源——
            # running 只是投递窗口，bot 真正执行在 job done 之后，须用宽限窗口覆盖）
            if job["kind"] == "chat":
                until = db.now_iso(seconds_offset=CHAT_CONTEXT_SECONDS)
                conn.execute(
                    "UPDATE wake_jobs SET chat_context_until=? WHERE id=?",
                    (until, job["id"]),
                )
            # req#168：离线点名按「实际注入的目标点名」与「同一 submission 的
            # 回执」结算（manager node1977 ② + node1981 ①）——admitted（receipt
            # 已受理）且有 submission_id 才标 submitted；未决（pending
            # reconciliation）保留 waiting 并持久关联 submission_id 供后续
            # 权威回执结算（apply_receipt → settle_by_submission），收口跳过
            # 已尝试但未决者。
            injected_ids = result.get("injected_message_ids") or []
            submission_id = result.get("submission_id")
            if injected_ids and result.get("admitted") is True and submission_id:
                relay.mark_submitted(conn, message_ids=injected_ids,
                                     member=job["profile"],
                                     submission_id=submission_id)
            elif injected_ids and submission_id:
                relay.attach_submission(conn, message_ids=injected_ids,
                                        member=job["profile"],
                                        submission_id=submission_id)
            # req#58：心跳归属不再写 last_wake_kind/last_wake_thread_id——判活事实源
            # 已改为心跳槽的 thread_id（MCP beat 时按会话报，heartbeat.active_entries
            # 按槽粒度输出），DB last_wake 关联是 profile 级单一归属、同 profile 双话题
            # 并行时会把 A 话题心跳替 B 话题气泡背书，已废弃删除。last_wake 两列保留在
            # schema 里（删列需重建表、风险大于收益），但不再读写。
            _mark(conn, job["id"], "done", result.get("detail", ""))
        else:
            _mark(conn, job["id"], "failed", result.get("detail", ""), exit_code=1)
            if not result.get('failure_handled') and not wake._shutting_down.is_set():
                task_retry.finish(job['profile'], _proj, bound_task, f"queue:{job['id']}",
                                  result.get('detail', 'delivery failed'), job_id=job['id'])
    except Exception as exc:  # noqa: BLE001
        logger.exception("deliver job %s failed", job["id"])
        _mark(conn, job["id"], "failed", str(exc), exit_code=1)
        if 'bound_task' in locals() and not wake._shutting_down.is_set():
            task_retry.finish(job['profile'], _proj, bound_task, f"queue:{job['id']}", str(exc), job_id=job['id'])
    return True


def watchdog(conn) -> int:
    """把 running 超过 WATCHDOG_TIMEOUT_SECONDS 的 job 标记 killed。返回 kill 数。"""
    cutoff = db.now_iso()
    # 用 started_at 字符串比较不可靠，改用时间戳：直接查 running 且 started_at 早于阈值
    rows = conn.execute(
        "SELECT id, started_at FROM wake_jobs WHERE status='running'"
    ).fetchall()
    killed = 0
    now = time.time()
    for r in rows:
        started = r["started_at"]
        if not started:
            continue
        try:
            t = time.mktime(time.strptime(started, "%Y-%m-%dT%H:%M:%S"))
        except ValueError:
            continue
        if now - t > WATCHDOG_TIMEOUT_SECONDS:
            _mark(conn, r["id"], "killed", "hang watchdog 3600s")
            killed += 1
    return killed


def run_forever(stop_event) -> None:
    """队列 worker 主循环（后台线程）。"""
    while not stop_event.is_set():
        if wake._shutting_down.is_set():
            stop_event.wait(0.1)
            continue
        conn = db.get_connection()
        try:
            processed = process_one(conn)
            watchdog(conn)
        except Exception:  # noqa: BLE001
            logger.exception("queue worker tick error")
        finally:
            conn.close()
        # 有活就快转，没活就慢等
        stop_event.wait(0.5 if processed else 2.0)
