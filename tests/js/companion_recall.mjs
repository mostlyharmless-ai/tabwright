// Load the companion's background.js against a stub browser and check recall and homing.
// Run by tests/test_usage.py: node tests/js/companion_recall.mjs src/tabwright/extension/background.js
import fs from "node:fs";
import vm from "node:vm";

const src = fs.readFileSync(process.argv[2], "utf8");
const ev = () => {
  const fns = [];
  return { addListener: (f) => fns.push(f), fire: (...a) => Promise.all(fns.map((f) => f(...a))) };
};
const tab = (id, windowId, url, groupId = -1, title = url) => ({ id, windowId, url, title, groupId, incognito: false, active: false, lastAccessed: id });
const tabs = [
  tab(1, 1, "https://a.example/", 7, "Alpha"),
  tab(2, 1, "https://b.example/"),
  tab(3, 2, "https://c.example/", 9, "Gamma"),
  tab(4, 2, "https://d.example/", 9, "Delta"),
];
const groups = [
  { id: 7, windowId: 1, title: "work", color: "blue" },
  { id: 9, windowId: 2, title: "reading", color: "green" },
];
const wins = [{ id: 1, focused: true, incognito: false }, { id: 2, focused: false, incognito: false }];
const grouped = [];
const focusedWins = [];
const store = {};
let nextId = 100;
const port = { onMessage: ev(), onDisconnect: ev(), postMessage: (m) => sent.push(m) };
const sent = [];
const chrome = {
  runtime: { id: "x", getManifest: () => ({ version: "t" }), connectNative: () => port, onStartup: ev(), onInstalled: ev() },
  storage: { local: { get: async (k) => ({ [k]: store[k] }), set: async (o) => Object.assign(store, JSON.parse(JSON.stringify(o))) } },
  tabs: {
    query: async (q = {}) => tabs.filter((t) => q.windowId === undefined || t.windowId === q.windowId),
    get: async (id) => tabs.find((t) => t.id === id),
    create: async ({ url, windowId }) => {
      const t = tab(nextId++, windowId, "chrome://newtab/");
      tabs.push(t);
      await chrome.tabs.onCreated.fire({ ...t });
      t.url = url;
      return { ...t, url: "" }; // created: its page has not committed yet
    },
    group: async ({ tabIds, groupId }) => {
      grouped.push([tabIds, groupId]);
      tabs.find((t) => t.id === tabIds).groupId = groupId;
    },
    update: async (id, p) => Object.assign(tabs.find((t) => t.id === id), p),
    onActivated: ev(), onUpdated: ev(), onRemoved: ev(), onReplaced: ev(), onCreated: ev(),
  },
  windows: {
    WINDOW_ID_NONE: -1,
    getAll: async () => wins.map((w) => ({ ...w, tabs: tabs.filter((t) => t.windowId === w.id), state: "normal" })),
    get: async (id) => wins.find((w) => w.id === id),
    getLastFocused: async () => wins.find((w) => w.focused),
    update: async (id) => focusedWins.push(id),
    onFocusChanged: ev(), onCreated: ev(), onRemoved: ev(),
  },
  tabGroups: { query: async (q = {}) => groups.filter((g) => q.windowId === undefined || g.windowId === q.windowId), onCreated: ev(), onUpdated: ev() },
  idle: { setDetectionInterval: () => {}, queryState: async () => "active", onStateChanged: ev() },
  omnibox: { setDefaultSuggestion: () => {}, onInputChanged: ev(), onInputEntered: ev() },
  management: {},
};
const setIntervalUnref = (f, ms) => setInterval(f, ms).unref(); // the poll must not keep node alive
vm.runInNewContext(src, { chrome, console, setTimeout, setInterval: setIntervalUnref, Date, URL });
const tick = (ms = 5) => new Promise((r) => setTimeout(r, ms));
const check = (what, ok) => { console.log(`${ok ? "ok  " : "FAIL"} ${what}`); if (!ok) process.exitCode = 1; };
const close = async (id) => { tabs.splice(tabs.findIndex((t) => t.id === id), 1); await chrome.tabs.onRemoved.fire(id, { windowId: 1, isWindowClosing: false }); };
const fresh = async (id, windowId, url, title = url) => {
  const t = tab(id, windowId, "chrome://newtab/");
  tabs.push(t);
  await chrome.tabs.onCreated.fire({ ...t });
  Object.assign(t, { url, title }); // the page commits and its title arrives
  await chrome.tabs.onUpdated.fire(id, { url, title }, { ...t });
  await tick(); // homing runs after the listener returns
};
await tick();

await chrome.tabs.onUpdated.fire(2, { groupId: 7 }, { ...tabs.find((t) => t.id === 2), groupId: 7 }); // Beta into work...
await chrome.tabs.onUpdated.fire(2, { groupId: -1 }, { ...tabs.find((t) => t.id === 2), groupId: -1 }); // ...and out
await close(1); // Alpha, in "work" of window 1
await close(3); // Gamma, in "reading" of window 2
const f = tab(20, 1, "https://f.example/", 7, "Foxtrot"); // in work...
tabs.push(f);
await chrome.tabs.onUpdated.fire(20, { title: "Foxtrot" }, { ...f });
await chrome.tabs.onUpdated.fire(20, { groupId: -1 }, { ...f, groupId: -1 }); // ...ungrouped...
Object.assign(f, { url: "https://g.example/", title: "Golf", groupId: -1 });
await chrome.tabs.onUpdated.fire(20, { url: f.url, title: f.title }, { ...f }); // ...then on to another page
await close(20);
check("a page does not inherit the group of the tab's previous page", store.closed[0].url === "https://g.example/" && store.closed[0].group === null);
const h = tab(21, 1, "https://h.example/", 7, "Hotel");
tabs.push(h);
await chrome.tabs.onUpdated.fire(21, { title: "Hotel" }, { ...h });
tabs.splice(tabs.indexOf(h), 1);
tabs.push(tab(22, 1, "https://h.example/", 7, "Hotel")); // a prerendered copy swaps in
await chrome.tabs.onReplaced.fire(22, 21);
await tick();
await close(22);
check("a replaced tab's close is recorded, with its group", store.closed[0].url === "https://h.example/" && store.closed[0].group?.title === "work");
await close(2);
check("a tab closed loose after leaving a group keeps that group", store.closed[0].url === "https://b.example/" && store.closed[0].group?.title === "work");
const k = { ...tab(60, 1, "", 7, ""), pendingUrl: "https://kilo.example/" }; // a link closed before it loads
tabs.push(k);
await chrome.tabs.onCreated.fire({ ...k });
await close(60);
check("a link closed before it loads is still recalled", store.closed[0].url === "https://kilo.example/");
check("closed tabs are kept with their group, newest first",
  store.closed?.map((c) => `${c.title}:${c.group?.title}`).join() === ":work,https://b.example/:work,Hotel:work,Golf:undefined,Gamma:reading,Alpha:work");

await fresh(10, 1, "https://a.example/#top");
check("a fresh tab on a page last in a group of its window joins it", grouped.some(([t, g]) => t === 10 && g === 7));
await fresh(11, 1, "https://c.example/", "Gamma");
check("never across windows: Gamma's group is in window 2", !grouped.some(([t]) => t === 11));
const before = grouped.length;
tabs.push(tab(2, 1, "https://b.example/"));
await chrome.tabs.onUpdated.fire(2, { url: "https://a.example/" }, { ...tabs.find((t) => t.id === 2), url: "https://a.example/" });
check("a tab that was not fresh is not homed", grouped.length === before);
const restored = tab(13, 1, "https://e.example/"); // arrives showing a page, as at a session restore
tabs.push(restored);
await chrome.tabs.onCreated.fire({ ...restored });
await chrome.tabs.onUpdated.fire(13, { url: "https://a.example/" }, { ...restored, url: "https://a.example/" });
await tick();
check("a tab that arrived showing a page is not homed, even on its next page", !grouped.some(([t]) => t === 13));

// a page closed in work, reopened, then moved to reading in window 2: a fresh copy there joins reading
const j = tab(30, 2, "https://j.example/", 9, "Juliet");
tabs.push(j);
await chrome.tabs.onUpdated.fire(30, { groupId: 9 }, { ...j });
await fresh(31, 2, "https://j.example/");
check("homing follows the group a page is in now, not an older closed record", grouped.some(([t, g]) => t === 31 && g === 9));
groups.push({ id: 40, windowId: 9, title: "reading", color: "red" }); // a private window's group of the same title
wins.push({ id: 9, focused: false, incognito: true });
await chrome.windows.onCreated.fire({ id: 9, incognito: true });

// the user groups the tab while homing looks up its old group
chrome.tabGroups.query = ((q0) => async (q) => { const r = await q0(q); if (racing) { racing = false; tabs.find((t) => t.id === 71).groupId = 9; await chrome.tabs.onUpdated.fire(71, { groupId: 9 }, { ...tabs.find((t) => t.id === 71) }); } return r; })(chrome.tabGroups.query);
let racing = true;
await fresh(71, 1, "https://a.example/");
check("a group chosen by hand while homing looked it up stands", !grouped.some(([t]) => t === 71));
chrome.tabGroups.query = ((q0) => async (q) => { const r = await q0(q); if (moving) { moving = false; tabs.find((t) => t.id === 72).windowId = 2; } return r; })(chrome.tabGroups.query);
let moving = true; // the user drags the tab to another window while homing looks
await fresh(72, 1, "https://f.example/"); // last in work (a.example is in reading by now)
check("a tab moved to another window while homing looked is not pulled back", !grouped.some(([t]) => t === 72));
chrome.tabGroups.query = ((q0) => async (q) => { const r = await q0(q); if (hopping) { hopping = false; tabs.find((t) => t.id === 73).url = "https://elsewhere.example/"; } return r; })(chrome.tabGroups.query);
let hopping = true; // the tab goes on to another page while homing looks
await fresh(73, 1, "https://f.example/");
check("a tab that went on to another page while homing looked is left loose", !grouped.some(([t]) => t === 73));
const born = tab(70, 1, "chrome://newtab/", 7); // a blank tab made inside work...
tabs.push(born);
await chrome.tabs.onCreated.fire({ ...born });
born.groupId = -1;
await chrome.tabs.onUpdated.fire(70, { groupId: -1 }, { ...born }); // ...taken out by hand...
born.url = "https://a.example/";
await chrome.tabs.onUpdated.fire(70, { url: born.url }, { ...born }); // ...then given a remembered page
await tick();
check("a tab born in a group and ungrouped by hand stays loose", !grouped.some(([t]) => t === 70));
groups.push({ id: 90, windowId: 1, title: "reading", color: "cyan" }); // window 1 gets its own, unrelated "reading"
await chrome.tabGroups.onCreated.fire(groups.at(-1));
const r = tab(91, 2, "https://r.example/", 9, "Romeo"); // a page in window 2's reading
tabs.push(r);
await chrome.tabs.onUpdated.fire(91, { title: "Romeo" }, { ...r });
await fresh(92, 1, "https://r.example/");
check("a namesake group in another window is not the page's group", !grouped.some(([t]) => t === 92));
groups.splice(groups.findIndex((g) => g.id === 90), 1);
await port.onMessage.fire({ id: 1, op: "open", windows: [] }); // a companion write...
await fresh(12, 1, "https://a.example/"); // ...during which a tab appears
check("a tab made while the companion writes is not homed", !grouped.some(([t]) => t === 12));

await close(11); // Gamma, reopened loose in window 1, closed again
check("a page closed loose keeps the group it last occupied", store.closed[0].title === "Gamma" && store.closed[0].group?.title === "reading");

for (const [id, url] of [[80, "https://q.example/?path=/"], [81, "https://q.example/?path="]]) {
  tabs.push(tab(id, 1, url, -1, `Q${id}`));
  await chrome.tabs.onUpdated.fire(id, { title: `Q${id}` }, { ...tabs.at(-1) });
  await close(id);
}
for (const [id, url] of [[82, "https://docs.example/#/documents/123"], [83, "https://docs.example/#/documents/456"]]) {
  tabs.push(tab(id, 1, url, -1, `D${id}`));
  await chrome.tabs.onUpdated.fire(id, { title: `D${id}` }, { ...tabs.at(-1) });
}
await close(82);
const routed = [];
await chrome.omnibox.onInputChanged.fire("D82", (x) => routed.push(...x));
check("a hash route is part of the page: a closed route shows while another route is open", routed.some((x) => x.description.includes("closed")));
tabs.splice(tabs.findIndex((t) => t.id === 83), 1);
check("a slash inside a query is part of the page", store.closed.filter((c) => c.url.startsWith("https://q.example/")).length === 2);


const shown = [];
await chrome.omnibox.onInputChanged.fire("example", (s) => shown.push(...s));
const kinds = shown.map((s) => (s.description.includes(" open ·") ? "open" : "closed"));
const firstClosed = kinds.includes("closed") ? kinds.indexOf("closed") : kinds.length; // eight open matches can fill the list
check("tw lists open tabs first, then closed ones not open",
  firstClosed > 0 && kinds.slice(firstClosed).every((k) => k === "closed") && !shown.slice(firstClosed).some((x) => x.content === "https://a.example/"));
shown.length = 0;
await chrome.omnibox.onInputChanged.fire("gam", (s) => shown.push(...s));
check("tw finds a closed tab, with its group and age", shown.length === 1 && shown[0].content === "https://c.example/" &&
  shown[0].description.includes("[reading] closed") && /closed \dm ago/.test(shown[0].description));
shown.length = 0;
await chrome.omnibox.onInputChanged.fire("<b>&", (s) => shown.push(...s));
check("suggestions escape markup", shown.every((s) => !s.description.includes("<b>")));

tabs.push(tab(50, 1, "https://d.example/", -1, "Newer copy")); // a newer copy of Delta's page, not matching "delta"
tabs.find((t) => t.id === 50).lastAccessed = 999;
const offeredNow = [];
await chrome.omnibox.onInputChanged.fire("delta", (s) => offeredNow.push(...s));
check("one suggestion per address", offeredNow.filter((x) => x.content === "https://d.example/").length === 1);
await chrome.omnibox.onInputEntered.fire(offeredNow[0].content); // pick the suggestion shown
await tick();
check("Enter on an open tab switches to it and its window", tabs.find((t) => t.id === 4).active === true && focusedWins.at(-1) === 2);
const offeredAgain = [];
await chrome.omnibox.onInputChanged.fire("delta", (s) => offeredAgain.push(...s));
tabs.find((t) => t.id === 4).url = "https://moved-on.example/"; // Delta's tab goes elsewhere before Enter
await chrome.omnibox.onInputEntered.fire(offeredAgain[0].content);
await tick();
check("a suggestion whose tab moved on switches to another copy of its page", tabs.find((t) => t.id === 50).active === true);
tabs.find((t) => t.id === 4).url = "https://d.example/";
tabs.push(tab(95, 1, "https://www.google.com/search?q=x&client=brave", -1, "x - Google Search")); // "brave" only in the query
tabs.push(tab(96, 1, "https://zulu.example/", -1, "Brave settings guide")); // in the title
tabs.push(tab(97, 1, "https://brave.example/", -1, "Some page")); // in the site
tabs.find((t) => t.id === 97).lastAccessed = 10_000; // the most recent: still after a title match
const ranked = [];
await chrome.omnibox.onInputChanged.fire("brave", (s) => ranked.push(...s));
check("title matches first, then site and path; the query string is not searched",
  ranked.map((x) => x.content).join() === "https://zulu.example/,https://brave.example/");
check("the group and state lead the description", ranked[0].description.startsWith("<dim>loose open ·</dim> Brave settings"));
const before2 = tabs.length;
await chrome.omnibox.onInputEntered.fire("https://d.ex"); // typed, not picked: a search first
await tick();
check("typed text that matches is a search, not an address: the most recent match", tabs.length === before2 && tabs.find((t) => t.id === 50).active === true);
await chrome.omnibox.onInputEntered.fire("gam");
await tick();
const reopened = tabs.at(-1);
check("Enter on a closed tab reopens it in the window of its group, inside it",
  reopened.url === "https://c.example/" && reopened.windowId === 2 && reopened.groupId === 9 && focusedWins.at(-1) === 2);
