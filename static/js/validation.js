// Live form validation. Each rule MIRRORS a Python rule in models/
// (the server is the source of truth and re-validates on submit).
// Inputs opt in with data-rule="..."; forms with data-validate.

import { MAX_PAISA, parsePaisa } from "./money.js";

const USERNAME = /^[A-Za-z0-9_.]{3,30}$/;

function todayIso(offsetDays = 0) {
  const d = new Date();
  d.setDate(d.getDate() + offsetDays);
  // Local date as YYYY-MM-DD (toISOString would convert to UTC).
  return [d.getFullYear(), String(d.getMonth() + 1).padStart(2, "0"),
          String(d.getDate()).padStart(2, "0")].join("-");
}

// Each rule returns an error message, or null when the value is fine.
const RULES = {
  amount(value) {                       // models/transaction.py + money.py
    const r = parsePaisa(value);
    if (!r.ok) return r.error;
    if (r.paisa <= 0) return "Amount must be more than zero.";
    if (r.paisa > MAX_PAISA) return "Amount cannot be more than Rs 10,000,000.";
    return null;
  },
  "amount-optional"(value) {            // blank allowed (e.g. "no limit")
    if (value.trim() === "") return null;
    const r = parsePaisa(value);
    if (!r.ok) return r.error;
    return r.paisa > MAX_PAISA ? "Amount cannot be more than Rs 10,000,000." : null;
  },
  description(value) {                  // Transaction.validate
    const n = value.trim().length;
    return n >= 1 && n <= 100 ? null : "Description must be 1–100 characters.";
  },
  date(value) {                         // Transaction.validate
    if (!/^\d{4}-\d{2}-\d{2}$/.test(value)) return "Choose a date.";
    if (value > todayIso(1)) return "Date cannot be more than 1 day in the future.";
    if (value < "2000-01-01") return "Date must be in the year 2000 or later.";
    return null;
  },
  name(value) {                         // Category.validate
    const v = value.trim();
    if (v.length < 1 || v.length > 30) return "Name must be 1–30 characters.";
    return v.includes("›") ? "Name cannot contain the › symbol." : null;
  },
  username(value) {                     // User.validate
    return USERNAME.test(value.trim()) ? null : "3–30 characters: letters, numbers, _ or . only.";
  },
  password(value) {                     // User.password_problem
    if (value.length < 8) return "Use at least 8 characters.";
    if (!/[A-Za-z]/.test(value) || !/\d/.test(value)) return "Use at least one letter and one number.";
    return null;
  },
  confirm(value, input) {
    const other = document.getElementById(input.dataset.match);
    return other && other.value === value ? null : "Passwords don't match.";
  },
};

function errorElementFor(input) {
  return input.closest(".field, .limit-row")?.querySelector(".field__error");
}

/** Check one input, show or clear its message. Returns true if valid. */
export function validateField(input) {
  const rule = RULES[input.dataset.rule];
  if (!rule || input.disabled) return true;
  const message = rule(input.value, input);
  const errorEl = errorElementFor(input);
  if (errorEl) errorEl.textContent = message ?? "";
  input.toggleAttribute("aria-invalid", Boolean(message));
  input.closest(".field")?.classList.toggle("field--error", Boolean(message));
  return !message;
}

/** Validate on blur (and while typing once a field has been touched), and
 *  block submitting while anything is invalid. */
export function enhanceForm(form) {
  const inputs = () => [...form.querySelectorAll("[data-rule]")];
  for (const input of inputs()) {
    input.addEventListener("blur", () => { input.dataset.touched = "1"; validateField(input); });
    input.addEventListener("input", () => { if (input.dataset.touched) validateField(input); });
  }
  form.addEventListener("submit", (event) => {
    const invalid = inputs().filter((input) => !validateField(input));
    if (invalid.length) {
      event.preventDefault();
      invalid[0].focus();
    }
  });
}
