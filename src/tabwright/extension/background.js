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
  sync().catch(() => {});
}
chrome.runtime.onStartup.addListener(connect);
chrome.runtime.onInstalled.addListener(connect);

// Usage: what the user looks at, reported to the host, which keeps the log (tabwright/usage.py).
// Private windows are left out. shortcut: events wait in memory while the host is away and are
// lost if the browser stops the worker meanwhile; the sync on the next connection restores the
// state, so only the looks in that gap go uncounted. Move the queue to storage.session if it bites.
const IDLE_S = 300;
const FOCUS_SETTLE_MS = 250;
const pending = [];
let syncing = false; // while a sync collects the state, later events wait behind it
function report(ev) {
  pending.push({ t: Date.now(), ...ev });
  if (pending.length > 10000) pending.shift();
  flush();
}
function flush() {
  if (syncing) return;
  try {
    while (port && pending.length) {
      port.postMessage({ usage: pending[0] });
      pending.shift();
    }
  } catch (e) {
    // the port went away: the rest waits for the next connection
  }
}
async function sync() {
  if (syncing) return;
  syncing = true;
  const t = Date.now();
  const at = pending.length;
  try {
    pending.splice(at, 0, { t, ...(await collect()) }); // logged before what happened meanwhile
  } finally {
    syncing = false;
    flush();
  }
}
// a tab can be "audible" while muted: only sound that can be heard counts
const heard = (t) => !!t.audible && !(t.mutedInfo && t.mutedInfo.muted);
async function collect() {
  const tabs = (await chrome.tabs.query({ windowType: "normal" })).filter((t) => !t.incognito);
  const wins = new Set(tabs.map((t) => t.windowId));
  const focused = (await chrome.windows.getAll({ windowTypes: ["normal"] })).find((w) => w.focused && !w.incognito);
  lastWin = focused ? focused.id : null;
  const idle = await chrome.idle.queryState(IDLE_S);
  return {
    ev: "sync", focused: focused ? focused.id : null, idle,
    tabs: tabs.map((t) => ({
      tab: t.id, win: t.windowId, url: t.url || t.pendingUrl || "", title: t.title || "", group: t.groupId,
      active: t.active, lastAccessed: t.lastAccessed, audible: heard(t),
    })),
    groups: (await chrome.tabGroups.query({})).filter((g) => wins.has(g.windowId))
      .map((g) => ({ group: g.id, title: g.title || "", color: g.color })),
  };
}
// Private windows, so their events are dropped; focusing one counts as leaving the browser.
const privateWins = new Set();
const privateReady = chrome.windows.getAll().then((ws) => ws.forEach((w) => w.incognito && privateWins.add(w.id)), () => {});
chrome.windows.onCreated.addListener((w) => w.incognito && privateWins.add(w.id));
chrome.windows.onRemoved.addListener((id) => privateWins.delete(id));
const normal = async (win) => (await privateReady, !privateWins.has(win));
// Which window has focus is asked, not taken from onFocusChanged: on Wayland that event reports
// "no window" when a tab is clicked and nothing when the user leaves for another app, while the
// windows' focused flag stays right. So each focus event, each tab switch and a 10 s poll ask.
let lastWin;
async function checkFocus() {
  const w = (await chrome.windows.getAll({ windowTypes: ["normal"] })).find((x) => x.focused && !x.incognito);
  const win = w ? w.id : null;
  if (win !== lastWin) {
    lastWin = win;
    report({ ev: "window", win });
  }
}
const recheck = () => setTimeout(() => checkFocus().catch(() => {}), FOCUS_SETTLE_MS);
chrome.windows.onFocusChanged.addListener(recheck);
setInterval(() => checkFocus().catch(() => {}), 10000);
chrome.tabs.onActivated.addListener(async ({ tabId, windowId }) => {
  if (await normal(windowId)) report({ ev: "focus", tab: tabId, win: windowId });
  recheck();
});
chrome.idle.setDetectionInterval(IDLE_S);
chrome.idle.onStateChanged.addListener((state) => report({ ev: "idle", state }));
chrome.tabs.onCreated.addListener((t) => {
  // a tab can arrive with its address set and never report it again (a restored or unloaded tab)
  if (!t.incognito && (t.url || t.pendingUrl)) {
    report({ ev: "url", tab: t.id, win: t.windowId, url: t.pendingUrl || t.url, title: t.title || "", group: t.groupId });
  }
});
chrome.tabs.onUpdated.addListener((tabId, info, t) => {
  if (t.incognito) return;
  if (info.url !== undefined || info.title !== undefined) {
    report({ ev: "url", tab: tabId, win: t.windowId, url: t.url || "", title: t.title || "", group: t.groupId });
  }
  if (info.groupId !== undefined) report({ ev: "group", tab: tabId, group: info.groupId });
  // sound keeps a look going while the user is idle: a video watched without touching anything
  if (info.audible !== undefined || info.mutedInfo !== undefined) report({ ev: "audio", tab: tabId, on: heard(t) });
});
chrome.tabs.onRemoved.addListener(async (tabId, { windowId, isWindowClosing }) => {
  if (await normal(windowId)) report({ ev: "close", tab: tabId, closing: isWindowClosing });
});
chrome.tabs.onReplaced.addListener(async (added, removed) => {
  const t = await chrome.tabs.get(added).catch(() => null);
  if (t && !t.incognito) {
    report({
      ev: "replace", old: removed, tab: added, win: t.windowId, url: t.url || "", title: t.title || "", group: t.groupId,
      audible: heard(t),
    });
  }
});
const groupinfo = (g) => chrome.windows.get(g.windowId).then((w) => {
  if (!w.incognito) report({ ev: "groupinfo", group: g.id, title: g.title || "", color: g.color });
}, () => {});
chrome.tabGroups.onCreated.addListener(groupinfo);
chrome.tabGroups.onUpdated.addListener(groupinfo);

async function handle(msg) {
  switch (msg.op) {
    case "ping":
      // `guard` comes from this script, not the manifest: a browser can keep running a cached
      // older script under a newer manifest version.
      return { id: chrome.runtime.id, version: chrome.runtime.getManifest().version, guard: true, open: true };
    case "snapshot":
      return snapshot();
    case "apply": {
      const report = await writing(() => apply(msg.session, !!msg.replace));
      const after = await snapshot();
      after.extra.reconcile = report;
      return after;
    }
    case "open": {
      const report = await writing(() => openWindows(msg.windows || []));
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
        active: !!t.active, extra: { tabId: t.id, lastAccessed: t.lastAccessed },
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
    const unloading = [];
    const place = async () => {
      for (let i = 0; i < flat.length; i++) {
        const t = flat[i].tab;
        let id = t.extra && t.extra.tabId;
        if (liveTabs.has(id)) {
          const live = await chrome.tabs.get(id); // fresh: an unneeded move can disturb a group
          if (live.windowId !== winId || live.index !== i) await chrome.tabs.move(id, { windowId: winId, index: i });
          if (!!live.pinned !== !!t.pinned) await chrome.tabs.update(id, { pinned: !!t.pinned });
        } else {
          const made = await createUnloaded({ windowId: winId, url: t.url, index: i, pinned: !!t.pinned });
          id = made.tab.id;
          t.extra = { ...(t.extra || {}), tabId: id };
          liveTabs.set(id, made.tab);
          unloading.push([t, id, made.id]);
        }
        keep.add(id);
      }
      // a discarded tab has a new id: carry it everywhere the old one is held
      for (const [t, old, next] of unloading.splice(0)) {
        const id = await next;
        if (id === old) continue;
        t.extra.tabId = id;
        liveTabs.set(id, liveTabs.get(old));
        liveTabs.delete(old);
        keep.delete(old);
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

// New tabs load at most LOADING at a time, and each is unloaded (discarded) once its URL has
// committed, as session restore leaves background tabs: discarding sooner leaves the tab blank.
// It shows its URL until visited. Discarding gives a tab a new id, so callers use the id that
// the returned promise gives.
const LOADING = 8;
let loading = 0;
const queue = [];
function release() {
  loading--;
  const next = queue.shift();
  if (next) next();
}
function committed(id, url) {
  return new Promise((resolve) => {
    const ready = (t) => t && t.url && t.url !== "about:blank" && !t.pendingUrl;
    const done = (t) => {
      chrome.tabs.onUpdated.removeListener(on);
      clearTimeout(timer);
      resolve(t);
    };
    const on = (tid, info, t) => { if (tid === id && ready(t)) done(t); };
    const timer = setTimeout(() => done(null), 10000); // never committed: left loaded
    if (!url || url === "about:blank") return done(null);
    chrome.tabs.onUpdated.addListener(on);
    chrome.tabs.get(id).then((t) => { if (ready(t)) done(t); }, () => done(null));
  });
}
async function createUnloaded(props) {
  while (loading >= LOADING) await new Promise((r) => queue.push(r));
  loading++;
  let tab;
  try {
    tab = await chrome.tabs.create({ ...props, active: false });
  } catch (e) {
    release();
    throw e;
  }
  const id = committed(tab.id, props.url)
    .then(async (t) => {
      if (!t || t.active) return tab.id;
      const d = await chrome.tabs.discard(tab.id).catch(() => null); // closed meanwhile: keep the id
      return d ? d.id : tab.id;
    })
    .finally(release);
  return { tab, id };
}

// Append windows: each is created with its tabs, groups and size. Nothing that exists is read,
// moved or closed, so a concurrent edit elsewhere in the browser cannot be undone. Tabs open
// unloaded, and each group is made as soon as its tabs exist.
async function openWindows(windows) {
  const report = { windows: [], tabs: 0, groups: 0 };
  for (const w of windows) {
    const items = w.items.filter((it) => it.kind !== "group" || it.tabs.length);
    if (!items.length) continue;
    const firstTab = items[0].kind === "group" ? items[0].tabs[0] : items[0];
    const win = await chrome.windows.create({ url: firstTab.url, focused: false });
    const first = (await chrome.tabs.query({ windowId: win.id }))[0].id; // loaded: a window needs an active tab
    if (firstTab.pinned) await chrome.tabs.update(first, { pinned: true }); // before the rest: pinning later reorders
    const ids = new Map(); // session tab -> promise of its final id
    ids.set(firstTab, Promise.resolve(first));
    for (const it of items) {
      for (const t of it.kind === "group" ? it.tabs : [it]) {
        if (!ids.has(t)) ids.set(t, (await createUnloaded({ windowId: win.id, url: t.url, pinned: !!t.pinned })).id);
      }
      if (it.kind === "group") {
        const tabIds = await Promise.all(it.tabs.map((t) => ids.get(t)));
        const gid = await chrome.tabs.group({ tabIds, createProperties: { windowId: win.id } });
        await chrome.tabGroups.update(gid, { title: it.title || "", color: it.color || "grey", collapsed: !!it.collapsed });
        report.groups++;
      }
    }
    const final = new Map(await Promise.all([...ids].map(async ([t, p]) => [t, await p])));
    const active = [...final.keys()].find((t) => t.active);
    if (active && final.get(active) !== first) {
      await chrome.tabs.update(final.get(active), { active: true });
      if (await committed(first, firstTab.url)) await chrome.tabs.discard(first).catch(() => null); // the opening tab, once another is active
    }
    if (w.geometry) {
      const g = w.geometry;
      const upd = g.state && g.state !== "normal"
        ? { state: g.state }
        : { left: g.x, top: g.y, width: g.width, height: g.height, state: "normal" };
      try { await chrome.windows.update(win.id, upd); } catch (e) { /* bounds refused: keep going */ }
    }
    report.windows.push(win.id);
    report.tabs += final.size;
  }
  return report;
}

// Recall and homing. The companion keeps a list of recently closed tabs and the group each was
// in. `tw TEXT` in the address bar lists matching open tabs, then closed ones; Enter switches to
// an open tab, or reopens a closed one in the window that holds its old group, inside it. A fresh
// tab (a link, or a new tab given an address) whose page was last in a group of its own window,
// and that is not in a group already, joins that group: never across windows, and never a tab
// the companion makes while it writes.
const MAX_CLOSED = 1000;
const page = (u) => { // a page's key: no trailing slash on its path (query untouched), no fragment
  try { //                 unless it is a route (#/… or #!…), which names a page in a one-page app
    const x = new URL(u);
    if (!/^#[/!]/.test(x.hash)) x.hash = "";
    x.pathname = x.pathname.replace(/\/$/, "");
    return x.href;
  } catch (e) {
    return u || "";
  }
};
const web = (u) => /^https?:/.test(u || "");
const known = new Map(); // tab id -> {url, title}: what a closing tab showed
const pageGroup = new Map(); // page -> id of the group it was last seen in while open
const groupInfo = new Map(); // group id -> {title, color}
let closed = []; // most recent first: {url, title, group: {title, color} | null, t}
const closedReady = chrome.storage.local.get("closed").then((r) => { closed = r.closed || []; }, () => {});
const grouped = (id) => id !== undefined && id !== -1;
const remember = (t) => {
  const url = web(t.url) ? t.url : t.pendingUrl || t.url; // a link closed before it loads has only its pending address
  if (t.incognito || !url) return;
  known.set(t.id, { url, title: t.title || "" });
  if (grouped(t.groupId)) pageGroup.set(page(url), t.groupId); // per page: kept when it goes loose
};
const learnGroup = (g) => groupInfo.set(g.id, { id: g.id, title: g.title || "", color: g.color });
chrome.tabs.query({}).then((ts) => ts.forEach(remember), () => {});
chrome.tabGroups.query({}).then((gs) => gs.forEach(learnGroup), () => {});
chrome.tabGroups.onCreated.addListener(learnGroup);
chrome.tabGroups.onUpdated.addListener(learnGroup);

let writes = 0; // the companion's own writes (apply, open): their new tabs are not homed
async function writing(fn) {
  writes++;
  try {
    return await fn();
  } finally {
    setTimeout(() => writes--, 1000); // creation events can arrive after the call returns
  }
}
const fresh = new Set(); // new tabs whose first web page decides their group
const touched = new Set(); // tabs whose group changed while homing looked them up
chrome.tabs.onCreated.addListener((t) => {
  remember(t);
  // a tab that arrives showing a page (a restored or unloaded one) is not fresh: homing it would
  // regroup loose tabs at every session restore. A link's tab arrives with only a pendingUrl.
  // and a tab born inside a group has its group already
  if (!writes && !t.incognito && !web(t.url) && !grouped(t.groupId)) fresh.add(t.id);
});
chrome.tabs.onUpdated.addListener((tabId, info, t) => {
  remember(t);
  if (info.groupId !== undefined) { // grouped or ungrouped by hand: the user chose
    fresh.delete(tabId);
    touched.add(tabId);
  }
  if (info.url && web(info.url) && fresh.delete(tabId)) home(t, info.url).catch(() => {});
});
chrome.tabs.onRemoved.addListener(async (tabId) => {
  fresh.delete(tabId);
  touched.delete(tabId);
  const k = known.get(tabId);
  known.delete(tabId);
  if (!k || !web(k.url)) return;
  await closedReady;
  // the group the page last occupied, this time or an earlier time it was open
  const g = groupInfo.get(pageGroup.get(page(k.url))) || closed.find((c) => page(c.url) === page(k.url))?.group || null;
  closed = [{ url: k.url, title: k.title, group: g, t: Date.now() }, ...closed.filter((c) => page(c.url) !== page(k.url))]
    .slice(0, MAX_CLOSED);
  chrome.storage.local.set({ closed }).catch(() => {});
});
chrome.tabs.onReplaced.addListener(async (added, removed) => {
  known.delete(removed);
  fresh.delete(removed);
  const t = await chrome.tabs.get(added).catch(() => null);
  if (t) remember(t);
});
// the group a page last occupied: while it has been open this session, else when it last closed
const lastGroup = async (url) =>
  groupInfo.get(pageGroup.get(page(url))) || (await closedReady, closed.find((c) => page(c.url) === page(url))?.group);
// The live groups a remembered group can be: itself while it exists (same id and title), else,
// once its id is gone (a restart, a closed group), the normal-window groups of its title.
async function namesakes(g) {
  if (!g) return [];
  await privateReady;
  const all = (await chrome.tabGroups.query({})).filter((x) => !privateWins.has(x.windowId));
  const self = all.find((x) => x.id === g.id && x.title === g.title);
  if (self) return [self];
  return g.title ? all.filter((x) => x.title === g.title) : []; // an untitled group has no namesakes
}
async function home(t, url) {
  if (grouped(t.groupId)) return; // opened inside a group: it stays
  touched.delete(t.id);
  const gs = (await namesakes(await lastGroup(url))).filter((x) => x.windowId === t.windowId);
  if (gs.length !== 1) return; // in another window, gone or ambiguous: left loose
  const now = await chrome.tabs.get(t.id).catch(() => null);
  // the user chose while we looked: grouped it, ungrouped it, moved it to another window, or
  // went on to another page (a redirect too: left loose rather than guessed)
  if (!now || touched.has(t.id) || grouped(now.groupId) || now.windowId !== t.windowId) return;
  if (page(web(now.url) ? now.url : now.pendingUrl) !== page(url)) return;
  await chrome.tabs.group({ tabIds: t.id, groupId: gs[0].id });
}

const esc = (s) => s.replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&apos;" })[c]);
function ago(ms) {
  const s = Math.max(0, (Date.now() - ms) / 1000);
  return s >= 86400 ? `${Math.floor(s / 86400)}d` : s >= 3600 ? `${Math.floor(s / 3600)}h` : `${Math.floor(s / 60)}m`;
}
async function recall(text) {
  const q = text.trim().toLowerCase();
  const site = (u) => { // what a person reads in an address: host and path, not the query string
    try {
      const x = new URL(u);
      return x.host + x.pathname;
    } catch (e) {
      return u || "";
    }
  };
  // 2: the title matches; 1: only the site and path do; 0: no match
  const qs = q.replace(/^https?:\/\//, ""); // typed with its scheme, an address still matches its site
  const score = (x) => ((x.title || "").toLowerCase().includes(q) ? 2 : site(x.url).toLowerCase().includes(qs) ? 1 : 0);
  const open = (await chrome.tabs.query({})).filter((t) => !t.incognito && web(t.url));
  const openPages = new Set(open.map((t) => page(t.url)));
  await closedReady;
  const rank = (xs, when) => xs.map((x) => [score(x), when(x), x]).filter(([s]) => s).sort((a, b) => b[0] - a[0] || b[1] - a[1]).map(([, , x]) => x);
  return [
    ...rank(open, (t) => t.lastAccessed || 0).map((t) => ({
      url: t.url, title: t.title || t.url, where: groupInfo.get(t.groupId)?.title, when: "open", tab: t.id,
    })),
    ...rank(closed.filter((c) => !openPages.has(page(c.url))), (c) => c.t).map((c) => ({
      url: c.url, title: c.title || c.url, where: c.group?.title, when: `closed ${ago(c.t)} ago`,
    })),
  ];
}
// shortcut: Firefox shows omnibox descriptions as plain text, so the markup shows there; strip it
// for Firefox if anyone uses tw on it
chrome.omnibox.setDefaultSuggestion({ description: "tabwright: switch to or reopen a tab matching %s" });
let offered = new Map(); // suggestion content -> the match it showed: Enter acts on that one
let asked = 0; // the latest input: a slower, older lookup must not replace what it offered
chrome.omnibox.onInputChanged.addListener(async (text, suggest) => {
  const mine = ++asked;
  const found = await recall(text);
  if (mine !== asked) return;
  const shown = [];
  for (const m of found) {
    if (shown.length < 8 && !shown.some((x) => x.url === m.url)) shown.push(m); // one per address, as the bar shows
  }
  offered = new Map(shown.map((m) => [m.url, m]));
  suggest(shown.map((m) => ({
    content: m.url,
    // group and state first: a long title would push them out of sight
    description: `<dim>${m.where ? "[" + esc(m.where) + "]" : "loose"} ${m.when} ·</dim> ${esc(m.title)} <url>${esc(m.url)}</url>`,
  })));
});
chrome.omnibox.onInputEntered.addListener(async (text) => {
  // a suggestion picked from the list, else the best match for typed text, else typed text as an address
  const m = offered.get(text) || (await recall(text))[0] || (web(text) ? { url: text } : null);
  if (!m) return;
  const url = m.url;
  let open = m.tab !== undefined ? await chrome.tabs.get(m.tab).catch(() => null) : null;
  if (!open || page(open.url) !== page(url)) { // gone, or gone on to another page: another copy, if any
    open = (await chrome.tabs.query({})).filter((t) => !t.incognito && page(t.url) === page(url))
      .sort((a, b) => (b.lastAccessed || 0) - (a.lastAccessed || 0))[0];
  }
  if (open) {
    await chrome.tabs.update(open.id, { active: true });
    await chrome.windows.update(open.windowId, { focused: true });
    return;
  }
  // reopen where its group is: the one window holding a group of that title, else this window
  const homes = await namesakes(await lastGroup(url));
  const winIds = [...new Set(homes.map((x) => x.windowId))];
  const windowId = winIds.length === 1 ? winIds[0] : (await chrome.windows.getLastFocused()).id;
  const t = await chrome.tabs.create({ url, windowId, active: true });
  await chrome.windows.update(windowId, { focused: true });
  await home(t, url); // fresh too, but grouping now saves waiting for the page to commit
});

connect(); // last, so everything it reaches is declared
