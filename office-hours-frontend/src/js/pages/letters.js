import { api } from "../../api/client.js";
import { store } from "../store.js";
import { esc, formatDate, formatRelativeAge, formatCountdown } from "../utils/dom.js";
import { icon } from "../ui/icons.js";
import { channelBadge, statusStamp } from "../ui/badges.js";
import { confirmDialog, openDrawer } from "../ui/dialog.js";
import { showToast } from "../ui/toast.js";
import { renderSkeleton, renderEmpty, renderError } from "../ui/states.js";

export async function renderLetters(main, { params }) {
  const filters = {
    channel: "all",
    status: "held",
    reason: "all",
    age: "newest"
  };

  let items = [];
  let selectedId = params?.id || null;
  let revealedAddresses = new Set();
  let focusedIndex = 0;

  main.innerHTML = `
    <div class="page-header">
      <div>
        <h1>Letters</h1>
        <p class="page-subtitle">
          Review held student messages, inspect attached evidence, edit drafts, or hand off to yourself.
          <span class="kbd-hint">J</span> / <span class="kbd-hint">K</span> to move, <span class="kbd-hint">Enter</span> to open.
        </p>
      </div>
    </div>

    <div class="letters-toolbar" role="region" aria-label="Filter letters">
      <div class="field" style="margin-bottom:0;">
        <label class="field-label" for="flt-channel">Channel</label>
        <select id="flt-channel" class="select">
          <option value="all">All channels</option>
          <option value="gmail">Gmail (EMAIL)</option>
          <option value="whatsapp">WhatsApp (CHAT)</option>
        </select>
      </div>
      <div class="field" style="margin-bottom:0;">
        <label class="field-label" for="flt-status">Status</label>
        <select id="flt-status" class="select">
          <option value="held" selected>Held for review</option>
          <option value="all">All statuses</option>
          <option value="approved">Approved</option>
          <option value="dismissed">Dismissed</option>
          <option value="taken_over">Taken over</option>
        </select>
      </div>
      <div class="field" style="margin-bottom:0;">
        <label class="field-label" for="flt-reason">Reason</label>
        <select id="flt-reason" class="select">
          <option value="all">All reasons</option>
          <option value="mixed_intent">Mixed intent</option>
          <option value="sensitive_grade">Grade dispute</option>
          <option value="conflicting_evidence">Conflicting evidence</option>
          <option value="human_requested">Human requested</option>
          <option value="window_expired">Window closed</option>
          <option value="reply_to_mismatch">Reply-To mismatch</option>
          <option value="review_mode">Review mode</option>
        </select>
      </div>
      <div class="field" style="margin-bottom:0;">
        <label class="field-label" for="flt-age">Order</label>
        <select id="flt-age" class="select">
          <option value="newest">Newest first</option>
          <option value="oldest">Oldest waiting first</option>
        </select>
      </div>
    </div>

    <div id="letters-content">${renderSkeleton(6)}</div>
  `;

  ["flt-channel", "flt-status", "flt-reason", "flt-age"].forEach((id) => {
    document.getElementById(id).addEventListener("change", (e) => {
      const key = id.replace("flt-", "");
      filters[key] = e.target.value;
      loadList();
    });
  });

  async function loadList() {
    const content = document.getElementById("letters-content");
    if (!content) return;
    content.innerHTML = renderSkeleton(5);
    try {
      items = await api.listLetters(filters);
      const heldAll = await api.listLetters({ status: "held" });
      store.set({ heldCount: heldAll.length });

      if (!selectedId && items.length > 0) {
        selectedId = items[0].id;
      } else if (selectedId && !items.some((i) => i.id === selectedId)) {
        selectedId = items[0]?.id || null;
      }

      renderSplit();
    } catch (err) {
      content.innerHTML = renderError({ message: err.message });
      content.querySelector("[data-retry]")?.addEventListener("click", loadList);
    }
  }

  function renderSplit() {
    const content = document.getElementById("letters-content");
    if (!content) return;

    if (items.length === 0) {
      content.innerHTML = renderEmpty({
        title: "No letters match these filters",
        body: "When new student messages are held or match your filter, they will appear here as perforated review cards."
      });
      return;
    }

    const active = items.find((i) => i.id === selectedId) || items[0];
    selectedId = active.id;

    content.innerHTML = `
      <div class="desk-grid">
        <section aria-label="Review queue list">
          <div class="stack stack--sm" role="listbox" aria-label="Student letters">
            ${items.map((m, idx) => {
              const isSelected = m.id === active.id;
              return `
                <article
                  class="letter-card letter-card--interactive ${isSelected ? "letter-card--selected" : ""}"
                  role="option"
                  aria-selected="${isSelected ? "true" : "false"}"
                  tabindex="${idx === focusedIndex ? "0" : "-1"}"
                  data-letter-id="${esc(m.id)}"
                  data-idx="${idx}"
                >
                  <div class="letter-meta-row">
                    <div class="row">
                      ${channelBadge(m.channel)}
                      <strong>${esc(m.sender.name)}</strong>
                      <span class="mono text-xs muted">${esc(m.sender.maskedAddress)}</span>
                    </div>
                    <div class="row">
                      ${statusStamp(m.decision.status)}
                      <span class="text-xs muted tabular">${esc(formatRelativeAge(m.receivedAt))}</span>
                    </div>
                  </div>
                  ${m.subject ? `<div class="text-sm"><strong>${esc(m.subject)}</strong></div>` : ""}
                  <p class="letter-snippet mt-2">${esc(m.body)}</p>
                  <div class="row row--between mt-2 text-xs muted">
                    <span>${esc(m.decision.holdReason)}</span>
                    <span class="version-chip">rev ${m.decision.draftRevision}</span>
                  </div>
                </article>
              `;
            }).join("")}
          </div>
        </section>

        <aside class="margin-column" aria-label="Selected letter detail">
          <div id="letter-detail-root">${renderDetailHtml(active)}</div>
        </aside>
      </div>
    `;

    bindListEvents();
    bindDetailEvents(active);
  }

  function renderDetailHtml(m) {
    const isRevealed = revealedAddresses.has(m.id);
    const displayAddr = isRevealed ? m.sender.address : m.sender.maskedAddress;
    const isWa = m.channel === "whatsapp";
    const waClosed = isWa && m.whatsappWindow && !m.whatsappWindow.isOpen;
    const isFinal = ["dismissed", "taken_over"].includes(m.decision.status);

    return `
      <div class="sheet stack" data-detail-id="${esc(m.id)}">
        <div class="row row--between">
          <div class="row">
            ${channelBadge(m.channel)}
            ${statusStamp(m.decision.status)}
          </div>
          <span class="version-chip">Revision ${m.decision.draftRevision}</span>
        </div>

        <div>
          <h2 style="font-size: var(--text-lg);">${esc(m.sender.name)}</h2>
          <div class="row mt-2 text-xs">
            <span class="mono">${esc(displayAddr)}</span>
            <button type="button" class="btn btn--ghost btn--sm" id="reveal-addr-btn">
              ${isRevealed ? icon("eye-off") : icon("eye")} ${isRevealed ? "Hide" : "Reveal"}
            </button>
            <span class="muted">Received ${esc(formatDate(m.receivedAt))}</span>
          </div>
        </div>

        ${m.replyToMismatch ? `
          <div class="callout callout--warn" role="status">
            <strong>${icon("alert")} Reply-To mismatch</strong>
            <p class="text-xs mt-2">Sender is <code>${esc(m.sender.address)}</code>, but Reply-To is <code>${esc(m.replyTo)}</code>. Confirm recipient before sending.</p>
          </div>
        ` : ""}

        ${isWa && m.whatsappWindow ? `
          <div class="callout ${waClosed ? "callout--danger" : m.whatsappWindow.remainingMs < 3 * 3600 * 1000 ? "callout--warn" : ""}" role="status">
            <strong>${icon("clock")} WhatsApp 24-hour service window</strong>
            <p class="text-xs mt-2">
              ${waClosed
                ? "Window closed — no free-form reply can leave until the student writes again."
                : esc(formatCountdown(m.whatsappWindow.remainingMs))}
            </p>
          </div>
        ` : ""}

        ${m.decision.staleReason ? `
          <div class="callout callout--danger" role="alert">
            <strong>${icon("alert")} Stale draft — review again</strong>
            <p class="text-xs mt-2">${esc(m.decision.staleReason)}</p>
          </div>
        ` : ""}

        <div class="callout callout--warn">
          <strong>Why this is held</strong>
          <p class="text-sm mt-2">${esc(m.decision.holdReason)}</p>
        </div>

        <div>
          <h3 class="text-sm mb-2">Original student message</h3>
          <div class="sheet sheet--deep text-sm" style="white-space: pre-wrap;">${esc(m.body)}</div>
        </div>

        <div>
          <h3 class="text-sm mb-2">Attached evidence (${m.decision.evidence.length})</h3>
          ${m.decision.evidence.length === 0
            ? `<p class="text-xs muted">No approved course section matched this message.</p>`
            : `<div class="stack stack--sm">
                ${m.decision.evidence.map((ev) => `
                  <div class="evidence-note">
                    <div class="evidence-note-header">
                      <span class="evidence-clip">${icon("paperclip")} ${esc(ev.title)}</span>
                      <div class="row">
                        <span class="version-chip">v${ev.version}</span>
                        <span class="mono text-xs muted">${esc(ev.sectionId)}</span>
                      </div>
                    </div>
                    <p class="text-xs muted">${esc(ev.excerpt)}</p>
                    <button type="button" class="btn btn--ghost btn--sm mt-2" data-open-evidence="${esc(ev.sectionId)}">
                      Inspect full passage
                    </button>
                  </div>
                `).join("")}
              </div>`}
        </div>

        <div class="field" style="margin-bottom:0;">
          <label class="field-label" for="draft-editor">Reply draft (Revision ${m.decision.draftRevision})</label>
          <textarea id="draft-editor" class="textarea" ${isFinal ? "disabled" : ""}>${esc(m.decision.draftBody)}</textarea>
          <div id="edit-notice" class="field-hint" aria-live="polite">
            Editing creates a new revision and cancels any prior approval.
          </div>
        </div>

        <div class="row">
          <button type="button" class="btn" id="save-edit-btn" ${isFinal ? "disabled" : ""}>
            ${icon("edit")} Save edit (new revision)
          </button>
          <button
            type="button"
            class="btn btn--primary"
            id="approve-rev-btn"
            ${isFinal || waClosed || !m.decision.draftBody.trim() ? "disabled" : ""}
          >
            ${icon("check")} Approve revision ${m.decision.draftRevision}
          </button>
        </div>

        <div class="row">
          <button type="button" class="btn btn--sm" id="dismiss-btn" ${isFinal ? "disabled" : ""}>
            ${icon("x")} Dismiss
          </button>
          <button type="button" class="btn btn--danger btn--sm" id="takeover-btn" ${isFinal ? "disabled" : ""}>
            ${icon("user")} Take over (human)
          </button>
        </div>
      </div>
    `;
  }

  function bindListEvents() {
    const cards = Array.from(document.querySelectorAll("[data-letter-id]"));
    cards.forEach((card) => {
      card.addEventListener("click", () => {
        selectedId = card.dataset.letterId;
        focusedIndex = Number(card.dataset.idx);
        renderSplit();
      });
      card.addEventListener("keydown", (e) => {
        if (e.key === "Enter" || e.key === " ") {
          e.preventDefault();
          selectedId = card.dataset.letterId;
          focusedIndex = Number(card.dataset.idx);
          renderSplit();
        } else if (e.key === "j" || e.key === "J" || e.key === "ArrowDown") {
          e.preventDefault();
          focusedIndex = Math.min(cards.length - 1, Number(card.dataset.idx) + 1);
          cards[focusedIndex]?.focus();
        } else if (e.key === "k" || e.key === "K" || e.key === "ArrowUp") {
          e.preventDefault();
          focusedIndex = Math.max(0, Number(card.dataset.idx) - 1);
          cards[focusedIndex]?.focus();
        }
      });
    });
  }

  function bindDetailEvents(m) {
    document.getElementById("reveal-addr-btn")?.addEventListener("click", () => {
      if (revealedAddresses.has(m.id)) revealedAddresses.delete(m.id);
      else revealedAddresses.add(m.id);
      renderSplit();
    });

    document.querySelectorAll("[data-open-evidence]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const secId = btn.getAttribute("data-open-evidence");
        try {
          const sections = await api.listKnowledge();
          const sec = sections.find((s) => s.id === secId);
          openDrawer({
            title: sec ? `${sec.title} (v${sec.version})` : secId,
            bodyHtml: sec
              ? `<p class="mono text-xs muted mb-2">ID: ${esc(sec.id)} · Status: ${esc(sec.status)}</p>
                 <div class="sheet sheet--deep" style="white-space: pre-wrap;">${esc(sec.body)}</div>`
              : `<p>Section not found.</p>`
          });
        } catch (err) {
          showToast(err.message, { tone: "danger" });
        }
      });
    });

    document.getElementById("save-edit-btn")?.addEventListener("click", async () => {
      const draftBody = document.getElementById("draft-editor").value;
      try {
        const res = await api.editLetterDraft(m.id, draftBody);
        showToast(
          res.cancelledPriorApproval
            ? `Saved revision ${res.letter.decision.draftRevision}. Edit cancelled the earlier approval.`
            : `Saved revision ${res.letter.decision.draftRevision}.`,
          { tone: res.cancelledPriorApproval ? "warn" : "info" }
        );
        await loadList();
      } catch (err) {
        showToast(err.message, { tone: "danger" });
      }
    });

    document.getElementById("approve-rev-btn")?.addEventListener("click", async () => {
      const draftEl = document.getElementById("draft-editor");
      if (draftEl.value !== m.decision.draftBody) {
        showToast("Save your edits first so you approve the exact new revision.", { tone: "warn" });
        return;
      }
      try {
        const res = await api.approveLetter(m.id, m.decision.draftRevision);
        showToast(`Approved revision ${m.decision.draftRevision}. Dispatch ${res.attempt.deliveryState}.`, { tone: "success" });
        await loadList();
      } catch (err) {
        showToast(err.message, { tone: "danger" });
      }
    });

    document.getElementById("dismiss-btn")?.addEventListener("click", async () => {
      const res = await confirmDialog({
        title: "Dismiss this letter?",
        body: "No reply will be sent to the student. You can still inspect this decision in Outcomes.",
        confirmLabel: "Dismiss letter",
        inputLabel: "Optional note",
        inputPlaceholder: "e.g., Answered in person after class"
      });
      if (!res || !res.confirmed) return;
      try {
        await api.dismissLetter(m.id, res.value);
        showToast("Letter dismissed.", { tone: "info" });
        await loadList();
      } catch (err) {
        showToast(err.message, { tone: "danger" });
      }
    });

    document.getElementById("takeover-btn")?.addEventListener("click", async () => {
      const ok = await confirmDialog({
        title: "Take over this conversation?",
        body: "Automated drafting and sending will be cancelled for this message. Reply directly from your Gmail or WhatsApp app.",
        confirmLabel: "Take over (human)",
        tone: "danger",
        destructive: true
      });
      if (!ok) return;
      try {
        await api.takeoverLetter(m.id);
        showToast("Conversation handed over to human instructor.", { tone: "info" });
        await loadList();
      } catch (err) {
        showToast(err.message, { tone: "danger" });
      }
    });
  }

  await loadList();
}
