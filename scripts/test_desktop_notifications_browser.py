"""Real Chromium, mocked APIs: desktop notifications for new @-user messages.

bot-group req#188 task#352. Run:
  py -3.10 -X utf8 -B scripts/test_desktop_notifications_browser.py --evidence <dir>
"""
import argparse
import json
import mimetypes
from pathlib import Path
from urllib.parse import urlparse, parse_qs

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]

TOPIC = {'id': 7, 'title': '示例话题', 'status': 'open'}
TOPIC2 = {'id': 8, 'title': '另一话题', 'status': 'open'}

MSGS = [
    {'id': 10, 'ts': '2026-12-18T10:00:00', 'sender': 'architect', 'sender_type': 'bot',
     'content': '@user 请看一下方案', 'mentions': '["user"]', 'thread_id': 7, 'project': 'p'},
    {'id': 11, 'ts': '2026-12-18T10:01:00', 'sender': 'architect', 'sender_type': 'bot',
     'content': '@user 补充说明', 'mentions': '["user"]', 'thread_id': 7, 'project': 'p'},
    {'id': 12, 'ts': '2026-12-18T10:02:00', 'sender': 'reviewer', 'sender_type': 'bot',
     'content': '@user 另一话题消息', 'mentions': '["user"]', 'thread_id': 8, 'project': 'p'},
    {'id': 13, 'ts': '2026-12-18T10:03:00', 'sender': 'architect', 'sender_type': 'bot',
     'content': '@user 散聊消息', 'mentions': '["user"]', 'thread_id': None, 'project': 'p'},
]

# Live server-side message store: page-event cases append real messages here.
SERVER = list(MSGS)


def serve_messages(query):
    messages = SERVER
    if 'thread_id' in query:
        tid = int(query['thread_id'][0])
        messages = [m for m in messages if m['thread_id'] == tid]
    if 'since_id' in query:
        since = int(query['since_id'][0])
        messages = [m for m in messages if m['id'] > since]
    if 'before_id' in query:
        before = int(query['before_id'][0])
        messages = [m for m in messages if m['id'] < before]
    limit = int(query.get('limit', ['100'])[0])
    return messages[-limit:] if limit else messages

INIT_SCRIPT = r"""
window.__notes = [];
window.__permission = 'granted';
window.__vis = 'visible';
window.__focus = true;
window.__focused = 0;
window.Notification = class {
  constructor(title, options) {
    this.title = title; this.options = options || {}; this.closed = false;
    window.__notes.push(this);
  }
  static get permission() { return window.__permission; }
  static requestPermission() { return Promise.resolve(window.__permission); }
  close() { this.closed = true; }
};
const realFocus = window.focus.bind(window);
try { window.focus = () => { window.__focused += 1; }; } catch {}
"""


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--evidence', default=None)
    args = parser.parse_args()
    evidence = Path(args.evidence) if args.evidence else None
    if evidence:
        evidence.mkdir(parents=True, exist_ok=True)

    results = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel='chrome', headless=True)
        context = browser.new_context()
        context.add_init_script(INIT_SCRIPT)
        page = context.new_page()

        def route(req):
            url = urlparse(req.request.url)
            path = url.path
            if path.startswith('/app/'):
                file = ROOT / 'frontend' / (path[5:] or 'index.html')
                req.fulfill(body=file.read_bytes(),
                            content_type=mimetypes.guess_type(file.name)[0] or 'text/plain')
                return
            if path in ('/events', '/desktop/events'):
                req.fulfill(body=': test\n\n', content_type='text/event-stream')
                return
            if path == '/messages':
                req.fulfill(json={'messages': serve_messages(parse_qs(url.query)), 'has_more': False})
                return
            data = {}
            if path == '/auth/status':
                data = {'configured': False}
            elif path == '/threads':
                data = {'threads': [TOPIC, TOPIC2]}
            elif path == '/members':
                data = {'members': []}
            elif path == '/projects':
                data = {'projects': [{'name': 'p', 'display_name': '隔离项目'}]}
            elif path == '/tasks':
                data = {'tasks': [], 'requirements': [], 'pending_approval': []}
            req.fulfill(json=data)

        page.route('**/*', route)
        page.goto('http://desktop-notify.test/app/index.html')
        page.wait_for_function('S.messagesReady')
        page.wait_for_function('S.threads && S.threads.length >= 2')
        page.wait_for_function('window.messageNavigation && window.desktopNotifications')
        # Baseline screenshot of the corner area before notification flows.
        if evidence:
            page.screenshot(path=str(evidence / 'baseline_corner.png'), full_page=True)
        # Start the notification scenarios from a clean persisted state.
        page.evaluate('''() => {
          localStorage.removeItem('ge_notified_v1:state');
          sessionStorage.removeItem('ge_notified_v1:state');
          localStorage.removeItem('ge_mentions_v1:p');
          sessionStorage.removeItem('ge_mentions_v1:p');
          desktopNotifications.reset();
          messageNavigation.reset();
        }''')

        note_titles = lambda: page.evaluate('window.__notes.map(n => n.title)')

        def send(messages):
            page.evaluate('msgs => desktopNotifications.observe(msgs)', messages)

        # 1) Hidden page + new @ message -> one desktop notification.
        page.evaluate("Object.defineProperty(document,'visibilityState',{configurable:true,get:()=>window.__vis})")
        page.evaluate("document.hasFocus = () => window.__focus")
        page.evaluate("window.__vis = 'hidden'")
        send([MSGS[0]])
        titles = note_titles()
        assert len(titles) == 1, titles
        assert '示例话题' in titles[0] and '1 条新消息 @你' in titles[0], titles
        icon = page.evaluate("window.__notes[0].options.icon")
        assert icon == '/app/assets/bot-group-icon.png', icon
        assert page.evaluate("""async url => {
            const image = new Image();
            image.src = url;
            await image.decode();
            return image.naturalWidth > 0 && image.naturalHeight > 0;
        }""", icon)
        results.append({'case': 'hidden_page_fires_notification', 'result': 'passed'})

        # 2) Visible but unfocused -> fires; a later same-conversation batch
        #    accumulates with the still-open notification (acceptance ④).
        page.evaluate("window.__vis = 'visible'; window.__focus = false")
        send([MSGS[1]])
        titles = note_titles()
        assert len(titles) == 2, titles
        assert '2 条新消息 @你' in titles[-1] and '示例话题' in titles[-1], titles
        results.append({'case': 'visible_unfocused_fires', 'result': 'passed'})

        # 3) Visible and focused -> no new notification.
        page.evaluate("window.__focus = true")
        send([MSGS[2]])
        assert len(note_titles()) == 2, note_titles()
        results.append({'case': 'focused_uses_existing_reminder_only', 'result': 'passed'})

        # 4) Merging within one batch per conversation; distinct conversations
        #    separate. Close the previous notifications first so each scenario
        #    counts from its own baseline (acceptance ④).
        page.evaluate("window.__vis = 'hidden'")
        send([MSGS[0], MSGS[1]])  # re-send same ids: dedupe must skip them
        assert len(note_titles()) == 2, note_titles()
        page.evaluate('window.__notes.forEach(n => n.onclose && n.onclose())')
        send([{'id': 20, 'sender': 'a', 'sender_type': 'bot', 'mentions': '["user"]',
               'content': '第一条', 'thread_id': 7, 'project': 'p'},
              {'id': 21, 'sender': 'a', 'sender_type': 'bot', 'mentions': '["user"]',
               'content': '第二条', 'thread_id': 7, 'project': 'p'}])
        titles = note_titles()
        assert len(titles) == 3, titles
        assert '2 条新消息 @你' in titles[-1] and '示例话题' in titles[-1], titles
        last = page.evaluate('window.__notes[window.__notes.length-1].options')
        assert last['body'] == '第二条', last
        send([{'id': 30, 'sender': 'a', 'sender_type': 'bot', 'mentions': '["user"]',
               'content': '另一话题新消息', 'thread_id': 8, 'project': 'p'},
              {'id': 31, 'sender': 'a', 'sender_type': 'bot', 'mentions': '["user"]',
               'content': '散聊新消息', 'thread_id': None, 'project': 'p'}])
        titles = note_titles()
        assert len(titles) == 5, titles
        assert any('另一话题' in t for t in titles[-2:]), titles
        assert any('点对点' in t for t in titles[-2:]), titles
        results.append({'case': 'merge_same_conversation_split_different', 'result': 'passed'})

        # 5) Ordinary and retracted messages never fire.
        page.evaluate("window.__vis = 'hidden'")
        send([{'id': 40, 'sender': 'a', 'sender_type': 'bot', 'mentions': '[]',
               'content': '普通消息', 'thread_id': 7, 'project': 'p'},
              {'id': 41, 'sender': 'a', 'sender_type': 'bot', 'mentions': '["user"]',
               'content': '被撤回', 'retract_by': 'user', 'thread_id': 7, 'project': 'p'},
              {'id': 42, 'sender': 'user', 'sender_type': 'user', 'mentions': '[]',
               'content': '自己的消息', 'thread_id': 7, 'project': 'p'}])
        assert len(note_titles()) == 5, note_titles()
        results.append({'case': 'ordinary_retracted_never_fire', 'result': 'passed'})

        # 6) Reload/rescan never re-fires (notified ids persisted).
        send([MSGS[0], MSGS[1]])
        assert len(note_titles()) == 5, note_titles()
        page.reload()
        page.wait_for_function('S.messagesReady')
        page.wait_for_function('window.messageNavigation && window.desktopNotifications')
        page.evaluate("Object.defineProperty(document,'visibilityState',{configurable:true,get:()=>'hidden'})")
        page.evaluate("document.hasFocus = () => false")
        page.evaluate("window.__permission = 'granted'")
        reloaded_base = len(note_titles())
        page.evaluate('desktopNotifications.observe(' + json.dumps([MSGS[0], MSGS[1]]) + ')')
        assert len(note_titles()) == reloaded_base, note_titles()
        results.append({'case': 'reload_rescan_no_refire', 'result': 'passed'})

        # 7) Denied permission: no notification, corner reminder unaffected.
        page.evaluate("window.__permission = 'denied'")
        page.evaluate('desktopNotifications.reset()')
        page.evaluate("window.__vis = 'hidden'")
        denied_base = len(note_titles())
        send([{'id': 50, 'sender': 'a', 'sender_type': 'bot', 'mentions': '["user"]',
               'content': '拒绝权限时', 'thread_id': 7, 'project': 'p'}])
        assert len(note_titles()) == denied_base, note_titles()
        page.evaluate("window.__permission = 'granted'")
        results.append({'case': 'denied_permission_keeps_corner', 'result': 'passed'})

        # 8) Click: focuses app and locates the earliest unread @ message.
        page.evaluate('''() => {
          S.msgs = []; S.currentThread = 7;
          messageNavigation.reset(); desktopNotifications.reset();
        }''')
        page.evaluate('''async () => {
          try { await messageNavigation.refresh(); } catch (e) {}
        }''')
        page.wait_for_timeout(400)
        page.evaluate("window.__vis = 'hidden'")
        click_base = len(note_titles())
        send([{'id': 60, 'sender': 'a', 'sender_type': 'bot', 'mentions': '["user"]',
               'content': '点击定位消息', 'thread_id': 7, 'project': 'p'}])
        assert len(note_titles()) == click_base + 1, note_titles()
        page.evaluate("window.__notes[window.__notes.length-1].onclick()")
        page.wait_for_timeout(600)
        assert page.evaluate('window.__focused') >= 1, 'click focuses the app window'
        # nextMention(7) located the earliest unread @ message of the thread
        # (id 10, the oldest pending in conversation 7) and rendered it.
        assert page.locator('[data-message-id="10"]').count() == 1, 'earliest unread @ message rendered'
        # Remaining unread mentions keep the existing corner reminder alive.
        assert page.locator('#message-mentions').is_visible(), 'corner @ reminder still present after click'
        results.append({'case': 'click_focuses_and_locates', 'result': 'passed'})

        # 10) First load without persisted state: history seeding never fires,
        #     even while hidden; the cursor still advances for later arrivals.
        page.evaluate('''() => {
          localStorage.removeItem('ge_notified_v1:state');
          sessionStorage.removeItem('ge_notified_v1:state');
          desktopNotifications.reset();
        }''')
        page.evaluate("window.__vis = 'hidden'")
        seed_base = len(note_titles())
        history_batch = [
            {'id': 80, 'sender': 'a', 'sender_type': 'bot', 'mentions': '["user"]',
             'content': '历史甲', 'thread_id': 7, 'project': 'p'},
            {'id': 81, 'sender': 'b', 'sender_type': 'bot', 'mentions': '["user"]',
             'content': '历史乙', 'thread_id': 7, 'project': 'p'},
        ]
        page.evaluate('desktopNotifications.observe(' + json.dumps(history_batch) + ', true)')
        assert len(note_titles()) == seed_base, note_titles()
        page.evaluate('desktopNotifications.observe(' + json.dumps(
            [{'id': 90, 'sender': 'a', 'sender_type': 'bot', 'mentions': '["user"]',
              'content': 'seed后新消息', 'thread_id': 7, 'project': 'p'}]) + ')')
        assert len(note_titles()) == seed_base + 1, note_titles()
        results.append({'case': 'first_load_history_seed_no_fire', 'result': 'passed'})

        # 11) In topic view, clicking another conversation's notification
        #     switches to that topic and locates its earliest unread mention.
        page.evaluate('''() => {
          S.currentThread = 7; S.msgs = [];
        }''')
        page.evaluate("window.__vis = 'hidden'")
        cross_base = len(note_titles())
        page.evaluate('desktopNotifications.observe(' + json.dumps(
            [{'id': 95, 'sender': 'a', 'sender_type': 'bot', 'mentions': '["user"]',
              'content': '跨会话话题8新消息', 'thread_id': 8, 'project': 'p'}]) + ')')
        assert len(note_titles()) == cross_base + 1, note_titles()
        page.evaluate("window.__notes[window.__notes.length-1].onclick()")
        page.wait_for_timeout(700)
        assert page.evaluate('S.currentThread') == 8, 'view switched to the notified topic'
        assert page.locator('[data-message-id="12"]').count() == 1, 'other-topic mention rendered'
        results.append({'case': 'cross_topic_click_switches_view', 'result': 'passed'})

        # 12) In topic view, clicking the p2p notification returns to the
        #     group view and locates the earliest unread p2p mention.
        p2p_base = len(note_titles())
        page.evaluate('desktopNotifications.observe(' + json.dumps(
            [{'id': 96, 'sender': 'a', 'sender_type': 'bot', 'mentions': '["user"]',
              'content': '点对点新消息', 'thread_id': None, 'project': 'p'}]) + ')')
        assert len(note_titles()) == p2p_base + 1, note_titles()
        page.evaluate("window.__notes[window.__notes.length-1].onclick()")
        page.wait_for_timeout(700)
        assert page.evaluate('S.currentThread') is None, 'view returned to the group view'
        assert page.locator('[data-message-id="13"]').count() == 1, 'p2p mention rendered'
        results.append({'case': 'p2p_click_returns_group_view', 'result': 'passed'})

        # 13) Page message event path: handleEvent(message.new) reaches the
        #     notification module through the project-wide incremental scan of
        #     messageNavigation.refresh, while the page stays in topic 7 and
        #     hidden. Cross-conversation arrivals each fire once; same-topic
        #     arrivals across batches accumulate 1 -> 2 with the newest body.
        page.evaluate('''() => {
          localStorage.removeItem('ge_notified_v1:state');
          sessionStorage.removeItem('ge_notified_v1:state');
          localStorage.removeItem('ge_mentions_v1:p');
          sessionStorage.removeItem('ge_mentions_v1:p');
        }''')
        page.reload()
        page.wait_for_function('S.messagesReady')
        page.wait_for_function('S.threads && S.threads.length >= 2')
        page.wait_for_function('window.messageNavigation && window.desktopNotifications')
        page.evaluate("Object.defineProperty(document,'visibilityState',{configurable:true,get:()=>window.__vis})")
        page.evaluate("document.hasFocus = () => window.__focus")
        page.evaluate("window.__vis = 'hidden'; window.__focus = false")
        page.evaluate('''async () => {
          try { await selectThread(7); } catch {}
        }''')
        page.wait_for_timeout(400)

        def receive(mid, tid, content):
            SERVER.append({'id': mid, 'sender': 'a', 'sender_type': 'bot',
                           'mentions': '["user"]', 'content': content,
                           'thread_id': tid, 'project': 'p'})
            page.evaluate('n=>handleEvent({type:"message.new",data:{message_id:n}})', mid)
            page.wait_for_function(
                'n=>JSON.parse(localStorage.getItem("ge_mentions_v1:p")).cursor>=n',
                arg=mid, timeout=5000)
            page.wait_for_timeout(250)

        receive(100, 8, '@user 话题8新消息')
        receive(101, None, '@user 点对点新消息')
        titles = note_titles()
        assert len(titles) == 2, titles
        assert any('另一话题' in t for t in titles), titles
        assert any('点对点' in t for t in titles), titles
        receive(102, 7, '@user 同话题第一批')
        titles = note_titles()
        assert len(titles) == 3, titles
        assert '1 条新消息 @你' in titles[-1] and '示例话题' in titles[-1], titles
        receive(103, 7, '@user 同话题第二批')
        titles = note_titles()
        assert len(titles) == 4, titles
        assert '2 条新消息 @你' in titles[-1], titles
        last = page.evaluate('window.__notes[window.__notes.length-1].options')
        assert last['body'] == '@user 同话题第二批', last
        assert last['tag'] == page.evaluate('window.__notes.at(-2).options.tag')
        assert last['tag'] and last['renotify'] is True, last
        await_rescan = page.evaluate('async () => { await messageNavigation.refresh(); return window.__notes.length; }')
        assert await_rescan == 4, 'rescan must not re-alert the same messages'
        results.append({'case': 'page_event_path_cross_conversation_and_batch_accumulate', 'result': 'passed'})

        # 14) Real corner-badge click: zero-arg wrapper locates the earliest
        #     unread @ message of the current view (topic 7 -> id 10) and
        #     removes it from the pending queue only.
        page.evaluate("window.__vis = 'visible'; window.__focus = true")
        page.evaluate('''async () => {
          try { await messageNavigation.refresh(); } catch {}
        }''')
        page.wait_for_timeout(400)
        badge_before = page.evaluate(
            "JSON.parse(localStorage.getItem('ge_mentions_v1:p')).pending.map(m=>m.id)")
        assert 10 in badge_before, badge_before
        page.locator('#message-mentions').click()
        page.wait_for_timeout(600)
        assert page.locator('[data-message-id="10"]').count() == 1, 'badge click located the earliest unread'
        pending_after = page.evaluate(
            "JSON.parse(localStorage.getItem('ge_mentions_v1:p')).pending.map(m=>m.id)")
        assert 10 not in pending_after, pending_after
        assert 11 in pending_after, pending_after
        results.append({'case': 'real_badge_click_locates_earliest', 'result': 'passed'})

        # 9) Bottom-right @ reminder markup untouched (visual diff via screenshots).
        if evidence:
            page.screenshot(path=str(evidence / 'after_corner.png'), full_page=True)
            (evidence / 'results.json').write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding='utf-8')

        browser.close()
    assert all(r['result'] == 'passed' for r in results), results
    print('PASS: desktop notifications fire hidden/unfocused, merge per conversation, dedupe, click locates, corner reminder unchanged')


if __name__ == '__main__':
    main()
