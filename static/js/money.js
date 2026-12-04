// MIRROR of models/money.py, for instant feedback while typing.
// Python is the SOURCE OF TRUTH: the server re-checks every value.
// Like the Python version, this works in whole paisa (integers), never floats.

export const MAX_PAISA = 1_000_000_000; // Rs 10,000,000
const AMOUNT = /^\d+(\.\d{1,2})?$/;

/**
 * Parse "Rs 12,500.50" -> { ok: true, paisa: 1250050 }
 * or { ok: false, error: "friendly message" }.
 */
export function parsePaisa(text) {
  let cleaned = String(text ?? "").trim().toLowerCase();
  for (const prefix of ["pkr", "rs.", "rs"]) {
    if (cleaned.startsWith(prefix)) { cleaned = cleaned.slice(prefix.length); break; }
  }
  cleaned = cleaned.replaceAll(",", "").replaceAll(" ", "");
  if (cleaned === "") return { ok: false, error: "Enter an amount." };
  if (!AMOUNT.test(cleaned)) {
    if (cleaned.startsWith("-")) return { ok: false, error: "Amount must be more than zero." };
    if (/^\d+\.\d{3,}$/.test(cleaned)) return { ok: false, error: "Use at most 2 decimal places." };
    return { ok: false, error: "Enter a number, like 1250 or 1,250.50." };
  }
  // Split instead of multiplying a float, so "0.29" is exactly 29 paisa.
  const [rupees, fraction = ""] = cleaned.split(".");
  return { ok: true, paisa: Number(rupees) * 100 + Number(fraction.padEnd(2, "0")) };
}

/** 1250000 -> "Rs 12,500"; 1250050 -> "Rs 12,500.50"; negatives get "−". */
export function formatRs(paisa) {
  const sign = paisa < 0 ? "−" : "";
  const abs = Math.abs(paisa);
  const rupees = Math.floor(abs / 100);
  const rest = abs % 100;
  let text = rupees.toLocaleString("en-US");
  if (rest) text += "." + String(rest).padStart(2, "0");
  return `${sign}Rs ${text}`;
}
