"""唤醒器：纯信号注入 + wake_jobs 入队。

唤醒通过 subprocess 启动独立宿主进程：
- subprocess hermes -p <profile> chat --in ~ -c <会话名> --create-if-missing -Q -q "<纯信号>"
- 会话名按方案 B 三层派生（session_name()）：{profile}-{project}-{type}[-{thread_id}]

信号是纯信号，不带消息内容——bot 醒后自己去群里读（GET /inbox / GET /thread）。
"""

from __future__ import annotations

import os
import re
import shutil
import sqlite3
import logging
import subprocess
import sys
import threading
import time
from pathlib import Path

from . import db, process_query

_session_lock = threading.RLock()
_running_sessions: set[str] = set()
_running_wakes: dict[str, dict] = {}
_native_procs: dict[str, tuple] = {}
_intentional_stops: set[str] = set()
_shutting_down = threading.Event()


def active_runs() -> list[dict]:
    """Snapshot of spawned executions, including those awaiting their first heartbeat."""
    with _session_lock:
        return [dict(run) for run in _running_wakes.values()]


def mark_intentional_stop(profile: str, session: str) -> None:
    """Record stop intent before killing children so their reapers cannot auto-block."""
    with _session_lock:
        if session in _running_sessions:
            _intentional_stops.add(session)


def _handle_task_exit(profile, project, kind, session, started_at, ended_at, exit_code,
                      event_floor=None, task_id=None, error="", job_id=None):
    from . import task_retry
    with _session_lock:
        intentional = session in _intentional_stops
        if kind == 'work' and not intentional and not _shutting_down.is_set():
            from .execution_errors import MESSAGES, classify
            if error.startswith('execution timed out'):
                reason = MESSAGES['timeout']
            elif exit_code == 0:
                # Task state and handoff events determine whether a completed run needs retry.
                reason = MESSAGES['incomplete']
            else:
                reason = MESSAGES[classify(error or f'process exited with code {exit_code}')]
            return task_retry.finish(profile, project, task_id, f'{session}:{started_at}', reason, job_id, event_floor)
    return {"blocked": []}


def _report_execution_error(profile, project, thread_id, session, attempt, detail, **kwargs):
    with _session_lock:
        if session in _intentional_stops or _shutting_down.is_set():
            return
    try:
        from .execution_errors import report
        return report(profile, project, thread_id, attempt, detail, **kwargs)
    except Exception:
        logging.getLogger(__name__).error('Could not persist execution failure for %s', profile)


def _dsh_failure_detail(error='', tail='', had_final=True, corrupt_count=0) -> str:
    """req#137 task#266 验收 5：构建 dsh 退出诊断。

    缺 final、损坏 JSON 计数显式并入文本；再经 dsh_auth.classify_auth_error 三分类
    （missing_credential/auth/init）细化，前缀映射 execution_errors.classify 的
    'missing_credential'/'authentication'/'init' 类别，不再落 unknown。
    """
    text = str(error or '')
    if corrupt_count:
        text += ('\n' if text else '') + f'dsh output contained {corrupt_count} unparseable line(s)'
    if not had_final:
        text += ('\n' if text else '') + 'dsh run ended without a final event'
    if tail:
        text += ('\n' if text else '') + str(tail)
    if text:
        from . import dsh_auth
        kind = dsh_auth.classify_auth_error(None, text)
        if kind == 'init':
            text = 'initialization failed: ' + text
        elif kind == 'missing_credential':
            text = 'missing credential: ' + text
        elif kind == 'auth':
            text = 'authentication failed: ' + text
    return text


def _dsh_effective_exit(runtime, returncode, had_final, corrupt_count) -> int:
    """req#138 F10：DSH 有效退出码——exit 0 但缺 final/坏 JSON 仍判协议失败（记 -1）。

    协议有效性独立于进程退出码：退出码 0 而缺 final 事件或含损坏 JSON 行时，wake_runs
    不得记 exit_code=0，须上报协议失败（非零终态）。
    """
    protocol_failed = runtime == "dsh" and ((not had_final) or corrupt_count > 0)
    return returncode if returncode else (-1 if protocol_failed else 0)


def session_busy(profile, kind, thread_id, project):
    session = session_name(profile, kind, thread_id, project)
    with _session_lock:
        if session in _running_sessions:
            return True
    return find_bot_processes(profile, session=session) != []


def topic_busy(conn, thread_id, project):
    """Protect a topic while any of its executions is alive, including after reply."""
    profiles = {r[0] for r in conn.execute(
        'SELECT profile FROM wake_runs WHERE thread_id=? AND project=? AND ended_at IS NULL AND profile IS NOT NULL',
        (thread_id, project))}
    profiles.update(r[0] for r in conn.execute(
        "SELECT profile FROM session_bindings WHERE kind='chat' AND thread_id=? AND project=?",
        (thread_id, project)))
    row = conn.execute('SELECT turn_profile FROM threads WHERE id=? AND project=?', (thread_id, project)).fetchone()
    if row and row['turn_profile']:
        profiles.add(row['turn_profile'])
    with _session_lock:
        profiles.update(r['profile'] for r in _running_wakes.values()
                        if r.get('thread_id') == thread_id and r.get('project') == project)
    return any(session_busy(profile, 'chat', thread_id, project) for profile in profiles)

# Console child processes must remain hidden when the engine runs under pythonw.
_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0) if sys.platform == "win32" else 0

# uv trampoline 的包装进程会很快退出；实际 Bot 进程通过
# find_bot_processes 按命令行实时匹配，供停止流程定位。

def find_bot_processes(profile: str, session: str | None = None) -> "list[int] | None":
    """Match live Bot arguments; None means unknown and [] proves absence.

    Hermes launchers may wrap Python children. Match the physical profile and
    exact session title or persisted runtime ID to retain stop/restart scope.
    """
    native = _find_codex_processes(profile, session)
    if native is not False:
        return native
    if session is not None:
        from . import hermes_gateway
        managed = hermes_gateway.process_state(session, profile=profile)
        if managed is not False:
            return managed
    physical_profile = profile
    if profile.startswith('bot-'):
        from . import bot_identity
        conn = db.get_connection()
        try:
            bot = bot_identity.global_bot(conn, profile)
            if bot:
                physical_profile = bot['profile']
        finally:
            conn.close()
    processes = process_query.list_processes({'python.exe', 'pythonw.exe', 'hermes'}, scope=profile)
    if processes is None:
        return None
    pids = []
    session_ids = None
    for pid, argv in processes:
        # Limit identity checks to CLI arguments before the user prompt.
        args = argv[:next((i for i, arg in enumerate(argv) if arg in ('-q', '--query', '--')), len(argv))]
        if (any('hermes' in arg.lower() for arg in args[:3]) and 'chat' in args
                and process_query.option(args, '-p', '--profile') == physical_profile):
            actual_session = process_query.option(args, '-c', '--continue')
            if session is not None and actual_session != session:
                if session_ids is None:
                    conn = db.get_connection()
                    try:
                        session_ids = {r[0] for r in conn.execute(
                            'SELECT session_id FROM session_bindings WHERE profile=? AND title=?',
                            (profile, session))}
                        session_ids.update(r[0] for r in conn.execute(
                            'SELECT runtime_session_id FROM wake_runs WHERE session=? AND runtime_session_id IS NOT NULL',
                            (session,)))
                    except sqlite3.Error as exc:
                        process_query.diagnostic(profile, 'session_bindings', exc)
                        return None
                    finally:
                        conn.close()
                if not actual_session or actual_session not in session_ids:
                    continue
            pids.append(pid)
    process_query.diagnostic(profile, 'session_bindings')
    return pids


def _find_codex_processes(profile, session):
    """Return scoped native PIDs, None on query failure, False for Hermes.

    req#137 task#267：覆盖 codex 与 dsh 两种原生 runtime——dsh /stop 经同一
    wake_runs + 命令行身份链路定位（进程命令行无 session 参数，靠 overlay 目录标签）。
    """
    conn = db.get_connection()
    try:
        member = conn.execute('SELECT b.runtime,b.runtime_entry FROM members m JOIN bots b ON b.id=m.bot_id '
                              'WHERE m.profile=?', (profile,)).fetchone()
        rows = conn.execute("SELECT session,started_at,pid,project,runtime FROM wake_runs WHERE profile=? "
                            "AND runtime IN ('codex','dsh') AND (ended_at IS NULL OR exit_code=-1) "
                            + ('AND session=?' if session else ''),
                            (profile, session) if session else (profile,)).fetchall()
        if not rows and (not member or member['runtime'] not in ('codex', 'dsh')):
            return False
    except sqlite3.Error as exc:
        process_query.diagnostic(profile, 'codex_records', exc)
        return None
    finally:
        conn.close()
    process_query.diagnostic(profile, 'codex_records')
    pids = []
    for run in rows:
        with _session_lock:
            owned = _native_procs.get(run['session'])
        if owned and owned[1] == run['started_at']:
            if owned[0].poll() is None:
                pids.append(owned[0].pid)
            continue
        if run['pid'] is None:
            # A restart may have interrupted PID persistence. Recover identity
            # from the execution token before declaring the session absent.
            names = {'codex', 'node', 'cmd', 'dsh', 'electron', 'DeepSeek Harness'}
            if member and member['runtime_entry']:
                names.add(Path(member['runtime_entry']).name)
            candidates = process_query.list_processes(names, scope=profile)
            if candidates is None:
                return None
            match = (_matches_dsh_execution if run['runtime'] == 'dsh'
                     else lambda argv, row: _matches_codex_execution(argv, profile, row))
            pids.extend(pid for pid, argv in candidates if match(argv, run))
            continue
        argv = process_query.command_line(run['pid'], scope=profile)
        if argv is None:
            return None
        if run['runtime'] == 'dsh':
            if _matches_dsh_execution(argv, run):
                pids.append(run['pid'])
        elif _matches_codex_execution(argv, profile, run):
            pids.append(run['pid'])
    process_query.diagnostic(profile, 'codex_pid')
    return pids


def _dsh_spawn_tag(session: str, wake_started_at) -> str:
    """req#137 task#267：dsh 私有目录标签。

    dsh 命令行 `--patch <overlay>` 的 overlay 位于带该标签的目录——/stop 与引擎
    重启后的进程定位用它核验进程身份（命令行匹配，不信任裸 pid）。
    """
    return f'dsh-spawn-{session}-{wake_started_at}'


def _matches_dsh_execution(argv: list[str], run) -> bool:
    """校验 dsh 内联执行身份：命名 profile、JSON 模式及 overlay
    路径含本会话/启动时间标签（_dsh_spawn_tag）。"""
    if '--patch' not in argv or not process_query.option(argv, '--profile') or '--json' not in argv:
        return False
    idx = argv.index('--patch')
    if idx + 1 >= len(argv):
        return False
    return _dsh_spawn_tag(run['session'], run['started_at']) in argv[idx + 1]


def _matches_codex_execution(argv, profile, run):
    """Validate the exact inline execution identity before trusting a persisted PID."""
    import json
    import tomlkit

    if 'exec' not in argv or not any('codex' in arg.lower() for arg in argv[:argv.index('exec')]):
        return False
    for index, arg in enumerate(argv[:-1]):
        if arg not in ('-c', '--config') or not argv[index + 1].startswith('mcp_servers.task_queue='):
            continue
        try:
            server = tomlkit.parse(argv[index + 1])['mcp_servers']['task_queue']
            context = json.loads(server['env']['XDG_GROUP_ENGINE_EXECUTION'])
            return (isinstance(context, dict) and context.get('profile') == profile
                    and context.get('project') == run['project']
                    and context.get('session') == run['session']
                    and context.get('wake_started_at') == run['started_at'])
        except (ValueError, TypeError, KeyError):
            return False
    return False


# 信号模板（纯信号，不带消息内容，不带拉取策略——拉取策略是工具内部的事）。
# 协作规则通过 HERMES_EPHEMERAL_SYSTEM_PROMPT 注入 system prompt，
# agents.md 走 --in 项目root 由 Hermes 原生加载进 system prompt——信号瘦身到只剩 per-wake 动态指令。
# req#45（task#80）：三个信号开头统一加「[系统唤醒信号]」前缀——bot 醒来一眼分清
# 「系统指令」与「用户消息」，保持唤醒信号的来源清晰。
# work 信号：只留「有新消息」这个动态事实
_WORK_SIGNAL = "[系统唤醒信号] 你有新消息（点对点派活），调 group_read_inbox() 看未读。"
# chat 信号：只留「有新消息」这个动态事实
_CHAT_SIGNAL = "[系统唤醒信号] 你有新消息（话题讨论），调 group_read_inbox() 看未读。"
# approved 信号在用户批准后触发，携带动态 task_id，供执行者定位获批任务。
_APPROVED_SIGNAL = (
    "[系统唤醒信号] 任务 #{task_id} 已获批准，请读取该任务与批准结果后继续执行。"
)

# `<整数>` 是说明占位符，调用时填写实际数字。source_ref 沿用当前的 thread_id、message_id 两项格式。
_COMMON_SYSTEM_PROMPT = (
    "## 需求、任务链与节点（三层结构）\n"
    "任务队列是协作状态与交付记录的唯一事实源，使用 requirement → task → node 三层结构：\n"
    "```text\n"
    "requirement（需求：本轮目标、范围和验收标准）\n"
    "├─ task A（可独立验收的业务目标或模块，拆解时创建）\n"
    "│  ├─ node 1（拆解记录）\n"
    "│  ├─ node 2（执行成员完成本环节后的记录）\n"
    "│  └─ node …（评审、返修、复审、验收等实际发生的记录）\n"
    "└─ task B（另一独立目标，有自己的完整节点链）\n"
    "```\n"
    "一个 task 从拆解到验收始终保持同一个 task_id，按项目流程经过多个环节和成员。"
    "任务按业务目标、模块或可独立验收的成果范围拆分；同一目标的设计、执行、评审、返修和验收归入原 task 的节点链。"
    "每条任务链按真实依赖与资源条件独立推进，验收完成即可关闭；requirement 在其全部任务完成后关闭。\n"
    "node 是协作过程中实际产生的环节日志，每次记录都证明该成员完成了什么、依据什么交付、留下什么问题。\n"
    "task_create 建任务时生成拆解 node，并用 next_bot 指定第一个接手人。"
    "之后成员每完成一个环节，由上游调用 task_log 追加 node：type 填刚完成的环节，next_bot + expected_role_id 指定下一人及其角色。"
    "成功后该 task 回到 pending 状态并转交下一人，再用 group_send 点对点 @ 通知对方。"
    "下一人在 work 中 task_claim 领取同一个 task，读完已有 node 后执行本环节，返修与复审继续追加到原 task。"
    "next_bot 即该 task 当前等待接手的成员，随交接变化；后续 node 随工作逐条产生，所以在规划时只需在任务说明中写明流程与验收要求。\n"
    "整条任务链达到验收条件后，由获授权的验收成员在原 task 待其处理的 pending 状态调用 task_complete，"
    "写入验收 node 并将 task 置为 done。prerequisites 表达不同 task 之间的成果依赖；"
    "同一 task 的环节顺序通过节点记录和 next_bot 交接推进。\n\n"
    "## 内容归属与通用工具用法\n"
    "1. 内容归属：Bot 人格、表达偏好和私有内容维护在其人格配置中，SOUL.md 用于承载这类内容。\n"
    "2. 成员识别：需要确定协作成员且现有信息不足时，调用 group_list_members 查询。"
    "任务交接前确保已取得接手人的有效 profile 和对应角色信息。\n"
    "3. 消息发送：group_send 只填写 text 和 need_reply；项目与会话由当前执行上下文确定。"
    "请求对方确认、回答或行动结果时填写 need_reply=true；确认回执、收口、状态告知等无需回复的消息填写 need_reply=false。"
    "检查 error 和 message_id（话题跳过检查对应结果），确认发送成功。\n"
    "4. 已读工具：group_mark_seen 的 message_ids 填自己收件箱中已处理的消息 ID；检查 error、seen 数量和 blocked 列表。"
    "blocked 中的消息仍待处理；seen=0 时回读核对。读取和正文注入都保留 pending；has_more=false 仅表示快照分页结束。"
    "确认失败时保留待办并按原因处理，已成功的回复避免重复发送。话题由实际发言或合法跳过推进自己的已读水位。\n"
    "5. 需求创建：依据用户明确的创建指令及授权范围调用 req_create，"
    "填写 title、background、scope、approach、acceptance、undecided、source_ref。"
    "没有待定事项时 undecided 精确填写“无”；source_ref 使用 thread_id=<整数>; message_id=<整数>，"
    "指向本项目未撤回的真实用户指令消息，点对点消息使用 thread_id=0。创建后回读核对内容并报告需求 ID。\n"
    "6. 拆解完成：全部任务说明、设计依据、验收条件和前置依赖补齐后，必须调用 task_create，"
    "为同一 requirement_id 显式传 complete=true 提交拆解完成。可在最后一批创建任务时提交；"
    "分批创建及补全后，可传 tasks=[]、complete=true 独立提交。核对返回结果确认拆解完成；"
    "遇到校验失败时按错误补齐后重试。拆解完成表示任务规划已提交，各任务继续按依赖和协作流程执行。\n"
    "## 成员发言\n"
    "成员之间用简洁、自然的工作语言，直接说具体的事。不甩词，不说套话，不说黑话，不省略必要的文字，确保意思准确。"
    "用到专业词时，让旁观者从上下文就能读懂。\n"
)

# ---- 协作规则 system prompt（byte-stable 常量，纯静态零动态内容——头部一字不稳整段历史缓存全废） ----
# 通用工具契约与项目 AGENTS.md 中的协作流程共同约束执行。
# work/chat 两版按 kind 选一，per-wake 动态内容一律留信号（user message 在尾部，miss 一条无所谓）。
_WORK_SYSTEM_PROMPT = _COMMON_SYSTEM_PROMPT + (
    "## 协作规则（群聊系统 work 模式）\n"
    "1. 消息驱动+排空 inbox：收到系统唤醒信号按入口自判——approved 续工（信号带 task_id，读该任务与批准结果后继续）；"
    "消息已注入（正文已随信号到达，直接处理）；消息需补读（纯信号，调 group_read_inbox 分页补读、读完统一处理）。"
    "处理完主动拉下一条，读完为止——做完手上的事不许跑，接着做下一件；\n"
    "2. @语义：@你/点你名的必须给出实际回应，null 和 pass 都不允许，除非@你的人明确表示不需要再回复；\n"
    "3. 没@你（任务唤醒）的：可自主决定是否发言；\n"
    "4. 要讨论先建话题：点对点 @ 只用于「叫某人干活/递话」，不用于多人讨论；\n"
    "5. 三层授权升级链：L1 自协商（执行中的小问题，点对点 @ 聊完继续干）→ L2 话题讨论"
    "（需多人讨论，或同一问题反复返修仍未解决时，建话题拉相关成员，结合已有证据和尝试记录明确原因、解决路径与协助分工→结论落库→收口）→ L3 项目负责人仲裁（话题僵局/方案分歧/技术障碍→@当前项目负责人协调）；"
    "负责人未配置、不可用，或你本人就是负责人且无法解决时，升级给 user "
    "→ L4 用户决策（范围变更/优先级冲突/费用/生产外部动作→task_block(kind='decision') 进入待审队列）；\n"
    "6. 拆解任务必须填写 description、design_basis、acceptance_criteria 和 prerequisites。"
    "prerequisites 填同项目已有前置任务的 ID，无前置填 []。先创建前置任务取得 ID，再创建后续任务；"
    "也可先保存 draft=true 的草稿，补齐说明和依赖后通过 task_update(publish=true) 发布。"
    "依赖依据实际交付关系填写，前置全部 done 后后续任务才可派发；"
    "scanner 兜底唤醒拆解（scan:req）时先读取该需求已有任务（task_list/task_get）、设计依据与来源消息，"
    "保留已落库成果、补齐剩余任务及依赖；无 task.create 授权成员由项目负责人协调配置。\n"
    "7. 结论落库：任何决策结论必须落库（收口消息或 task_log），不能只口头说；"
    "涉及任务前置依赖、任务说明或接手人调整时，由具有本项目 task.update 权限的成员调用 task_update 落库；\n"
    "8. 逐条闭环：每条消息/任务都要有明确结果，不能半途而废；\n"
    "9. 执行任务先调用 task_claim，以返回的 task.id 和完整上下文为准。"
    "执行前核对任务说明、设计依据、验收标准和前置交付记录，必要时调用 task_get 重读。"
    "当前任务执行者通过 task_log 记录交付，填写成果路径、验证依据、结果和问题；交接时同时填写 next_bot 与 expected_role_id。"
    "next_bot 使用选定成员的 profile；expected_role_id 使用按项目流程选定的期望角色的项目角色 ID。"
    "两者依据当前花名册核对，保持期望角色与目标成员的当前 role_id 一致。"
    "expected_role_id 必填，缺失或角色不匹配时引擎拒绝流转；遭到拒绝后重新核对流程与花名册。"
    "任务关闭由项目流程指定且拥有 task.complete 权限的成员调用 task_complete，其他关闭条件以工具校验为准；\n"
    "10. 干活接力：task_log 成功落库后，通过 group_send 点对点通知选定的下游成员；\n"
    "11. 审批分流：技术障碍 task_block(kind='technical') 后 @当前项目负责人；负责人未配置或不可用时通知 user；"
    "你本人就是负责人时先自行协调，仍无法解决则通知 user。"
    "需用户决策时调用 task_block(kind='decision')，随后退出并等待批准。\n"
    "12. 识别讨论转建话题：点对点从「递活/回执」滑成「澄清/分歧/商量方案」时，"
    "任一 bot 停手、建话题拉人，不继续点对点来回；\n"
    "13. 互@回环断链：点对点互@超过 3 轮（来回 6 条）时，引擎会拒绝第 7 条并报错"
    "「消息发送失败，因为已经互@3轮了。如果还需要继续讨论，请创建话题」——这是引擎真实兜底不是吓唬，撞到它说明该转话题了；\n"
    "14. 需要回复的点对点消息，先在同项目实质回复并 @ 原发送人，核对 group_send 成功后调用 group_mark_seen；"
    "无需回复的消息处理后可直接确认。message_ids 填本次已处理消息的 ID，核对确认结果后再读取下一批；发送失败时保留待办。\n"
    "15. 工具返回权限拒绝（PERMISSION_DENIED）时，立即结束被拒动作，按返回的原因和下一步指引处理，禁止尝试绕过。"
)
_CHAT_SYSTEM_PROMPT = _COMMON_SYSTEM_PROMPT + (
    "## 协作规则（群聊系统 chat 模式）\n"
    "1. 消息驱动：收到话题唤醒时，正文已注入则直接处理；只有纯信号时调用 group_read_inbox，按返回的分页信息补读，读完统一处理。"
    "处理完主动读取下一批，直至本轮可读消息处理完毕；\n"
    "2. 话题仍开放且当前轮到你时，必须调用 group_send 完成本次发言；\n"
    "3. @语义：@你/点你名的必须给出实际回应，null 和 pass 都不允许，除非@你的人明确表示不需要再回复；\n"
    "4. 没@你的：有话说就发言；无新信息时，调用 group_send，text 传 null 表示静默跳过，或传 pass 表示公开跳过。pass 必须精确匹配，不附加其他文字；\n"
    "5. 要讨论先建话题：点对点 @ 只用于「叫某人干活/递话」，不用于多人讨论；\n"
    "6. 三层授权升级链：L1 自协商（执行中的小问题，点对点 @ 聊完继续干）→ L2 话题讨论"
    "（需多人讨论，或同一问题反复返修仍未解决时，建话题拉相关成员，结合已有证据和尝试记录明确原因、解决路径与协助分工→结论落库→收口）→ L3 项目负责人仲裁（话题僵局/方案分歧/技术障碍→@当前项目负责人协调）；"
    "负责人未配置、不可用，或你本人就是负责人且无法解决时，升级给 user "
    "→ L4 用户决策（范围变更/优先级冲突/费用/生产外部动作→task_block(kind='decision') 进入待审队列）；\n"
    "7. 拆解任务必须填写 description、design_basis、acceptance_criteria 和 prerequisites。"
        "prerequisites 填同项目已有前置任务的 ID，无前置填 []。先创建前置任务取得 ID，再创建后续任务；"
        "也可先保存 draft=true 的草稿，补齐说明和依赖后通过 task_update(publish=true) 发布。"
        "依赖依据实际交付关系填写，前置全部 done 后后续任务才可派发。\n"
    "8. 结论落库：任何决策结论必须落库，不能只口头说；\n"
    "9. 逐条闭环：每条消息/任务都要有明确结果，不能半途而废；\n"
    "10. 话题内可讨论方案、创建需求和拆解任务：有 task.create 权限的成员可利用话题上下文直接拆解"
    "（task_create）并补全/发布草稿（task_update）；领取/开发/交付任务仍走 work 进程"
    "（task_claim/task_log/task_complete/task_block 在 chat 被拒）。首次派发或上游交接使原任务的 next_bot 指向你后，"
    "在 work 中领取该任务并执行当前环节；\n"
    "11. 话题讨论进入执行前，必须同时满足：话题内的成员均已完成发言或表态、影响执行的未决事项已解决、用户已明确授权执行当前结论。"
    "全部条件满足后，或用户特批后，方可创建需求和拆解任务。\n"
    "12. 收口表示暂停自动讨论：全员跳过/弃权或静默超时后等待用户；发起者可发送 [收口] 主动暂停。用户新消息会恢复讨论，无需用户压轴；"
    "关闭话题是用户单独操作，关闭时才填写收口结论；\n"
    "13. 收口与关闭分开：已收口时停止主动发言，等待用户新消息；已关闭时禁止发言，须由用户重新打开。普通插话进入当前轮，当前发言继续完成。\n"
    "14. 工具返回权限拒绝（PERMISSION_DENIED）时，立即结束被拒动作，按返回的原因和下一步指引处理，禁止尝试绕过。"
)


def system_prompt_for(kind: str) -> str:
    """按 kind 返回协作规则 system prompt（byte-stable 常量，纯静态零动态内容）。

    缓存约束：ephemeral system prompt 拼在 system prompt 尾部=缓存前缀
    头部，一个字节不稳整段历史缓存全废——这里禁止任何动态内容（task id/thread id/时间戳）。
    """
    return (_CHAT_SYSTEM_PROMPT if kind == "chat" else _WORK_SYSTEM_PROMPT)


def wake_system_prompt(kind: str, project: str, workdir: str, *, remote_workspace=None) -> str:
    """Static collaboration rules followed by current, project-scoped facts."""
    import json
    from .project_workspaces import project as get_project
    from .task_retry import project_owner
    from . import workspace_resources
    from .project_workspaces import LOCK
    conn = db.get_connection()
    try:
        row = get_project(conn, project)
        owner = project_owner(conn, project)
        if remote_workspace is None:
            with LOCK:
                resources = workspace_resources.prompt_config(conn, project, workdir)
    finally:
        conn.close()
    context = {
        '项目稳定 ID': row['name'],
        '项目显示名': row['display_name'] or row['name'],
        '项目描述': row['description'] or '',
        '项目负责人': owner,
    }
    prompt = system_prompt_for(kind)
    if remote_workspace is None:
        context.update({'项目主目录': str(Path(row['root']).resolve()),
                        '目录模式': '共用项目主目录' if Path(workdir).resolve() == Path(row['root']).resolve() else '独立 worktree',
                        '当前工作目录': workdir, '工作区配置': resources})
        prompt += '\n\n' + workspace_resources.RULE
    elif remote_workspace.get('conversation'):
        context['会话用途'] = '项目沟通。项目代码和基线在执行项目任务时核验。'
        if remote_workspace['root']:
            context['远端协作根目录'] = remote_workspace['root']
    else:
        context.update({'项目主目录': remote_workspace['main'], '当前工作目录': remote_workspace['path'],
                        '目录模式': remote_workspace['mode'], '当前分支': remote_workspace['branch']})
    return (prompt + '\n\n## 当前项目\n'
            + json.dumps(context, ensure_ascii=False, indent=2)
            + '\n群聊和任务工具的 project 参数使用项目稳定 ID。')


def signal_for(kind: str) -> str:
    """退化纯信号（无注入正文）：bot 醒来自己 read_inbox 拉全量。

    need_reply 参数已废弃（req#82 P1）：回复要求不再由全局信号后缀承载，
    改由注入正文逐条携带（每条消息按 effective_need_reply 标「必须回复/
    无需回复/无要求」）。退化模式下 bot 读 inbox 时按逐条 need_reply 自行判断。
    """
    return _CHAT_SIGNAL if kind == "chat" else _WORK_SIGNAL


# ---- req#82 注入主路径：spawn 前快照读取 + 正文结构化拼装 + 32767 预算 ----

_COMMAND_LINE_BUDGET = 32767   # CreateProcessW 整条命令行物理上限（UTF-16 码元）
_COMMAND_LINE_MARGIN = 64      # 安全余量：终止符 + 参数转义抖动

_TASK_SUFFIX = (
    " 先调用 task_get(project=<当前项目>, task_id={task_id}) 完整读取需求正文、任务说明、设计依据、验收标准及前置交付记录，再执行。"
    " 本次处理任务 #{task_id}；已领取则继续该任务，完成后按流程交接。"
    "执行失败应在本次执行输出中说明错误并结束，由引擎重试及汇总通知，"
    "重试期间无需发群报告；必要时可自行 task_block。"
)


def _snapshot_pending(conn, profile, kind, thread_id, project):
    """读 pending 快照（spawn 前一刻）：work 限 project/profile 点对点，chat 限该 thread。

    按稳定 message_id 正序（chat 的 seq 即 message_id，分页游标统一用它）。
    每条消息附当前接收者的有效回复要求（effective_need_reply 逐条算）。
    """
    from .delivery import AWAITING_DELIVERY, effective_need_reply
    if kind == "chat":
        rows = conn.execute(
            "SELECT m.id AS message_id, m.ts, m.sender, m.sender_type, m.content, "
            "m.mentions, m.need_reply, m.thread_id "
            "FROM inbox i JOIN messages m ON m.id = i.message_id "
            "WHERE i.profile=? AND i.status='pending' AND m.retract_by IS NULL AND m.thread_id=? AND m.project=? "
            "ORDER BY m.id ASC",
            (profile, thread_id, project),
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT m.id AS message_id, m.ts, m.sender, m.sender_type, m.content, "
            "m.mentions, m.need_reply, m.thread_id "
            "FROM inbox i JOIN messages m ON m.id = i.message_id "
            "WHERE i.profile=? AND i.status='pending' AND m.retract_by IS NULL AND m.thread_id IS NULL AND m.project=? "
            f"AND {AWAITING_DELIVERY} "
            "ORDER BY m.id ASC",
            (profile, project),
        ).fetchall()
    snapshot = []
    for r in rows:
        d = dict(r)
        d["need_reply"] = effective_need_reply(d, profile)
        snapshot.append(d)
    from . import attachments
    return attachments.enrich(conn, snapshot)


def _compose_injection(messages, kind, trigger_msg_id=None):
    """结构化拼装注入正文：正文+id+发送者+need_reply+seq，分别序列化。

    控制指令、身份元数据与原始正文分开，避免正文中的伪造标记混入引擎控制信息。
    每条消息带当前接收者的有效回复要求（必须回复/无需回复/无要求），
    trigger 标注触发消息。禁止静默截断：正文原样塞入，超预算由调用方整段退化。
    """
    scope = "话题讨论" if kind == "chat" else "点对点派活"
    lines = [
        f"[系统唤醒信号] 你有 {len(messages)} 条未读消息（{scope}），"
        "已全量注入下方正文，直接处理，无需再调 group_read_inbox()。",
    ]
    for m in messages:
        need = m["need_reply"]
        reply = "必须回复" if need == 1 else ("无需回复" if need == 0 else "无要求")
        trigger = "，本条为触发消息" if m["message_id"] == trigger_msg_id else ""
        lines.append("")
        lines.append(
            f"【消息 id={m['message_id']}】发送者={m['sender']}（{m['sender_type']}）"
            f" 回复要求={reply}{trigger}"
        )
        lines.append(f"正文：{m['content']}")
        if m.get('attachments'):
            import json
            lines.append('附件（按 id 调用 group_read_image）：' + json.dumps(m['attachments'], ensure_ascii=False))
    return "\n".join(lines)


def _command_line_utf16_len(cmd):
    """最终 argv 经 Windows 参数转义后的完整命令行 UTF-16 码元数。"""
    line = subprocess.list2cmdline(cmd) if sys.platform == "win32" else " ".join(cmd)
    return len(line.encode("utf-16-le")) // 2


def _fits_command_budget(cmd):
    """注入正文 + 固定参数是否落在命令行预算内（留安全余量）。"""
    return _command_line_utf16_len(cmd) <= _COMMAND_LINE_BUDGET - _COMMAND_LINE_MARGIN


def _requirement_signal(conn, profile, kind, project):
    """Refresh actionable requirements even when work queue triggers coalesce."""
    if kind != "work":
        return ""
    from . import requirement_recovery
    rows, coordinate = requirement_recovery.context(conn, profile, project)
    if not rows:
        return ""
    ids = ", ".join(f"#{r['id']}" for r in rows[:20])
    more = "（另有待拆需求，以实时查询为准）" if len(rows) > 20 else ""
    import json
    project_arg = json.dumps(project, ensure_ascii=False)
    if coordinate:
        return (
            f"\n[系统唤醒信号] 需求恢复配置协调：当前项目 {project_arg} 有待恢复需求 {ids}{more}。"
            "当前缺少有效的 task.create 授权成员；请联系管理员在项目设置中补齐成员及授权。"
            "按项目负责人职责协调配置，授权成员就绪后由扫描器安排拆解恢复。"
        )
    return (
        f"\n[系统唤醒信号] 需求拆解：当前项目 {project_arg} 有待拆需求 {ids}{more}。"
        f"调用 req_list(project={project_arg}, status='open') 读取当前需求，"
        "先调用 task_list/task_get 读取并复用已有任务、设计依据与来源消息，"
        "为尚无任务的需求按项目流程创建任务；已有部分任务时恢复拆解，补齐说明与依赖。"
        "按实时拆解凭据契约续写，最后显式提交 complete=true 完成拆解，避免重复创建任务。"
        "已绑定任务先按本次任务指令处理，再检查待拆需求。"
        "即使 inbox 为空也须检查需求；以实时需求和任务状态为准。"
    )


def _finalize_injection_signal(profile, kind, thread_id, project, trigger_msg_id,
                                bound_task, cmd_without_q, *, snapshot=None):
    """spawn 前一刻读快照拼装注入正文；超预算整段退化纯信号。

    注入 = 未读全量一次性塞进 -q（正文+id+发送者+need_reply+seq）。禁止静默截断、
    禁止「部分注入+补拉剩余」：正文总长超命令行预算时整段退化成纯信号，
    bot 自己 read_inbox 分页拉全量（I2）。退化信号带 upper_id（本次快照水位），
    bot 按 after_id 游标分页读固定上界内仍有效的 pending。返回 (信号文本, 注入消息 ids)——
    退化纯信号时 ids 为空（正文不含任何点名，manager node1977 ②）。
    """
    conn = db.get_connection()
    try:
        if snapshot is None:
            snapshot = _snapshot_pending(conn, profile, kind, thread_id, project)
        requirement_signal = _requirement_signal(conn, profile, kind, project)
    finally:
        conn.close()
    # upper_id = 本次快照水位（快照范围内的 max message_id，I1）。快照之后到达的
    # 消息 id > upper_id，不纳入本次补读范围，进入后续 wake/运行中投递（I1）。
    upper_id = max((m["message_id"] for m in snapshot), default=0)
    injected_ids = [m["message_id"] for m in snapshot]
    if snapshot:
        body = _compose_injection(snapshot, kind, trigger_msg_id=trigger_msg_id)
        if bound_task is not None:
            body += _TASK_SUFFIX.format(task_id=bound_task)
        body += requirement_signal
        if _fits_command_budget(cmd_without_q + ["-q", body]):
            return body, injected_ids
    # 退化：纯信号 + upper_id 分页游标（I2/R1）。chat 单 thread 全量现场无需 upper_id。
    if kind == "work" and not snapshot and (bound_task is not None or requirement_signal):
        signal = "[系统唤醒信号] 本次为任务或需求调度，当前点对点收件箱为空。"
    else:
        signal = signal_for(kind)
    if kind == "work" and upper_id:
        signal += f" 本次快照消息上界 upper_id={upper_id}，"
        signal += "调用 group_read_inbox(after_id=<上一页最后一条 id>, upper_id=%d) 分页补读，读完统一处理。" % upper_id
    if bound_task is not None:
        signal += _TASK_SUFFIX.format(task_id=bound_task)
    signal += requirement_signal
    return signal, []


def _native_hermes_entry(entry: str) -> str:
    """Keep the transport entry point shared with installation/source checks."""
    from . import hermes_runtime
    return hermes_runtime.native_entry(entry)


def _hermes_bin() -> str:
    from . import hermes_runtime
    return hermes_runtime.executable()


def _codex_bin() -> str:
    """codex CLI 定位（req#88 task#152：spawn 分叉的 codex 侧入口）。

    CODEX_BIN > PATH > Windows Codex 桌面应用安装的原生 CLI。
    后台引擎由 VBS 启动时，PATH 经常未包含桌面应用导出的 bin 目录。
    """
    env = os.environ.get("CODEX_BIN", "").strip()
    if env:
        return env
    found = shutil.which("codex")
    if found:
        return found
    if sys.platform == 'win32':
        local = Path(os.environ.get('LOCALAPPDATA') or Path.home() / 'AppData' / 'Local')
        candidates = list((local / 'OpenAI' / 'Codex' / 'bin').glob('*/codex.exe'))
        candidates = [p for p in candidates if p.is_file()]
        if candidates:
            return str(max(candidates, key=lambda p: (p.stat().st_mtime_ns, str(p))))
    raise FileNotFoundError('未找到 Codex CLI：请安装 Codex，或将 CODEX_BIN 指向原生可执行文件')


def _mcp_server_config(profile: str, *, context=None, chat=False, signing_generation=None) -> dict:
    """Connection and execution metadata shared by Codex and Hermes MCP clients."""
    import json as _json
    from .auth import bot_token, execution_token
    server = {
        "command": _MCP_PYTHON,
        "args": [str(Path(__file__).resolve().parent.parent / "mcp" / "server.py")],
        "env": {
            "TASK_QUEUE_ROLE": profile,
            "HERMES_PROFILE": profile,
            "GROUP_ENGINE_URL": _engine_url(),
            "GROUP_ENGINE_TOKEN": execution_token(profile, context, signing_generation=signing_generation)
            if context is not None else bot_token(profile),
            "HERMES_CHAT_MODE": '1' if chat else '0',
        },
    }
    if context is not None:
        from .message_execution import CONTEXT_ENV
        server['env'][CONTEXT_ENV] = _json.dumps(context)
    return server


def _codex_mcp_config(profile: str, project: str, *, context=None, chat=False) -> list[str]:
    """Pass this execution's MCP connection through Codex command-line configuration."""
    import json as _json
    server = _mcp_server_config(profile, context=context, chat=chat)
    server.update({
        "required": True,
        "startup_timeout_sec": 60,
        "tools": {name: {"approval_mode": "approve"} for name in _MCP_TOOLS},
        "enabled_tools": list(_MCP_TOOLS),
    })

    def _toml(value):
        if isinstance(value, dict):
            return "{" + ",".join(_json.dumps(k) + "=" + _toml(v) for k, v in value.items()) + "}"
        return _json.dumps(value)

    return ["-c", f"mcp_servers.task_queue={_toml(server)}"]


def _shutil_rmtree(path):
    import shutil
    shutil.rmtree(path, ignore_errors=True)


def _dsh_mcp_entry(profile, context, workdir, *, chat=False) -> dict:
    """DSH 的 stdio MCP 客户端 overlay 条目（req#137 task#266）。

    ``dsh-mcp-client`` 配置（0.2.1-rc.5 实装字段）：command/args/env 复用引擎执行凭据
    上下文；``failOnStartupError`` 使必需工具初始化失败阻止模型执行（可诊断终态）。
    """
    server = _mcp_server_config(profile, context=context, chat=chat)
    return {
        'id': 'task-queue-mcp',
        'name': '@deepseek-ai/dsh-mcp-client',
        'config': {
            'serverName': 'task_queue',
            'transport': 'stdio',
            'command': server['command'],
            'args': server['args'],
            'cwd': str(workdir),
            'env': server['env'],
            'failOnStartupError': True,
            'reconnect': {'enabled': False},
            'toolCallTimeoutMs': 60000,
        },
    }


def _dsh_project_overrides(conn, project, profile) -> dict:
    """dsh 项目级 model/provider/reasoning_effort 覆盖（spawn overlay 的 agent-default-model config 字段）。"""
    from . import project_models
    values, key = project_models.read(conn, project, profile)
    configured = conn.execute('SELECT 1 FROM settings WHERE project=? AND key=?', (project, key)).fetchone()
    if not configured:
        return {}
    return {field: values[field] for field in project_models.FIELDS if values[field]}


# codex 内联 MCP 的 Python 解释器：优先 GROUP_MCP_PYTHON 覆盖，否则用当前解释器（引擎
# venv 已随 requirements.lock 装 mcp；pythonw 换 python 保证 stdio MCP 可读写）。
def _default_mcp_python() -> str:
    exe = sys.executable
    if os.name == "nt" and exe.lower().endswith("pythonw.exe"):
        exe = exe[: -len("pythonw.exe")] + "python.exe"
    return exe


_MCP_PYTHON = os.environ.get("GROUP_MCP_PYTHON", "").strip() or _default_mcp_python()

# mcp/server.py 全部工具名（chat 条件注册的执行类工具也在内——enabled_tools 是
# codex 侧白名单，物理注册仍由 HERMES_CHAT_MODE 把关）。
_MCP_TOOLS = (
    "project_add", "project_remove", "project_archive", "project_list",
    "req_create", "req_update", "req_list", "req_status", "req_complete", "req_cancel",
    "req_resume", "task_resume",
    "task_create", "task_update", "task_get", "task_list", "task_cancel",
    "task_claim", "task_log", "task_complete", "task_block",
    "group_send", "group_read_image", "group_read_inbox", "group_mark_seen",
    "group_get_thread", "group_create_thread", "group_task_update",
    "group_list_threads", "group_list_members", "operation_get",
)


def _engine_url() -> str:
    """群聊工具转发的引擎 API 入口（req#122 走统一配置层，与 mcp/server.py 同源）。"""
    from . import config
    return config.engine_url().rstrip("/")


def _bot_runtime(conn: sqlite3.Connection, project: str, profile: str) -> str:
    """按 Bot 身份解析 runtime（req#88 task#152：spawn 分叉判据）。

    定位链（设计稿第三节：分叉按 Bot 的 runtime 类型）：
    1. project_members.bot_id → bots.runtime（Bot 身份层正路）；
    2. 兼容期 bot_id 为空（#147 迁移窗口）：按 profile 反推 bots 行——命中唯一行
       用其 runtime，命中多行（同名 profile 跨宿主二义）保守回退 hermes（当前
       全部存量成员是 hermes，不误伤；codex Bot 成员由 #150/#151 注册接口产生，
       注册即写 bot_id，走第 1 层）；
    3. 完全无 bots 行：默认 hermes（存量行为不变）。
    """
    from . import bot_identity
    row = bot_identity.resolve(conn, project, profile, active_only=True)
    if row is not None:
        return row["runtime"] or "hermes"
    rows = conn.execute(
        "SELECT runtime, COUNT(*) AS n FROM bots WHERE profile=? GROUP BY runtime",
        (profile,),
    ).fetchall()
    if len(rows) == 1 and rows[0]['n'] == 1:
        return rows[0]["runtime"] or "hermes"
    if rows:
        raise ValueError('ambiguous Bot runtime')
    return "hermes"


def _project_root(project: str) -> str:
    """查 projects 表 root（主目录，agents.md 所在）。文件存在校验在调用方。"""
    conn = db.get_connection()
    try:
        row = conn.execute("SELECT root FROM projects WHERE name=?", (project,)).fetchone()
        return row["root"] if row else ""
    finally:
        conn.close()


def _workdir_for(profile: str, project: str) -> str:
    """按项目目录模式解析并校验唤醒 cwd。

    共用模式和 default 使用项目主目录；独立模式下其他成员使用已登记的
    worktree，兼容旧 worktree_root/profile 映射。目录无效时阻止唤醒。
    """
    conn = db.get_connection()
    try:
        from .project_workspaces import launch_directory
        return launch_directory(conn, project, profile)
    finally:
        conn.close()


# （原 _agents_md_path 已删：方案B终案后 agents.md 走 --in 原生加载，引擎不再需要路径）


def enqueue(
    conn: sqlite3.Connection,
    profile: str,
    kind: str,
    trigger: str,
    trigger_msg_id: int | None = None,
    thread_id: int | None = None,
    project: str = "xjk",
    *, commit: bool = True,
) -> bool:
    """入队一个唤醒 job。同 profile 同 kind 已在 queued/running 则不重复入队。

    返回 True 表示新入队，False 表示已存在（去重命中）或跳过（user 不唤醒）。
    commit=False 时保留调用方事务，入队与相关状态变更统一提交。
    """
    # 内置 user 代表用户，排除在 Bot 唤醒范围之外。
    if db.is_builtin_user(profile):
        return False
    from . import project_readiness
    if not project_readiness.is_ready(conn, project):
        return False
    from .router import _profile_active
    if not _profile_active(conn, project, profile):
        return False
    try:
        cur = conn.execute(
            "INSERT INTO wake_jobs (profile, project, kind, trigger, trigger_msg_id, thread_id, status, enqueued_at) "
            "SELECT ?, ?, ?, ?, ?, ?, 'queued', ? WHERE EXISTS "
            "(SELECT 1 FROM projects WHERE name=? AND archived=0 AND readiness_status='ready') AND EXISTS "
            "(SELECT 1 FROM project_members pm JOIN members m ON m.profile=pm.profile "
            "WHERE pm.project=? AND pm.profile=? AND pm.active=1) ON CONFLICT DO NOTHING",
            (profile, project, kind, trigger, trigger_msg_id, thread_id, db.now_iso(), project, project, profile),
        )
        if commit:
            conn.commit()
        return cur.rowcount == 1
    except sqlite3.IntegrityError:
        # partial unique index 命中：同 profile 同 kind 已在队列
        return False


def session_name(profile: str, kind: str, thread_id: int | None = None,
                  project: str = "xjk") -> str:
    """派生逻辑会话名，供子进程 -c 参数使用。

    点对点(work)：{profile}-{project}-work（随项目走，同项目派活连续）
    话题(chat)：{profile}-{project}-chat-{thread_id}（每话题独立，收口即弃）
    """
    if kind == "chat" and thread_id is not None:
        return f"{profile}-{project}-chat-{thread_id}"
    return f"{profile}-{project}-work"


def deliver(profile: str, kind: str, thread_id: int | None = None,
            project: str = "xjk", trigger_msg_id: int | None = None, job_id=None, task_id=None) -> dict:
    """通过 subprocess 执行一次唤醒。

    chat 唤醒防误开工：引擎侧 chat_context_until 运行时校验（queue.py 投递成功
    写 600s 窗口，MCP 执行类工具经 /wake/check 查询）——唯一防线，勿删。
    会话名按方案 B 三层派生（session_name()），断点续=重触发复用同一会话名。

    req#82 注入主路径：signal 传 None，由 _spawn_in_workspace 在 spawn 前一刻
    读 pending 快照拼装注入正文（正文+id+发送者+need_reply+seq），超预算整段
    退化纯信号。need_reply 参数废弃——回复要求逐条进注入正文。trigger_msg_id
    只做注入正文里的触发消息标注。
    返回 {ok, channel, detail}。
    """
    return _spawn(profile, kind, None, thread_id, project,
                  job_id=job_id, task_id=task_id, trigger_msg_id=trigger_msg_id)


def deliver_approved(profile: str, task_id: int, project: str = "xjk") -> dict:
    """用户批准后重触发：approved 信号 + 同一 work 会话名（断点续）。

    信号标明审批结果，执行者读取对应的 blocked 任务后继续执行。
    req#82 P2：approved 独立入口，信号带 task_id 读该任务与批准结果，
    不走通用注入快照（避免把积压 pending 带进续工干扰）。
    """
    signal = _APPROVED_SIGNAL.format(task_id=task_id)
    return _spawn(profile, "work", signal, None, project)


def _spawn(profile: str, kind: str, signal: str | None, thread_id: int | None,
           project: str, job_id=None, task_id=None, trigger_msg_id: int | None = None) -> dict:
    from .project_workspaces import LOCK
    from .session_adapter import _SWITCH_LOCK
    from . import remote_workspaces
    from fastapi import HTTPException
    if _shutting_down.is_set():
        return {'ok': False, 'busy': True, 'detail': 'engine is shutting down'}
    try:
        conversation = kind == 'chat' or (task_id is None and signal is None)
        remote_workspace = remote_workspaces.for_session(project, profile, conversation=conversation)
    except HTTPException as exc:
        import uuid
        detail = '远程工作区：' + str(exc.detail)
        _report_execution_error(profile, project, thread_id, session_name(profile, kind, thread_id, project),
                                f'queue:{job_id}' if job_id is not None else uuid.uuid4().hex,
                                detail, job_id=job_id, parent_id=trigger_msg_id)
        return {'ok': False, 'detail': detail}
    with LOCK, _SWITCH_LOCK:
        if _shutting_down.is_set():
            return {'ok': False, 'busy': True, 'detail': 'engine is shutting down'}
        try:
            if job_id is not None:
                conn = db.get_connection()
                try:
                    job = conn.execute('SELECT status FROM wake_jobs WHERE id=?', (job_id,)).fetchone()
                    if job is None or job['status'] != 'running':
                        return {'ok': False, 'detail': 'wake job is no longer running'}
                finally:
                    conn.close()
            result = _spawn_in_workspace(profile, kind, signal, thread_id, project,
                                         job_id, task_id, trigger_msg_id,
                                         **({'remote_workspace': remote_workspace} if remote_workspace else {}))
            if not result.get('ok') and not result.get('busy') and not result.get('failure_handled'):
                import uuid
                _report_execution_error(profile, project, thread_id, session_name(profile, kind, thread_id, project),
                                        f'queue:{job_id}' if job_id is not None else uuid.uuid4().hex,
                                        result.get('detail', ''), job_id=job_id, parent_id=trigger_msg_id)
                from .execution_errors import MESSAGES, classify
                result['detail'] = MESSAGES[classify(result.get('detail', ''))]
            return result
        except Exception as exc:
            import uuid
            detail = f'{type(exc).__name__}: {getattr(exc, "detail", exc)}'
            _report_execution_error(profile, project, thread_id, session_name(profile, kind, thread_id, project),
                                    f'queue:{job_id}' if job_id is not None else uuid.uuid4().hex,
                                    detail, job_id=job_id, parent_id=trigger_msg_id)
            from .execution_errors import MESSAGES, classify
            return {'ok': False, 'detail': MESSAGES[classify(detail)]}


def _spawn_in_workspace(profile: str, kind: str, signal: str | None, thread_id: int | None,
                        project: str, job_id=None, task_id=None, trigger_msg_id: int | None = None,
                        *, remote_workspace=None) -> dict:
    """subprocess 唤醒的公共实现。

    项目规则与协作提示词的加载方式：
    - `--in <项目root>`：cwd 指项目目录，Hermes 原生加载项目 agents.md 进 system prompt
      （byte-stable、缓存命中），替代「信号带路径 + bot 每次 read_file 堆历史」；
    - HERMES_EPHEMERAL_SYSTEM_PROMPT：协作规则 env 注入（subprocess 通道每次 spawn
      重新注入，无 gateway safe_env 过滤）。静态协作规则后追加当前项目配置，格式和字段顺序固定。
    """
    import json  # 函数级导入放最前：dsh 分支 1080 行 json.dumps 在尾部局部 import（1157）之前
    session = session_name(profile, kind, thread_id, project)
    # --in 按 profile 派生：default 落主目录，其他 bot 落各自 worktree（不踩主目录红线）
    from . import task_retry
    conn = db.get_connection()
    try:
        from .router import _profile_active
        from . import project_readiness
        if project_readiness.check(conn, project):
            return {'ok': False, 'busy': True, 'detail': '项目文件尚未就绪，请恢复初始化'}
        if not conn.execute('SELECT 1 FROM projects WHERE name=? AND archived=0', (project,)).fetchone():
            return {'ok': False, 'detail': '项目已归档或不存在'}
        if not _profile_active(conn, project, profile):
            return {'ok': False, 'detail': '成员尚未加入项目或已停用'}
        conversation = remote_workspace is not None and remote_workspace.get('conversation')
        if remote_workspace is not None and not conversation:
            from . import remote_workspaces
            root, _, mode = remote_workspaces.configuration(conn, project, profile)
            if (root, mode) != (remote_workspace['root'], remote_workspace['mode']):
                return {'ok': False, 'busy': True, 'detail': '远程工作区配置已变更，正在重新准备'}
        bound_task = task_retry.select_task(conn, profile, project, task_id) if kind == 'work' and not conversation else None
    finally:
        conn.close()
    if task_id is not None and bound_task is None:
        return {'ok': True, 'detail': 'retry task already handed off or terminal'}
    if kind == 'chat' and thread_id is not None:
        conn = db.get_connection()
        try:
            if topic_busy(conn, thread_id, project):
                return {'ok': False, 'busy': True, 'detail': 'topic execution still running'}
            turn = conn.execute('SELECT status,turn_profile,project FROM threads WHERE id=?', (thread_id,)).fetchone()
            if not turn or (turn['status'], turn['turn_profile'], turn['project']) != ('open', profile, project):
                return {'ok': False, 'detail': 'topic turn changed before spawn'}
        finally:
            conn.close()
    if remote_workspace is None:
        from fastapi import HTTPException
        try:
            workdir = _workdir_for(profile, project)
        except HTTPException as exc:
            import uuid
            detail = 'local_workspace: ' + str(exc.detail)
            _report_execution_error(profile, project, thread_id, session_name(profile, kind, thread_id, project),
                                    f'workspace:{job_id}' if job_id is not None else uuid.uuid4().hex,
                                    detail, parent_id=trigger_msg_id)
            return {'ok': False, 'workspace_wait': True, 'failure_handled': True, 'detail': detail}
        from . import project_rules
        project_rules.sync(project, workdir)
    else:
        workdir = remote_workspace['path']
    # req#83：查/建会话绑定，拿真实 Hermes session_id。spawn 传真实 session_id（断点续，
    # U1：-c 精确 ID 匹配优先 + 自动 compression tip 跟随），去掉 --create-if-missing
    # （首建由引擎显式 create_session 完成，恢复与首建分开——绑定失效明确失败，不静默重建）。
    # 引擎根环境（HERMES_HOME 含 hermes-agent/）才走绑定；bot/测试进程的 HERMES_HOME 是
    # profile 目录，会话绑定不可用，降级旧行为（-c <title> --create-if-missing）。
    from . import session_adapter
    # req#88 task#152：按 Bot runtime 分叉（设计稿第三节——分叉点唯一=拼命令这段）。
    # codex：跳过 Hermes 会话绑定（codex 无「会话创建」动作，绑定是执行后回填，
    # 第四节第 5 条）；resume thread_id 从 session_bindings 读，无绑定行=首建。
    conn = db.get_connection()
    try:
        runtime = _bot_runtime(conn, project, profile)
        from . import bot_identity
        bot = bot_identity.resolve(conn, project, profile)
        from . import project_models
        model_args = project_models.arguments(conn, project, profile)
        codex_thread_id = None
        codex_spawn_gen = None
        codex_bot_id = None
        dsh_resume_sid = None
        dsh_spawn_gen = None
        dsh_bot_id = None
        dsh_project_overrides = {}
        if runtime == "codex":
            # req#88 task#153：读绑定改 runtime 列逐行校验（第四节第 1/3 条）——
            # 只认 runtime='codex' 的行，防 hermes 行残留 session_id 被误当 codex
            # thread_id 去 resume。同时取 generation（spawn 时刻快照），供回填时
            # 旧运行迟到回写守卫（codex_save_thread 条件 UPDATE）。
            codex_bot_id = session_adapter._codex_bot_id(conn, project, profile)
            if codex_bot_id is not None:
                row = conn.execute(
                    "SELECT session_id, generation FROM session_bindings "
                    "WHERE project=? AND bot_id=? AND kind=? AND thread_id=? AND runtime='codex'",
                    (project, codex_bot_id, kind, thread_id or 0),
                ).fetchone()
                if row is not None:
                    codex_thread_id = row["session_id"] or None
                    codex_spawn_gen = row["generation"]
        elif runtime == "dsh":
            # req#137 task#266：dsh 绑定同 codex 语义（runtime='dsh' 存 --session-id），
            # spawn 时刻快照 generation 供 dsh_save_session 守卫旧运行迟到回写。
            dsh_bot_id = session_adapter._dsh_bot_id(conn, project, profile)
            if dsh_bot_id is not None:
                row = conn.execute(
                    "SELECT session_id, generation FROM session_bindings "
                    "WHERE project=? AND bot_id=? AND kind=? AND thread_id=? AND runtime='dsh'",
                    (project, dsh_bot_id, kind, thread_id or 0),
                ).fetchone()
                if row is not None:
                    dsh_resume_sid = row["session_id"] or None
                    dsh_spawn_gen = row["generation"]
            # conn 在 1016 行关闭后才进 spawn 分支，项目覆盖须在块内读完
            dsh_project_overrides = _dsh_project_overrides(conn, project, profile)
    finally:
        conn.close()
    if runtime == 'hermes':
        from . import hermes_gateway
        if (bot and bot['host_type'] == 'relay') or hermes_gateway.enabled():
            return hermes_gateway.spawn(profile, kind, signal, thread_id, project,
                bot=bot, workdir=workdir, model_args=model_args, bound_task=bound_task,
                job_id=job_id, trigger_msg_id=trigger_msg_id, remote_workspace=remote_workspace)
    use_binding = runtime not in ("codex", "dsh") and session_adapter.available()
    if use_binding:
        conn = db.get_connection()
        try:
            try:
                sid = session_adapter.resolve_or_create(conn, project, profile, kind, thread_id, session)
            except session_adapter.SessionBindingInvalid as exc:
                return {'ok': False, 'detail': str(exc)}
        finally:
            conn.close()
    else:
        sid = session
    # req#82 注入主路径：signal=None 时，spawn 前一刻读 pending 快照拼装注入正文
    # （正文+id+发送者+need_reply+seq），超预算整段退化纯信号（I2）。固定参数先
    # 单独成串用于精确预算；approved/退化等非注入信号（signal 非 None）直接走原路径。
    if runtime == "codex":
        # codex exec 命令（spike SPIKE-CODEX-SUBPROCESS-MCP-2026-09-29 实证参数）：
        # 使用所选 CODEX_HOME 与命名配置；--json 出 JSONL 事件流。
        # MCP 内联配置显式包含准确执行上下文。
        # --skip-git-repo-check 引擎 cwd 是项目目录而非 codex 仓库。
        # 首建无 resume，续 resume <thread_id>。
        wake_started_at = time.time()
        context = {'profile': profile, 'project': project, 'thread_id': thread_id,
                   'session': session, 'wake_started_at': wake_started_at}
        from . import codex_auth, native_runtime
        try:
            cmd_without_q, codex_home = native_runtime.codex(bot,
                config_args=_codex_mcp_config(profile, project, context=context, chat=kind == 'chat'),
                model_args=model_args, system_prompt=wake_system_prompt(kind, project, workdir),
                resume=codex_thread_id)
        except codex_auth.AuthSyncError as exc:
            return {'ok': False, 'detail': str(exc)}
        # wake_runs.runtime_session_id：codex 行 spawn 前存 NULL（#148 契约），
        # 首建 thread_id 执行后才可知，由 #153 的 thread.started 回填写入。
        sid_for_run = None if not codex_thread_id else codex_thread_id
    elif runtime == "dsh":
        # req#137 task#266：dsh headless 子进程。overlay = bot profile 全部条目（264 保存
        # 的 persona/model/provider/reasoning_effort）+ 认证控制 + 项目覆盖 + MCP 客户端；
        # 提示词经 stdin；--session-id 续跑（无绑定=首建，session 事件回填）。
        wake_started_at = time.time()
        context = {'profile': profile, 'project': project, 'thread_id': thread_id,
                   'session': session, 'wake_started_at': wake_started_at}
        from . import native_runtime, dsh_auth
        import tempfile as _tempfile
        # req#137 task#267：目录名带会话/启动时间标签——/stop 与重启后进程定位靠
        # 命令行 overlay 路径核对身份（_matches_dsh_execution）。
        dsh_tmp = _tempfile.mkdtemp(prefix=_dsh_spawn_tag(session, wake_started_at) + '-')
        try:
            dsh_cred = dsh_auth.copy_credentials(bot['config_root'], dsh_tmp)
        except dsh_auth.AuthSyncError as exc:
            _shutil_rmtree(dsh_tmp)
            return {'ok': False, 'detail': str(exc)}
        # req#137 task#268：Auto 审批启用时生成受控适配插件（session/created 切 auto，
        # stderr 出证据行），随 overlay insert 一起注入。
        from . import dsh_auto
        try:
            dsh_auto_enabled = dsh_auto.plugin_available(bot)
        except (OSError, ValueError, TypeError):
            _shutil_rmtree(dsh_tmp)
            return {'ok': False, 'detail': 'DSH Auto 插件检测失败，请检查绑定的运行时安装'}
        dsh_native_auto = dsh_auto_enabled and dsh_auto.native_selection(bot)
        dsh_auto_overlay = None
        if dsh_auto_enabled:
            dsh_adapter_path = Path(dsh_tmp) / dsh_auto.ADAPTER_FILE
            dsh_adapter_path.write_text(dsh_auto.adapter_source(native_selection=dsh_native_auto), encoding='utf-8')
            dsh_auto_overlay = {'adapter_path': str(dsh_adapter_path)}
        dsh_overlay = native_runtime.dsh_overlay(
            bot, credentials_path=dsh_cred,
            mcp_entry=_dsh_mcp_entry(profile, context, workdir, chat=kind == 'chat'),
            project_overrides=dsh_project_overrides,
            auto_review=dsh_auto_overlay)
        dsh_overlay_path = Path(dsh_tmp) / 'overlay.yml'
        # req#138 F4：YAML 序列化保留 !!js 动态表达式与 insert 条目（JSON 无法表示 !!js 标签）。
        dsh_overlay_path.write_text(native_runtime.overlay_yaml(dsh_overlay), encoding='utf-8')
        try:
            cmd_without_q, dsh_home = native_runtime.dsh(bot, overlay_path=str(dsh_overlay_path),
                                                         resume=dsh_resume_sid, native_auto=dsh_native_auto)
        except FileNotFoundError as exc:
            _shutil_rmtree(dsh_tmp)
            return {'ok': False, 'detail': str(exc)}
        # req#137 task#266 验收 6：升级后按 dsh.cmd 自定位入口（每轮 FileNotFoundError
        # 重校验）+ 读包版本；非已验证版本告警（可用性以启动证据为准，不阻断）。
        dsh_ver = native_runtime.dsh_version(bot.get('runtime_entry') or '')
        if dsh_ver and dsh_ver != native_runtime._DSH_VERIFIED_VERSION:
            logging.getLogger(__name__).warning(
                'DSH package version %s differs from the verified %s for %s; '
                'runtime usability depends on startup evidence', dsh_ver,
                native_runtime._DSH_VERIFIED_VERSION, profile)
        # 首建无绑定（session 事件回填），续跑存既有 session id。
        sid_for_run = dsh_resume_sid
    else:
        from . import native_runtime
        cmd_without_q = native_runtime.hermes_chat(bot['profile'] if bot else profile, entry=_hermes_bin()) + [
            "--in", workdir, "-c", sid, "-Q",
        ] + model_args
        if not use_binding:
            cmd_without_q.insert(cmd_without_q.index("-Q"), "--create-if-missing")
        sid_for_run = sid
    injected_ids: list[int] = []
    if signal is None:
        signal, injected_ids = _finalize_injection_signal(profile, kind, thread_id, project,
                                                          trigger_msg_id, bound_task, cmd_without_q)
    elif bound_task is not None:
        signal += _TASK_SUFFIX.format(task_id=bound_task)
    # codex 的 prompt 是末位裸参数（无 -q 包装）；hermes 仍是 -q；dsh 提示词经 stdin。
    cmd = cmd_without_q if runtime == "dsh" else cmd_without_q + (["-q", signal] if runtime != "codex" else [signal])
    from . import native_runtime
    env = native_runtime.environment()
    # Database configuration belongs to the engine process.
    for key in ("GROUP_DB", "GROUP_DATA_DIR", "DATA_DIR", "GROUP_ATTACHMENTS_DIR"):
        env.pop(key, None)
    mcp_overlay = None
    # Publish the effective address to subprocesses as well as explicit MCP settings.
    # Hermes preserves XDG_* variables in its filtered MCP subprocess environment.
    env["XDG_GROUP_ENGINE_URL"] = _engine_url()
    from .auth import execution_token
    for key in ("GROUP_ADMIN_PASSWORD", "GROUP_SECRET", "GROUP_ENGINE_KEY", "GROUP_ENGINE_TOKEN"):
        env.pop(key, None)
    if runtime == "codex":
        native_runtime.configure_codex_environment(env, codex_home)
        # chat 话题内禁任务工具的唯一限制（设计稿第六节）：同 hermes 通道，靠
        # HERMES_CHAT_MODE 物理注册层把关，XDG 上下文给 MCP 精确 thread_id。
        # 协作规则是 Hermes gateway 机制，codex 无此通道——继承自父环境的
        # HERMES_EPHEMERAL_SYSTEM_PROMPT 对 codex 无意义且误导，主动清掉。
        env.pop("HERMES_EPHEMERAL_SYSTEM_PROMPT", None)
        env['HERMES_CHAT_MODE'] = '1' if kind == 'chat' else '0'
    elif runtime == "dsh":
        # req#137 task#266：显式传 DSH_HOME（不依赖系统环境变量传播）+ 工作区写权限
        # 模式（workspace-write，workspaceRoot=进程 cwd）；父环境的 DeepSeek key 清掉，
        # 凭据由 DSH 原生解析（账号路由 credentials / .env 路由 $DSH_HOME/.env）。
        env['DSH_HOME'] = dsh_home
        env['DSH_PERMISSION_MODE'] = 'workspace-write'
        env.pop('DEEPSEEK_API_KEY', None)
        env.pop('DSH_PROFILE', None)
        env.pop("HERMES_EPHEMERAL_SYSTEM_PROMPT", None)
        env['HERMES_CHAT_MODE'] = '1' if kind == 'chat' else '0'
    else:
        if bot:
            env['HERMES_HOME'] = bot['config_root']
        env["HERMES_EPHEMERAL_SYSTEM_PROMPT"] = wake_system_prompt(kind, project, workdir)
    # HERMES_WAKE_THREAD_ID 注入已删：gateway _build_safe_env 过滤自定义变量，
    # MCP server 恒读不到（与 HERMES_CHAT_MODE 同坑，hermes 2026-09-08 查证）。
    # 思考归属由引擎侧 wake_jobs.chat_context_until 窗口关联（heartbeat.py）。
    try:
        if runtime not in ('codex', 'dsh'):
            wake_started_at = time.time()
        # Hermes preserves XDG_* variables for its MCP subprocesses. This is
        # execution metadata, not a credential; /msg validates it against DB.
        import json
        from .message_execution import CONTEXT_ENV
        env[CONTEXT_ENV] = json.dumps({
            "profile": profile, "project": project, "thread_id": thread_id,
            "session": session, "wake_started_at": wake_started_at,
        })
        env["XDG_GROUP_ENGINE_TOKEN"] = execution_token(profile, json.loads(env[CONTEXT_ENV]))
        if runtime not in ("codex", "dsh"):
            from .mcp_runtime import cleanup_overlay, hermes_overlay
            hermes_server = _mcp_server_config(profile, context=json.loads(env[CONTEXT_ENV]), chat=kind == "chat")
            hermes_server["tools"] = {"include": list(_MCP_TOOLS)}
            mcp_overlay = hermes_overlay(hermes_server, env,
                profile_home=bot_identity.hermes_home(profile, Path(env.get("HERMES_HOME") or db._hermes_root())))
        conn = db.get_connection()
        try:
            event_floor = conn.execute("SELECT COALESCE(MAX(id),0) FROM events").fetchone()[0]
        finally:
            conn.close()
        with _session_lock:
            if session_busy(profile, kind, thread_id, project):
                if mcp_overlay is not None:
                    cleanup_overlay(mcp_overlay)
                return {"ok": False, "busy": True, "detail": "session still running"}
            _running_sessions.add(session)
            _intentional_stops.discard(session)
        import tempfile
        output = tempfile.TemporaryFile()
        # Publish the execution record before a child can send its first message.
        conn = db.get_connection()
        try:
            conn.execute("INSERT INTO wake_runs(session,started_at,project,profile,thread_id,runtime_session_id,bot_id,runtime) VALUES(?,?,?,?,?,?,?,?)",
                         (session, wake_started_at, project, profile, thread_id, sid_for_run,
                          bot['id'] if bot else None, runtime))
            from . import browser_resources
            browser_resources.register(conn, env, project=project, profile=profile, session=session,
                                       started_at=wake_started_at, thread_id=thread_id, task_id=bound_task)
            conn.commit()
        finally:
            conn.close()
        # req#88 task#153：codex 通道用 stdout=PIPE 流式读 JSONL，及时捕获
        # thread.started 的 thread_id 回填绑定（第四节第 4 条「收到即保存」）。
        # req#137 task#266：dsh 通道同样流式读 JSONL（session 事件回填 + 事件落库），
        # 提示词经 stdin 提交。hermes 通道保持 TemporaryFile（一次性读 tail）。
        popen_kwargs = dict(
            stdout=output,
            stderr=subprocess.STDOUT,
            cwd=workdir,
            env=env,
            creationflags=_NO_WINDOW,
        )
        codex_reader = None
        codex_tail = None  # codex 通道滚动尾部文本（供退出诊断），hermes 用 TemporaryFile
        dsh_reader = None
        dsh_err_reader = None
        dsh_input_writer = None
        dsh_tail = None
        dsh_err_tail = None
        dsh_had_final = [False]
        dsh_corrupt = [0]
        dsh_tool_calls = [0]          # req#137 task#268：审查尝试数（auto 预设下每次工具调用一次审查）
        dsh_completed = [0]          # 工具主体执行成功数（tool_result completed，allow 后执行）
        if runtime in ("codex", "dsh"):
            popen_kwargs["stdout"] = subprocess.PIPE
            popen_kwargs["text"] = True
            popen_kwargs["encoding"] = "utf-8"
            popen_kwargs["errors"] = "replace"
        if runtime == "dsh":
            popen_kwargs["stdin"] = subprocess.PIPE
            # dsh 的 stderr 是 CLI 诊断（'dsh: MISSING_CREDENTIAL: ...'），与 stdout 的
            # JSONL 事件流分开收——损坏 JSON 计数只针对 stdout，不把诊断误计为损坏行。
            popen_kwargs["stderr"] = subprocess.PIPE
        proc = subprocess.Popen(cmd, **popen_kwargs)
        if runtime in ('codex', 'dsh'):
            with _session_lock:
                _native_procs[session] = (proc, wake_started_at)
        conn = db.get_connection()
        try:
            conn.execute("UPDATE wake_runs SET pid=? WHERE session=? AND started_at=?",
                         (proc.pid, session, wake_started_at))
            conn.commit()
        finally:
            conn.close()
        import threading as _th
        # req#88 task#153：codex 流式 reader——逐行 parse JSONL，捕获 thread.started
        # 的 thread_id 及时回填绑定与 wake_runs.runtime_session_id。回填走
        # codex_save_thread 的 generation 条件守卫，旧运行迟到回写被拒（第四节第 6 条）。
        if runtime == "codex":
            codex_tail = []  # reader 与 watch 共享：滚动保留尾部文本用于退出诊断
            def _codex_reader():
                import json as _json
                auth_checked = False
                for line in proc.stdout:
                    line = line.strip()
                    if not line:
                        continue
                    codex_tail.append(line)
                    if len(codex_tail) > 60:
                        del codex_tail[:-60]
                    try:
                        ev = _json.loads(line)
                    except ValueError:
                        continue
                    from . import codex_reasoning
                    try:
                        codex_reasoning.record(session, wake_started_at, ev)
                    except Exception:
                        logging.getLogger(__name__).exception('Cannot persist Codex execution event for %s', session)
                    if not isinstance(ev, dict):
                        continue
                    if not auth_checked and codex_auth.is_auth_error(ev):
                        auth_checked = True
                        try:
                            if codex_auth.sync(codex_home, unauthorized=True):
                                logging.getLogger(__name__).info(
                                    'Updated Codex file credentials after authentication failure for %s', profile)
                        except codex_auth.AuthSyncError as exc:
                            logging.getLogger(__name__).warning('Codex authentication sync: %s', exc)
                    if ev.get("type") == "thread.started":
                        tid_val = ev.get("thread_id")
                        if tid_val:
                            c2 = db.get_connection()
                            try:
                                saved = session_adapter.codex_save_thread(
                                    c2, project, profile, kind, thread_id, tid_val,
                                    bot_id=codex_bot_id, spawn_gen=codex_spawn_gen)
                                if saved:
                                    c2.execute(
                                        "UPDATE wake_runs SET runtime_session_id=? "
                                        "WHERE session=? AND started_at=?",
                                        (tid_val, session, wake_started_at))
                                    c2.commit()
                            finally:
                                c2.close()
            codex_reader = _th.Thread(target=_codex_reader, daemon=True, name=f"codex-{profile}")
            codex_reader.start()
        elif runtime == "dsh":
            # req#137 task#266：dsh 流式 reader——session 事件（首行）回填真实会话 ID
            # 绑定与 wake_runs.runtime_session_id（dsh_save_session 同 generation 守卫）；
            # thinking/tool_call/tool_result/final 落 dsh_run_events（dsh_reasoning）。
            dsh_tail = []
            def _dsh_reader():
                import json as _json
                for line in proc.stdout:
                    line = line.strip()
                    if not line:
                        continue
                    dsh_tail.append(line)
                    if len(dsh_tail) > 60:
                        del dsh_tail[:-60]
                    try:
                        ev = _json.loads(line)
                    except ValueError:
                        # req#137 task#266 验收 5：损坏 JSON 不静默丢弃——计数并
                        # 在退出诊断（_dsh_failure_detail）中显式告警。
                        dsh_corrupt[0] += 1
                        continue
                    from . import dsh_reasoning
                    try:
                        dsh_reasoning.record(session, wake_started_at, ev)
                    except Exception:
                        logging.getLogger(__name__).exception('Cannot persist DSH execution event for %s', session)
                    if not isinstance(ev, dict):
                        continue
                    if ev.get("type") == "final":
                        dsh_had_final[0] = True
                    if ev.get("type") == "tool_call":
                        dsh_tool_calls[0] += 1
                    elif ev.get("type") == "tool_result" and ev.get("status") == "completed":
                        dsh_completed[0] += 1
                    if ev.get("type") == "session":
                        sid_val = ev.get("sessionId")
                        if sid_val:
                            c2 = db.get_connection()
                            try:
                                saved = session_adapter.dsh_save_session(
                                    c2, project, profile, kind, thread_id, sid_val,
                                    bot_id=dsh_bot_id, spawn_gen=dsh_spawn_gen)
                                if saved:
                                    c2.execute(
                                        "UPDATE wake_runs SET runtime_session_id=? "
                                        "WHERE session=? AND started_at=?",
                                        (sid_val, session, wake_started_at))
                                    c2.commit()
                            finally:
                                c2.close()
            dsh_reader = _th.Thread(target=_dsh_reader, daemon=True, name=f"dsh-{profile}")
            dsh_reader.start()
            # stderr 单独收（CLI 诊断），只保留滚动尾部供退出判读；必须排空防止管道
            # 写满阻塞子进程。req#138 F6：Auto 状态行在读取线程内**流式维护**（独立于
            # 40 行诊断尾部滚动），40 行截断不丢 session/created 与早期 pre-execute 证据。
            dsh_err_tail = []
            dsh_auto_state_lines = []
            def _dsh_err_reader():
                for line in proc.stderr:
                    line = line.strip()
                    if line:
                        # 保留 state/ENTRY/BLOCK 三类 [auto-enable] 证据行（callId 关联与
                        # tools/execute 主体入口计数不因 40 行诊断尾部截断丢失）。
                        if (dsh_auto.STATE_MARKER in line
                                or dsh_auto.ENTRY_MARKER in line
                                or dsh_auto.BLOCK_MARKER in line):
                            dsh_auto_state_lines.append(line)
                        dsh_err_tail.append(line)
                        if len(dsh_err_tail) > 40:
                            del dsh_err_tail[:-40]
            dsh_err_reader = _th.Thread(target=_dsh_err_reader, daemon=True, name=f"dsh-err-{profile}")
            dsh_err_reader.start()
            def _dsh_send_prompt():
                try:
                    proc.stdin.write(signal or '')
                except (BrokenPipeError, OSError):
                    pass
                finally:
                    try:
                        proc.stdin.close()
                    except OSError:
                        pass
            dsh_input_writer = _th.Thread(target=_dsh_send_prompt, daemon=True, name=f"dsh-input-{profile}")
            dsh_input_writer.start()
        # 进程退出事件：后台线程 wait()
        # 子进程，退出即清心跳+唤醒归属——心跳从「90s 超时推断」升级为「真退出事件」。
        # 90s TTL 保留为兜底（wait 线程意外死亡/进程被强杀时仍能超时清）。
        import threading as _th
        from . import heartbeat as _hb

        def _watch_session():
            # req#39：改用 proc.wait() 判退出——实测 chat 模式下壳进程（hermes.exe
            # uv trampoline）会 wait 它的真 python 子进程，壳 poll 归零 = 整条进程链
            # 退完，无需再每 0.5s wmic 全表扫命令行模糊匹配（那个每 tick 卡顿的根源）。
            # 旧 find_bot_processes(profile, session=...) 循环退役。
            error = ''
            try:
                if bound_task is not None:
                    proc.wait(timeout=3600)
                else:
                    proc.wait()
            except subprocess.TimeoutExpired:
                from .stop import _kill_process_tree
                if not _kill_process_tree(proc.pid):
                    _report_execution_error(profile, project, thread_id, session, f'{session}:{wake_started_at}',
                                            'execution timeout; process tree termination failed', job_id=job_id,
                                            parent_id=trigger_msg_id, env=env)
                    events.bus.publish('execution.failed', {'profile': profile, 'project': project,
                        'task_id': bound_task, 'error': 'execution timeout; process tree termination failed; manual stop required'})
                    output.close()
                    return
                proc.wait()
                error = 'execution timed out after 3600 seconds'
            if mcp_overlay is not None:
                cleanup_overlay(mcp_overlay)
            output.seek(0, 2)
            length = output.tell()
            output.seek(max(0, length - 2048))
            tail = output.read().decode('utf-8', errors='replace').strip()
            output.close()
            if runtime == "codex":
                # codex 的 stdout 走 PIPE（reader 消费），退出诊断用滚动尾部文本
                if codex_reader is not None:
                    codex_reader.join(timeout=5)
                tail = "\n".join(codex_tail or []) if codex_tail else tail
            elif runtime == "dsh":
                # dsh 同 PIPE 流式：退出诊断用滚动尾部；清理本次执行私有目录
                # （凭据副本 + overlay JSON）。req#137 task#266 验收 5：缺 final、
                # 损坏 JSON 计数、初始化/凭据/认证细分并入 _dsh_failure_detail；
                # stderr 诊断（dsh: MISSING_CREDENTIAL: ...）作主错误文本参与判读。
                if dsh_reader is not None:
                    dsh_reader.join(timeout=5)
                if dsh_err_reader is not None:
                    dsh_err_reader.join(timeout=5)
                if dsh_input_writer is not None:
                    dsh_input_writer.join(timeout=5)
                tail = "\n".join(dsh_tail or []) if dsh_tail else tail
                err_text = "\n".join(dsh_err_tail or [])
                error = _dsh_failure_detail(error or err_text, tail, dsh_had_final[0], dsh_corrupt[0])
                if dsh_corrupt[0]:
                    logging.getLogger(__name__).warning(
                        'dsh output contained %d unparseable line(s) for %s', dsh_corrupt[0], profile)
                # req#137 task#268：Auto 审批 fail-closed。已启用 Auto 的执行必须拿到
                # 「session/created -> preset=auto」运行时证据，否则判能力失效——
                # 阻止已启用审批的执行继续（插件卸载会把 Auto 会话迁移 Full access）。
                if dsh_auto_enabled:
                    # req#138 F6：用读取线程内流式维护的状态行（独立于 40 行诊断尾部），
                    # 而非被截断的 dsh_err_tail。
                    auto_evidence = dsh_auto.preset_evidence(dsh_auto_state_lines or [])
                    if not auto_evidence['confirmed']:
                        error = (dsh_auto.AUDIT_FAIL_TEXT + '; ' + (error or '')).strip()
                    conn = db.get_connection()
                    try:
                        dsh_auto.audit(conn, session=session, wake_started_at=wake_started_at,
                                       enabled=dsh_auto_enabled, evidence=auto_evidence,
                                       tool_calls=dsh_tool_calls[0],
                                       completed_results=dsh_completed[0], ts=db.now_iso())
                        conn.commit()
                    except Exception:
                        logging.getLogger(__name__).exception(
                            'Cannot persist DSH auto audit for %s', session)
                    finally:
                        conn.close()
                _shutil_rmtree(dsh_tmp)
            if proc.returncode or bound_task is not None:
                if runtime == "dsh":
                    # dsh 尾部已由 _dsh_failure_detail 并入，避免重复
                    error = error or f'process exit={proc.returncode}; task not handed off/completed'
                else:
                    error = (error or f'process exit={proc.returncode}; task not handed off/completed') + (f'\n{tail}' if tail else '')
            # req#138 F10：协议有效性独立于退出码——exit 0 但缺 final/坏 JSON 仍是协议失败，
            # 须上报失败并记非零 exit_code（不把协议失败误记为成功 exit_code=0）。
            effective_exit = _dsh_effective_exit(runtime, proc.returncode, dsh_had_final[0], dsh_corrupt[0])
            ended_at = time.time()
            if effective_exit or error.startswith('execution timed out') \
                    or error.startswith('auto review capability unavailable'):
                _report_execution_error(profile, project, thread_id, session, f'{session}:{wake_started_at}',
                                        error, exit_code=effective_exit, job_id=job_id,
                                        parent_id=trigger_msg_id or parent_id, env=env)
            try:
                _handle_task_exit(profile, project, kind, session, wake_started_at, ended_at,
                                  effective_exit, event_floor, task_id=bound_task, job_id=job_id, error=error)
            except Exception:
                logging.getLogger(__name__).exception("Task exit handling failed for %s", session)
            conn = db.get_connection()
            try:
                conn.execute("UPDATE wake_runs SET ended_at=?,exit_code=? WHERE session=? AND started_at=?",
                             (ended_at, effective_exit, session, wake_started_at))
                conn.commit()
                from . import steer_ledger
                steer_ledger.reconcile_targets(conn)
            finally:
                conn.close()
                try:
                    browser_resources.finish_run(session, wake_started_at)
                except Exception:
                    logging.getLogger(__name__).exception('Browser cleanup failed for %s', session)
                with _session_lock:
                    _running_sessions.discard(session)
                    _running_wakes.pop(session, None)
                    _native_procs.pop(session, None)
                    _intentional_stops.discard(session)
            events.bus.publish("wake.finished", {"session": session, "wake_started_at": wake_started_at,
                                                  "ended_at": ended_at})
            # 精确清理已退出的进程，避免清掉立即重试或其他会话的新心跳。
            _hb.on_exit(profile, pid=proc.pid, thread_id=thread_id)
        # SSE「已唤醒」事件在 spawn 后推送，表示进程已经启动；
        # 「思考中」由心跳上报，与进程启动状态分别展示。
        # session 字段：前端思考气泡用（session_name() 派生，精确锁定会话读 reasoning）
        from . import events
        # 树模型：气泡按 parent_id 挂到所回应的消息后，
        # spawn 时从 threads 查当前 turn 的 parent_id/round，随事件带给前端
        parent_id = None
        round_no = None
        if kind == "chat" and thread_id is not None:
            try:
                conn = db.get_connection()
                try:
                    row = conn.execute(
                        "SELECT turn_parent_id, round FROM threads WHERE id=?", (thread_id,)
                    ).fetchone()
                    if row is not None:
                        parent_id = row["turn_parent_id"]
                        round_no = row["round"] if "round" in row.keys() else None
                finally:
                    conn.close()
            except Exception:  # noqa: BLE001
                pass  # 查不到就退化为时间锚（旧行为）
        run = {
            "profile": profile, "kind": kind,
            "thread_id": thread_id, "project": project,
            "session": session,
            "wake_started_at": wake_started_at,
            "spawned_at": db.now_iso(),  # 思考气泡在消息时间流中的插入锚点
            "parent_id": parent_id,      # 树模型：气泡挂到所回应的消息节点后
            "round": round_no,
        }
        with _session_lock:
            _running_wakes[session] = run
        events.bus.publish("wake.spawned", run)
        _th.Thread(target=_watch_session, daemon=True, name=f"session-{profile}").start()
        return {"ok": True, "channel": "subprocess", "detail": f"pid {proc.pid}",
                "injected_message_ids": injected_ids}
    except Exception as exc:  # noqa: BLE001
        if 'proc' in locals() and proc.poll() is None:
            from .stop import _kill_process_tree
            if not _kill_process_tree(proc.pid):
                logging.getLogger(__name__).exception('Failed to stop partially initialized execution %s', session)
                return {'ok': False, 'busy': True, 'detail': str(exc)}
            proc.wait()
        if 'output' in locals():
            output.close()
        if mcp_overlay is not None:
            cleanup_overlay(mcp_overlay)
        conn = db.get_connection()
        try:
            conn.execute("UPDATE wake_runs SET ended_at=?,exit_code=1 WHERE session=? AND started_at=?",
                         (time.time(), session, wake_started_at))
            conn.commit()
        finally:
            conn.close()
        with _session_lock:
            _running_sessions.discard(session)
            _running_wakes.pop(session, None)
            _native_procs.pop(session, None)
        _handle_task_exit(profile, project, kind, session, wake_started_at, time.time(),
                          1, event_floor=locals().get('event_floor'), task_id=bound_task, error=str(exc), job_id=job_id)
        detail = f'{type(exc).__name__}: {exc}'
        _report_execution_error(profile, project, thread_id, session, f'{session}:{wake_started_at}', detail,
                                job_id=job_id, parent_id=trigger_msg_id, env=env)
        from .execution_errors import MESSAGES, classify
        return {"ok": False, "channel": "subprocess", "detail": MESSAGES[classify(detail)], "failure_handled": True}


def is_chat_active(profile: str) -> bool:
    """引擎侧运行时校验：该 profile 当前是否处于 chat（话题）执行上下文。

    wake_jobs.status='running' 表示队列
    worker 的信号投递窗口（deliver fire-and-forget，running→done 亚秒完成），
    bot 真正读话题/思考/回复发生在 job 已 done 之后——查 running 恒 False。

    正确事实源：chat 唤醒投递成功时记 chat 上下文到期时刻
    wake_jobs.chat_context_until = now + 执行窗口（CHAT_CONTEXT_SECONDS=600s，量纲=一次话题讨论实际执行时长）。
    MCP 执行类工具调用时查 now < chat_context_until，窗口内一律拒绝——
    覆盖「信号发出 → bot 醒来 → 读 inbox/thread → 思考 → 回复」全过程。
    API server 通道下 bot 由 gateway 管理、引擎拿不到进程退出事件，宽限窗口
    是唯一可跟踪的执行期事实源（work 进程同时跑的场景由 chat/work 并行
    设计保证：work 唤醒是独立 job，不受 chat 窗口影响——但同一 profile 的
    MCP 进程共享，work 调用会被误拒，这是已接受的保守取舍：宁可误拒 work
    一次（下周期重试），不可放进 chat 一次误开工）。
    """
    conn = db.get_connection()
    try:
        row = conn.execute(
            "SELECT COUNT(*) AS n FROM wake_jobs "
            "WHERE profile=? AND kind='chat' "
            "AND chat_context_until IS NOT NULL AND chat_context_until > ?",
            (profile, db.now_iso()),
        ).fetchone()
        return bool(row["n"])
    finally:
        conn.close()
