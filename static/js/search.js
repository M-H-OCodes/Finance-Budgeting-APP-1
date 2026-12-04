// Instant search (SC9): as the user types, fetch only the results list
// (?partial=1) and swap it in. The filtering and the merge sort run in
// Python (SearchService); without JavaScript the form still works normally.

const form = document.querySelector("[data-search-form]");
const results = document.querySelector("[data-search-results]");

if (form && results) {
  let timer = null;
  let latest = 0;

  async function refresh() {
    const params = new URLSearchParams(new FormData(form));
    history.replaceState(null, "", `${form.action}?${params}`);   // shareable URL
    params.set("partial", "1");
    const id = ++latest;
    results.setAttribute("aria-busy", "true");
    try {
      const response = await fetch(`${form.action}?${params}`, { credentials: "same-origin" });
      if (id !== latest) return;          // an older request finished late: ignore it
      if (response.ok) results.innerHTML = await response.text();
    } catch { /* offline: keep the old results */ }
    finally { if (id === latest) results.removeAttribute("aria-busy"); }
  }

  const later = () => { clearTimeout(timer); timer = setTimeout(refresh, 250); };
  form.addEventListener("input", later);
  form.addEventListener("change", later);
  form.addEventListener("submit", (e) => { e.preventDefault(); refresh(); });
}
