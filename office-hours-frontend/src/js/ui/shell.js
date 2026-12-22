import { store } from "../store.js";
import { api } from "../../api/client.js";
import { icon } from "./icons.js";
import { esc } from "../utils/dom.js";
import { confirmDialog } from "./dialog.js";
import { showToast } from "./toast.js";

const TABS = [
  { route: "/desk", label: "Desk", ico: "desk" },
  { route: "/letters", label: "Letters", ico: "mail", showHeld: true },
  { route: "/knowledge", label: "Knowledge", ico: "book" },
  { route: "/voice", label: "Voice", ico: "feather" },
  { route: "/preview", label: "Preview", ico: "eye" },
  { route: "/channels", label: "Channels", ico: "sliders" },
  { route: "/outcomes", label: "Outcomes", ico: "ledger" },
  { route: "/settings", label: "Settings", ico: "user" }
];

export function renderShell(currentRoute) {
  const { session, globalPaused, heldCount, theme } = store.state;
  const letterhead = document.getElementById("letterhead-root");
  const tabs = document.getElementById("tabs-root");

  if (!session.authenticated) {
    letterhead.innerHTML = `
      <div class="letterhead-inner">
        <div class="letterhead-brand">
          <a class="letterhead-title" href="#/signin">Office Hours</a>
          <span class="letterhead-meta">Private Correspondence Desk</span>
        </div>
        <div class="letterhead-controls">
          <button type="button" class="btn btn--sm" id="theme-cycle-btn" aria-label="Theme: ${esc(theme)}. Switch theme.">
            ${theme === "dark" ? icon("moon") : icon("sun")} <span>Theme: ${esc(theme)}</span>
          </button>
        </div>
      </div>
    `;
    tabs.innerHTML = "";
    tabs.hidden = true;
    bindShellEvents();
    return;
  }

  tabs.hidden = false;
  letterhead.innerHTML = `
    <div class="letterhead-inner">
      <div class="letterhead-brand">
        <a class="letterhead-title" href="#/desk">Office Hours</a>
        <span class="letterhead-meta">${esc(session.user?.name || "Instructor")} · ${esc(session.user?.courseCode || "CS 204")}</span>
      </div>
      <div class="letterhead-controls">
        <button type="button" class="pause-lever" id="global-pause-btn" aria-pressed="${globalPaused ? "true" : "false"}">
          ${globalPaused ? icon("play") : icon("pause")}
          <span>${globalPaused ? "Paused · Resume all" : "Pause everything"}</span>
        </button>
        <button type="button" class="btn btn--sm" id="theme-cycle-btn" aria-label="Theme: ${esc(theme)}. Switch theme.">
          ${theme === "dark" ? icon("moon") : icon("sun")} <span>${esc(theme)}</span>
        </button>
        <button type="button" class="btn btn--ghost btn--sm" id="signout-btn" aria-label="Sign out">
          ${icon("logout")} <span>Sign out</span>
        </button>
      </div>
    </div>
  `;

  tabs.innerHTML = `
    <div class="folder-tabs-list" role="navigation" aria-label="Portal sections">
      ${TABS.map((t) => {
        const active = currentRoute === t.route || (t.route === "/letters" && currentRoute.startsWith("/letters/"));
        const badge = t.showHeld && typeof heldCount === "number" && heldCount > 0
          ? `<span class="tab-count" aria-label="${heldCount} held">${heldCount}</span>`
          : "";
        return `
          <a class="folder-tab" href="#${t.route}" ${active ? 'aria-current="page"' : ""}>
            ${icon(t.ico)}
            <span>${t.label}</span>
            ${badge}
          </a>
        `;
      }).join("")}
    </div>
  `;

  bindShellEvents();
}

function bindShellEvents() {
  const themeBtn = document.getElementById("theme-cycle-btn");
  if (themeBtn) {
    themeBtn.onclick = () => {
      const order = ["system", "light", "dark"];
      const next = order[(order.indexOf(store.state.theme) + 1) % order.length];
      store.set({ theme: next });
      renderShell(window.location.hash.replace(/^#/, "").split("?")[0] || "/desk");
    };
  }

  const pauseBtn = document.getElementById("global-pause-btn");
  if (pauseBtn) {
    pauseBtn.onclick = async () => {
      const nextPaused = !store.state.globalPaused;
      const ok = await confirmDialog({
        title: nextPaused ? "Pause all outbound sending?" : "Resume outbound sending?",
        body: nextPaused
          ? "Both Gmail and WhatsApp Business will stop sending replies immediately. Incoming messages will still be drafted and held for your review."
          : "Channels will return to their individual settings (Review or Auto-send). Any channel paused individually stays paused.",
        confirmLabel: nextPaused ? "Pause everything" : "Resume sending",
        tone: nextPaused ? "danger" : "moss",
        destructive: nextPaused
      });
      if (!ok) return;
      try {
        const res = await api.setGlobalPause(nextPaused);
        store.set({ globalPaused: res.globalPaused });
        showToast(res.globalPaused ? "All sending is paused." : "Global pause lifted.", {
          tone: res.globalPaused ? "warn" : "success"
        });
        window.dispatchEvent(new CustomEvent("officehours:refresh"));
      } catch (err) {
        showToast(err.message, { tone: "danger" });
      }
    };
  }

  const signoutBtn = document.getElementById("signout-btn");
  if (signoutBtn) {
    signoutBtn.onclick = async () => {
      await api.logout();
      store.set({ session: { authenticated: false, user: null, expired: false }, heldCount: null });
      showToast("Signed out. Session cleared.", { tone: "info" });
      window.location.hash = "#/signin";
    };
  }

  // Roving Left/Right arrow navigation in folder tabs
  const tabLinks = Array.from(document.querySelectorAll(".folder-tab"));
  tabLinks.forEach((link, idx) => {
    link.addEventListener("keydown", (e) => {
      if (e.key === "ArrowRight") {
        e.preventDefault();
        tabLinks[(idx + 1) % tabLinks.length].focus();
      } else if (e.key === "ArrowLeft") {
        e.preventDefault();
        tabLinks[(idx - 1 + tabLinks.length) % tabLinks.length].focus();
      }
    });
  });
}
