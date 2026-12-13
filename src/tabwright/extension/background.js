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
      return { id: chrome.runtime.id, version: chrome.runtime.getManifest().version, guard: true };
    case "snapshot":
      return snapshot();
    case "apply":
      await apply(msg.session, !!msg.replace);
      return snapshot();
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

// Reconcile the browser to `session`. Tabs/groups/windows carrying ids are reused (moved,
// regrouped); nodes without ids are created; live tabs absent from the session are closed.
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
  const keep = new Set();
  const groupedNow = [...liveTabs.values()].filter((t) => t.groupId !== -1).map((t) => t.id);
  if (groupedNow.length) await chrome.tabs.ungroup(groupedNow);

  for (const w of session.windows) {
    const flat = []; // [{tab, groupNode|null}]
    for (const it of w.items) {
      if (it.kind === "group") for (const t of it.tabs) flat.push({ tab: t, group: it });
      else flat.push({ tab: it, group: null });
    }
    if (!flat.length) continue;
    let winId = w.extra && w.extra.windowId;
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
    for (let i = 0; i < flat.length; i++) {
      const t = flat[i].tab;
      let id = t.extra && t.extra.tabId;
      if (liveTabs.has(id)) {
        const live = liveTabs.get(id);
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
    for (const g of w.items.filter((it) => it.kind === "group" && it.tabs.length)) {
      // Groups were all dissolved above (an emptied group ceases to exist), so every group is
      // recreated; the snapshot returned after apply carries the fresh ids.
      const tabIds = g.tabs.map((t) => t.extra.tabId);
      const gid = await chrome.tabs.group({ tabIds, createProperties: { windowId: winId } });
      await chrome.tabGroups.update(gid, { title: g.title || "", color: g.color || "grey", collapsed: !!g.collapsed });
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
}
