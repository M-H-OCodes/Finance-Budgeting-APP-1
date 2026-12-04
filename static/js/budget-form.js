// Budget editor: live "how much have I allocated?" line.
// MIRRORS Budget.limits_total() / limits_exceed_total() in models/budget.py.
// Python is the source of truth: the server shows the same warning on save.

import { formatRs, parsePaisa } from "./money.js";

const form = document.querySelector("[data-budget-form]");

if (form) {
  const output = form.querySelector("[data-allocation]");
  const totalInput = form.querySelector('[name="total_limit"]');

  function update() {
    const total = parsePaisa(totalInput.value);
    let allocated = 0;
    for (const input of form.querySelectorAll("[data-limit]")) {
      const r = parsePaisa(input.value);
      if (r.ok) allocated += r.paisa;   // blank = no limit = adds nothing
    }
    if (!total.ok) { output.textContent = ""; return; }
    const left = total.paisa - allocated;
    output.classList.toggle("allocation--over", left < 0);
    output.textContent = left < 0
      ? `⚠ Category limits add up to ${formatRs(allocated)}: ${formatRs(-left)} more than your total.`
      : `${formatRs(allocated)} of ${formatRs(total.paisa)} given to categories · ${formatRs(left)} unallocated.`;
  }

  form.addEventListener("input", update);
  update();
}
