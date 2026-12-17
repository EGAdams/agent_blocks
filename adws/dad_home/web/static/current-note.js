import { createMonitorFetchRunner } from "/dad/shared/monitor/monitors/fetch/monitor-fetch-runner.js";
import { PollScheduler } from "/dad/shared/monitor/monitors/sources/poll-scheduler.js";

const connection = document.getElementById("connection-state");
const title = document.getElementById("note-title");
const text = document.getElementById("note-text");
const unavailable = document.getElementById("note-unavailable");
const summaries = [
  { heading: /^Hands-free graphics and picture viewer — / },
  { heading: /^Security audit — / },
  { heading: /^Remaining to-dos — / },
  { heading: /^- \[ \] Hands-free interactive terminal access:/, label: "Hands-free terminal" },
  { heading: /^- \[ \] Mandatory deployment gate /, label: "Terminal security" },
  { heading: /^Terminal administrator commands — / },
];

function commandBlock(command) {
  const container = document.createElement("div");
  const pre = document.createElement("pre");
  const code = document.createElement("code");
  code.textContent = command;
  pre.append(code);

  const button = document.createElement("button");
  button.type = "button";
  const icon = document.createElement("span");
  icon.setAttribute("aria-hidden", "true");
  icon.textContent = "⧉ ";
  button.append(icon, "Copy command");
  const status = document.createElement("span");
  status.setAttribute("role", "status");
  button.addEventListener("click", async () => {
    status.textContent = "";
    try {
      await navigator.clipboard.writeText(code.textContent);
      status.textContent = "Copied.";
    } catch {
      status.textContent = "Copy unavailable. Select the command to copy it manually.";
    }
  });
  container.className = "note-command";
  container.append(pre, button, status);
  return container;
}

function renderNote(note) {
  const openStates = new Map(Array.from(text.querySelectorAll("details"),
    detail => [detail.dataset.group, detail.open]));
  const groups = [{ label: "Project history", lines: [] }];
  let fenced = false;
  for (const line of note.split("\n")) {
    const group = !fenced && summaries.find(({ heading }) => heading.test(line));
    if (group) {
      groups.push({ label: group.label ?? line, lines: group.label ? [line] : [] });
    } else {
      groups.at(-1).lines.push(line);
    }
    if ((!fenced && line === "```text") || (fenced && line === "```")) fenced = !fenced;
  }

  const sections = groups.filter(({ lines }) => lines.some(line => line.trim())).map(group => {
    const detail = document.createElement("details");
    detail.dataset.group = group.label;
    detail.open = openStates.get(group.label) ?? false;
    const summary = document.createElement("summary");
    summary.textContent = group.label;
    const body = document.createElement("div");
    body.className = "note-section";
    const parts = group.lines.join("\n").split(/^```text\n([^\n]+)\n```$/m);
    parts.forEach((part, index) => body.append(index % 2 ? commandBlock(part) : part));
    detail.append(summary, body);
    return detail;
  });
  text.replaceChildren(...sections);
}

let renderedText;
const runner = createMonitorFetchRunner({
  async getJSON(url, { timeout }) {
    const response = await fetch(url, {
      mode: "same-origin",
      signal: AbortSignal.timeout(timeout),
    });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    return response.json();
  },
}, { baseMs: 1000, maxMs: 5000, notFoundMs: 5000 });

function render({ data, revision }) {
  const { scrollX, scrollY } = window;
  const nextTitle = data?.title ?? "";
  const nextText = data?.text ?? "";
  if (title.textContent !== nextTitle) title.textContent = nextTitle;
  if (renderedText !== nextText) {
    renderNote(nextText);
    renderedText = nextText;
  }
  if (text.dataset.revision !== revision) text.dataset.revision = revision;
  const missing = data === null;
  if (title.hidden !== missing) title.hidden = missing;
  if (text.hidden !== missing) text.hidden = missing;
  if (unavailable.hidden === missing) unavailable.hidden = !missing;
  if (window.scrollX !== scrollX || window.scrollY !== scrollY) window.scrollTo(scrollX, scrollY);
}

let streamReady = false;

function showConnection(live) {
  const state = live ? "Live" : "Disconnected. Reconnecting…";
  if (connection.textContent !== state) connection.textContent = state;
}

const source = {
  async refresh() {
    try {
      const snapshot = await runner.run("/dad/api/current-note");
      if (snapshot.stale) return showConnection(false);
      render(snapshot);
      if (streamReady) showConnection(true);
    } catch {
      showConnection(false);
    }
  },
};

const scheduler = new PollScheduler([source], { intervalMs: 5000 });

function connect() {
  const stream = new EventSource("/dad/api/components");
  function refresh() {
    streamReady = true;
    void scheduler.tick();
  }
  stream.addEventListener("snapshot", refresh);
  stream.addEventListener("update", refresh);
  stream.addEventListener("error", () => {
    streamReady = false;
    showConnection(false);
    if (stream.readyState === EventSource.CLOSED) window.setTimeout(connect, 1500);
  });
}

render({ data: title.hidden ? null : { title: title.textContent, text: text.textContent },
  revision: text.dataset.revision });
connect();
scheduler.start();
