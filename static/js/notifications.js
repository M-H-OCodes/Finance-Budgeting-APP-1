// Browser notifications for 75% (warning) and 100% (critical) alerts (SC6).
// The SERVER decides which alerts exist (AlertEngine in Python); this file
// only displays them. Each alert is shown once per device: shown ids are
// remembered in localStorage.

const STORE_KEY = "kifaro.notifiedAlertIds";

function loadShown() {
  try { return new Set(JSON.parse(localStorage.getItem(STORE_KEY) || "[]")); }
  catch { return new Set(); }           // storage can be blocked; fail safely
}

function saveShown(ids) {
  try { localStorage.setItem(STORE_KEY, JSON.stringify([...ids].slice(-200))); }
  catch { /* ignore */ }
}

async function showPending() {
  if (!("serviceWorker" in navigator)) return;
  let alerts;
  try {
    const response = await fetch("/api/alerts/pending", { credentials: "same-origin" });
    if (!response.ok) return;
    alerts = await response.json();
  } catch { return; }                  // offline: try again on the next page

  const shown = loadShown();
  const registration = await navigator.serviceWorker.ready;
  for (const alert of alerts) {
    if (shown.has(alert.id)) continue;
    await registration.showNotification(alert.title, {
      body: alert.body,
      tag: `kifaro-alert-${alert.id}`,
      icon: "/static/icons/icon-192.png",
      badge: "/static/icons/icon-192.png",
      requireInteraction: alert.level === "critical",   // 100%: stays until tapped
      vibrate: alert.level === "critical" ? [200, 100, 200, 100, 300] : [150],
      data: { url: "/alerts" },
    });
    shown.add(alert.id);
  }
  saveShown(shown);
}

function describe(statusEls, buttons) {
  let text;
  if (!("Notification" in window)) {
    text = /iPhone|iPad|iPod/i.test(navigator.userAgent)
      ? "On iPhone, first install Kifaro (Share → Add to Home Screen), then turn notifications on from inside the app."
      : "This browser doesn't support notifications.";
    buttons.forEach((b) => { b.disabled = true; });
  } else if (Notification.permission === "granted") {
    text = "Notifications are on.";
    buttons.forEach((b) => { b.hidden = true; });
  } else if (Notification.permission === "denied") {
    text = "Notifications are blocked. Allow them for this site in your browser or phone settings.";
    buttons.forEach((b) => { b.disabled = true; });
  } else {
    text = "";
  }
  statusEls.forEach((el) => { el.textContent = text; });
}

export function initNotifications() {
  const buttons = [...document.querySelectorAll("[data-notify-enable]")];
  const statusEls = [...document.querySelectorAll("[data-notify-status]")];
  describe(statusEls, buttons);

  buttons.forEach((button) => button.addEventListener("click", async () => {
    // Must run inside a tap: iPhone only allows asking after a user gesture.
    const result = await Notification.requestPermission();
    describe(statusEls, buttons);
    if (result === "granted") showPending();
  }));

  const loggedIn = document.body.classList.contains("app");
  if (loggedIn && "Notification" in window && Notification.permission === "granted") {
    showPending();
  }
}
