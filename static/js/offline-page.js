// The offline page's "Add transaction" form (E5). Saves to IndexedDB; the
// item is sent to the server automatically the next time Kifaro is online.

import { metaGet, queueAdd, queueAll } from "./offline-db.js";
import { parsePaisa, formatRs } from "./money.js";
import { enhanceForm, validateField } from "./validation.js";

const form = document.querySelector("[data-offline-form]");
const list = document.querySelector("[data-offline-list]");
const note = document.querySelector("[data-offline-note]");

async function showQueue(user) {
  const items = (await queueAll()).filter((i) => i.user === user);
  list.innerHTML = "";
  for (const item of items) {
    const li = document.createElement("li");
    const r = parsePaisa(item.amount);
    li.textContent = `${item.txn_date.split("-").reverse().join("/")} · ${item.description} · ${r.ok ? formatRs(r.paisa) : item.amount}`;
    list.append(li);
  }
  list.closest("section").hidden = items.length === 0;
}

async function init() {
  if (!form) return;
  const cached = await metaGet("categories").catch(() => null);
  if (!cached?.list?.length) {
    note.textContent = "Open Kifaro once while online and logged in, then you can add transactions here when offline.";
    form.hidden = true;
    return;
  }
  const select = form.querySelector("select");
  const fill = (kind) => {
    select.innerHTML = '<option value="">Choose…</option>';
    for (const c of cached.list.filter((c) => c.kind === kind)) {
      select.append(new Option(`${c.icon} ${c.name}`, c.id));
    }
  };
  form.addEventListener("change", (e) => { if (e.target.name === "kind") fill(e.target.value); });
  fill("expense");
  form.querySelector('[name="txn_date"]').valueAsDate = new Date();
  enhanceForm(form);

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const valid = [...form.querySelectorAll("[data-rule]")].every(validateField);
    if (!valid || !select.value) { select.focus(); return; }
    await queueAdd({
      client_uuid: crypto.randomUUID(),     // lets the server spot repeats
      user: cached.user,
      kind: form.kind.value,
      category_id: Number(select.value),
      amount: form.amount.value,
      txn_date: form.txn_date.value,
      description: form.description.value.trim(),
    });
    form.amount.value = "";
    form.description.value = "";
    note.textContent = "Saved on this device. It will sync automatically when you're back online.";
    showQueue(cached.user);
  });
  showQueue(cached.user);
}

init();
