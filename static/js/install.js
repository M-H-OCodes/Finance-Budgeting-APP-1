// "Install app" button.
// Chrome, Edge and Samsung Internet fire `beforeinstallprompt`: we keep the
// event and show our own button, which opens the browser's install dialog.
// Safari (iPhone, iPad, Mac) and Firefox never fire it, so there the same
// button opens step-by-step instructions instead.

let deferredPrompt = null;

const isStandalone = () =>
  window.matchMedia("(display-mode: standalone)").matches || navigator.standalone === true;

function platform() {
  const ua = navigator.userAgent;
  // iPadOS reports itself as a Mac, but Macs have no touch screen.
  if (/iPhone|iPad|iPod/i.test(ua) || (/Macintosh/.test(ua) && navigator.maxTouchPoints > 1)) return "ios";
  if (/Android/i.test(ua)) return "android";
  if (/Firefox/i.test(ua)) return "firefox";
  if (/Macintosh/.test(ua)) return "mac";
  return "desktop";
}

export function initInstall() {
  const buttons = [...document.querySelectorAll("[data-install]")];
  const card = document.querySelector("[data-install-card]");
  const show = (visible) => {
    buttons.forEach((b) => { b.hidden = !visible; });
    if (card) card.hidden = !visible || !deferredPrompt;
  };

  // On the help page, open the section for this device.
  document.querySelector(`[data-platform="${platform()}"]`)?.setAttribute("open", "");

  if (isStandalone()) {                 // already running as the installed app
    show(false);
    const note = document.querySelector("[data-installed-note]");
    if (note) note.hidden = false;
    return;
  }

  window.addEventListener("beforeinstallprompt", (event) => {
    event.preventDefault();             // stop the browser's own mini-bar
    deferredPrompt = event;
    show(true);
  });

  // No install event in this browser: the button links to the instructions.
  if (!("onbeforeinstallprompt" in window)) show(true);

  buttons.forEach((button) => button.addEventListener("click", async () => {
    if (deferredPrompt) {
      deferredPrompt.prompt();
      const { outcome } = await deferredPrompt.userChoice;
      deferredPrompt = null;
      if (outcome === "accepted") show(false);
    } else {
      window.location.href = `/install#${platform()}`;
    }
  }));

  window.addEventListener("appinstalled", () => show(false));
}
