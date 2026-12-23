import { api, isMockMode } from "../../api/client.js";
import { esc } from "../utils/dom.js";
import { showToast } from "../ui/toast.js";

const SCENARIOS = [
  { id: "default", label: "Default pilot fixtures (12 messages, 7 outcomes)" },
  { id: "auto_send_ready", label: "Auto-send enabled on both channels" },
  { id: "revoked_gmail", label: "Revoked Gmail credential" },
  { id: "stale_approval", label: "Stale approval / evidence updated" },
  { id: "session_expired", label: "Session expired (triggers 401 redirect)" },
  { id: "empty", label: "Empty queues (0 letters, 0 outcomes)" },
  { id: "slow_network", label: "Slow network (1.6s latency)" },
  { id: "api_failure", label: "API failure (503 errors)" }
];

export async function renderDev(main) {
  if (!isMockMode()) {
    main.innerHTML = `<div class="callout callout--danger">Dev Fixture Switcher is disabled in live API mode.</div>`;
    return;
  }

  const devState = await api.getDevState();
  let timerStart = null;

  main.innerHTML = `
    <div class="page-header">
      <div>
        <h1>Dev Fixture Switcher</h1>
        <p class="page-subtitle">Mock-mode only. Switch scenarios for demos, AT-07 timing, and Playwright tests.</p>
      </div>
      <div class="page-actions">
        <button type="button" class="btn btn--danger" id="dev-reset-btn">Reset all fixtures</button>
      </div>
    </div>

    <div class="desk-grid desk-grid--balanced">
      <section class="sheet stack">
        <h2>Scenarios</h2>
        <p class="text-xs muted">Active scenario: <strong class="mono">${esc(devState.activeScenario)}</strong> · Network: <strong class="mono">${esc(devState.networkProfile)}</strong></p>
        <div class="stack stack--sm">
          ${SCENARIOS.map((s) => `
            <button type="button" class="btn ${devState.activeScenario === s.id ? "btn--secondary" : ""}" data-scenario="${esc(s.id)}">
              ${esc(s.label)}
            </button>
          `).join("")}
        </div>
      </section>

      <aside class="margin-column">
        <div class="sheet stack">
          <h2>AT-07 Latency Helper</h2>
          <p class="text-xs muted">Stamp provider visibility time, then stamp when the draft/review appears in the portal (target: ≤ 90s).</p>
          <div class="row">
            <button type="button" class="btn" id="at07-start">Stamp provider visible</button>
            <button type="button" class="btn btn--primary" id="at07-stop" disabled>Stamp portal visible</button>
          </div>
          <div id="at07-log" class="mono text-xs muted" aria-live="polite">Ready.</div>
        </div>
      </aside>
    </div>
  `;

  main.querySelectorAll("[data-scenario]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      await api.applyScenario(btn.dataset.scenario);
      showToast(`Loaded scenario: ${btn.dataset.scenario}`, { tone: "info" });
      renderDev(main);
    });
  });

  document.getElementById("dev-reset-btn").addEventListener("click", async () => {
    await api.resetFixtures();
    showToast("Fixtures reset to default.", { tone: "success" });
    renderDev(main);
  });

  const startBtn = document.getElementById("at07-start");
  const stopBtn = document.getElementById("at07-stop");
  const logEl = document.getElementById("at07-log");

  startBtn.addEventListener("click", () => {
    timerStart = performance.now();
    stopBtn.disabled = false;
    logEl.textContent = `Provider visible stamped at ${new Date().toLocaleTimeString()}. Waiting for portal...`;
  });

  stopBtn.addEventListener("click", () => {
    if (!timerStart) return;
    const elapsedSec = ((performance.now() - timerStart) / 1000).toFixed(2);
    stopBtn.disabled = true;
    logEl.textContent = `Elapsed: ${elapsedSec}s (${Number(elapsedSec) <= 90 ? "PASS ≤ 90s" : "EXCEEDED 90s"})`;
  });
}
