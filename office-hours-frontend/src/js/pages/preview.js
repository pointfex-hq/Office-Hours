import { api } from "../../api/client.js";
import { esc } from "../utils/dom.js";
import { icon } from "../ui/icons.js";
import { channelBadge, statusStamp } from "../ui/badges.js";

export async function renderPreview(main) {
  main.innerHTML = `
    <div class="page-header">
      <div>
        <h1>Channel Preview</h1>
        <p class="page-subtitle">Test one student question across Gmail and WhatsApp side by side before enabling Auto-send.</p>
      </div>
    </div>

    <div class="sheet mb-4">
      <form id="preview-form" class="input-group">
        <label class="sr-only" for="preview-question">Sample student question</label>
        <input id="preview-question" class="input" type="text" value="Which file format should we submit for Problem Set 3?" placeholder="Enter a student question...">
        <button type="submit" class="btn btn--primary" id="preview-run-btn">${icon("eye")} Preview both channels</button>
      </form>
    </div>

    <div id="preview-result" aria-live="polite"></div>
  `;

  const form = document.getElementById("preview-form");
  const out = document.getElementById("preview-result");

  async function run(question) {
    out.innerHTML = `<div class="sheet"><p class="text-sm muted">Generating Email and Chat previews...</p></div>`;
    try {
      const res = await api.runPreview(question);
      out.innerHTML = `
        <div class="stack">
          <div class="sheet">
            <div class="row row--between">
              <div>
                <strong>Matched evidence:</strong>
                ${res.section
                  ? `${esc(res.section.title)} <span class="version-chip">v${res.section.version}</span> <span class="mono text-xs muted">${esc(res.section.id)}</span>`
                  : `<span class="muted">None (would be held)</span>`}
              </div>
              <span class="version-chip">Voice v${res.voiceVersion}</span>
            </div>
          </div>

          <div class="preview-split">
            <article class="letter-card stack">
              <div class="row row--between">
                ${channelBadge("gmail")}
                ${statusStamp(res.email.wouldAutoSend ? "auto_sent" : "held")}
              </div>
              <p class="text-xs muted">${esc(res.email.reason)}</p>
              <div class="sheet sheet--deep" style="white-space:pre-wrap;">${esc(res.email.draft)}</div>
            </article>

            <article class="letter-card stack">
              <div class="row row--between">
                ${channelBadge("whatsapp")}
                ${statusStamp(res.whatsapp.wouldAutoSend ? "auto_sent" : "held")}
              </div>
              <p class="text-xs muted">${esc(res.whatsapp.reason)}</p>
              <div class="sheet sheet--deep" style="white-space:pre-wrap;">${esc(res.whatsapp.draft)}</div>
            </article>
          </div>
        </div>
      `;
    } catch (err) {
      out.innerHTML = `<div class="callout callout--danger" role="alert">${esc(err.message)}</div>`;
    }
  }

  form.addEventListener("submit", (e) => {
    e.preventDefault();
    const q = document.getElementById("preview-question").value.trim();
    if (q) run(q);
  });

  await run(document.getElementById("preview-question").value.trim());
}
