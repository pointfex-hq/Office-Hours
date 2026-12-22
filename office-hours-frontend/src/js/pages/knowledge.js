import { api } from "../../api/client.js";
import { esc, formatDate } from "../utils/dom.js";
import { icon } from "../ui/icons.js";
import { statusStamp } from "../ui/badges.js";
import { confirmDialog } from "../ui/dialog.js";
import { showToast } from "../ui/toast.js";
import { renderSkeleton, renderEmpty, renderError } from "../ui/states.js";

export async function renderKnowledge(main) {
  let sections = [];
  let selectedId = null;
  let creating = false;

  main.innerHTML = `
    <div class="page-header">
      <div>
        <h1>Knowledge</h1>
        <p class="page-subtitle">Approved course facts with version history. Only published sections support new replies; retired sections remain readable in past decisions.</p>
      </div>
      <div class="page-actions">
        <button type="button" class="btn btn--primary" id="new-section-btn">${icon("edit")} New course section</button>
      </div>
    </div>

    <div class="sheet mb-4" aria-labelledby="ask-test-title">
      <h2 id="ask-test-title" class="text-sm mb-2">Ask a sample question</h2>
      <form id="ask-test-form" class="input-group">
        <label class="sr-only" for="ask-test-input">Sample student question</label>
        <input id="ask-test-input" class="input" type="text" placeholder="e.g., Can I submit a .docx file for Problem Set 3?">
        <button type="submit" class="btn btn--secondary">Test retrieval</button>
      </form>
      <div id="ask-test-result" class="mt-2" aria-live="polite"></div>
    </div>

    <div id="knowledge-body">${renderSkeleton(5)}</div>
  `;

  document.getElementById("new-section-btn").addEventListener("click", () => {
    creating = true;
    selectedId = null;
    renderContent();
    document.getElementById("sec-title")?.focus();
  });

  document.getElementById("ask-test-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const q = document.getElementById("ask-test-input").value.trim();
    const out = document.getElementById("ask-test-result");
    if (!q) {
      out.innerHTML = `<p class="field-error">Enter a sample question to test retrieval.</p>`;
      return;
    }
    out.innerHTML = `<p class="text-xs muted">Searching published sections...</p>`;
    try {
      const res = await api.askKnowledgeTest(q);
      out.innerHTML = res.matchedSection
        ? `<div class="callout callout--success mt-2">
             <strong>Matched: ${esc(res.matchedSection.title)}</strong>
             <span class="version-chip">v${res.matchedSection.version}</span>
             <span class="mono text-xs muted">${esc(res.matchedSection.id)}</span>
             <p class="text-xs mt-2">${esc(res.note)}</p>
           </div>`
        : `<div class="callout callout--warn mt-2"><p class="text-xs">${esc(res.note)}</p></div>`;
    } catch (err) {
      out.innerHTML = `<p class="field-error">${esc(err.message)}</p>`;
    }
  });

  async function load() {
    const body = document.getElementById("knowledge-body");
    const newBtn = document.getElementById("new-section-btn");
    if (newBtn) newBtn.disabled = true;
    body.innerHTML = renderSkeleton(5);
    try {
      sections = await api.listKnowledge();
      if (!creating && (!selectedId || !sections.some((s) => s.id === selectedId))) {
        selectedId = sections[0]?.id || null;
      }
      if (newBtn) newBtn.disabled = false;
      renderContent();
    } catch (err) {
      if (newBtn) newBtn.disabled = false;
      body.innerHTML = renderError({ message: err.message });
      body.querySelector("[data-retry]")?.addEventListener("click", load);
    }
  }

  function renderContent() {
    const body = document.getElementById("knowledge-body");
    if (!sections.length && !creating) {
      body.innerHTML = renderEmpty({ title: "No course sections yet", body: "Create your first approved course section." });
      return;
    }

    const active = creating ? null : sections.find((s) => s.id === selectedId) || sections[0];

    body.innerHTML = `
      <div class="desk-grid">
        <section class="stack stack--sm" aria-label="Course sections">
          ${sections.map((s) => `
            <article class="letter-card letter-card--interactive ${!creating && active?.id === s.id ? "letter-card--selected" : ""}" tabindex="0" data-sec-id="${esc(s.id)}">
              <div class="row row--between">
                <strong>${esc(s.title)}</strong>
                <div class="row">
                  <span class="version-chip">v${s.version}</span>
                  ${statusStamp(s.status)}
                </div>
              </div>
              <p class="letter-snippet mt-2">${esc(s.body)}</p>
              <div class="row row--between mt-2 text-xs muted">
                <span class="mono">${esc(s.id)}</span>
                <span>Updated ${esc(formatDate(s.updatedAt))}</span>
              </div>
            </article>
          `).join("")}
        </section>

        <aside class="margin-column" aria-label="Section editor and history">
          ${creating ? renderNewForm() : renderEditor(active)}
        </aside>
      </div>
    `;

    body.querySelectorAll("[data-sec-id]").forEach((el) => {
      const open = () => {
        creating = false;
        selectedId = el.dataset.secId;
        renderContent();
      };
      el.addEventListener("click", open);
      el.addEventListener("keydown", (e) => {
        if (e.key === "Enter" || e.key === " ") {
          e.preventDefault();
          open();
        }
      });
    });

    if (creating) bindNewForm();
    else if (active) bindEditor(active);
  }

  function renderNewForm() {
    return `
      <div class="sheet stack">
        <h2>New course section (Draft)</h2>
        <div class="field">
          <label class="field-label" for="sec-title">Section title</label>
          <input id="sec-title" class="input" type="text" placeholder="e.g., Collaboration & AI Policy">
        </div>
        <div class="field">
          <label class="field-label" for="sec-body">Approved facts</label>
          <textarea id="sec-body" class="textarea" placeholder="Write the exact rule students should receive..."></textarea>
        </div>
        <div class="row">
          <button type="button" class="btn btn--primary" id="create-sec-btn">Save as Draft</button>
          <button type="button" class="btn" id="cancel-create-btn">Cancel</button>
        </div>
      </div>
    `;
  }

  function bindNewForm() {
    document.getElementById("cancel-create-btn").addEventListener("click", () => {
      creating = false;
      renderContent();
    });
    document.getElementById("create-sec-btn").addEventListener("click", async () => {
      const title = document.getElementById("sec-title").value.trim();
      const bodyText = document.getElementById("sec-body").value.trim();
      if (!title || !bodyText) {
        showToast("Enter both a title and course facts.", { tone: "warn" });
        return;
      }
      try {
        const created = await api.createKnowledge({ title, body: bodyText });
        creating = false;
        selectedId = created.id;
        showToast("Draft section created.", { tone: "success" });
        await load();
      } catch (err) {
        showToast(err.message, { tone: "danger" });
      }
    });
  }

  function renderEditor(sec) {
    const isRetired = sec.status === "retired";
    return `
      <div class="sheet stack">
        <div class="row row--between">
          <span class="mono text-xs muted">${esc(sec.id)}</span>
          <div class="row">
            <span class="version-chip">v${sec.version}</span>
            ${statusStamp(sec.status)}
          </div>
        </div>

        <div class="field">
          <label class="field-label" for="sec-title">Section title</label>
          <input id="sec-title" class="input" type="text" value="${esc(sec.title)}" ${isRetired ? "disabled" : ""}>
        </div>

        <div class="field" style="margin-bottom:0;">
          <label class="field-label" for="sec-body">Course facts</label>
          <textarea id="sec-body" class="textarea" ${isRetired ? "disabled" : ""}>${esc(sec.body)}</textarea>
        </div>

        ${isRetired ? `
          <div class="callout">
            <strong>Retired section</strong>
            <p class="text-xs mt-2">This section is excluded from new answers, but its text and version ID remain readable for past decisions.</p>
          </div>
        ` : `
          <div class="row">
            ${sec.status === "draft" ? `
              <button type="button" class="btn" id="save-draft-btn">Save draft</button>
              <button type="button" class="btn btn--primary" id="publish-sec-btn">${icon("check")} Publish v${sec.version}</button>
            ` : `
              <button type="button" class="btn btn--primary" id="replace-sec-btn">${icon("edit")} Replace with v${sec.version + 1}</button>
            `}
            <button type="button" class="btn btn--danger" id="retire-sec-btn">${icon("x")} Retire</button>
          </div>
        `}

        ${sec.previousVersion ? `
          <div>
            <h3 class="text-sm mb-2">Current (v${sec.version}) vs Previous (v${sec.previousVersion.version})</h3>
            <div class="diff-grid">
              <div class="diff-pane">
                <div class="mono text-xs muted mb-2">Previous v${sec.previousVersion.version} (${esc(sec.previousVersion.status)})</div>
                ${esc(sec.previousVersion.body)}
              </div>
              <div class="diff-pane">
                <div class="mono text-xs muted mb-2">Current v${sec.version} (${esc(sec.status)})</div>
                ${esc(sec.body)}
              </div>
            </div>
          </div>
        ` : ""}

        <div>
          <h3 class="text-sm mb-2">Version history (read-only)</h3>
          <div class="stack stack--sm">
            ${sec.history.map((h) => `
              <div class="evidence-note">
                <div class="evidence-note-header">
                  <span class="version-chip">v${h.version}</span>
                  ${statusStamp(h.status)}
                  <span class="text-xs muted">${esc(formatDate(h.updatedAt))}</span>
                </div>
                <p class="text-xs">${esc(h.body)}</p>
              </div>
            `).join("")}
          </div>
        </div>
      </div>
    `;
  }

  function bindEditor(sec) {
    document.getElementById("save-draft-btn")?.addEventListener("click", async () => {
      const title = document.getElementById("sec-title").value;
      const bodyText = document.getElementById("sec-body").value;
      try {
        await api.updateKnowledgeDraft(sec.id, { title, body: bodyText });
        showToast("Draft saved.", { tone: "success" });
        await load();
      } catch (err) {
        showToast(err.message, { tone: "danger" });
      }
    });

    document.getElementById("publish-sec-btn")?.addEventListener("click", async () => {
      const ok = await confirmDialog({
        title: `Publish "${sec.title}" (v${sec.version})?`,
        body: "Published sections immediately become eligible evidence for new student drafts on both Gmail and WhatsApp.",
        confirmLabel: `Publish v${sec.version}`
      });
      if (!ok) return;
      try {
        await api.publishKnowledge(sec.id);
        showToast(`Published ${sec.id} v${sec.version}.`, { tone: "success" });
        await load();
      } catch (err) {
        showToast(err.message, { tone: "danger" });
      }
    });

    document.getElementById("replace-sec-btn")?.addEventListener("click", async () => {
      const title = document.getElementById("sec-title").value.trim();
      const bodyText = document.getElementById("sec-body").value.trim();
      const ok = await confirmDialog({
        title: `Replace with version ${sec.version + 1}?`,
        body: `Version ${sec.version} will be marked Superseded, and version ${sec.version + 1} will become the active published rule. Any queued stale drafts relying on v${sec.version} will be held for review.`,
        confirmLabel: `Publish v${sec.version + 1}`
      });
      if (!ok) return;
      try {
        const updated = await api.replaceKnowledge(sec.id, { title, body: bodyText });
        showToast(`Replaced with v${updated.version}.`, { tone: "success" });
        await load();
      } catch (err) {
        showToast(err.message, { tone: "danger" });
      }
    });

    document.getElementById("retire-sec-btn")?.addEventListener("click", async () => {
      const ok = await confirmDialog({
        title: `Retire "${sec.title}"?`,
        body: "Retired sections are excluded from future replies. Historical evidence IDs and past audit decisions remain readable.",
        confirmLabel: "Retire section",
        tone: "danger",
        destructive: true
      });
      if (!ok) return;
      try {
        await api.retireKnowledge(sec.id);
        showToast(`Retired ${sec.id}.`, { tone: "warn" });
        await load();
      } catch (err) {
        showToast(err.message, { tone: "danger" });
      }
    });
  }

  await load();
}
