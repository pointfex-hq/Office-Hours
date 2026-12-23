import { api } from "../../api/client.js";
import { store } from "../store.js";
import { esc, formatRelativeAge } from "../utils/dom.js";
import { icon } from "../ui/icons.js";
import { channelBadge, statusStamp } from "../ui/badges.js";
import { renderSkeleton, renderError, renderEmpty } from "../ui/states.js";

export async function renderDesk(main) {
  main.innerHTML = `
    <div class="page-header">
      <div>
        <h1>Correspondence Desk</h1>
        <p class="page-subtitle">At-a-glance status for CS 204 across Gmail and WhatsApp Business.</p>
      </div>
      <div class="page-actions">
        <a class="btn btn--primary" href="#/letters">${icon("mail")} Review held letters</a>
        <a class="btn" href="#/preview">${icon("eye")} Test both channels</a>
      </div>
    </div>
    <div id="desk-body">${renderSkeleton(5)}</div>
  `;

  async function load() {
    const body = document.getElementById("desk-body");
    try {
      const data = await api.getDeskSummary();
      store.set({ globalPaused: data.globalPaused, heldCount: data.heldCount });

      const oldestLabel = data.heldCount > 0
        ? (data.oldestAgeMinutes >= 60 ? `${Math.floor(data.oldestAgeMinutes / 60)}h ${data.oldestAgeMinutes % 60}m` : `${data.oldestAgeMinutes}m`)
        : "—";

      body.innerHTML = `
        ${data.globalPaused ? `
          <div class="callout callout--danger mb-4" role="status">
            <strong>${icon("pause")} All outbound sending is paused</strong>
            <p class="text-sm mt-2">Both Gmail and WhatsApp Business are holding all replies until you lift the global pause in the letterhead.</p>
          </div>
        ` : ""}

        ${data.alerts.length ? `
          <div class="stack stack--sm mb-4" aria-label="Desk alerts">
            ${data.alerts.map((a) => `
              <div class="callout callout--${a.tone === "danger" ? "danger" : "warn"}" role="status">
                <div class="row row--between">
                  <div>
                    <strong>${icon("alert")} ${esc(a.title)}</strong>
                    <p class="text-sm mt-2">${esc(a.detail)}</p>
                  </div>
                  <a class="btn btn--sm" href="#${esc(a.route)}">Inspect</a>
                </div>
              </div>
            `).join("")}
          </div>
        ` : ""}

        <div class="desk-metrics">
          <div class="metric-tile ${data.heldCount > 0 ? "metric-tile--urgent" : ""}">
            <div class="text-xs mono muted">HELD LETTERS WAITING</div>
            <div class="metric-value">${data.heldCount}</div>
            <div class="text-xs muted">Oldest waiting: <span class="tabular">${esc(oldestLabel)}</span></div>
          </div>
          ${data.channels.map((ch) => `
            <div class="metric-tile">
              <div class="row row--between">
                ${channelBadge(ch.channel)}
                ${statusStamp(ch.paused ? "paused" : ch.status)}
              </div>
              <div class="mt-2 text-sm"><strong>${esc(ch.providerAccount)}</strong></div>
              <div class="text-xs muted mt-2">
                Mode: <strong>${ch.mode === "auto_send" ? "Auto-send" : "Review"}</strong> ·
                Last event ${esc(formatRelativeAge(ch.lastEventAt))}
              </div>
            </div>
          `).join("")}
        </div>

        <div class="desk-grid">
          <section class="sheet" aria-labelledby="desk-outcomes-title">
            <div class="sheet-header">
              <h2 id="desk-outcomes-title">Last 5 outcomes</h2>
              <a class="btn btn--sm" href="#/outcomes">Full ledger</a>
            </div>
            ${data.recentOutcomes.length === 0
              ? renderEmpty({ title: "No outcomes yet", body: "Approved, auto-sent, and suppressed replies will appear here." })
              : `
                <div class="stack stack--sm">
                  ${data.recentOutcomes.map((o) => `
                    <div class="row row--between" style="padding: var(--space-2) 0; border-bottom: 1px solid var(--rule);">
                      <div class="row">
                        ${channelBadge(o.channel)}
                        <div>
                          <div class="text-sm"><strong>${esc(o.recipientMasked)}</strong> · <span class="mono text-xs">rev ${o.draftRevision}</span></div>
                          <div class="text-xs muted">${esc(o.deliveryNote)}</div>
                        </div>
                      </div>
                      <div class="row">
                        ${statusStamp(o.deliveryState)}
                      </div>
                    </div>
                  `).join("")}
                </div>
              `}
          </section>

          <aside class="margin-column" aria-label="Quick navigation">
            <div class="sheet sheet--deep">
              <h3>Quick actions</h3>
              <div class="stack stack--sm mt-4">
                <a class="btn" href="#/letters">${icon("mail")} Open review queue (${data.heldCount})</a>
                <a class="btn" href="#/knowledge">${icon("book")} Edit course facts</a>
                <a class="btn" href="#/voice">${icon("feather")} Shape writing voice</a>
                <a class="btn" href="#/channels">${icon("sliders")} Channel permissions & pause</a>
              </div>
            </div>
          </aside>
        </div>
      `;
    } catch (err) {
      body.innerHTML = renderError({ message: err.message });
      body.querySelector("[data-retry]")?.addEventListener("click", load);
    }
  }

  await load();
}
