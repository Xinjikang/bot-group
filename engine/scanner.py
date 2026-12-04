"""周期扫描器（180s，req#30：300→180）——五来源，产出 wake_jobs（同队列、同去重）。

1. 群消息：inbox 有 pending 未读的成员（点对点与话题消息都算）。
2. 任务池（只读不写）：可领（pending + next_bot 匹配 + 前置依赖均 done）/
   催办（claim 后 2h 无 node）/ 挂死重投。饥饿 >24h 只标红（不打扰人）。
3. 话题静默：open 话题 last_active_at 超时（默认 30min）→ 唤醒发起者评估收口。
4. 话题全员弃权：open 话题某轮全员 pass/弃权 → 暂停自动讨论。
5. 需求拆解：status=open 且待拆（decompose_state=pending）或拆解中超时（decomposing 且
   decompose_expires_at 过期）的需求 → 按项目确定性选一名 task.create 授权成员唤醒；
   无候选时写 gate_reason 并唤醒项目负责人。已拆完（done）/占用未超时的需求不扫。

扫描器只读任务池、只写 wake_jobs，不碰 inbox 的 seen（红线：只有 bot 自己能标 seen）。
"""

from __future__ import annotations

import json
import logging
import time

from . import db, events, router, wake
from .delivery import AWAITING_DELIVERY, effective_need_reply

logger = logging.getLogger(__name__)

SCAN_INTERVAL_SECONDS = 180
THREAD_IDLE_SECONDS = 30 * 60  # 话题静默超时，默认 30min
P2P_STALE_SECONDS = 30 * 60  # req#52 根因A：点对点 pending 超 30min 未读不再作为唤醒源
CLAIM_STALE_SECONDS = 2 * 3600  # claim 后 2h 无 node → 催办
STARVE_SECONDS = 24 * 3600  # 可领超 24h → 只标红


def _parse_ts(iso: str) -> float | None:
    try:
        return time.mktime(time.strptime(iso, "%Y-%m-%dT%H:%M:%S"))
    except (ValueError, TypeError):
        return None


def _finalize_stale_group(conn, profile: str, project: str) -> int:
    """req#82 R2：整组陈旧 → 显式 failed 终态 + 通知（不静默丢）。

    有界重投语义：pending 在 P2P_STALE_SECONDS 内由扫描器周期重投（唤醒），
    超时即停止重投。这里把「静默停止」改为「显式 failed 终态 + 通知」——
    判定粒度沿用 latest_by_recipient 的 MAX（整组，非逐条），动作终态化，
    原始消息保留（append-only 红线）。失败按 (message_id, recipient_profile)
    隔离（inbox.status='failed'），转 failed 后不再 pending，天然仅通知一次。

    返回转为 failed 的行数。
    """
    cur = conn.execute(
        "UPDATE inbox SET status='failed' "
        "WHERE profile=? AND status='pending' AND message_id IN "
        "(SELECT id FROM messages WHERE thread_id IS NULL AND project=?)",
        (profile, project),
    )
    conn.commit()
    n = cur.rowcount
    if n == 0:
        return 0
    from . import task_retry
    targets = task_retry.notification_targets(conn, project, profile)
    mentions = " ".join("@" + t for t in targets)
    report = router.route_message(
        conn,
        'engine',
        f"{mentions} {profile} 有 {n} 条点对点消息超过 30 分钟未读，"
        f"已按整组陈旧转为显式失败终态（inbox.status='failed'），不再重投。",
        "engine",
        None,
        project=project,
        need_reply=None,
    )
    events.bus.publish("message.new", {"message_id": report["message_id"],
                                       "sender": "engine", "thread_id": None, "project": project})
    return n


def scan_inbox(conn) -> int:
    """来源1：inbox 有 pending 未读的成员 → 入队唤醒。

    树模型：话题消息（thread_id 非空）只唤醒该话题
    「下一个该发言的发言位」（DFS 遍历），不是所有 pending 成员——否则扫描器
    每个周期（180s）把全体叫醒，破坏「一次只醒一个」的顺序。点对点消息（thread_id 空）
    照旧逐个唤醒被 @ 者（work）。

    只唤醒 members 表里的 bot（active=1）——user/非成员积压是死数据。
    """
    from . import router
    from . import project_readiness

    enqueued = 0
    now_ts = time.time()

    # 点对点：pending 且 thread_id 空 → 逐个唤醒（work）
    # req#27：启停按项目维度（project_members），在 Python 侧逐行判（行数少，可接受）
    # req#52 根因A：点对点 pending 加时效——但判据必须是「存在未超时效的 pending 才唤醒」
    # 使用 MAX(m.ts) 读取最新时间；MIN 在混合场景（陈旧 40min + 新鲜 1min 并存）
    # 会取到陈旧时间并跳过整组，
    # 新鲜 @ 被陈旧死行永久压制、陈旧行不唤醒又永远读不掉 → 死锁。正确语义：只要还有
    # 新鲜 @ 就唤醒（bot 上线一次拉回全部未读，陈旧行随之自然清理）；全陈旧才不唤醒
    # （陈旧行由 bot 因其他原因上线时兜底读，不让扫描器为它专打枪成永动机）。
    p2p = conn.execute(
        f"""
        SELECT i.profile, m.project, m.ts, m.mentions, m.need_reply, {AWAITING_DELIVERY} AS deliverable
        FROM inbox i
        JOIN messages m ON m.id = i.message_id
        WHERE i.status = 'pending' AND m.thread_id IS NULL AND m.retract_by IS NULL
          AND i.profile IN (SELECT profile FROM members WHERE profile != ?)
        """,
        (db.BUILTIN_USER_PROFILE,),
    ).fetchall()
    latest_by_recipient = {}
    recipients_with_new_input = set()
    for message in p2p:
        if effective_need_reply(message, message["profile"]) is None:
            continue
        key = (message["profile"], message["project"])
        if message["deliverable"]:
            recipients_with_new_input.add(key)
        latest_by_recipient[key] = max(latest_by_recipient.get(key, ""), message["ts"])
    for (profile, project), latest_ts in latest_by_recipient.items():
        if not project_readiness.is_ready(conn, project):
            continue
        r = {"profile": profile, "project": project, "latest_ts": latest_ts}
        if not router._profile_active(conn, r["project"], r["profile"]):
            continue  # 该项目内停用 → 不唤醒（req#27）
        # req#52 根因A：最新一条 pending 都超 30min（=全陈旧）→ 不唤醒；否则有新鲜 @ 就唤醒
        latest = _parse_ts(r["latest_ts"]) if r["latest_ts"] else None
        if latest is not None and now_ts - latest > P2P_STALE_SECONDS:
            # req#82 R2：整组陈旧 → 显式 failed 终态 + 通知（不静默丢）。
            from .session_adapter import _SWITCH_LOCK
            with _SWITCH_LOCK:
                if conn.execute("SELECT 1 FROM wake_jobs WHERE profile=? AND project=? AND kind='work' "
                                "AND status IN ('queued','running') AND detail='workspace_wait'",
                                (profile, project)).fetchone():
                    continue
                if wake.session_busy(profile, 'work', None, project):
                    continue
                _finalize_stale_group(conn, profile, project)
            continue
        if (profile, project) in recipients_with_new_input and wake.enqueue(conn, profile, "work", "scan:group", project=project):
            enqueued += 1

    # Upgrade/recovery for an older open topic with no assigned turn. Only
    # enqueue a durable selection request; the dispatcher owns the decision.
    candidates = conn.execute("""
        SELECT DISTINCT t.id FROM inbox i JOIN messages m ON m.id=i.message_id
        JOIN threads t ON t.id=m.thread_id
        JOIN projects p ON p.name=t.project AND p.archived=0 AND p.readiness_status='ready'
        WHERE i.status='pending' AND t.status='open' AND COALESCE(t.turn_profile,'')=''
          AND NOT EXISTS (SELECT 1 FROM topic_dispatch d WHERE d.thread_id=t.id)
    """).fetchall()
    if candidates:
        from . import topic_dispatch
        with conn:
            for row in candidates:
                conn.execute("""
                    INSERT INTO topic_dispatch(thread_id,through_id,trigger_msg_id)
                    SELECT id,(SELECT COALESCE(MAX(id),0) FROM messages),NULL FROM threads t
                    WHERE id=? AND status='open' AND COALESCE(turn_profile,'')=''
                      AND NOT EXISTS (SELECT 1 FROM topic_dispatch d WHERE d.thread_id=t.id)
                """, (row["id"],))
        topic_dispatch.changed.set()
    return enqueued


def scan_tasks(conn) -> dict:
    """来源2：任务池只读扫描（方案B：单库 group.db，遍历所有非归档项目）。

    返回 {claimable, stale, starved} 计数。
    """
    from .hermes_task_recovery import TASK_AVAILABLE
    now = time.time()

    # 所有非归档项目
    projects = [r["name"] for r in conn.execute(
        "SELECT name FROM projects WHERE archived=0"
    ).fetchall()]
    if not projects:
        return {"claimable": 0, "stale": 0, "starved": 0}

    enqueued = 0
    stale_enqueued = 0
    starved = 0

    for project in projects:
        from . import project_readiness
        if not project_readiness.is_ready(conn, project):
            continue
        # 可领：pending 且 next_bot 非空
        claimable = conn.execute(
            "SELECT t.* FROM tasks t JOIN requirements r ON r.id=t.requirement_id "
            f"WHERE t.project=? AND t.status='pending' AND t.next_bot != '' AND {TASK_AVAILABLE} "
            "AND r.status IN ('open','blocked') AND r.archived=0",
            (project,),
        ).fetchall()

        # 催办：in_progress 且 claimed_at 超 2h
        stale = conn.execute(
            "SELECT t.* FROM tasks t JOIN requirements r ON r.id=t.requirement_id "
            f"WHERE t.project=? AND t.status='in_progress' AND {TASK_AVAILABLE} "
            "AND r.status IN ('open','blocked') AND r.archived=0",
            (project,),
        ).fetchall()

        # 饥饿：pending 超 24h（只标红，不唤醒）
        for c in claimable:
            t = _parse_ts(c["created_at"])
            if t and now - t > STARVE_SECONDS:
                starved += 1

        # Exact assignee only. Roles help Bots select teammates from the roster;
        # the scheduler dispatches the selected concrete member.
        for c in claimable:
            from .task_brief import eligible
            if not eligible(conn, c):
                continue
            member = c["next_bot"]
            if not member or not router._profile_active(conn, project, member):
                continue
            if wake.enqueue(conn, member, "work", "scan:task", project=project):
                enqueued += 1

        # 催办只唤醒实际领取人。
        for st in stale:
            from .task_brief import dependency_blockers
            if dependency_blockers(conn, st):
                continue
            t = _parse_ts(st["claimed_at"])
            if not (t and now - t > CLAIM_STALE_SECONDS and st["claimed_by"]):
                continue
            member = st['claimed_by']
            if router._profile_active(conn, project, member) and wake.enqueue(
                    conn, member, "work", "scan:task", project=project):
                stale_enqueued += 1

    return {
        "claimable": enqueued,
        "stale": stale_enqueued,
        "starved": starved,
    }


def scan_thread_idle(conn) -> int:
    from .session_adapter import _SWITCH_LOCK
    # Earlier scan phases may retain a writer after a duplicate enqueue.
    conn.commit()
    with _SWITCH_LOCK:
        return _scan_thread_idle(conn)


def _scan_thread_idle(conn) -> int:
    """来源3：讨论静默超时后暂停自动发言，等待用户恢复。

    req#169 缺陷①：选人/等待移锁外——topic_busy 含进程查询 I/O，绝不能在
    写锁内执行；锁外先选（只读快照），锁内复核快照未变才写收口（新消息会
    更新 last_active_at 并登记新待办——收口绝不覆盖新消息）。
    """
    from . import router
    from . import project_readiness
    rows = conn.execute(
        "SELECT t.id, t.last_active_at, t.project, t.status, t.turn_profile, "
        "t.turn_parent_id, t.round, "
        "(SELECT COALESCE(MAX(id),0) FROM messages m WHERE m.thread_id=t.id) AS max_msg "
        "FROM threads t "
        "WHERE t.status='open' "
        "  AND NOT EXISTS (SELECT 1 FROM topic_dispatch d WHERE d.thread_id=t.id)"
    ).fetchall()
    now = time.time()
    candidates = []
    for r in rows:
        if not project_readiness.is_ready(conn, r['project']):
            continue
        t = _parse_ts(r["last_active_at"])
        if not (t and now - t > THREAD_IDLE_SECONDS):
            continue
        if wake.topic_busy(conn, r['id'], r['project']):
            continue
        candidates.append(r)
    if not candidates:
        return 0
    return _settle_after_recheck(conn, candidates, router)


def _scan_thread_all_responded(conn) -> int:
    """来源4：open 话题某轮全员 pass/弃权 → 暂停自动讨论。

    树模型（2026-09-11）：收口判定 = `_next_speaker` 返回 None（某轮全员
    pass/弃权），不是旧的「全员发过言」。旧语义「发过言=表态」会在 Round 1
    全员实质发言后误判收口，打断第二轮讨论。

    req#169 缺陷①：收口选人（_next_speaker + topic_busy 进程 I/O）在写锁外，
    锁内只复核+写（状态变化则重判，收口绝不覆盖锁外选人期间到达的新消息）。
    """
    from . import router
    from . import project_readiness

    rows = conn.execute(
        "SELECT t.id, t.project, t.status, t.turn_profile, t.turn_parent_id, t.round, "
        "t.turn_skipped, "
        "(SELECT COALESCE(MAX(id),0) FROM messages m WHERE m.thread_id=t.id) AS max_msg "
        "FROM threads t "
        "WHERE t.status='open' "
        "  AND NOT EXISTS (SELECT 1 FROM topic_dispatch d WHERE d.thread_id=t.id)"
    ).fetchall()
    candidates = []
    for r in rows:
        if not project_readiness.is_ready(conn, r['project']):
            continue
        if router._next_speaker(conn, r["id"]) is None:
            if wake.topic_busy(conn, r['id'], r['project']):
                continue
            candidates.append(r)
    if not candidates:
        return 0
    return _settle_after_recheck(conn, candidates, router)


def _settle_after_recheck(conn, candidates, router) -> int:
    """锁外选好的收口候选：写锁内复核快照未变才 settle_thread。

    req#169 缺陷①：写锁只在持久写入时持有（复核是几次点查），选人/等待/
    进程 I/O 全部在锁外。快照键：threads 调度状态 + 消息水位 + 待办仍为空——
    锁外选人期间任何新消息/发言/状态变化/新待办都会让复核失败并跳过，
    下个扫描周期重判（收口绝不覆盖新消息、绝不吞掉新登记的待办）。
    """
    conn.execute("BEGIN IMMEDIATE")
    locked = time.perf_counter()
    try:
        enqueued = 0
        for r in candidates:
            cur = conn.execute(
                "SELECT status, turn_profile, turn_parent_id, round, "
                "(SELECT COALESCE(MAX(id),0) FROM messages m WHERE m.thread_id=t.id) AS max_msg "
                "FROM threads t WHERE t.id=?", (r["id"],),
            ).fetchone()
            if cur is None or tuple(cur) != (r["status"], r["turn_profile"],
                                             r["turn_parent_id"], r["round"], r["max_msg"]):
                continue  # 状态变化：重判留到下个周期
            # 锁外选人期间可能登记了新待办（无新消息的 schedule，如静默 pass
            # 触发的选人请求）——settle_thread 会删该话题待办，必须确认仍为空。
            if conn.execute("SELECT 1 FROM topic_dispatch WHERE thread_id=? LIMIT 1",
                            (r["id"],)).fetchone():
                continue  # 新待办出现：跳过收口，保持 open 和原待办
            router.settle_thread(conn, r["id"])
            enqueued += 1
    finally:
        conn.commit()
        # 采样含提交释放（manager 返修：写锁持有时间必须覆盖提交释放，不能
        # 只算到复核/写结束）。
        held = (time.perf_counter() - locked) * 1000
    logger.debug("scanner settle write lock held %.1fms for %d topics", held, len(candidates))
    if held >= 10:
        logger.warning("scanner settle write lock held %.1fms for %d topics", held, len(candidates))
    if enqueued:
        events.bus.publish("thread.updated", {})
    return enqueued


def scan_thread_all_responded(conn) -> int:
    from .session_adapter import _SWITCH_LOCK
    conn.commit()
    with _SWITCH_LOCK:
        return _scan_thread_all_responded(conn)


def scan_requirements(conn) -> int:
    """Schedule pending/expired decomposition using shared recovery eligibility."""
    from . import requirement_gate, requirement_recovery
    rows = requirement_recovery.candidates(conn)
    enqueued = 0
    for r in rows:
        blocked = requirement_gate.check(conn, r)
        if blocked:
            reason = blocked['error'] if isinstance(blocked, dict) else str(blocked)
            conn.execute('UPDATE requirements SET gate_reason=? WHERE id=?', (reason, r['id']))
            conn.commit()
            continue
        # Avoid a write for rows whose previous gate reason is already empty.
        conn.execute("UPDATE requirements SET gate_reason='' WHERE id=? AND gate_reason<>''", (r['id'],))
        conn.commit()
        candidate = requirement_recovery.pick_candidate(conn, r['project'])
        if candidate is None:
            conn.execute("UPDATE requirements SET gate_reason=? WHERE id=?",
                         (requirement_recovery.NO_CANDIDATE_REASON, r['id']))
            conn.commit()
            candidate = requirement_recovery.coordination_owner(conn, r['project'])
        if candidate and wake.enqueue(conn, candidate, "work", "scan:req", project=r["project"]):
            enqueued += 1
    return enqueued


def run_once(conn) -> dict:
    """执行一轮扫描，返回各来源计数。"""
    from . import hermes_gateway, relay_pairing, router, steer_ledger
    relay_pairing.expire_stale(conn)
    steer_ledger.reconcile_targets(conn)
    steer_ledger.expire_stale(conn)
    for row in conn.execute("SELECT DISTINCT e.execution_id FROM hermes_executions e JOIN hermes_delegations d "
                            "ON d.execution_id=e.execution_id WHERE e.state='manual' AND e.cancel_reason IS NULL "
                            "AND d.consumed=0 AND d.delegation_id LIKE 'process:%'").fetchall():
        hermes_gateway._start_worker(row['execution_id'])
    result = {
        "inbox": scan_inbox(conn),
        "tasks": scan_tasks(conn),
        "thread_idle": scan_thread_idle(conn),
        "thread_all_responded": scan_thread_all_responded(conn),
        "requirements": scan_requirements(conn),
        "turn_timeout": router.advance_timed_out_turns(conn),
    }
    return result


def run_forever(stop_event) -> None:
    """扫描器主循环（后台线程）。"""
    while not stop_event.is_set():
        if wake._shutting_down.is_set():
            stop_event.wait(0.1)
            continue
        conn = db.get_connection()
        try:
            run_once(conn)
        except Exception:  # noqa: BLE001
            logger.exception("scanner tick error")
        finally:
            conn.close()
        stop_event.wait(SCAN_INTERVAL_SECONDS)
