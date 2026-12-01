import { createMonitorFetchRunner } from "/dad/shared/monitor/monitors/fetch/monitor-fetch-runner.js";
import { PollScheduler } from "/dad/shared/monitor/monitors/sources/poll-scheduler.js";

const connection = document.getElementById("connection-state");
const title = document.getElementById("note-title");
const text = document.getElementById("note-text");
const unavailable = document.getElementById("note-unavailable");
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
  if (text.textContent !== nextText) text.textContent = nextText;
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

connect();
scheduler.start();
