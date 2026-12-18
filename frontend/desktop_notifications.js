// Desktop notifications for new @-user messages (req#188 task#352).
// Fires only when the page is hidden or the window is unfocused; the
// in-app bottom-right @ reminder (message_navigation.js) is untouched.
(() => {
  if (!("Notification" in window)) return;
  const storagePrefix = "ge_notified_v1:";
  const storageNames = ["localStorage", "sessionStorage"];
  const MAX_KEEP = 1000; // notified ids retained per storage key

  // Per-origin state: cursor advances with every observed message id;
  // notified keeps ids that already produced a desktop notification.
  let state = null;
  const active = new Map();

  function savedState(storageName) {
    try {
      const saved = JSON.parse(globalThis[storageName].getItem(storagePrefix + "state"));
      if (saved && Number.isSafeInteger(saved.cursor) && Array.isArray(saved.ids)) return saved;
    } catch {}
    return null;
  }

  function loadState() {
    const merged = { cursor: 0, ids: [] };
    for (const storageName of storageNames) {
      const saved = savedState(storageName);
      if (!saved) continue;
      merged.cursor = Math.max(merged.cursor, saved.cursor);
      for (const id of saved.ids) if (!merged.ids.includes(id)) merged.ids.push(id);
    }
    state = merged;
    prune();
  }

  function save() {
    if (!state) return;
    const value = JSON.stringify({ cursor: state.cursor, ids: state.ids });
    for (const storageName of storageNames) {
      try {
        const storage = globalThis[storageName];
        if (storage.getItem(storagePrefix + "state") !== value) storage.setItem(storagePrefix + "state", value);
      } catch (error) { console.warn("Notification state storage unavailable:", storageName, error); }
    }
  }

  function prune() {
    state.ids.sort((a, b) => a - b);
    if (state.ids.length > MAX_KEEP) state.ids = state.ids.slice(-MAX_KEEP);
  }

  function isMention(message) {
    if (globalThis.messageNavigation?.isMention) return globalThis.messageNavigation.isMention(message);
    let recipients;
    try { recipients = typeof message.mentions === "string"
      ? JSON.parse(message.mentions) : message.mentions; } catch { return false; }
    return message.sender !== "user" && message.sender_type === "bot"
      && !message.retract_by && Array.isArray(recipients) && recipients.includes("user");
  }

  function appIsWatched() {
    return document.visibilityState === "visible" && document.hasFocus();
  }

  function threadName(message) {
    if (message.thread_id == null) return window.t("nt_p2p");
    // S is a top-level const in the inline script; classic scripts share the
    // global lexical environment, so bare S resolves (window.S stays undefined).
    const topic = (typeof S !== "undefined" && Array.isArray(S.threads) ? S.threads : [])
      .find(t => t.id === message.thread_id);
    return topic?.title || window.t("nt_unknown_topic");
  }

  // Group notification candidates by conversation; each group becomes one
  // desktop notification with its count and the newest summary.
  function groupCandidates(messages) {
    const groups = new Map();
    for (const message of messages) {
      const key = message.thread_id ?? "p2p";
      if (!groups.has(key)) groups.set(key, []);
      groups.get(key).push(message);
    }
    return [...groups.values()].map(list => {
      list.sort((a, b) => a.id - b.id);
      const newest = list[list.length - 1];
      return { key: list[0].thread_id ?? "p2p", name: threadName(newest),
        project: newest.project, ids: list.map(m => m.id),
        count: list.length, summary: newest.content || "",
        thread_id: newest.thread_id ?? null };
    });
  }

  async function requestPermissionOnGesture() {
    if (Notification.permission !== "default") return;
    let granted = false;
    const ask = () => {
      granted = true;
      document.removeEventListener("pointerdown", ask, true);
      Notification.requestPermission().catch(() => {});
    };
    document.addEventListener("pointerdown", ask, true);
    setTimeout(() => { if (!granted) document.removeEventListener("pointerdown", ask, true); }, 60000);
  }

  function showGroup(group, pending) {
    try {
      const tag = "ge-mention-" + group.project + "-" + group.key;
      const previous = active.get(tag);
      const ids = (previous?.ids || []).filter(id => !pending || pending.has(id));
      ids.push(...group.ids);
      const notification = new Notification(
        window.t("nt_title", [group.name, ids.length]), {
          body: group.summary.slice(0, 140),
          icon: "/app/assets/bot-group-icon.png",
          tag,
          // Replacing the previous summary should still alert for new mentions.
          renotify: true,
        });
      active.set(tag, {notification, ids});
      notification.onclose = () => {
        if (active.get(tag)?.notification === notification) active.delete(tag);
      };
      notification.onclick = () => {
        window.focus();
        // Let the navigation queue pick up the new pending entry (its own
        // refresh is idempotent), then locate the earliest unread @ message
        // of that conversation: nextMention selects the thread, loads
        // history, scrolls to the message and clears its pending entry.
        void (async () => {
          try { await globalThis.messageNavigation?.refresh(); } catch {}
          // 'p2p' asks nextMention for the point-to-point group (returns to
          // the group view first); numeric ids target that topic.
          void globalThis.messageNavigation?.nextMention(
            group.thread_id == null ? 'p2p' : group.thread_id);
        })();
        notification.close();
      };
    } catch (error) {
      console.warn("Desktop notification failed:", error);
    }
  }

  // New-message hook: called from the SSE/timeline refresh path with the
  // incoming batch. Only ids beyond the cursor (new arrivals, never history
  // reloads) that mention the user and were not already notified count.
  // initial=true marks the first page load: it only seeds the cursor and
  // records mentioned ids so background-loaded history never fires.
  function observe(messages, initial = false, pending = null) {
    if (!state) loadState();
    if (!Array.isArray(messages) || !messages.length) return;
    const previousCursor = state.cursor;
    const candidates = [];
    for (const message of messages) {
      const id = Number(message.id);
      if (!Number.isSafeInteger(id) || id <= previousCursor) continue;
      if (id > state.cursor) state.cursor = id;
      if (!isMention(message) || state.ids.includes(id)) continue;
      candidates.push(message);
      state.ids.push(id);
    }
    prune();
    save();
    if (!candidates.length || initial) return;
    // Foreground and focused: the existing bottom-right @ reminder is the
    // only feedback; ids are already recorded so switching away never
    // re-fires them.
    if (appIsWatched()) return;
    if (Notification.permission === "denied") return;
    if (Notification.permission === "default") {
      void requestPermissionOnGesture();
      return;
    }
    for (const group of groupCandidates(candidates)) showGroup(group, pending);
  }

  function reset() {
    active.clear();
    state = null;
  }

  globalThis.desktopNotifications = { observe, reset, groupCandidates };
  loadState();
})();
