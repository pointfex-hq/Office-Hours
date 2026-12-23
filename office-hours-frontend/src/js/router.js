import { api } from "../api/client.js";
import { store } from "./store.js";
import { renderShell } from "./ui/shell.js";
import { renderSignin } from "./pages/signin.js";
import { renderDesk } from "./pages/desk.js";
import { renderLetters } from "./pages/letters.js";
import { renderKnowledge } from "./pages/knowledge.js";
import { renderVoice } from "./pages/voice.js";
import { renderPreview } from "./pages/preview.js";
import { renderChannels } from "./pages/channels.js";
import { renderOutcomes } from "./pages/outcomes.js";
import { renderSettings } from "./pages/settings.js";
import { renderDev } from "./pages/dev.js";
import { renderNotFound } from "./pages/system.js";

function parseHash() {
  const raw = window.location.hash.replace(/^#/, "") || "/desk";
  const [pathPart, qsPart = ""] = raw.split("?");
  const path = pathPart.startsWith("/") ? pathPart : `/${pathPart}`;
  return { path, query: new URLSearchParams(qsPart) };
}

export async function navigate() {
  const main = document.getElementById("app-main");
  const { path, query } = parseHash();

  if (!store.state.session.authenticated) {
    try {
      const session = await api.getSession();
      store.set({ session });
    } catch {
      // ignore
    }
  }

  const isAuth = store.state.session.authenticated;
  if (!isAuth && path !== "/signin") {
    window.location.hash = "#/signin";
    return;
  }
  if (isAuth && path === "/signin") {
    window.location.hash = "#/desk";
    return;
  }

  renderShell(path);

  try {
    if (path === "/signin") {
      await renderSignin(main, { query });
    } else if (path === "/desk" || path === "/") {
      await renderDesk(main);
    } else if (path === "/letters") {
      await renderLetters(main, { params: {} });
    } else if (path.startsWith("/letters/")) {
      const id = decodeURIComponent(path.slice("/letters/".length));
      await renderLetters(main, { params: { id } });
    } else if (path === "/knowledge") {
      await renderKnowledge(main);
    } else if (path === "/voice") {
      await renderVoice(main);
    } else if (path === "/preview") {
      await renderPreview(main);
    } else if (path === "/channels") {
      await renderChannels(main);
    } else if (path === "/outcomes") {
      await renderOutcomes(main);
    } else if (path === "/settings") {
      await renderSettings(main);
    } else if (path === "/dev") {
      await renderDev(main);
    } else {
      renderNotFound(main, path);
    }
  } catch (err) {
    if (err.status === 401) {
      store.set({ session: { authenticated: false, user: null, expired: true } });
      window.location.hash = "#/signin?reason=expired";
      return;
    }
    main.innerHTML = `<div class="callout callout--danger" role="alert"><strong>Unexpected error</strong><p class="mt-2">${err.message}</p></div>`;
  }

  main.focus();
}
