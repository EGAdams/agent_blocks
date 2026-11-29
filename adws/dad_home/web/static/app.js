// Each tab is one object with open(host) returning a close function (Strategy); TABS is the only list of them.
// All text from the server goes in with textContent.
const $status = document.getElementById("status");
const say = (text, bad = false) => { $status.textContent = text; $status.className = bad ? "bad" : ""; };

function el(tag, props = {}, ...children) {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...children);
  return node;
}

async function get(url) {
  const response = await fetch(url, { cache: "no-store" });
  if (!response.ok) throw new Error(`HTTP ${response.status}`);
  return response.json();
}

async function post(url, body) {
  const response = await fetch(url, { method: "POST", headers: { "X-Dad-Home": "1" }, body });
  if (!response.ok) throw new Error(`HTTP ${response.status}`);
  const answer = await response.json();
  if (!answer.ok) throw new Error(answer.line);
  return answer;
}
const operation = (name, args) => post(`/dad/api/op/${name}`, JSON.stringify(args));

function every(ms, task) {
  let timer, stopped = false;
  const tick = async () => {
    try { await task(); } catch (error) { say(error.message, true); }
    if (!stopped) timer = setTimeout(tick, ms);
  };
  timer = setTimeout(tick, ms);
  return () => { stopped = true; clearTimeout(timer); };
}

// A queue state's colour: green is moving, yellow is waiting, red needs a person. The word stays beside it.
const STATE_TONES = { running: "go", queued: "wait", "unread reply": "wait", "waiting to be sent": "wait",
  failed: "bad", undelivered: "bad" };

// ---- A queued task's terminal: opens under its row, follows what the task does, closes on a second click -------
const terminals = new Map();        // key -> { node, screen, cursor, timer, following }

function openTerminal(task, failed) {
  const screen = el("div", { className: "screen", role: "log" });
  const it = { screen, cursor: "", following: true, timer: 0,
    node: el("div", { className: "terminal" }, el("div", { className: "terminal-head", textContent: task }), screen) };
  screen.onscroll = () => { it.following = screen.scrollTop + screen.clientHeight >= screen.scrollHeight - 8; };
  const write = (text, bad = false) => {
    screen.append(el("div", { className: bad ? "line bad" : "line", textContent: text }));
    if (it.following) screen.scrollTop = screen.scrollHeight;
  };
  const poll = async (trace) => {
    try {
      const answer = await get(`/dad/api/activity?task=${encodeURIComponent(task)}&after=${it.cursor}${trace ? "&trace=1" : ""}`);
      if (!answer.ok) throw new Error(answer.line);
      it.screen.querySelector(".waiting")?.remove();
      const about = answer.data.about;
      // Nothing has happened yet, or it failed: say what the task is before anything else.
      if (about && (failed || !answer.data.lines.length)) {
        write(`${about.kind || "task"} from ${about.from} to ${about.to}`);
        write(about.text || "(no description)");
      }
      for (const line of answer.data.lines)
        write(`${new Date(line.at).toLocaleTimeString()}  ${line.text}`, ["failed", "blocked"].includes(line.state));
      it.cursor = answer.data.cursor;
      if (about && failed) write(`Why it failed: ${about.error || "no failure reason was recorded."}`, true);
      if (!screen.childElementCount)
        screen.append(el("div", { className: "line waiting", textContent: "No actions recorded yet. Waiting…" }));
    } catch (error) {
      write(`cannot read the actions: ${error.message}`, true);
    }
    if (it.node.dataset.closed !== "yes") it.timer = setTimeout(() => poll(false), 1500);
  };
  poll(true);
  return it;
}

function closeTerminal(key) {
  const it = terminals.get(key);
  if (!it) return;
  it.node.dataset.closed = "yes";
  clearTimeout(it.timer);
  it.node.remove();
  terminals.delete(key);
}

// The terminal's own row, kept alive across the page's refreshes so nothing already shown is lost.
const terminalRow = (key, width) => {
  const row = el("tr", { className: "terminal-row" }, el("td", { colSpan: width }, terminals.get(key).node));
  row.dataset.key = key;
  return row;
};

const rowKey = (columns, cells) =>
  ["Queue", "Agent", "Task"].map((name) => cells[columns.indexOf(name)]).join("/");

function expandable(row, columns, cells) {
  const task = cells[columns.indexOf("Task")];
  const failed = STATE_TONES[cells[columns.indexOf("State")]] === "bad";
  const key = rowKey(columns, cells);
  const toggle = () => {
    if (terminals.has(key)) {
      closeTerminal(key);
      row.parentNode.querySelector(`tr[data-key="${CSS.escape(key)}"]`)?.remove();
    } else {
      terminals.set(key, openTerminal(task, failed));
      row.after(terminalRow(key, columns.length));
    }
    row.setAttribute("aria-expanded", String(terminals.has(key)));
  };
  row.classList.add("opens");
  row.tabIndex = 0;
  row.title = "Show what this task is doing";
  row.setAttribute("aria-expanded", String(terminals.has(key)));
  row.onclick = toggle;
  row.onkeydown = (event) => {
    if (event.key === "Enter" || event.key === " ") { event.preventDefault(); toggle(); }
  };
  return key;
}

// `listed` is every openable row on the page; `keepLost` marks the one table that holds terminals with no row.
function rowsOf(data, listed, keepLost) {
  const rows = data.rows.flatMap((cells) => {
    const row = tableRow(data.columns, cells);
    if (!data.expandable) return [row];
    const key = expandable(row, data.columns, cells);
    return terminals.has(key) ? [row, terminalRow(key, data.columns.length)] : [row];
  });
  // An open task that has left the queue keeps its terminal, so its last lines can still be read.
  if (data.expandable && keepLost)
    for (const key of terminals.keys())
      if (!listed.has(key)) {
        const head = el("tr", { className: "opens", textContent: "", tabIndex: 0 },
          el("td", { colSpan: data.columns.length, textContent: `${key} has left the queue. Click to close.` }));
        const last = terminalRow(key, data.columns.length);
        head.onclick = () => { closeTerminal(key); head.remove(); last.remove(); };
        rows.push(head, last);
      }
  return rows;
}

// Reattaching a node loses its scroll position: put the followed ones back at the bottom.
const followTerminals = () => {
  for (const it of terminals.values()) if (it.following) it.screen.scrollTop = it.screen.scrollHeight;
};

function tableRow(columns, cells) {
  const at = columns.indexOf("State");
  const row = el("tr", {}, ...cells.map((c, i) => el("td", {},
    i === at && STATE_TONES[c] ? el("span", { className: "state", textContent: c }) : c)));
  if (STATE_TONES[cells[at]]) row.dataset.tone = STATE_TONES[cells[at]];
  return row;
}

const table = (data, listed = new Set(), keepLost = false) => el("section", {}, el("h2", { textContent: data.title }),
  data.rows.length || (keepLost && [...terminals.keys()].some((key) => !listed.has(key)))
    ? el("div", { className: "table-wrap" }, el("table", {},
        el("tr", {}, ...data.columns.map((c) => el("th", { textContent: c }))),
        ...rowsOf(data, listed, keepLost)))
    : el("p", { textContent: data.empty }));

// A page of read-only data: traced when opened or refreshed, then refreshed quietly.
function dataPage(name, interval, draw) {
  return (host) => {
    const body = el("div");
    let alive = true;
    const load = async (traced) => {
      const answer = await get(`/dad/api/page/${name}${traced ? "?trace=1" : ""}`);
      if (!answer.ok) throw new Error(answer.line);
      if (alive) {
        body.replaceChildren(...draw(answer.data));
        followTerminals();
      }
      if (traced && alive) say(`Read by ADW ${answer.adw_id}`);
    };
    const refresh = el("button", { textContent: "Refresh",
      onclick: () => load(true).catch((e) => say(e.message, true)) });
    host.append(el("div", { className: "row" }, refresh), body);
    load(true).catch((e) => say(e.message, true));
    const stop = every(interval, () => load(false));
    return () => { alive = false; stop(); [...terminals.keys()].forEach(closeTerminal); };
  };
}

function tablesOf(list) {
  const openable = list.filter((t) => t.expandable);
  const listed = new Set(openable.flatMap((t) => t.rows.map((cells) => rowKey(t.columns, cells))));
  return list.map((t) => table(t, listed, t === openable[0]));
}

const tables = (data) => [el("p", { textContent: [data.notice, `Taken ${data.taken_at}`].filter(Boolean).join(" · ") }),
                          ...tablesOf(data.tables)];

const gauges = (data) => [el("p", { textContent: `Taken ${data.taken_at}` }),
  el("div", { className: "gauges" }, ...data.gauges.map((g) => el("div", { className: "gauge" },
    el("div", { textContent: g.name }), el("strong", { textContent: `${g.percent}%` }),
    el("meter", { min: 0, max: 100, high: 85, low: 60, optimum: 0, value: g.percent }),
    el("div", { textContent: g.detail })))),
  table(data.network)];

// ---- Notes ------------------------------------------------------------------------------------------------
function notesPage(host) {
  let notes = [], current = null, dirty = false, timer, recorder = null, stream = null, cycle, closed = false;
  let saving = Promise.resolve(), hearing = Promise.resolve();
  const list = el("ul");
  const title = el("input", { placeholder: "Title", ariaLabel: "Note title" });
  const text = el("textarea", { placeholder: "Type here, or press Start transcribing and talk.", ariaLabel: "Note" });
  const talk = el("button", { className: "big", textContent: "Start transcribing" });
  const fresh = el("button", { textContent: "New note" });
  const keep = el("button", { textContent: "Save now" });

  const draft = (note) => { try { localStorage.setItem(`note-${note.note_id}`, JSON.stringify(note)); } catch {} };
  const forget = (id) => { try { localStorage.removeItem(`note-${id}`); } catch {} };

  const store = (note) => {
    saving = saving.then(async () => {
      const answer = await operation("note", { note_id: note.note_id, title: note.title, text: note.text });
      forget(note.note_id);
      say(`Saved (ADW ${answer.adw_id})`);
    }).catch((error) => { dirty = true; say(`Not saved, kept in this browser: ${error.message}`, true); });
    return saving;
  };
  const flush = () => {
    clearTimeout(timer);
    if (!dirty || !current) return saving;
    dirty = false;
    return store({ ...current });
  };
  const changed = () => {
    if (!current) return;
    current.title = title.value || "Untitled";
    current.text = text.value;
    dirty = true;
    draft(current);
    drawList();
    clearTimeout(timer);
    timer = setTimeout(flush, 4000);
  };
  const show = (note) => {
    flush();
    current = note;
    title.value = note.title;
    text.value = note.text;
    drawList();
  };
  const drawList = () => list.replaceChildren(...notes.map((n) => el("li", {}, el("button", {
    textContent: n.title, ariaCurrent: String(n === current), onclick: () => show(n) }))));
  const create = async () => {
    const answer = await operation("note", { title: `Notes ${new Date().toLocaleString()}` });
    notes.unshift(answer.data.note);
    show(notes[0]);
  };

  // Words land in the note that was open when recording started, even if another is opened meanwhile.
  const addWords = (note, words) => {
    if (!words) return;
    note.text = note.text ? `${note.text.trimEnd()} ${words}` : words;
    draft(note);
    if (note === current) { text.value = note.text; text.scrollTop = text.scrollHeight; dirty = true; return flush(); }
    return store({ ...note });
  };
  const record = (note) => {
    const pieces = [];
    recorder = new MediaRecorder(stream);
    recorder.ondataavailable = (event) => pieces.push(event.data);
    recorder.onstop = () => {
      const audio = new Blob(pieces, { type: recorder?.mimeType });
      hearing = hearing.then(async () => {
        say("Writing down what you said…");
        const answer = await post("/dad/api/transcribe", audio);
        await addWords(note, answer.data.text);
      }).catch((error) => say(`Transcription failed: ${error.message}`, true));
      if (stream && recorder.keepGoing) record(note);
    };
    recorder.start();
    cycle = setTimeout(() => { recorder.keepGoing = true; recorder.stop(); }, 30000);
  };
  const stopTalking = () => {
    clearTimeout(cycle);
    if (recorder?.state === "recording") { recorder.keepGoing = false; recorder.stop(); }
    stream?.getTracks().forEach((track) => track.stop());
    stream = null;
    talk.textContent = "Start transcribing";
    talk.classList.remove("recording");
  };
  talk.onclick = async () => {
    if (stream) return stopTalking();
    talk.disabled = true;
    try {
      if (!navigator.mediaDevices) throw new Error("the microphone needs the https:// address");
      if (!current) await create();
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      if (closed) return stopTalking();
      record(current);
      talk.textContent = "Stop transcribing";
      talk.classList.add("recording");
      say("Listening. Words appear every 30 seconds, and when you press Stop.");
    } catch (error) {
      say(`Cannot start the microphone: ${error.message}`, true);
    } finally {
      talk.disabled = false;
    }
  };

  title.oninput = text.oninput = changed;
  fresh.onclick = () => create().catch((e) => say(e.message, true));
  keep.onclick = () => { dirty = Boolean(current); flush(); };
  host.append(el("div", { className: "row" }, talk, fresh, keep),
              el("div", { className: "notes" }, list, el("div", {}, title, text)));
  get("/dad/api/notes").then((stored) => {
    notes = stored.map((n) => {                       // a draft that never reached the computer wins
      try {
        const kept = JSON.parse(localStorage.getItem(`note-${n.note_id}`));
        return kept ? { ...n, title: kept.title, text: kept.text } : n;
      } catch { return n; }
    });
    if (notes.length) show(notes[0]); else drawList();
  }).catch((e) => say(e.message, true));
  return () => { closed = true; stopTalking(); flush(); };
}

// ---- Plan for today -----------------------------------------------------------------------------------------
const PLAN = [["in_progress", "In progress"], ["current", "Current"], ["completed", "Completed"]];

function planPage(host) {
  const input = el("input", { placeholder: "Add something to the plan", size: 40, ariaLabel: "New plan item" });
  const columns = el("div", { className: "columns" });
  const load = async () => {
    const items = await get("/dad/api/plan");
    columns.replaceChildren(...PLAN.map(([state, label]) => el("section", {}, el("h2", { textContent: label }),
      ...items.filter((i) => i.state === state).map((item) => {
        const choose = el("select", { ariaLabel: `State of ${item.title}` },
          ...PLAN.map(([value, name]) => el("option", { value, textContent: name })));
        choose.value = item.state;
        choose.onchange = () => change({ item_id: item.item_id, state: choose.value });
        return el("div", { className: "card" }, el("div", { textContent: item.title }), choose);
      }))));
  };
  const change = (args) => operation("plan", args).then((a) => { say(`${a.line} (ADW ${a.adw_id})`); return load(); })
    .catch((e) => say(e.message, true));
  const add = el("form", { className: "row", onsubmit: (event) => {
    event.preventDefault();
    if (input.value.trim()) change({ title: input.value.trim(), state: "current" }).then(() => { input.value = ""; });
  } }, input, el("button", { textContent: "Add" }));
  host.append(add, columns);
  load().catch((e) => say(e.message, true));
  return every(15000, async () => { if (!columns.contains(document.activeElement)) await load(); });
}

// ---- Terminal: the sequence diagram of the newest ADW, redrawn when another starts ---------------------------
function terminalPage(host) {
  let mounted = null, shown = "", pinned = "", cursor = null, alive = true, stop = () => {};
  const runs = el("div", { className: "row" });
  const stage = el("div", { id: "sequence" });
  const hello = (fail) => operation("hello", { fail }).then((a) => say(`${a.line} (ADW ${a.adw_id})`))
    .catch((e) => say(e.message, true));
  host.append(el("div", { className: "row" },
    el("button", { textContent: "Run hello world ADW", onclick: () => hello(false) }),
    el("button", { textContent: "Run one that fails", onclick: () => hello(true) }),
    el("button", { textContent: "Follow newest", onclick: () => { pinned = ""; poll(); } })), runs, stage);

  import("/vendor/adw-run-sequence/adw-run-sequence.js").then(({ mountRunSequence }) => {
    if (!alive) return;
    const show = (runId) => {
      if (runId === shown) return;
      mounted?.unmount();
      stage.replaceChildren();
      const box = el("div");
      stage.append(box);
      mounted = mountRunSequence(box, { url: `/api/adw-debugger/run?run_id=${encodeURIComponent(runId)}`, runId });
      shown = runId;
    };
    poll = async () => {
      const page = await get(`/api/adw-debugger/feed${cursor === null ? "" : `?after=${cursor}`}`);
      if (!alive) return;
      if (!page.ok) throw new Error(page.error);
      cursor = page.cursor;
      const newest = [...page.runs].sort((a, b) => b.started_at.localeCompare(a.started_at));
      if (newest.length) show(pinned || newest[0].run_id);
      runs.replaceChildren(...newest.slice(0, 6).map((run) => el("button", {
        textContent: `${run.adw_name} · ${run.status}`, ariaPressed: String(run.run_id === shown),
        onclick: () => { pinned = run.run_id; show(pinned); } })));
    };
    poll().catch((e) => say(e.message, true));
    stop = every(2000, poll);
  }).catch((e) => say(`The sequence diagram could not load: ${e.message}`, true));
  var poll = async () => {};
  return () => { alive = false; stop(); mounted?.unmount(); };
}

function debuggerPage(host) {
  host.append(el("iframe", { src: "/od/object-debugger.html", title: "Object Debugger" }));
  return () => {};
}

const TABS = [
  ["notes", "Notes", notesPage],
  ["plan", "Plan for Today", planPage],
  ["terminal", "Terminal", terminalPage],
  ["queue", "Worker Q", dataPage("queue", 10000, tables)],
  ["ssh", "SSH Connections", dataPage("ssh", 10000, tables)],
  ["monitor", "PC Monitor", dataPage("monitor", 3000, gauges)],
  ["debugger", "Object Debugger", debuggerPage],
];

let close = () => {};
function route() {
  const [id, label, open] = TABS.find((t) => `#${t[0]}` === location.hash) ?? TABS[0];
  close();
  say("");
  document.getElementById("tabs").replaceChildren(...TABS.map(([tab, name]) =>
    el("a", { href: `#${tab}`, textContent: name, ariaCurrent: tab === id ? "page" : "false" })));
  const host = el("div");
  document.getElementById("page").replaceChildren(host);
  document.title = `${label} · Dad's Computer`;
  close = open(host);
}
addEventListener("hashchange", route);
route();
