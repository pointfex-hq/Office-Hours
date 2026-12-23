import { api } from "../../api/client.js";
import { esc, formatDate, copyToClipboard, downloadCsv } from "../utils/dom.js";
import { icon } from "../ui/icons.js";
import { channelBadge, statusStamp } from "../ui/badges.js";
import { openDrawer } from "../ui/dialog.js";
import { showToast } from "../ui/toast.js";
import { renderSkeleton, renderEmpty, renderError } from "../ui/states.js";

export async function renderOutcomes(main) {
  const filters = { channel: "all", deliveryState: "all" };
  let rows = [];

  main.innerHTML = `
    <div class="page-header">
      <div>
        <h1>Outcomes</h1>
        <p class="page-subtitle">Chronological audit ledger of every decision, reservation, provider ID, and delivery state.</p>
      </div>
      <div class="page-actions">
        <button type="button" class="btn" id="export-csv-btn">${icon("download")} Export redacted CSV</button>
      </div>
    </div>

    <div class="letters-toolbar" role="region" aria-label="Filter outcomes">
      <div class="field" style="margin-bottom:0;">
        <label class="field-label" for="out-channel">Channel</label>
        <select id="out-channel" class="select">
          <option value="all">All channels</option>
          <option value="gmail">Gmail (EMAIL)</option>
          <option value="whatsapp">WhatsApp (CHAT)</option>
        </select>
      </div>
      <div class="field" style="margin-bottom:0;">
        <label class="field-label" for="out-state">Delivery state</label>
        <select id="out-state" class="select">
          <option value="all">All states</option>
          <option value="queued">Queued</option>
          <option value="accepted">Accepted</option>
          <option value="delivered">Delivered</option>
          <option value="failed">Failed</option>
          <option value="unknown">Unknown (needs reconcile)</option>
          <option value="not_observable">Not observable</option>
        </select>
      </div>
    </div>

    <div id="outcomes-body">${renderSkeleton(5)}</div>
  `;

  document.getElementById("out-channel").addEventListener("change", (e) => {
    filters.channel = e.target.value;
    load();
  });
  document.getElementById("out-state").addEventListener("change", (e) => {
    filters.deliveryState = e.target.value;
    load();
  });

  document.getElementById("export-csv-btn").addEventListener("click", () => {
    const csvRows = [
      ["Attempt ID", "Channel", "Recipient (Masked)", "Actor", "Action", "Revision", "Evidence", "Provider ID", "Delivery State", "Timestamp"],
      ...rows.map((r) => [r.id, r.channel, r.recipientMasked, r.actor, r.action, r.draftRevision, r.evidenceSummary, r.providerId, r.deliveryState, r.timestamp])
    ];
    downloadCsv("office-hours-outcomes-redacted.csv", csvRows);
    showToast("Exported redacted CSV.", { tone: "success" });
  });

  async function load() {
    const body = document.getElementById("outcomes-body");
    body.innerHTML = renderSkeleton(5);
    try {
      rows = await api.listOutcomes(filters);
      if (rows.length === 0) {
        body.innerHTML = renderEmpty({ title: "No outcomes match these filters", body: "Send, dismiss, or take over a letter to record an outcome." });
        return;
      }

      body.innerHTML = `
        <div class="table-wrap">
          <table class="ledger-table">
            <thead>
              <tr>
                <th>Time</th>
                <th>Channel</th>
                <th>Recipient</th>
                <th>Actor &amp; Rev</th>
                <th>Provider ID</th>
                <th>Delivery State</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              ${rows.map((r) => `
                <tr>
                  <td class="tabular text-xs">${esc(formatDate(r.timestamp))}</td>
                  <td>${channelBadge(r.channel)}</td>
                  <td class="mono text-xs">${esc(r.recipientMasked)}</td>
                  <td class="text-xs">
                    <div><strong>${esc(r.actor)}</strong></div>
                    <div class="muted">rev ${r.draftRevision} · ${esc(r.action)}</div>
                  </td>
                  <td class="mono text-xs">
                    <span>${esc(r.providerId)}</span>
                    ${r.providerId && r.providerId !== "—" && r.providerId !== "pending"
                      ? `<button type="button" class="btn btn--ghost btn--sm" data-copy-id="${esc(r.providerId)}" aria-label="Copy provider ID">${icon("copy")}</button>`
                      : ""}
                  </td>
                  <td>${statusStamp(r.deliveryState)}</td>
                  <td>
                    <div class="row">
                      <button type="button" class="btn btn--sm" data-inspect-outcome="${esc(r.id)}">Inspect</button>
                      ${r.deliveryState === "unknown"
                        ? `<button type="button" class="btn btn--primary btn--sm" data-reconcile-open="${esc(r.id)}">Reconcile</button>`
                        : ""}
                    </div>
                  </td>
                </tr>
              `).join("")}
            </tbody>
          </table>
        </div>
      `;

      body.querySelectorAll("[data-copy-id]").forEach((btn) => {
        btn.addEventListener("click", async () => {
          await copyToClipboard(btn.dataset.copyId);
          showToast("Provider ID copied.", { tone: "info" });
        });
      });

      body.querySelectorAll("[data-inspect-outcome], [data-reconcile-open]").forEach((btn) => {
        btn.addEventListener("click", () => {
          const id = btn.dataset.inspectOutcome || btn.dataset.reconcileOpen;
          const item = rows.find((r) => r.id === id);
          if (item) openOutcomeDrawer(item);
        });
      });
    } catch (err) {
      body.innerHTML = renderError({ message: err.message });
      body.querySelector("[data-retry]")?.addEventListener("click", load);
    }
  }

  function openOutcomeDrawer(r) {
    const isUnknown = r.deliveryState === "unknown";
    const close = openDrawer({
      title: `Outcome ${r.id}`,
      bodyHtml: `
        <div class="stack">
          <div class="row row--between">
            ${channelBadge(r.channel)}
            ${statusStamp(r.deliveryState)}
          </div>

          <div class="sheet sheet--deep text-sm stack stack--sm">
            <div><strong>Recipient (masked):</strong> <span class="mono">${esc(r.recipientMasked)}</span></div>
            <div><strong>Actor:</strong> ${esc(r.actor)} (rev ${r.draftRevision})</div>
            <div><strong>Evidence:</strong> <span class="mono text-xs">${esc(r.evidenceSummary)}</span></div>
            <div><strong>Reservation:</strong> <span class="mono text-xs">${esc(r.reservationState)}</span></div>
            <div><strong>Provider ID:</strong> <span class="mono text-xs">${esc(r.providerId)}</span></div>
            <div><strong>Note:</strong> ${esc(r.deliveryNote)}</div>
          </div>

          ${isUnknown ? `
            <div class="callout callout--warn" role="alert">
              <strong>${icon("alert")} Do not resend until checked</strong>
              <p class="text-sm mt-2">This send attempt lost its acknowledgement before completion. Check your Gmail Sent folder or WhatsApp Business log first — there is intentionally no blind resend button.</p>
              <div class="row mt-4">
                <button type="button" class="btn btn--moss btn--sm" id="rec-delivered-btn">Confirm provider delivered</button>
                <button type="button" class="btn btn--danger btn--sm" id="rec-failed-btn">Mark failed (not sent)</button>
              </div>
            </div>
          ` : ""}
        </div>
      `
    });

    if (isUnknown) {
      document.getElementById("rec-delivered-btn")?.addEventListener("click", async () => {
        await api.reconcileOutcome(r.id, "confirm_delivered");
        close();
        showToast("Reconciled as delivered. No resend needed.", { tone: "success" });
        await load();
      });
      document.getElementById("rec-failed-btn")?.addEventListener("click", async () => {
        await api.reconcileOutcome(r.id, "mark_failed");
        close();
        showToast("Marked failed. Safe to review and send again from Letters.", { tone: "warn" });
        await load();
      });
    }
  }

  await load();
}
