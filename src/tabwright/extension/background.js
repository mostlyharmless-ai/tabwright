// tabwright companion: answers requests from the native host (tabwright.native_host).
// Protocol: host -> {id, op, ...params}; extension -> {id, ok, result | error}.
const HOST = "com.mostlyharmless.tabwright";
let port = null;

function connect() {
  if (port) return;
  try {
    port = chrome.runtime.connectNative(HOST);
  } catch (e) {
    port = null;
    return;
  }
  port.onMessage.addListener(async (msg) => {
    let reply;
    try {
      reply = { id: msg.id, ok: true, result: await handle(msg) };
    } catch (e) {
      reply = { id: msg.id, ok: false, error: String((e && e.message) || e) };
    }
    if (port) port.postMessage(reply);
  });
  port.onDisconnect.addListener(() => {
    port = null;
    setTimeout(connect, 2000);
  });
  port.postMessage({ hello: chrome.runtime.id, version: chrome.runtime.getManifest().version });
}
chrome.runtime.onStartup.addListener(connect);
chrome.runtime.onInstalled.addListener(connect);
connect();

async function handle(msg) {
  switch (msg.op) {
    case "ping":
      // `guard` comes from this script, not the manifest: a browser can keep running a cached
      // older script under a newer manifest version.
      return { id: chrome.runtime.id, version: chrome.runtime.getManifest().version, guard: true, open: true };
    case "snapshot":
      return snapshot();
    case "apply": {
      const report = await apply(msg.session, !!msg.replace);
      const after = await snapshot();
      after.extra.reconcile = report;
      return after;
    }
    case "open": {
      const report = await openWindows(msg.windows || []);
      const after = await snapshot();
      after.extra.opened = report;
      return after;
    }
    case "extensions":
      return (await chrome.management.getAll()).map(extInfo);
    case "set_extension":
      await chrome.management.setEnabled(msg.ext, !!msg.enabled);
      return extInfo(await chrome.management.get(msg.ext));
    default:
      throw new Error("unknown op " + msg.op);
  }
}

function extInfo(e) {
  return {
    id: e.id, name: e.name, version: e.version, enabled: e.enabled, type: e.type,
    installType: e.installType, mayDisable: e.mayDisable, permissions: e.permissions,
    hostPermissions: e.hostPermissions, homepageUrl: e.homepageUrl,
  };
}

// Model shape: Session > Window.items: (Tab | Group.tabs: Tab). Ids live in `extra`.
async function snapshot() {
  const wins = await chrome.windows.getAll({ populate: true, windowTypes: ["normal"] });
  const groups = new Map((await chrome.tabGroups.query({})).map((g) => [g.id, g]));
  const windows = [];
  for (const w of wins) {
    const items = [];
    for (const t of w.tabs) {
      const tab = {
        kind: "tab", url: t.pendingUrl || t.url || "", title: t.title || "", pinned: !!t.pinned,
        active: !!t.active, extra: { tabId: t.id },
      };
      if (t.groupId !== undefined && t.groupId !== -1) {
        const last = items[items.length - 1];
        if (last && last.kind === "group" && last.extra.groupId === t.groupId) {
          last.tabs.push(tab);
        } else {
          const g = groups.get(t.groupId) || {};
          items.push({
            kind: "group", title: g.title || "", color: g.color || "grey", collapsed: !!g.collapsed,
            tabs: [tab], extra: { groupId: t.groupId },
          });
        }
      } else {
        items.push(tab);
      }
    }
    const state = ["normal", "maximized", "minimized", "fullscreen"].includes(w.state) ? w.state : "normal";
    windows.push({
      kind: "window", items,
      geometry: { x: w.left, y: w.top, width: w.width, height: w.height, state },
      extra: { windowId: w.id, focused: w.focused },
    });
  }
  return { kind: "session", windows, browser: "", extra: { live: true } };
}

// Reconcile the browser to `session`. Tabs, groups and windows carrying ids are reused: tabs
// are moved, kept groups keep their id and are edited in place; nodes without ids are created;
// live tabs absent from the session are closed. Returns {kept, created, fallback} counts.
// Only normal windows are in play, the set `snapshot` reports: a popup or app window is never
// touched. Before anything changes, a close of a tab outside `session.extra.seen` (the tabs
// the session's snapshot saw) is refused unless `replace`; checked here, on the tabs about
// to be acted on, so nothing can open in between.
async function apply(session, replace) {
  const liveTabs = new Map((await chrome.tabs.query({ windowType: "normal" })).map((t) => [t.id, t]));
  if (!replace) {
    const wanted = new Set();
    for (const w of session.windows)
      for (const it of w.items)
        for (const t of it.kind === "group" ? it.tabs : [it]) wanted.add(t.extra && t.extra.tabId);
    const seen = new Set((session.extra && session.extra.seen) || []);
    const unseen = [...liveTabs.keys()].filter((id) => !wanted.has(id) && !seen.has(id));
    if (unseen.length)
      throw new Error(`refused: applying would close ${unseen.length} open tab(s) this session never saw`);
  }
  const liveWins = new Set((await chrome.windows.getAll({ windowTypes: ["normal"] })).map((w) => w.id));
  const liveGroups = new Map((await chrome.tabGroups.query({})).map((g) => [g.id, g]));
  const report = { kept: 0, created: 0, fallback: 0 };
  const keep = new Set();

  // Kept groups: a session group naming a live group in the same, existing window. A group id
  // claimed twice is kept once. Every other session group is created new.
  const keptGroup = new Map(); // session group node -> live group id
  for (const w of session.windows) {
    const winId = w.extra && w.extra.windowId;
    for (const it of w.items) {
      const gid = it.kind === "group" && it.tabs.length && it.extra && it.extra.groupId;
      const live = liveGroups.get(gid);
      if (live && live.windowId === winId && liveWins.has(winId) && ![...keptGroup.values()].includes(gid))
        keptGroup.set(it, gid);
    }
  }
  // Ungroup only tabs whose group changes: leaving for loose, for a new group, for another kept
  // group, or about to be closed. Tabs staying in their kept group are left alone.
  const desired = new Map(); // live tab id -> kept live group id, or -1
  for (const w of session.windows)
    for (const it of w.items)
      for (const t of it.kind === "group" ? it.tabs : [it]) {
        const id = t.extra && t.extra.tabId;
        if (liveTabs.has(id)) desired.set(id, it.kind === "group" ? keptGroup.get(it) ?? -1 : -1);
      }
  // Stage incoming members first, so a kept group whose every member is replaced is never
  // emptied (and deleted) by the ungroup below. Only tabs already in the group's window: moving
  // a window's last tab elsewhere would close that window. Tabs from other windows arrive in
  // the placement pass, as before.
  const staged = new Set();
  for (const gid of new Set(keptGroup.values())) {
    const win = liveGroups.get(gid).windowId;
    const incoming = [...liveTabs.values()].filter(
      (t) => desired.get(t.id) === gid && t.groupId !== gid && t.windowId === win,
    );
    // Any membership change can delete a group (an exchange empties the other side): a group
    // gone by now is skipped here and created new below.
    if (!incoming.length || !(await chrome.tabGroups.get(gid).catch(() => null))) continue;
    await chrome.tabs.group({ groupId: gid, tabIds: incoming.map((t) => t.id) });
    for (const t of incoming) staged.add(t.id);
  }
  const leaving = [...liveTabs.values()]
    .filter((t) => !staged.has(t.id) && t.groupId !== -1 && (desired.get(t.id) ?? -1) !== t.groupId)
    .map((t) => t.id);
  if (leaving.length) await chrome.tabs.ungroup(leaving);

  for (const w of session.windows) {
    const flat = []; // [{tab, groupNode|null}]
    for (const it of w.items) {
      if (it.kind === "group") for (const t of it.tabs) flat.push({ tab: t, group: it });
      else flat.push({ tab: it, group: null });
    }
    if (!flat.length) continue;
    let winId = w.extra && w.extra.windowId;
    // An earlier window's pass may have taken this window's last tab, and Chrome closed it.
    if (liveWins.has(winId) && !(await chrome.windows.get(winId).catch(() => null))) liveWins.delete(winId);
    if (!liveWins.has(winId)) {
      const first = flat[0].tab;
      const fid = first.extra && first.extra.tabId;
      const created = liveTabs.has(fid)
        ? await chrome.windows.create({ tabId: fid, focused: false })
        : await chrome.windows.create({ url: first.url, focused: false });
      winId = created.id;
      liveWins.add(winId);
      const t0 = (await chrome.tabs.query({ windowId: winId }))[0];
      first.extra = { ...(first.extra || {}), tabId: t0.id };
      liveTabs.set(t0.id, t0);
    }
    const place = async () => {
      for (let i = 0; i < flat.length; i++) {
        const t = flat[i].tab;
        let id = t.extra && t.extra.tabId;
        if (liveTabs.has(id)) {
          const live = await chrome.tabs.get(id); // fresh: an unneeded move can disturb a group
          if (live.windowId !== winId || live.index !== i) await chrome.tabs.move(id, { windowId: winId, index: i });
          if (!!live.pinned !== !!t.pinned) await chrome.tabs.update(id, { pinned: !!t.pinned });
        } else {
          const nt = await chrome.tabs.create({ windowId: winId, url: t.url, index: i, pinned: !!t.pinned, active: false });
          id = nt.id;
          t.extra = { ...(t.extra || {}), tabId: id };
          liveTabs.set(id, nt);
        }
        keep.add(id);
      }
    };
    const groups = w.items.filter((it) => it.kind === "group" && it.tabs.length);
    const style = async (gid, g) => {
      const want = { title: g.title || "", color: g.color || "grey", collapsed: !!g.collapsed };
      const was = await chrome.tabGroups.get(gid); // as it is now: a move can expand a group
      if (was.title !== want.title || was.color !== want.color || was.collapsed !== want.collapsed)
        await chrome.tabGroups.update(gid, want);
    };
    await place();
    const groupOf = new Map(); // session group node -> live group id after this pass
    for (const g of groups) {
      const tabIds = g.tabs.map((t) => t.extra.tabId);
      let gid = keptGroup.get(g);
      // Firefox takes a moved tab out of its group, so the moves above can empty and delete a
      // kept group. One that no longer exists is created new.
      if (gid !== undefined && !(await chrome.tabGroups.get(gid).catch(() => null))) {
        keptGroup.delete(g);
        gid = undefined;
      }
      if (gid !== undefined) {
        // Re-add members a move pushed out, then eject tabs a move pulled in.
        await chrome.tabs.group({ groupId: gid, tabIds });
        const extra = (await chrome.tabs.query({ groupId: gid })).filter((t) => !tabIds.includes(t.id));
        if (extra.length) await chrome.tabs.ungroup(extra.map((t) => t.id));
        report.kept++;
      } else {
        gid = await chrome.tabs.group({ tabIds, createProperties: { windowId: winId } });
        report.created++;
      }
      groupOf.set(g, gid);
      await style(gid, g);
    }
    // Self-check: Chrome does not document what a move into or out of a group's range does to
    // membership, so read the window back. A window that differs is rebuilt the old way.
    const want = flat.map((f) => [f.tab.extra.tabId, f.group ? groupOf.get(f.group) : -1]);
    const got = (await chrome.tabs.query({ windowId: winId }))
      .sort((x, y) => x.index - y.index)
      .filter((t) => keep.has(t.id))
      .map((t) => [t.id, t.groupId]);
    if (JSON.stringify(got) !== JSON.stringify(want)) {
      report.fallback++;
      const keptHere = groups.filter((g) => keptGroup.has(g)).length; // re-created below, so not kept
      report.kept -= keptHere;
      report.created += keptHere;
      const grouped = (await chrome.tabs.query({ windowId: winId })).filter((t) => t.groupId !== -1);
      if (grouped.length) await chrome.tabs.ungroup(grouped.map((t) => t.id));
      await place();
      for (const g of groups) {
        const gid = await chrome.tabs.group({ tabIds: g.tabs.map((t) => t.extra.tabId), createProperties: { windowId: winId } });
        await chrome.tabGroups.update(gid, { title: g.title || "", color: g.color || "grey", collapsed: !!g.collapsed });
      }
    }
    const active = flat.find((f) => f.tab.active);
    if (active) await chrome.tabs.update(active.tab.extra.tabId, { active: true });
    if (w.geometry) {
      const g = w.geometry;
      // bounds only apply to a normal window; Wayland compositors ignore left/top.
      const upd = g.state && g.state !== "normal"
        ? { state: g.state }
        : { left: g.x, top: g.y, width: g.width, height: g.height, state: "normal" };
      try { await chrome.windows.update(winId, upd); } catch (e) { /* bounds refused: keep going */ }
    }
  }
  const close = [...liveTabs.keys()].filter((id) => !keep.has(id));
  if (close.length) await chrome.tabs.remove(close);
  return report;
}

// Append windows: each is created with its tabs, groups and size. Nothing that exists is read,
// moved or closed, so a concurrent edit elsewhere in the browser cannot be undone.
async function openWindows(windows) {
  const report = { windows: [], tabs: 0, groups: 0 };
  for (const w of windows) {
    const flat = [];
    for (const it of w.items) {
      if (it.kind === "group") for (const t of it.tabs) flat.push({ tab: t, group: it });
      else flat.push({ tab: it, group: null });
    }
    if (!flat.length) continue;
    const win = await chrome.windows.create({ url: flat[0].tab.url, focused: false });
    const ids = [(await chrome.tabs.query({ windowId: win.id }))[0].id];
    for (let i = 1; i < flat.length; i++) {
      const t = flat[i].tab;
      ids.push((await chrome.tabs.create({ windowId: win.id, url: t.url, index: i, active: false })).id);
    }
    for (let i = 0; i < flat.length; i++) if (flat[i].tab.pinned) await chrome.tabs.update(ids[i], { pinned: true });
    for (const g of w.items.filter((it) => it.kind === "group" && it.tabs.length)) {
      const tabIds = flat.map((f, i) => (f.group === g ? ids[i] : null)).filter((id) => id !== null);
      const gid = await chrome.tabs.group({ tabIds, createProperties: { windowId: win.id } });
      await chrome.tabGroups.update(gid, { title: g.title || "", color: g.color || "grey", collapsed: !!g.collapsed });
      report.groups++;
    }
    const active = flat.findIndex((f) => f.tab.active);
    if (active >= 0) await chrome.tabs.update(ids[active], { active: true });
    if (w.geometry) {
      const g = w.geometry;
      const upd = g.state && g.state !== "normal"
        ? { state: g.state }
        : { left: g.x, top: g.y, width: g.width, height: g.height, state: "normal" };
      try { await chrome.windows.update(win.id, upd); } catch (e) { /* bounds refused: keep going */ }
    }
    report.windows.push(win.id);
    report.tabs += ids.length;
  }
  return report;
}
