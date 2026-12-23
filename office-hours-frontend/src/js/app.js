import { navigate } from "./router.js";
import { store } from "./store.js";
import { renderShell } from "./ui/shell.js";

function updateOfflineBanner() {
  const banner = document.getElementById("offline-banner");
  if (!banner) return;
  if (!navigator.onLine) {
    banner.hidden = false;
    banner.setAttribute("data-tone", "danger");
    banner.textContent = "You are offline. Changes cannot be saved until your connection returns.";
  } else {
    banner.hidden = true;
    banner.textContent = "";
  }
}

window.addEventListener("hashchange", navigate);
window.addEventListener("officehours:refresh", navigate);
window.addEventListener("online", updateOfflineBanner);
window.addEventListener("offline", updateOfflineBanner);

store.subscribe(() => {
  const current = window.location.hash.replace(/^#/, "").split("?")[0] || "/desk";
  renderShell(current);
});

updateOfflineBanner();
navigate();
