import { api } from "../../api/client.js";
import { store } from "../store.js";
import { esc } from "../utils/dom.js";
import { icon } from "../ui/icons.js";
import { showToast } from "../ui/toast.js";
import { renderSkeleton, renderError } from "../ui/states.js";

export async function renderSettings(main) {
  main.innerHTML = `
    <div class="page-header">
      <div>
        <h1>Settings</h1>
        <p class="page-subtitle">Instructor profile, theme, proposed data retention, and model boundary budget.</p>
      </div>
    </div>
    <div id="settings-body">${renderSkeleton(4)}</div>
  `;

  async function load() {
    const body = document.getElementById("settings-body");
    try {
      const s = await api.getSettings();
      body.innerHTML = `
        <div class="desk-grid desk-grid--balanced">
          <section class="sheet stack">
            <h2>Instructor profile</h2>
            <div class="text-sm stack stack--sm">
              <div><strong>Name:</strong> ${esc(s.ownerName)}</div>
              <div><strong>Email:</strong> <span class="mono">${esc(s.ownerEmail)}</span></div>
              <div><strong>Course:</strong> ${esc(s.courseCode)}</div>
              <div><strong>Pilot scope:</strong> ${esc(s.pilotWindow)}</div>
              <div><strong>Session timeout:</strong> ${s.sessionTimeoutMinutes} minutes</div>
            </div>

            <div class="field mt-2">
              <label class="field-label" for="settings-theme">Desk appearance</label>
              <select id="settings-theme" class="select">
                <option value="system" ${store.state.theme === "system" ? "selected" : ""}>System default</option>
                <option value="light" ${store.state.theme === "light" ? "selected" : ""}>Paper (Light)</option>
                <option value="dark" ${store.state.theme === "dark" ? "selected" : ""}>Night Desk (Dark)</option>
              </select>
            </div>

            <button type="button" class="btn btn--danger" id="settings-signout">${icon("logout")} Sign out</button>
          </section>

          <aside class="margin-column">
            <div class="sheet stack">
              <h2>Retention &amp; Model Budget (Read-only)</h2>
              <div class="callout callout--warn">
                <strong>Proposed retention</strong>
                <p class="text-xs mt-2">${esc(s.retention.note)}</p>
                <ul class="text-xs mt-2" style="padding-left:1.2rem; margin:0;">
                  <li>Message bodies &amp; drafts: <strong>${s.retention.bodiesAndDraftsDays} days</strong></li>
                  <li>Redacted audit events: <strong>${s.retention.redactedAuditDays} days</strong></li>
                </ul>
              </div>

              <div class="sheet sheet--deep text-xs stack stack--sm">
                <div><strong>Model adapter:</strong> ${esc(s.modelBudget.provider)}</div>
                <div><strong>Daily budget cap:</strong> <span class="mono">$${s.modelBudget.dailyCapUsd.toFixed(2)}</span> (Used: <span class="mono">$${s.modelBudget.usedUsd.toFixed(2)}</span>)</div>
                <div><strong>Data boundary:</strong> ${esc(s.modelBudget.dataTerms)}</div>
              </div>
            </div>
          </aside>
        </div>
      `;

      document.getElementById("settings-theme").addEventListener("change", (e) => {
        store.set({ theme: e.target.value });
        showToast(`Theme set to ${e.target.value}.`, { tone: "info" });
      });

      document.getElementById("settings-signout").addEventListener("click", async () => {
        await api.logout();
        store.set({ session: { authenticated: false, user: null, expired: false }, heldCount: null });
        window.location.hash = "#/signin";
      });
    } catch (err) {
      body.innerHTML = renderError({ message: err.message });
      body.querySelector("[data-retry]")?.addEventListener("click", load);
    }
  }

  await load();
}
