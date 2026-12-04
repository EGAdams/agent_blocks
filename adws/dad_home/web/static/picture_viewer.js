import { PollScheduler } from "/dad/shared/monitor/monitors/sources/poll-scheduler.js";
import { createMonitorFetchRunner } from "/dad/shared/monitor/monitors/fetch/monitor-fetch-runner.js";

const byId = id => document.getElementById(id);
const selector = byId("folder");
const stage = byId("stage");
const photo = byId("photo");
const previous = byId("previous");
const next = byId("next");
const position = byId("position");
const filename = byId("filename");
const status = byId("status");
const runner = createMonitorFetchRunner({
  async getJSON(url, { timeout }) {
    const response = await fetch(url, { mode: "same-origin", signal: AbortSignal.timeout(timeout) });
    if (!response.ok) throw new Error("Equipment folders unavailable");
    return response.json();
  },
}, { baseMs: 1000, maxMs: 5000, notFoundMs: 5000 });

let folders = [];
const initialLink = new URL(location.href);
let folderPath = initialLink.searchParams.get("folder");
let voiceRevision;
let firstListing = true;
let images = [];
let index = 0;
let listingError = "";
let photoError = "";

function setText(element, text) {
  if (element.textContent !== text) element.textContent = text;
}

function showStatus() {
  setText(status, listingError || photoError || (images.length ? "" :
    folders.some(folder => folder.path === folderPath) ? "This folder has no pictures." :
    folderPath !== null ? "That equipment folder was not found. Choose a folder above." :
    "No equipment folders found."));
}

function render() {
  const picture = images[index];
  const url = picture?.url ?? null;
  if (photo.getAttribute("src") !== url) {
    photoError = "";
    photo.hidden = true;
    if (picture) photo.src = url;
    else photo.removeAttribute("src");
  }
  if (photo.alt !== (picture?.name ?? "")) photo.alt = picture?.name ?? "";
  setText(position, picture ? `${index + 1} of ${images.length}` : "0 of 0");
  setText(filename, picture?.source ? `${picture.source} · ${picture.name}` : picture?.name ?? "");
  previous.disabled = next.disabled = images.length < 2;
  showStatus();
}

function pictureKey(picture) {
  return picture?.url.split("?")[0];
}

function selectFolder(path, preserveImage = false, requestedIndex = 0) {
  const currentPicture = preserveImage ? pictureKey(images[index]) : undefined;
  folderPath = path;
  const folder = folders.find(item => item.path === path);
  selector.value = folder ? path : "";
  images = folder?.images ?? [];
  const preserved = images.findIndex(image => pictureKey(image) === currentPicture);
  index = preserved >= 0 ? preserved : Math.max(0, Math.min(requestedIndex, images.length - 1));
  render();
}

function updateOptions(updated) {
  if (JSON.stringify(folders.map(({ path, label }) => [path, label])) ===
      JSON.stringify(updated.map(({ path, label }) => [path, label]))) return;
  const placeholder = new Option("Choose equipment", "");
  placeholder.disabled = true;
  selector.replaceChildren(placeholder, ...updated.map(folder => new Option(folder.label, folder.path)));
}

const source = {
  async refresh() {
    try {
      const result = await runner.run("/dad/api/picture-viewer");
      if (result.stale) throw new Error("Stale listing");
      const updated = result.folders;
      updateOptions(updated);
      folders = updated;
      selector.disabled = !folders.length;
      listingError = "";
      const selection = result.selection;
      const changed = selection && selection.revision !== voiceRevision;
      voiceRevision = selection?.revision;
      if (changed && (!firstListing || folderPath === null)) {
        selectFolder(selection.folder, false, selection.index);
      } else {
        const linkedImage = Number(initialLink.searchParams.get("image"));
        const linkedIndex = firstListing && Number.isSafeInteger(linkedImage) ? linkedImage - 1 : 0;
        selectFolder(folderPath ?? folders[0]?.path ?? null, true, linkedIndex);
      }
      firstListing = false;
    } catch {
      listingError = "Could not refresh equipment folders. Try Refresh.";
      showStatus();
    }
  },
};
const scheduler = new PollScheduler([source], { intervalMs: 5000, isActive: () => !document.hidden });

selector.addEventListener("change", () => {
  selectFolder(selector.value);
  const url = new URL(location.href);
  url.searchParams.set("folder", folderPath);
  url.searchParams.delete("image");
  history.pushState(null, "", url);
});
window.addEventListener("popstate", () => {
  const link = new URL(location.href);
  const linkedImage = Number(link.searchParams.get("image"));
  selectFolder(link.searchParams.get("folder") ?? folders[0]?.path ?? null, false,
    Number.isSafeInteger(linkedImage) ? linkedImage - 1 : 0);
});
photo.addEventListener("load", () => {
  photo.hidden = false;
  photoError = "";
  showStatus();
});
photo.addEventListener("error", () => {
  photo.hidden = true;
  photoError = "This picture could not be opened.";
  showStatus();
});
byId("refresh").addEventListener("click", () => scheduler.tick());
document.addEventListener("visibilitychange", () => scheduler.tick());

function step(direction) {
  if (images.length < 2) return;
  index = (index + direction + images.length) % images.length;
  render();
}

previous.addEventListener("click", () => step(-1));
next.addEventListener("click", () => step(1));
document.addEventListener("keydown", event => {
  if (event.altKey || event.ctrlKey || event.metaKey || event.shiftKey ||
      event.target.closest?.("select, input, textarea, [contenteditable]")) return;
  if (event.key !== "ArrowLeft" && event.key !== "ArrowRight") return;
  event.preventDefault();
  step(event.key === "ArrowLeft" ? -1 : 1);
});

let touch;
stage.addEventListener("touchstart", event => {
  touch = event.touches.length === 1 && !event.target.closest("button") ? event.touches[0] : null;
}, { passive: true });
stage.addEventListener("touchcancel", () => { touch = null; });
stage.addEventListener("touchend", event => {
  if (!touch) return;
  const end = [...event.changedTouches].find(point => point.identifier === touch.identifier);
  if (end) {
    const dx = end.clientX - touch.clientX;
    const dy = end.clientY - touch.clientY;
    if (Math.abs(dx) >= 45 && Math.abs(dx) > Math.abs(dy)) step(dx < 0 ? 1 : -1);
  }
  touch = null;
}, { passive: true });

scheduler.start();
