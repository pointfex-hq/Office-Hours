import { api } from "../../api/client.js";
import { esc } from "../utils/dom.js";
import { icon } from "../ui/icons.js";
import { channelBadge } from "../ui/badges.js";
import { confirmDialog } from "../ui/dialog.js";
import { showToast } from "../ui/toast.js";
import { renderSkeleton, renderError } from "../ui/states.js";

export async function renderVoice(main) {
  let voiceState = null;

  main.innerHTML = `
    <div class="page-header">
      <div>
        <h1>Voice</h1>
        <p class="page-subtitle">Shape how replies sound on Gmail and WhatsApp. Draft edits update the preview only until you publish a new style version.</p>
      </div>
    </div>
    <div id="voice-body">${renderSkeleton(6)}</div>
  `;

  async function load() {
    const body = document.getElementById("voice-body");
    try {
      voiceState = await api.getVoice();
      renderContent();
    } catch (err) {
      body.innerHTML = renderError({ message: err.message });
      body.querySelector("[data-retry]")?.addEventListener("click", load);
    }
  }

  function renderSamplePreviews(draft) {
    const sampleFact = "Submit all problem sets as a single PDF exported from LaTeX or Markdown. Code appendices go in a .zip archive.";
    const greeting = (draft.greeting || "Hi {first_name},").replace("{first_name}", "Maya");
    const signOff = draft.signOff || "Best,\nDr. Vance";

    const emailText = draft.typicalLength === "detailed"
      ? `${greeting}\n\nThank you for checking on the submission format. ${sampleFact} Please make sure no .docx or Google Docs links are uploaded.\n\n${signOff}`
      : `${greeting}\n\n${sampleFact}\n\n${signOff}`;

    const chatGreeting = greeting.replace(",", " —");
    const chatText = draft.typicalLength === "brief"
      ? `${chatGreeting} PDF only for the writeup, plus a .zip for code.`
      : `${chatGreeting} Please submit a single PDF for the writeup and a .zip archive for code.`;

    return { emailText, chatText };
  }

  function renderContent() {
    const body = document.getElementById("voice-body");
    const d = voiceState.draft;
    const { emailText, chatText } = renderSamplePreviews(d);

    body.innerHTML = `
      <div class="desk-grid desk-grid--balanced">
        <section class="sheet stack" aria-label="Style guide editor">
          <div class="row row--between">
            <h2>Style guide</h2>
            <span class="version-chip">Published v${voiceState.publishedVersion}</span>
          </div>

          <details>
            <summary class="text-sm" style="cursor:pointer; font-weight:600;">Anonymized writing samples (${voiceState.samples.length}/10)</summary>
            <div class="field mt-2">
              <label class="field-label" for="voice-samples">One sample per line (up to 10)</label>
              <textarea id="voice-samples" class="textarea">${esc(voiceState.samples.join("\n"))}</textarea>
              <button type="button" class="btn btn--sm mt-2" id="propose-voice-btn">${icon("feather")} Propose style guide from samples</button>
            </div>
          </details>

          <div class="field">
            <label class="field-label" for="v-greeting">Greeting</label>
            <input id="v-greeting" class="input" type="text" value="${esc(d.greeting)}">
          </div>

          <div class="field">
            <label class="field-label" for="v-length">Typical length</label>
            <select id="v-length" class="select">
              <option value="brief" ${d.typicalLength === "brief" ? "selected" : ""}>Brief (1–2 sentences)</option>
              <option value="concise" ${d.typicalLength === "concise" ? "selected" : ""}>Concise (short paragraph)</option>
              <option value="detailed" ${d.typicalLength === "detailed" ? "selected" : ""}>Detailed (full explanation)</option>
            </select>
          </div>

          <div class="field">
            <label class="field-label" for="v-warmth">Warmth: <span class="mono" id="v-warmth-val">${d.warmth}</span></label>
            <input id="v-warmth" type="range" min="0" max="100" value="${d.warmth}">
          </div>

          <div class="field">
            <label class="field-label" for="v-direct">Directness: <span class="mono" id="v-direct-val">${d.directness}</span></label>
            <input id="v-direct" type="range" min="0" max="100" value="${d.directness}">
          </div>

          <div class="field">
            <label class="field-label" for="v-signoff">Sign-off</label>
            <textarea id="v-signoff" class="textarea" style="min-height:4.5rem;">${esc(d.signOff)}</textarea>
          </div>

          <div class="field">
            <label class="field-label" for="v-avoid">Phrases to avoid (comma-separated)</label>
            <input id="v-avoid" class="input" type="text" value="${esc((d.avoidPhrases || []).join(", "))}">
          </div>

          <div class="row">
            <button type="button" class="btn" id="save-voice-draft-btn">Save draft (preview only)</button>
            <button type="button" class="btn btn--primary" id="publish-voice-btn">${icon("check")} Publish v${voiceState.publishedVersion + 1}</button>
          </div>
        </section>

        <aside class="margin-column" aria-label="Live channel previews">
          <div class="sheet stack">
            <h2>Live channel preview</h2>
            <p class="text-xs muted">Draft changes appear here immediately without affecting live replies until you publish.</p>

            <div class="evidence-note">
              <div class="evidence-note-header">${channelBadge("gmail")}</div>
              <pre id="preview-email-text" style="white-space:pre-wrap; font-family:var(--font-sans); margin:0;">${esc(emailText)}</pre>
            </div>

            <div class="evidence-note">
              <div class="evidence-note-header">${channelBadge("whatsapp")}</div>
              <pre id="preview-chat-text" style="white-space:pre-wrap; font-family:var(--font-sans); margin:0;">${esc(chatText)}</pre>
            </div>
          </div>
        </aside>
      </div>
    `;

    const syncLive = () => {
      const updated = {
        greeting: document.getElementById("v-greeting").value,
        typicalLength: document.getElementById("v-length").value,
        warmth: Number(document.getElementById("v-warmth").value),
        directness: Number(document.getElementById("v-direct").value),
        signOff: document.getElementById("v-signoff").value,
        avoidPhrases: document.getElementById("v-avoid").value.split(",").map((s) => s.trim()).filter(Boolean)
      };
      document.getElementById("v-warmth-val").textContent = updated.warmth;
      document.getElementById("v-direct-val").textContent = updated.directness;
      const next = renderSamplePreviews(updated);
      document.getElementById("preview-email-text").textContent = next.emailText;
      document.getElementById("preview-chat-text").textContent = next.chatText;
      return updated;
    };

    ["v-greeting", "v-length", "v-warmth", "v-direct", "v-signoff", "v-avoid"].forEach((id) => {
      document.getElementById(id).addEventListener("input", syncLive);
    });

    document.getElementById("propose-voice-btn").addEventListener("click", async () => {
      const samples = document.getElementById("voice-samples").value.split("\n").map((s) => s.trim()).filter(Boolean);
      try {
        voiceState = await api.proposeVoice(samples);
        showToast("Proposed style guide from your samples (saved as draft).", { tone: "info" });
        renderContent();
      } catch (err) {
        showToast(err.message, { tone: "danger" });
      }
    });

    document.getElementById("save-voice-draft-btn").addEventListener("click", async () => {
      const draft = syncLive();
      try {
        voiceState = await api.saveVoiceDraft(draft);
        showToast("Voice draft saved. Preview only — not yet published.", { tone: "info" });
      } catch (err) {
        showToast(err.message, { tone: "danger" });
      }
    });

    document.getElementById("publish-voice-btn").addEventListener("click", async () => {
      const draft = syncLive();
      const ok = await confirmDialog({
        title: `Publish style guide v${voiceState.publishedVersion + 1}?`,
        body: "All new drafts on Gmail and WhatsApp will use this published voice.",
        confirmLabel: `Publish v${voiceState.publishedVersion + 1}`
      });
      if (!ok) return;
      try {
        await api.saveVoiceDraft(draft);
        voiceState = await api.publishVoice();
        showToast(`Published style guide v${voiceState.publishedVersion}.`, { tone: "success" });
        renderContent();
      } catch (err) {
        showToast(err.message, { tone: "danger" });
      }
    });
  }

  await load();
}
