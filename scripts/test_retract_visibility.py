"""req#189 #351：撤回可见性——撤回后 bot 读不到原文（话题/收件箱/计数/唤醒/存量）。

验收路径：
- group_get_thread（GET /thread）与 group_read_inbox（GET /inbox，work/chat 两种）均不返回已撤回原文；
- 未读计数同步扣除，分页补读不再空转；
- 撤回同事务把 pending 收件箱行置 seen；
- 唤醒注入快照不含已撤回消息；
- 存量已撤回记录即使残留 pending 行也不可读；
- append-only 红线：只写 retract_by/retract_at，绝不改 content。
"""
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from engine import api, db, wake


class _IsolatedTopicFixture(unittest.TestCase):
    """隔离临时库 + 话题 100 + dev-1 成员 + 身份/事件打桩（两组用例共用）。"""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="retract_vis_")
        self.addCleanup(self.tmp.cleanup)
        patcher = patch.object(db, "db_path", return_value=str(Path(self.tmp.name) / "group.db"))
        patcher.start()
        self.addCleanup(patcher.stop)
        self.conn = sqlite3.connect(db.db_path())
        self.conn.row_factory = sqlite3.Row
        self.addCleanup(self.conn.close)
        db.init_schema(self.conn)
        self.conn.execute("INSERT INTO members(profile,display_name,role) VALUES('dev-1','dev','dev')")
        self.conn.execute("INSERT INTO projects(name,root,created_at) VALUES('bot-group','.','now')")
        self.conn.execute("INSERT INTO project_members(project,profile,active) VALUES('bot-group','dev-1',1)")
        self.conn.execute(
            "INSERT INTO threads(id,project,title,creator,members,status,created_at,last_active_at) "
            "VALUES(100,'bot-group','t100','user','[\"user\",\"dev-1\"]','open',?,?)",
            (db.now_iso(), db.now_iso()))
        self.conn.commit()
        self.identity = patch.object(api, '_resolve_identity', return_value=('user', 'user'))
        self.identity.start()
        self.addCleanup(self.identity.stop)
        self.publish = patch.object(api.events.bus, 'publish')
        self.publish.start()
        self.addCleanup(self.publish.stop)

    def message(self, content, thread_id=None, sender='user', mentions='["dev-1"]'):
        cur = self.conn.execute(
            "INSERT INTO messages(project,ts,sender,sender_type,content,mentions,thread_id,need_reply) "
            "VALUES('bot-group',?,?,'user',?,?,?,1)",
            (db.now_iso(), sender, content, mentions, thread_id))
        mid = cur.lastrowid
        self.conn.execute("INSERT INTO inbox(message_id,profile,status) VALUES(?,'dev-1','pending')", (mid,))
        self.conn.commit()
        return mid

    def retract(self, mid):
        api.post_message_retract(mid, {})


class RetractVisibilityTests(_IsolatedTopicFixture):
    """req#189 #351：撤回可见性——撤回后 bot 读不到原文（话题/收件箱/计数/唤醒/存量）。

    验收路径：
    - group_get_thread（GET /thread）与 group_read_inbox（GET /inbox，work/chat 两种）均不返回已撤回原文；
    - 未读计数同步扣除，分页补读不再空转；
    - 撤回同事务把 pending 收件箱行置 seen；
    - 唤醒注入快照不含已撤回消息；
    - 存量已撤回记录即使残留 pending 行也不可读；
    - append-only 红线：只写 retract_by/retract_at，绝不改 content。
    """

    def window(self, until="2099-01-01T00:00:00"):
        self.conn.execute(
            "INSERT INTO wake_jobs(profile,project,kind,trigger,thread_id,status,enqueued_at,chat_context_until) "
            "VALUES('dev-1','bot-group','chat','scan:group',100,'done',?,?)",
            (db.now_iso(), until))
        self.conn.commit()

    def work_inbox(self, after_id=0, upper_id=None):
        return api.get_inbox(profile='dev-1', limit=100, kind='work', x_group_profile='dev-1',
                             project='bot-group', after_id=after_id, upper_id=upper_id)

    # ---- 事故复现路径：先发后撤再读 ----

    def test_thread_history_hides_retracted_message(self):
        """group_get_thread 路径：撤回后话题历史不再返回该消息原文。"""
        mid = self.message('需要隐藏的原文', thread_id=100)
        self.retract(mid)
        thread = api.get_thread(100, x_group_profile='dev-1')
        self.assertNotIn(mid, [m['id'] for m in thread['messages']])
        self.assertNotIn('需要隐藏的原文', [m['content'] for m in thread['messages']])
        row = self.conn.execute('SELECT retract_by, retract_at, content FROM messages WHERE id=?', (mid,)).fetchone()
        self.assertEqual((row['retract_by'], bool(row['retract_at'])), ('user', True))
        self.assertEqual(row['content'], '需要隐藏的原文')  # append-only 红线

    def test_inbox_p2p_skips_retracted_and_counts(self):
        """group_read_inbox 点对点路径：主查询与未读计数同步扣除。"""
        keep = self.message('保留')
        gone = self.message('撤回我')
        before = self.work_inbox()
        self.assertEqual(before['pending_p2p'], 2)
        self.retract(gone)
        after = self.work_inbox()
        self.assertEqual([m['message_id'] for m in after['messages']], [keep])
        self.assertEqual((after['pending_p2p'], after['pending_total']), (1, 1))
        self.assertNotIn('撤回我', [m['content'] for m in after['messages']])

    def test_inbox_chat_skips_retracted(self):
        """group_read_inbox 话题路径：chat 收件箱不返回已撤回消息。"""
        self.window()
        keep = self.message('保留话题', thread_id=100)
        gone = self.message('撤回话题', thread_id=100)
        self.retract(gone)
        after = api.get_inbox(profile='dev-1', limit=100, kind='chat', thread_id=100,
                              x_group_profile='dev-1', project='bot-group')
        self.assertEqual([m['message_id'] for m in after['messages']], [keep])
        self.assertEqual(after['pending_thread'], 1)

    def test_retract_marks_pending_inbox_seen(self):
        """撤回同事务把该消息 pending 收件箱行置 seen。"""
        mid = self.message('标已读')
        self.retract(mid)
        row = self.conn.execute('SELECT status, seen_at FROM inbox WHERE message_id=?', (mid,)).fetchone()
        self.assertEqual(row['status'], 'seen')
        self.assertIsNotNone(row['seen_at'])

    def test_wake_snapshot_excludes_retracted(self):
        """撤回后唤醒注入快照不含该消息（注入主路径 _snapshot_pending 复核）。"""
        mid = self.message('不注入')
        self.retract(mid)
        snap = wake._snapshot_pending(self.conn, 'dev-1', 'work', None, 'bot-group')
        self.assertNotIn(mid, [m['message_id'] for m in snap])

    def test_paginated_read_and_has_more_exclude_retracted(self):
        """分页补读跳过已撤回消息，范围末端不再空转（has_more=false）。"""
        ids = [self.message(f'm{i}') for i in range(3)]
        self.retract(ids[2])
        r = self.work_inbox(upper_id=ids[2])
        self.assertEqual([m['message_id'] for m in r['messages']], ids[:2])
        self.assertFalse(r['has_more'])

    def test_legacy_retracted_row_with_pending_inbox_is_hidden(self):
        """存量：已撤回记录即使残留 pending 行也不可读（读取侧过滤兜底）。"""
        self.window()
        mid = self.message('存量原文', thread_id=100)
        # 模拟历史撤回只写了标记、未处理收件箱的存量数据
        self.conn.execute("UPDATE messages SET retract_by='user',retract_at=? WHERE id=?", (db.now_iso(), mid))
        self.conn.commit()
        thread = api.get_thread(100, x_group_profile='dev-1')
        self.assertNotIn(mid, [m['id'] for m in thread['messages']])
        inbox = api.get_inbox(profile='dev-1', limit=100, kind='chat', thread_id=100,
                              x_group_profile='dev-1', project='bot-group')
        self.assertEqual(inbox['messages'], [])
        self.assertEqual(inbox['pending_thread'], 0)

    def test_unretracted_messages_unaffected(self):
        """回归：未撤回消息正常可读，话题与收件箱行为不变。"""
        self.window()
        a = self.message('话题一', thread_id=100)
        b = self.message('话题二', thread_id=100)
        p = self.message('点对点')
        thread = api.get_thread(100, x_group_profile='dev-1')
        self.assertEqual([m['content'] for m in thread['messages']], ['话题一', '话题二'])
        inbox = api.get_inbox(profile='dev-1', limit=100, kind='chat', thread_id=100,
                              x_group_profile='dev-1', project='bot-group')
        self.assertEqual([m['message_id'] for m in inbox['messages']], [a, b])
        p2p = self.work_inbox()
        self.assertEqual([m['message_id'] for m in p2p['messages']], [p])
        self.assertEqual((p2p['pending_p2p'], inbox['pending_thread']), (1, 2))

    # ---- 话题派发空投递（manager-check.md 三种路径 + 混合接棒 + 排队闸门） ----

    def _prep_topic_dispatch(self):
        self.conn.execute("UPDATE threads SET round=1")
        self.conn.execute("UPDATE projects SET readiness_status='ready'")
        self.conn.execute("INSERT INTO members(profile,display_name,role) VALUES('user','user','user')")
        self.conn.commit()

    def _turn(self):
        return tuple(self.conn.execute(
            "SELECT turn_profile,turn_parent_id,status FROM threads WHERE id=100").fetchone())

    def test_topic_retract_before_dispatch_zero_deliver(self):
        """选人前撤回：零投递，发言位不指向撤回 ID（话题收口）。"""
        from engine import queue, router, topic_dispatch
        self._prep_topic_dispatch()
        with patch.object(wake, 'session_busy', return_value=False), \
             patch.object(wake, 'deliver', return_value={'ok': True}) as calls:
            mid = router.route_message(self.conn, 'user', '@dev-1 obsolete', 'user', 100,
                                       project='bot-group')['message_id']
            self.retract(mid)
            topic_dispatch.process_one(self.conn)
            queue.process_one(self.conn)
            self.assertEqual(calls.call_count, 0)
            self.assertEqual(self._turn(), ('', None, 'settled'))

    def test_topic_retract_after_dispatch_zero_deliver(self):
        """排队后撤回：撤回释放已排队的发言位并重排，零投递。"""
        from engine import queue, router, topic_dispatch
        self._prep_topic_dispatch()
        with patch.object(wake, 'session_busy', return_value=False), \
             patch.object(wake, 'deliver', return_value={'ok': True}) as calls:
            mid = router.route_message(self.conn, 'user', '@dev-1 obsolete', 'user', 100,
                                       project='bot-group')['message_id']
            topic_dispatch.process_one(self.conn)  # 已选人、发言位与唤醒已排队
            self.assertEqual(self._turn(), ('dev-1', mid, 'open'))
            self.retract(mid)
            topic_dispatch.process_one(self.conn)  # 重排：无有效点名 → 收口
            queue.process_one(self.conn)
            self.assertEqual(calls.call_count, 0)
            self.assertEqual(self._turn(), ('', None, 'settled'))

    def test_topic_legacy_retracted_pending_via_scanner_zero_deliver(self):
        """历史撤回残留 pending 经扫描：零投递，残留 pending 被收口清理。"""
        from engine import queue, scanner, topic_dispatch
        self._prep_topic_dispatch()
        with patch.object(wake, 'session_busy', return_value=False), \
             patch.object(wake, 'deliver', return_value={'ok': True}) as calls:
            mid = self.message('@dev-1 obsolete', 100)
            # 模拟历史撤回：只写标记，未处理收件箱（pending 残留）
            self.conn.execute("UPDATE messages SET retract_by='user',retract_at='now',round=1 WHERE id=?", (mid,))
            self.conn.commit()
            scanner.scan_inbox(self.conn)
            topic_dispatch.process_one(self.conn)
            queue.process_one(self.conn)
            self.assertEqual(calls.call_count, 0)
            self.assertEqual(self._turn(), ('', None, 'settled'))
            row = self.conn.execute("SELECT status FROM inbox WHERE message_id=?", (mid,)).fetchone()
            self.assertEqual(row['status'], 'expired')  # 残留 pending 不再悬挂

    def test_topic_stale_queued_turn_gate_discards(self):
        """投递前闸门：发言位父消息已撤回（绕过撤回副作用）→ 丢弃 + 释放 + 重排。"""
        from engine import queue, router, topic_dispatch
        self._prep_topic_dispatch()
        with patch.object(wake, 'session_busy', return_value=False), \
             patch.object(wake, 'deliver', return_value={'ok': True}) as calls:
            mid = router.route_message(self.conn, 'user', '@dev-1 obsolete', 'user', 100,
                                       project='bot-group')['message_id']
            topic_dispatch.process_one(self.conn)  # turn + 唤醒已排队
            # 绕过撤回 API 的副作用，模拟旧版撤回只写标记
            self.conn.execute("UPDATE messages SET retract_by='user',retract_at='now' WHERE id=?", (mid,))
            self.conn.commit()
            queue.process_one(self.conn)  # 闸门：父消息已撤回 → 丢弃不投递
            self.assertEqual(calls.call_count, 0)
            job = self.conn.execute("SELECT status,detail FROM wake_jobs WHERE thread_id=100").fetchone()
            self.assertEqual((job['status'], job['detail']), ('done', 'turn parent retracted'))
            topic_dispatch.process_one(self.conn)  # 重排消费：无有效点名 → 收口
            self.assertEqual(self._turn(), ('', None, 'settled'))

    def test_topic_retract_mixed_valid_message_hands_over(self):
        """混合有效消息：撤回一条点名后，另一条有效点名照常接棒投递。"""
        from engine import queue, router, topic_dispatch
        self._prep_topic_dispatch()
        with patch.object(wake, 'session_busy', return_value=False), \
             patch.object(wake, 'deliver', return_value={'ok': True}) as calls:
            gone = router.route_message(self.conn, 'user', '@dev-1 gone', 'user', 100,
                                        project='bot-group')['message_id']
            self.retract(gone)
            keep = router.route_message(self.conn, 'user', '@dev-1 keep', 'user', 100,
                                        project='bot-group')['message_id']
            topic_dispatch.process_one(self.conn)  # 消费撤回消息的待办：无可见输入
            topic_dispatch.process_one(self.conn)  # 消费有效消息待办：接棒
            self.assertEqual(self._turn()[:2], ('dev-1', keep))
            snapshot = wake._snapshot_pending(self.conn, 'dev-1', 'chat', 100, 'bot-group')
            self.assertEqual([m['message_id'] for m in snapshot], [keep])
            queue.process_one(self.conn)
            self.assertEqual(calls.call_count, 1)

    def test_p2p_retract_before_delivery_zero_deliver(self):
        """点对点排队后撤回：零投递（对照基线）。"""
        from engine import queue, router
        self._prep_topic_dispatch()
        with patch.object(wake, 'session_busy', return_value=False), \
             patch.object(wake, 'deliver', return_value={'ok': True}) as calls:
            mid = router.route_message(self.conn, 'user', '@dev-1 p2p', 'user', None,
                                       project='bot-group')['message_id']
            self.retract(mid)
            queue.process_one(self.conn)
            self.assertEqual(calls.call_count, 0)

    # ---- manager-root-turn.md：普通发言位（turn_parent_id 为空）撤回矩阵 ----

    def _drain_dispatch(self):
        from engine import topic_dispatch
        for _ in range(6):
            if not topic_dispatch.process_one(self.conn):
                return

    def test_plain_message_retract_before_dispatch_zero_deliver(self):
        """普通消息（无点名）选人前撤回：零投递（根轮次抑制）。"""
        from engine import queue, router
        self._prep_topic_dispatch()
        with patch.object(wake, 'session_busy', return_value=False), \
             patch.object(wake, 'deliver', return_value={'ok': True}) as calls:
            mid = router.route_message(self.conn, 'user', 'plain', 'user', 100,
                                       project='bot-group')['message_id']
            self.retract(mid)
            self._drain_dispatch()
            queue.process_one(self.conn)
            self.assertEqual(calls.call_count, 0)
            self.assertEqual(self._turn(), ('', None, 'settled'))

    def test_plain_message_retract_after_dispatch_zero_deliver(self):
        """普通消息已排队后撤回：普通发言位释放，零投递。"""
        from engine import queue, router, topic_dispatch
        self._prep_topic_dispatch()
        with patch.object(wake, 'session_busy', return_value=False), \
             patch.object(wake, 'deliver', return_value={'ok': True}) as calls:
            mid = router.route_message(self.conn, 'user', 'plain', 'user', 100,
                                       project='bot-group')['message_id']
            topic_dispatch.process_one(self.conn)
            self.assertEqual(self._turn()[:2], ('dev-1', None))  # 普通发言位已排队
            self.retract(mid)
            self._drain_dispatch()
            queue.process_one(self.conn)
            self.assertEqual(calls.call_count, 0)
            self.assertEqual(self._turn(), ('', None, 'settled'))

    def test_need_reply_false_mention_retract_after_dispatch_zero_deliver(self):
        """点名且无需回复，已排队后撤回：普通发言位释放，零投递。"""
        from engine import queue, router, topic_dispatch
        self._prep_topic_dispatch()
        with patch.object(wake, 'session_busy', return_value=False), \
             patch.object(wake, 'deliver', return_value={'ok': True}) as calls:
            mid = router.route_message(self.conn, 'user', '@dev-1 FYI', 'user', 100,
                                       project='bot-group', need_reply=0)['message_id']
            topic_dispatch.process_one(self.conn)
            self.assertEqual(self._turn()[:2], ('dev-1', None))
            self.retract(mid)
            self._drain_dispatch()
            queue.process_one(self.conn)
            self.assertEqual(calls.call_count, 0)
            self.assertEqual(self._turn(), ('', None, 'settled'))

    def test_root_turn_stale_queued_gate_discards(self):
        """绕过撤回副作用：普通发言位排队的唤醒在投递前闸门被丢弃并释放。"""
        from engine import queue, router, topic_dispatch
        self._prep_topic_dispatch()
        with patch.object(wake, 'session_busy', return_value=False), \
             patch.object(wake, 'deliver', return_value={'ok': True}) as calls:
            mid = router.route_message(self.conn, 'user', 'plain', 'user', 100,
                                       project='bot-group')['message_id']
            topic_dispatch.process_one(self.conn)
            self.conn.execute("UPDATE messages SET retract_by='user',retract_at='now' WHERE id=?", (mid,))
            self.conn.commit()  # 只写标记，不清发言位
            queue.process_one(self.conn)
            self.assertEqual(calls.call_count, 0)
            job = self.conn.execute("SELECT status,detail FROM wake_jobs WHERE thread_id=100").fetchone()
            self.assertEqual((job['status'], job['detail']), ('done', 'turn parent retracted'))
            self._drain_dispatch()
            self.assertEqual(self._turn(), ('', None, 'settled'))

    def test_opening_root_turn_still_delivers(self):
        """正常开场（有效普通消息）不误伤：普通发言位照常投递。"""
        from engine import queue, router, topic_dispatch
        self._prep_topic_dispatch()
        with patch.object(wake, 'session_busy', return_value=False), \
             patch.object(wake, 'deliver', return_value={'ok': True}) as calls:
            router.route_message(self.conn, 'user', 'plain', 'user', 100, project='bot-group')
            topic_dispatch.process_one(self.conn)
            self.assertEqual(self._turn()[:2], ('dev-1', None))
            queue.process_one(self.conn)
            self.assertEqual(calls.call_count, 1)
            self.assertEqual(self._turn()[:2], ('dev-1', None))  # 发言位不被动过

    def test_root_turn_retract_then_new_message_hands_over(self):
        """普通发言位撤回释放后，新有效消息重新接棒投递。"""
        from engine import queue, router, topic_dispatch
        self._prep_topic_dispatch()
        with patch.object(wake, 'session_busy', return_value=False), \
             patch.object(wake, 'deliver', return_value={'ok': True}) as calls:
            gone = router.route_message(self.conn, 'user', 'plain', 'user', 100,
                                        project='bot-group')['message_id']
            topic_dispatch.process_one(self.conn)
            self.retract(gone)
            keep = router.route_message(self.conn, 'user', '@dev-1 keep', 'user', 100,
                                        project='bot-group')['message_id']
            self._drain_dispatch()
            self.assertEqual(self._turn()[:2], ('dev-1', keep))
            snapshot = wake._snapshot_pending(self.conn, 'dev-1', 'chat', 100, 'bot-group')
            self.assertEqual([m['message_id'] for m in snapshot], [keep])
            queue.process_one(self.conn)
            self.assertEqual(calls.call_count, 1)


if __name__ == '__main__':
    unittest.main(verbosity=2)


class UnifiedRuleMatrixTests(_IsolatedTopicFixture):
    """req#189 返修三：按轮次来源统一判定——真实建话题矩阵（E1/D1/X1/S1/A5/迁移）。

    与 reports/tests/2026-12-18-351/architect-opening-handoff-probe.py 同口径：
    真实 api.post_thread / route_message / post_message_retract / topic_dispatch /
    queue 链路，只 patch session_busy 与 deliver 计数。
    """

    def _add_dev2(self):
        self.conn.execute("INSERT INTO members(profile,display_name,role) VALUES('dev-2','dev2','dev')")
        self.conn.execute("INSERT INTO project_members(project,profile,active) VALUES('bot-group','dev-2',1)")
        self.conn.execute("UPDATE projects SET readiness_status='ready'")
        self.conn.commit()

    def user_topic(self, members=("dev-1",)):
        tid = api.post_thread({"title": "t", "opening": "opening text",
                               "members": list(members), "project": "bot-group"})["thread_id"]
        return tid

    def drain(self, n=6):
        from engine import queue, topic_dispatch
        for _ in range(n):
            topic_dispatch.process_one(self.conn)
            queue.process_one(self.conn)

    def state(self, tid):
        return tuple(self.conn.execute(
            "SELECT status,round,turn_profile,turn_parent_id FROM threads WHERE id=?", (tid,)).fetchone())

    def test_substantive_reply_after_resume_advances(self):
        from engine import router
        self._add_dev2()
        with patch.object(wake, "session_busy", return_value=False), \
             patch.object(wake, "deliver", return_value={"ok": True}) as calls:
            tid = self.user_topic()
            self.drain()
            api.post_thread_settle(tid, {})
            router.route_message(self.conn, "user", "resume", "user", tid, project="bot-group")
            self.drain()
            self.assertEqual(self.state(tid), ("open", 2, "dev-1", None))
            router.route_message(self.conn, "dev-1", "answer", "bot", tid, project="bot-group")
            self.drain()
            self.assertEqual(self.state(tid), ("open", 3, "dev-1", None))
            self.assertEqual(calls.call_count, 3)

    def test_retract_opening_preserves_later_turn(self):
        from engine import router
        self._add_dev2()
        with patch.object(wake, "session_busy", return_value=False), \
             patch.object(wake, "deliver", return_value={"ok": True}) as calls:
            tid = self.user_topic()
            self.drain()
            opening = self.conn.execute("SELECT id FROM messages WHERE thread_id=?", (tid,)).fetchone()[0]
            router.route_message(self.conn, "dev-1", "answer", "bot", tid, project="bot-group")
            self.drain()
            self.retract(opening)
            self.assertEqual(self.state(tid), ("open", 2, "dev-1", None))
            self.drain()
            self.assertEqual(calls.call_count, 2)

    def test_normal_round2_progression_converges(self):
        """E1：第 1 轮两人实质发言后正常进入第 2 轮（无新用户消息）——照常投递、不重排。"""
        from engine import router
        self._add_dev2()
        tid = self.user_topic(members=("dev-1", "dev-2"))
        self.drain()
        router.route_message(self.conn, "dev-1", "substantive one", "bot", tid)
        self.drain()  # 选 dev-2
        router.route_message(self.conn, "dev-2", "substantive two", "bot", tid)
        with patch.object(wake, 'session_busy', return_value=False), \
             patch.object(wake, 'deliver', return_value={'ok': True}) as calls:
            self.drain()
        self.assertEqual(self.state(tid), ("open", 2, "dev-1", None))  # 第 2 轮发言位
        self.assertEqual(self.conn.execute(
            "SELECT COUNT(*) FROM topic_dispatch WHERE thread_id=?", (tid,)).fetchone()[0], 0)
        jobs = self.conn.execute(
            "SELECT detail FROM wake_jobs WHERE thread_id=?", (tid,)).fetchall()
        self.assertNotIn("turn parent retracted", [j["detail"] for j in jobs])  # 无失效循环
        self.assertEqual(len(jobs), 3)  # round1 两人 + round2 dev-1，不重复排队

    def test_round2_only_message_retract_keeps_turn(self):
        """D1：第 2 轮唯一消息（插话）撤回 → 原发言位保留、收敛不循环。"""
        from engine import router
        self._add_dev2()
        tid = self.user_topic(members=("dev-1", "dev-2"))
        self.drain()
        router.route_message(self.conn, "dev-1", "substantive one", "bot", tid)
        self.drain()
        router.route_message(self.conn, "dev-2", "substantive two", "bot", tid)
        self.drain()
        self.assertEqual(self.state(tid)[:3], ("open", 2, "dev-1"))
        mid = router.route_message(self.conn, "user", "@dev-1 interjection", "user", tid)["message_id"]
        self.retract(mid)
        self.drain()
        self.assertEqual(self.state(tid), ("open", 2, "dev-1", None))  # 发言位保留
        self.assertEqual(self.conn.execute(
            "SELECT COUNT(*) FROM topic_dispatch WHERE thread_id=?", (tid,)).fetchone()[0], 0)
        jobs = self.conn.execute(
            "SELECT detail FROM wake_jobs WHERE thread_id=?", (tid,)).fetchall()
        self.assertNotIn("turn parent retracted", [j["detail"] for j in jobs])

    def test_cross_topic_retract_does_not_touch_other_topic(self):
        """X1：撤回 A 话题消息不影响 B 话题同轮发言位（候选限消息所属话题）。"""
        from engine import router
        self._add_dev2()
        tid_a = self.user_topic(members=("dev-1", "dev-2"))
        tid_b = self.user_topic(members=("dev-1", "dev-2"))
        self.drain()
        for tid in (tid_a, tid_b):
            router.route_message(self.conn, "dev-1", "substantive one", "bot", tid)
            self.drain()
            router.route_message(self.conn, "dev-2", "substantive two", "bot", tid)
            self.drain()
        self.assertEqual(self.state(tid_b)[:3], ("open", 2, "dev-1"))
        b_before = self.state(tid_b)
        mid_a = router.route_message(self.conn, "user", "a round2 msg", "user", tid_a)["message_id"]
        self.retract(mid_a)
        self.drain()
        self.assertEqual(self.state(tid_b), b_before)  # B 发言位未被清空
        self.assertEqual(self.conn.execute(
            "SELECT COUNT(*) FROM topic_dispatch WHERE thread_id=?", (tid_b,)).fetchone()[0], 0)

    def test_settle_resume_retract_returns_to_settled(self):
        """S1：全员 pass 收口 → 唯一新消息恢复 → 撤回 → 回到 settled，待办不增长。"""
        from engine import router
        self._add_dev2()
        tid = self.user_topic(members=("dev-1", "dev-2"))
        self.drain()
        router.route_message(self.conn, "dev-1", "pass", "bot", tid)
        self.drain()
        router.route_message(self.conn, "dev-2", "pass", "bot", tid)
        self.drain()
        self.assertEqual(self.state(tid)[0], "settled")
        mid = router.route_message(self.conn, "user", "resume", "user", tid)["message_id"]
        self.drain()
        self.assertEqual(self.state(tid)[:3], ("open", 2, "dev-1"))
        self.retract(mid)
        self.drain()
        self.assertEqual(self.state(tid), ("settled", 2, "", None))
        self.assertEqual(self.conn.execute(
            "SELECT COUNT(*) FROM topic_dispatch WHERE thread_id=?", (tid,)).fetchone()[0], 0)
        jobs = self.conn.execute(
            "SELECT detail FROM wake_jobs WHERE thread_id=?", (tid,)).fetchall()
        self.assertNotIn("turn parent retracted", [j["detail"] for j in jobs])

    def test_bot_opening_retract_settles_zero_deliver(self):
        """A5：bot 开场排队后撤回 → 零投递、settled（不再空快照投递）。"""
        self._add_dev2()
        with patch.object(api, "_resolve_identity", return_value=("dev-1", "bot")):
            tid = api.post_thread({"title": "t", "opening": "@dev-2 start",
                                   "members": ["dev-1", "dev-2"], "project": "bot-group"})["thread_id"]
        oid = self.conn.execute(
            "SELECT MAX(id) FROM messages WHERE thread_id=?", (tid,)).fetchone()[0]
        self.drain()
        self.assertEqual(self.state(tid)[:3], ("open", 1, "dev-2"))
        with patch.object(wake, 'session_busy', return_value=False), \
             patch.object(wake, 'deliver', return_value={'ok': True}) as calls:
            self.retract(oid)
            self.drain()
        self.assertEqual(self.state(tid), ("settled", 1, "", None))
        self.assertEqual(calls.call_count, 0)

    def test_round_origin_migration_idempotent(self):
        """旧库无列补列 + 重复 init 幂等 + 存量行默认空串。"""
        import sqlite3 as _sqlite3
        old = _sqlite3.connect(":memory:")
        old.row_factory = _sqlite3.Row
        # 旧库最小 threads 表（无 round_origin）
        old.executescript(
            "CREATE TABLE threads (id INTEGER PRIMARY KEY, project TEXT NOT NULL DEFAULT 'xjk', "
            "title TEXT NOT NULL, creator TEXT NOT NULL, members TEXT NOT NULL, "
            "status TEXT NOT NULL DEFAULT 'open', round INTEGER NOT NULL DEFAULT 0, "
            "turn_profile TEXT DEFAULT '', created_at TEXT NOT NULL, last_active_at TEXT NOT NULL);"
            "INSERT INTO threads(project,title,creator,members,created_at,last_active_at) "
            "VALUES('p','t','user','[\"user\"]','now','now');")
        db.init_schema(old)
        cols = [r["name"] for r in old.execute("PRAGMA table_info(threads)")]
        self.assertIn("round_origin", cols)
        db.init_schema(old)  # 重复 init 不报错、不重复加列
        row = old.execute("SELECT round_origin FROM threads WHERE id=1").fetchone()
        self.assertEqual(row["round_origin"], "")  # 存量行默认空串
        old.close()

    def test_legacy_round2_without_origin_viable(self):
        """存量 round>=2、无来源标记、本轮无用户消息 → 放行（保护进行中的多轮）。"""
        from engine import router
        self._add_dev2()
        self.conn.execute("UPDATE threads SET round=2, round_origin='' WHERE id=100")
        self.conn.commit()
        nxt = router._next_speaker(self.conn, 100)
        self.assertEqual(nxt, {"profile": "dev-1", "parent_id": None, "round": 2, "depth": 0})

    def test_legacy_round2_all_user_retracted_settles(self):
        """存量 round>=2、无来源标记、本轮用户消息全部撤回 → 失效收口。"""
        from engine import router
        self._add_dev2()
        mid = self.message("@dev-1 gone", 100)
        self.conn.execute("UPDATE messages SET round=2 WHERE id=?", (mid,))
        self.conn.execute("UPDATE threads SET round=2, round_origin='' WHERE id=100")
        self.conn.commit()
        self.conn.execute("UPDATE messages SET retract_by='user',retract_at='now' WHERE id=?", (mid,))
        self.conn.commit()
        self.assertIsNone(router._next_speaker(self.conn, 100))  # 收口，不跳轮
