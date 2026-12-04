// Entry point loaded on every page.
import { initInstall } from "./install.js";
import { initNotifications } from "./notifications.js";
import "./sync.js";
import { enhanceForm } from "./validation.js";

// 1. Service worker: makes the app installable and shows the offline page.
if ("serviceWorker" in navigator) {
  window.addEventListener("load", () => {
    navigator.serviceWorker.register("/sw.js", { scope: "/" }).catch((err) => {
      console.warn("Service worker registration failed:", err);
    });
  });
}

// 2. Live validation on every form that asks for it.
document.querySelectorAll("form[data-validate]").forEach(enhanceForm);

// 3. Toast messages: closable, and calm ones fade out by themselves.
document.querySelectorAll("[data-toast]").forEach((toast) => {
  const close = () => {
    toast.classList.add("is-leaving");
    setTimeout(() => toast.remove(), 200);
  };
  toast.querySelector("[data-toast-close]")?.addEventListener("click", close);
  const urgent = toast.classList.contains("toast--danger") || toast.classList.contains("toast--warning");
  if (!urgent) setTimeout(close, 6000);  // warnings stay until dismissed
});

// 4. Offline indicator.
const offlineBanner = document.querySelector("[data-offline-banner]");
const updateOnline = () => { if (offlineBanner) offlineBanner.hidden = navigator.onLine; };
window.addEventListener("online", updateOnline);
window.addEventListener("offline", updateOnline);
updateOnline();

// 5. Undo toast (E3): counts down 10 seconds, then disappears.
const undo = document.querySelector("[data-undo-toast]");
if (undo) {
  const timer = undo.querySelector("[data-undo-timer]");
  let left = 10;
  const tick = setInterval(() => {
    left -= 1;
    timer.textContent = left;
    if (left <= 0) { clearInterval(tick); undo.classList.add("is-leaving"); setTimeout(() => undo.remove(), 200); }
  }, 1000);
}

// 6. Install button and notifications.
initInstall();
initNotifications();
