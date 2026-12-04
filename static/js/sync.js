// Offline sync (E5). On every page load while logged in, and whenever the
// connection comes back:
//   1. keep a copy of the category list for the offline form
//   2. send queued offline transactions to /api/sync
// The server validates every item again (Python is the source of truth)
// and ignores repeats, using each item's client_uuid.

import { metaSet, queueAll, queueDelete } from "./offline-db.js";

const csrf = document.querySelector('meta[name="csrf-token"]')?.content;
const user = document.querySelector('meta[name="kifaro-user"]')?.content;

function toast(text, kind = "info") {
  const box = document.querySelector(".toasts") ?? Object.assign(document.createElement("div"), { className: "toasts" });
  if (!box.isConnected) document.querySelector("#main")?.prepend(box);
  const el = Object.assign(document.createElement("div"), { className: `toast toast--${kind}` });
  el.setAttribute("role", "status");
  el.append(Object.assign(document.createElement("span"), { textContent: text }));
  box.append(el);
}

async function updatePendingBadge() {
  const badge = document.querySelector("[data-pending]");
  if (!badge) return;
  const mine = (await queueAll()).filter((i) => i.user === user);
  badge.hidden = mine.length === 0;
  badge.textContent = `${mine.length} waiting to sync`;
}

async function cacheCategories() {
  try {
    const response = await fetch("/api/categories", { credentials: "same-origin" });
    if (response.ok) await metaSet("categories", { user, list: await response.json() });
  } catch { /* offline: keep the old copy */ }
}

export async function flushQueue() {
  if (!user || !csrf || !navigator.onLine) return;
  // Only this user's items: another account on the same device can't receive them.
  const items = (await queueAll()).filter((i) => i.user === user);
  if (items.length === 0) return updatePendingBadge();
  let data;
  try {
    const response = await fetch("/api/sync", {
      method: "POST",
      credentials: "same-origin",
      headers: { "Content-Type": "application/json", "X-CSRFToken": csrf },
      body: JSON.stringify({ items }),
    });
    if (!response.ok) return;
    data = await response.json();
  } catch { return; }                       // still offline: try again later

  let saved = 0;
  const problems = [];
  for (const result of data.results) {
    await queueDelete(result.client_uuid);  // saved, duplicate, or rejected: done either way
    if (result.ok) saved += 1;
    else problems.push(result.errors.join(" "));
  }
  if (saved) toast(`Synced ${saved} transaction${saved === 1 ? "" : "s"} you added offline. Refresh to see ${saved === 1 ? "it" : "them"}.`, "success");
  if (problems.length) toast(`${problems.length} offline transaction(s) could not be saved: ${problems[0]}`, "warning");
  updatePendingBadge();
}

if (user) {
  cacheCategories();
  flushQueue();
  window.addEventListener("online", flushQueue);
}
