// Kifaro service worker.
// Strategy:
//   * App shell (CSS, JS, icons, offline page): cached at install, then
//     "stale-while-revalidate": answer from the cache instantly and quietly
//     fetch a fresh copy for next time.
//   * Pages (HTML): ALWAYS from the network, never cached, because they
//     contain personal financial data. If the network fails, show /offline.
// Bump VERSION whenever the shell files change, so old caches are removed.

const VERSION = "kifaro-v4";
const SHELL = [
  "/offline",
  "/static/css/tokens.css",
  "/static/css/layout.css",
  "/static/css/components.css",
  "/static/js/app.js",
  "/static/js/install.js",
  "/static/js/notifications.js",
  "/static/js/validation.js",
  "/static/js/money.js",
  "/static/js/offline-db.js",
  "/static/js/offline-page.js",
  "/static/js/sync.js",
  "/static/icons/favicon.svg",
  "/static/icons/icon-192.png",
  "/static/icons/icon-512.png",
];

self.addEventListener("install", (event) => {
  event.waitUntil(caches.open(VERSION).then((cache) => cache.addAll(SHELL)));
  self.skipWaiting();                   // activate the new version straight away
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== VERSION).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (event) => {
  const request = event.request;
  if (request.method !== "GET") return;               // never touch form posts
  const url = new URL(request.url);
  if (url.origin !== self.location.origin) return;    // leave other sites alone

  // Page navigations: network first, offline page if that fails.
  if (request.mode === "navigate") {
    event.respondWith(fetch(request).catch(() => caches.match("/offline")));
    return;
  }

  // Static files: stale-while-revalidate. ignoreSearch makes
  // "/static/css/x.css?v=1" match the cached "/static/css/x.css".
  if (url.pathname.startsWith("/static/")) {
    event.respondWith(
      caches.open(VERSION).then(async (cache) => {
        const cached = await cache.match(request, { ignoreSearch: true });
        const network = fetch(request).then((response) => {
          if (response.ok) cache.put(request, response.clone());
          return response;
        }).catch(() => cached);
        return cached || network;
      })
    );
  }
  // Everything else (e.g. /api/...) goes straight to the network.
});

// Tapping a notification opens (or focuses) Kifaro on the alerts page.
self.addEventListener("notificationclick", (event) => {
  event.notification.close();
  const target = event.notification.data?.url || "/";
  event.waitUntil(
    self.clients.matchAll({ type: "window", includeUncontrolled: true }).then((windows) => {
      for (const win of windows) {
        if ("focus" in win) { win.navigate(target); return win.focus(); }
      }
      return self.clients.openWindow(target);
    })
  );
});
