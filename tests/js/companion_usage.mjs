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
  storage: { local: { get: async () => ({}), set: async () => {} } },
  omnibox: { setDefaultSuggestion: () => {}, onInputChanged: ev(), onInputEntered: ev() },
  management: {},
};
const setIntervalUnref = (f, ms) => setInterval(f, ms).unref(); // the poll must not keep node alive
vm.runInNewContext(src, { chrome, console, setTimeout, setInterval: setIntervalUnref, Date, URL });
const tick = () => new Promise((r) => setTimeout(r, 5));
await tick();
chrome.tabs.onActivated.fire({ tabId: 2, windowId: 1 }); // while the sync waits on its group query
await tick();
groupsGate();
await tick();
chrome.windows.onFocusChanged.fire(-1); // Wayland's spurious "no window" on a tab click: ignored
await new Promise((r) => setTimeout(r, 300));
wins[0].focused = false; wins[1].focused = true; // the user moves to the private window
chrome.tabs.onActivated.fire({ tabId: 5, windowId: 9 }); // a private window's tab
chrome.windows.onFocusChanged.fire(9);
await new Promise((r) => setTimeout(r, 300));
chrome.tabs.onRemoved.fire(5, { windowId: 9, isWindowClosing: false });
chrome.tabs.onUpdated.fire(5, { url: "https://secret.example/2" }, tabs[2]);
chrome.tabs.onUpdated.fire(1, { audible: true }, { ...tabs[0], audible: true });
chrome.tabs.onUpdated.fire(5, { audible: true }, { ...tabs[2], audible: true }); // private: not logged
chrome.tabs.onUpdated.fire(2, { mutedInfo: { muted: true } }, { ...tabs[1], audible: true, mutedInfo: { muted: true } });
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
const winEvs = usage.filter((u) => u.ev === "window").map((u) => u.win);
check("a spurious no-window event is not logged; the private window is logged as leaving", JSON.stringify(winEvs) === "[null]");
check("replacement reported, with its own sound state", usage.some((u) => u.ev === "replace" && u.old === 2 && u.tab === 12 && u.url === "https://d.example/" && u.audible === false));
check("a new tab's address is reported", usage.some((u) => u.ev === "url" && u.tab === 20 && u.url === "https://e.example/"));
check("a tab starting to play sound is reported", usage.some((u) => u.ev === "audio" && u.tab === 1 && u.on === true));
check("a muted tab's sound is reported as not heard", usage.some((u) => u.ev === "audio" && u.tab === 2 && u.on === false));
check("sync carries whether each tab plays sound", usage[0].tabs.every((t) => t.audible === false));
check("nothing mentions secret.example", !JSON.stringify(sent).includes("secret"));
console.log(JSON.stringify(usage.map((u) => u.ev)));
