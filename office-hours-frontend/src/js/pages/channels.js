import { api } from "../../api/client.js";
import { store } from "../store.js";
import { esc, formatRelativeAge } from "../utils/dom.js";
import { icon } from "../ui/icons.js";
import { channelBadge, statusStamp } from "../ui/badges.js";
import { confirmDialog } from "../ui/dialog.js";
import { showToast } from "../ui/toast.js";
import { renderSkeleton, renderError } from "../ui/states.js";

export async function renderChannels(main) {
  let channels = [];

  main.innerHTML = `
    <div class="page-header">
      <div>
        <h1>Channels</h1>
        <p class="page-subtitle">Per-channel connections, delegation modes, allowlists, and independent pause controls. New channels start in Review mode with empty allowlists.</p>
      </div>
    </div>
    <div id="channels-body">${renderSkeleton(5)}</div>
  `;

  async function load() {
    const body = document.getElementById("channels-body");
    try {
      channels = await api.listChannels();
      renderContent();
    } catch (err) {
      body.innerHTML = renderError({ message: err.message });
      body.querySelector("[data-retry]")?.addEventListener("click", load);
    }
  }

  function renderContent() {
    const body = document.getElementById("channels-body");
    body.innerHTML = `
      ${store.state.globalPaused ? `
        <div class="callout callout--danger mb-4">
          <strong>${icon("pause")} Global pause is active</strong>
          <p class="text-sm mt-2">All outbound sending is paused from the letterhead, regardless of individual channel settings.</p>
        </div>
      ` : ""}

      <div class="desk-grid desk-grid--balanced">
        ${channels.map((ch) => renderChannelPanel(ch)).join("")}
      </div>
    `;

    channels.forEach((ch) => bindChannelEvents(ch));
  }

  function renderChannelPanel(ch) {
    const name = ch.channel === "gmail" ? "Gmail" : "WhatsApp Business";
    const isRevoked = ch.status === "revoked";
    const isPending = ch.status === "pending_approval";
    const isDisconnected = ch.status === "disconnected";

    return `
      <section class="sheet stack" data-ch-panel="${esc(ch.channel)}" aria-label="${esc(name)} settings">
        <div class="row row--between">
          <div class="row">
            ${channelBadge(ch.channel)}
            <h2>${esc(name)}</h2>
          </div>
          <div class="row">
            ${statusStamp(ch.paused ? "paused" : ch.status)}
          </div>
        </div>

        <div class="text-sm">
          <div><strong>Account:</strong> <span class="mono">${esc(ch.providerAccount)}</span></div>
          <div class="text-xs muted mt-2">Last event: ${esc(formatRelativeAge(ch.lastEventAt))} · Policy v${ch.policy.version}</div>
        </div>

        ${isRevoked ? `
          <div class="callout callout--danger" role="alert">
            <strong>${icon("alert")} Credential revoked</strong>
            <p class="text-xs mt-2">${esc(ch.errorDetail || "Authorization expired or was revoked. Reconnect to resume intake and dispatch.")}</p>
            <button type="button" class="btn btn--sm mt-2" data-connect="${esc(ch.channel)}">Reconnect ${esc(name)}</button>
          </div>
        ` : ""}

        ${isPending ? `
          <div class="callout callout--warn">
            <strong>${icon("clock")} Pending provider approval</strong>
            <p class="text-xs mt-2">Live sending is blocked until provider approval finishes.</p>
          </div>
        ` : ""}

        <div class="row">
          <button type="button" class="btn ${ch.paused ? "btn--moss" : "btn--danger"}" data-pause="${esc(ch.channel)}">
            ${ch.paused ? icon("play") : icon("pause")}
            <span>${ch.paused ? `Resume ${name}` : `Pause ${name}`}</span>
          </button>

          ${isDisconnected
            ? `<button type="button" class="btn" data-connect="${esc(ch.channel)}">Connect ${esc(name)}</button>`
            : `<button type="button" class="btn btn--sm" data-disconnect="${esc(ch.channel)}">Disconnect</button>`}
        </div>

        <div class="field" style="margin-bottom:0;">
          <span class="field-label">Delegation mode</span>
          <div class="row mt-2">
            <button
              type="button"
              class="btn btn--sm ${ch.mode === "review" ? "btn--secondary" : ""}"
              aria-pressed="${ch.mode === "review" ? "true" : "false"}"
              data-mode="${esc(ch.channel)}:review"
            >Review (default)</button>
            <button
              type="button"
              class="btn btn--sm ${ch.mode === "auto_send" ? "btn--primary" : ""}"
              aria-pressed="${ch.mode === "auto_send" ? "true" : "false"}"
              data-mode="${esc(ch.channel)}:auto_send"
            >Auto-send eligible</button>
          </div>
        </div>

        <div>
          <span class="field-label">Allowed senders (${ch.policy.allowedSenders.length})</span>
          ${ch.policy.allowedSenders.length === 0
            ? `<p class="text-xs muted mt-2">Empty allowlist — no sender can auto-send until added.</p>`
            : `<ul class="chip-list">
                ${ch.policy.allowedSenders.map((s) => `
                  <li class="chip">
                    <span class="mono">${esc(s)}</span>
                    <button type="button" aria-label="Remove ${esc(s)}" data-rm-sender="${esc(ch.channel)}:${esc(s)}">×</button>
                  </li>
                `).join("")}
              </ul>`}
          <form class="input-group mt-2" data-add-sender-form="${esc(ch.channel)}">
            <label class="sr-only" for="add-sender-${esc(ch.channel)}">Add allowed sender</label>
            <input id="add-sender-${esc(ch.channel)}" class="input" type="text" placeholder="${ch.channel === "gmail" ? "e.g., *@university.edu" : "e.g., +1555*"}">
            <button type="submit" class="btn btn--sm">Add</button>
          </form>
        </div>

        <div>
          <span class="field-label">Allowed topics (${ch.policy.allowedTopics.length})</span>
          ${ch.policy.allowedTopics.length === 0
            ? `<p class="text-xs muted mt-2">Empty allowlist — no topic can auto-send until added.</p>`
            : `<ul class="chip-list">
                ${ch.policy.allowedTopics.map((t) => `
                  <li class="chip">
                    <span>${esc(t)}</span>
                    <button type="button" aria-label="Remove ${esc(t)}" data-rm-topic="${esc(ch.channel)}:${esc(t)}">×</button>
                  </li>
                `).join("")}
              </ul>`}
          <form class="input-group mt-2" data-add-topic-form="${esc(ch.channel)}">
            <label class="sr-only" for="add-topic-${esc(ch.channel)}">Add allowed topic</label>
            <input id="add-topic-${esc(ch.channel)}" class="input" type="text" placeholder="e.g., submission_format">
            <button type="submit" class="btn btn--sm">Add</button>
          </form>
        </div>

        <div>
          <span class="field-label">Always-review exceptions</span>
          <ul class="text-xs muted mt-2" style="padding-left: 1.2rem; margin: 0;">
            ${ch.policy.alwaysReviewExceptions.map((ex) => `<li>${esc(ex)}</li>`).join("")}
          </ul>
        </div>
      </section>
    `;
  }

  function bindChannelEvents(ch) {
    const panel = document.querySelector(`[data-ch-panel="${ch.channel}"]`);
    if (!panel) return;
    const name = ch.channel === "gmail" ? "Gmail" : "WhatsApp Business";

    panel.querySelector(`[data-pause="${ch.channel}"]`)?.addEventListener("click", async () => {
      const next = !ch.paused;
      const ok = await confirmDialog({
        title: `${next ? "Pause" : "Resume"} ${name}?`,
        body: next
          ? `${name} will stop sending replies immediately. The other channel is unaffected.`
          : `${name} will resume sending according to its delegation mode.`,
        confirmLabel: next ? `Pause ${name}` : `Resume ${name}`,
        tone: next ? "danger" : "moss",
        destructive: next
      });
      if (!ok) return;
      try {
        await api.pauseChannel(ch.channel, next);
        showToast(`${name} ${next ? "paused" : "resumed"}.`, { tone: next ? "warn" : "success" });
        await load();
      } catch (err) {
        showToast(err.message, { tone: "danger" });
      }
    });

    panel.querySelector(`[data-disconnect="${ch.channel}"]`)?.addEventListener("click", async () => {
      const ok = await confirmDialog({
        title: `Disconnect ${name}?`,
        body: `Intake and outbound dispatch will stop for ${name} only. The other channel stays active.`,
        confirmLabel: `Disconnect ${name}`,
        tone: "danger",
        destructive: true
      });
      if (!ok) return;
      try {
        await api.disconnectChannel(ch.channel);
        showToast(`${name} disconnected.`, { tone: "warn" });
        await load();
      } catch (err) {
        showToast(err.message, { tone: "danger" });
      }
    });

    panel.querySelectorAll(`[data-connect="${ch.channel}"]`).forEach((btn) => {
      btn.addEventListener("click", async () => {
        try {
          await api.connectChannel(ch.channel);
          showToast(`${name} connected.`, { tone: "success" });
          await load();
        } catch (err) {
          showToast(err.message, { tone: "danger" });
        }
      });
    });

    panel.querySelector(`[data-mode="${ch.channel}:review"]`)?.addEventListener("click", async () => {
      if (ch.mode === "review") return;
      await api.updateChannelPolicy(ch.channel, { mode: "review" });
      showToast(`${name} set to Review mode.`, { tone: "info" });
      await load();
    });

    panel.querySelector(`[data-mode="${ch.channel}:auto_send"]`)?.addEventListener("click", async () => {
      if (ch.mode === "auto_send") return;
      const ok = await confirmDialog({
        title: `Enable Auto-send on ${name}?`,
        body: `Routine questions from allowed senders and topics with valid evidence will send automatically without waiting for your approval. Exceptions (extensions, grades, human requests) are still held.`,
        confirmLabel: "Enable Auto-send",
        tone: "primary",
        destructive: true
      });
      if (!ok) return;
      await api.updateChannelPolicy(ch.channel, { mode: "auto_send" });
      showToast(`${name} set to Auto-send.`, { tone: "warn" });
      await load();
    });

    panel.querySelector(`[data-add-sender-form="${ch.channel}"]`)?.addEventListener("submit", async (e) => {
      e.preventDefault();
      const input = document.getElementById(`add-sender-${ch.channel}`);
      const val = input.value.trim();
      if (!val) return;
      const next = [...ch.policy.allowedSenders, val];
      await api.updateChannelPolicy(ch.channel, { policy: { allowedSenders: next } });
      await load();
    });

    panel.querySelector(`[data-add-topic-form="${ch.channel}"]`)?.addEventListener("submit", async (e) => {
      e.preventDefault();
      const input = document.getElementById(`add-topic-${ch.channel}`);
      const val = input.value.trim();
      if (!val) return;
      const next = [...ch.policy.allowedTopics, val];
      await api.updateChannelPolicy(ch.channel, { policy: { allowedTopics: next } });
      await load();
    });

    panel.querySelectorAll(`[data-rm-sender^="${ch.channel}:"]`).forEach((btn) => {
      btn.addEventListener("click", async () => {
        const val = btn.dataset.rmSender.split(":").slice(1).join(":");
        const next = ch.policy.allowedSenders.filter((s) => s !== val);
        await api.updateChannelPolicy(ch.channel, { policy: { allowedSenders: next } });
        await load();
      });
    });

    panel.querySelectorAll(`[data-rm-topic^="${ch.channel}:"]`).forEach((btn) => {
      btn.addEventListener("click", async () => {
        const val = btn.dataset.rmTopic.split(":").slice(1).join(":");
        const next = ch.policy.allowedTopics.filter((t) => t !== val);
        await api.updateChannelPolicy(ch.channel, { policy: { allowedTopics: next } });
        await load();
      });
    });
  }

  await load();
}
