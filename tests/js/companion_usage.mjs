// Load the companion's background.js against a stub browser and check what it sends the host.
// Run by tests/test_usage.py: node tests/js/companion_usage.mjs src/tabwright/extension/background.js
import fs from "node:fs";
import vm from "node:vm";

const src = fs.readFileSync(process.argv[2], "utf8");
const sent = [];
const ev = () => { const fns = []; return { addListener: (f) => fns.push(f), fire: (...a) => fns.map((f) => f(...a)), fns }; };
let groupsGate;
const tabs = [
  { id: 1, windowId: 1, url: "https://a.example/", title: "A", groupId: 7, active: true, incognito: false, lastAccessed: 111 },
  { id: 2, windowId: 1, url: "https://b.example/", title: "B", groupId: -1, active: false, incognito: false, lastAccessed: 222 },
  { id: 5, windowId: 9, url: "https://secret.example/", title: "S", groupId: -1, active: true, incognito: true },
];
const wins = [{ id: 1, focused: true, incognito: false }, { id: 9, focused: false, incognito: true }];
const port = { onMessage: ev(), onDisconnect: ev(), postMessage: (m) => sent.push(m) };
const chrome = {
  runtime: { id: "x", getManifest: () => ({ version: "t" }), connectNative: () => port, onStartup: ev(), onInstalled: ev() },
  tabs: {
    query: async () => tabs, get: async (id) => ({ id, windowId: 1, url: "https://d.example/", title: "D", groupId: 7, incognito: false }),
    onActivated: ev(), onUpdated: ev(), onRemoved: ev(), onReplaced: ev(), onCreated: ev(),
  },
  windows: { WINDOW_ID_NONE: -1, getAll: async () => wins, get: async (id) => wins.find((w) => w.id === id), onFocusChanged: ev(), onCreated: ev(), onRemoved: ev() },
  tabGroups: {
    query: () => new Promise((r) => { groupsGate = () => r([{ id: 7, windowId: 1, title: "work", color: "blue" }, { id: 8, windowId: 9, title: "hidden", color: "red" }]); }),
    onCreated: ev(), onUpdated: ev(),
  },
  idle: { setDetectionInterval: () => {}, queryState: async () => "active", onStateChanged: ev() },
  management: {},
};
vm.runInNewContext(src, { chrome, console, setTimeout, Date });
const tick = () => new Promise((r) => setTimeout(r, 5));
await tick();
chrome.tabs.onActivated.fire({ tabId: 2, windowId: 1 }); // while the sync waits on its group query
await tick();
groupsGate();
await tick();
chrome.tabs.onActivated.fire({ tabId: 5, windowId: 9 }); // a private window's tab
chrome.windows.onFocusChanged.fire(9);
chrome.tabs.onRemoved.fire(5, { windowId: 9, isWindowClosing: false });
chrome.tabs.onUpdated.fire(5, { url: "https://secret.example/2" }, tabs[2]);
chrome.tabs.onReplaced.fire(12, 2);
chrome.tabs.onCreated.fire({ id: 20, windowId: 1, url: "", pendingUrl: "https://e.example/", title: "", groupId: 7, incognito: false });
chrome.tabs.onCreated.fire({ id: 21, windowId: 9, url: "https://secret.example/3", groupId: -1, incognito: true });
await tick();
const usage = sent.filter((m) => m.usage).map((m) => m.usage);
const check = (what, ok) => { console.log(`${ok ? "ok  " : "FAIL"} ${what}`); if (!ok) process.exitCode = 1; };
check("hello first", sent[0].hello === "x");
check("sync is logged, before the focus fired while it collected", usage[0].ev === "sync" && usage[1].ev === "focus" && usage[1].tab === 2);
check("sync is stamped no later than that focus", usage[0].t <= usage[1].t);
check("sync leaves out the private window's tab and group", usage[0].tabs.map((t) => t.tab).join() === "1,2" && usage[0].groups.map((g) => g.group).join() === "7");
check("sync carries lastAccessed and idle", usage[0].tabs[0].lastAccessed === 111 && usage[0].idle === "active");
check("no private tab's focus, close or url", !usage.some((u) => u.tab === 5));
check("focusing a private window is leaving the browser", usage.some((u) => u.ev === "window" && u.win === null));
check("replacement reported", usage.some((u) => u.ev === "replace" && u.old === 2 && u.tab === 12 && u.url === "https://d.example/"));
check("a new tab's address is reported", usage.some((u) => u.ev === "url" && u.tab === 20 && u.url === "https://e.example/"));
check("nothing mentions secret.example", !JSON.stringify(sent).includes("secret"));
console.log(JSON.stringify(usage.map((u) => u.ev)));
