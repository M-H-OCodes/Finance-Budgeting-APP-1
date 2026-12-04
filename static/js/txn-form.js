// Transaction form: expense/income switch + live "what will this do to my
// budget?" preview. The numbers come from /api/budget-impact, which runs the
// Python AlertEngine (the source of truth); this file only displays them.

import { formatRs, parsePaisa } from "./money.js";
import { queueAdd } from "./offline-db.js";

const form = document.querySelector("[data-txn-form]");

if (form) {
  const panels = [...form.querySelectorAll("[data-kind-panel]")];
  const impactBox = form.querySelector("[data-impact]");
  const submit = form.querySelector("[data-submit]");
  const originalLabel = submit.textContent.trim();
  const kind = () => form.querySelector('input[name="kind"]:checked')?.value
    ?? form.querySelector('input[name="kind"][type="hidden"]')?.value ?? "expense";

  // Show only the category list that matches Expense/Income. The hidden
  // <select> is disabled so the browser does not send it.
  function syncKind() {
    for (const panel of panels) {
      const active = panel.dataset.kindPanel === kind();
      panel.hidden = !active;
      panel.querySelector("select").disabled = !active;
    }
    schedulePreview();
  }

  function setConfirm(on) {
    let input = form.querySelector('input[name="confirm_over"][data-js]');
    if (on && !input) {
      input = Object.assign(document.createElement("input"),
        { type: "hidden", name: "confirm_over", value: "1" });
      input.dataset.js = "1";
      form.append(input);
    } else if (!on && input) {
      input.remove();
    }
  }

  function render(data) {
    if (!data || !data.ok || !data.has_limit) {
      impactBox.hidden = true;
      setConfirm(false);
      submit.textContent = originalLabel;
      return;
    }
    const pct = data.percent_after === null ? "over 100%" : `${Math.round(data.percent_after)}%`;
    let level = "ok", text;
    if (data.goes_over) {
      level = "critical";
      text = data.remaining_after < 0
        ? `This takes the category over budget: ${formatRs(-data.remaining_after)} over your limit.`
        : `This uses up the whole budget for this category (${pct}).`;
    } else if (data.percent_after >= 75) {
      level = "warning";
      text = `Careful: after this you'll have used ${pct} of this budget. ${data.remaining_after_text} left.`;
    } else {
      text = `After this: ${pct} of this budget used, ${data.remaining_after_text} left.`;
    }
    const icon = level === "ok" ? "✓" : level === "warning" ? "⚠" : "⛔";
    impactBox.className = `impact impact--${level}`;
    impactBox.innerHTML = "";
    const iconEl = Object.assign(document.createElement("span"), { textContent: icon, className: "icon" });
    iconEl.setAttribute("aria-hidden", "true");
    impactBox.append(iconEl, Object.assign(document.createElement("span"), { textContent: text }));
    impactBox.hidden = false;

    // Going over budget: the button says so, and pressing it confirms.
    setConfirm(data.goes_over);
    submit.textContent = data.goes_over ? "Add anyway (over budget)" : originalLabel;
    submit.classList.toggle("btn--danger", data.goes_over);
    submit.classList.toggle("btn--primary", !data.goes_over);
  }

  let timer = null;
  let requestId = 0;
  function schedulePreview() {
    clearTimeout(timer);
    timer = setTimeout(preview, 300);   // wait until typing pauses
  }

  async function preview() {
    const select = form.querySelector(`[data-kind-panel="${kind()}"] select`);
    const amount = parsePaisa(form.querySelector('[name="amount"]').value);
    const date = form.querySelector('[name="txn_date"]').value;
    if (kind() !== "expense" || !select?.value || !amount.ok || amount.paisa <= 0 || !date) {
      render(null);
      return;
    }
    const params = new URLSearchParams({ category_id: select.value, amount: form.amount.value, date });
    if (form.dataset.txnId) params.set("txn_id", form.dataset.txnId);
    const myId = ++requestId;
    try {
      const response = await fetch(`${form.dataset.impactUrl}?${params}`, { credentials: "same-origin" });
      if (myId !== requestId) return;   // a newer request has started; ignore this one
      render(response.ok ? await response.json() : null);
    } catch {
      render(null);                     // offline: the server will still check on save
    }
  }

  // E5: offline while adding a NEW transaction -> keep it on the device.
  form.addEventListener("submit", async (event) => {
    if (navigator.onLine || form.dataset.txnId || event.defaultPrevented) return;
    event.preventDefault();
    const user = document.querySelector('meta[name="kifaro-user"]')?.content;
    const select = form.querySelector(`[data-kind-panel="${kind()}"] select`);
    await queueAdd({ client_uuid: crypto.randomUUID(), user, kind: kind(),
      category_id: Number(select.value), amount: form.amount.value,
      txn_date: form.txn_date.value, description: form.description.value.trim() });
    impactBox.className = "impact impact--ok";
    impactBox.textContent = "✓ Saved on this device. It will sync when you're back online.";
    impactBox.hidden = false;
    form.amount.value = "";
    form.description.value = "";
  });

  form.addEventListener("change", (e) => { if (e.target.name === "kind") syncKind(); else schedulePreview(); });
  form.addEventListener("input", schedulePreview);
  syncKind();
}
