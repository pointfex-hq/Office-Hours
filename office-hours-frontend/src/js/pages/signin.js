import { api } from "../../api/client.js";
import { store } from "../store.js";
import { esc } from "../utils/dom.js";
import { icon } from "../ui/icons.js";
import { showToast } from "../ui/toast.js";

export async function renderSignin(main, { query }) {
  const expired = query.get("reason") === "expired";

  main.innerHTML = `
    <div class="signin-wrap">
      <div class="sheet">
        <div class="sheet-header">
          <div>
            <h1>Sign in to Office Hours</h1>
            <p class="page-subtitle">Private correspondence desk for CS 204. Only the course instructor may access student drafts and channel controls.</p>
          </div>
        </div>

        ${expired ? `
          <div class="callout callout--warn mb-4" role="alert">
            <strong>${icon("clock")} Session expired</strong>
            <p class="text-sm mt-2">Your previous session timed out. Sign in again to continue reviewing drafts.</p>
          </div>
        ` : ""}

        <div id="signin-error" class="callout callout--danger mb-4" role="alert" hidden></div>

        <form id="signin-form" novalidate>
          <div class="field">
            <label class="field-label" for="signin-email">Instructor email</label>
            <input id="signin-email" name="email" type="email" class="input" autocomplete="username" value="elena.vance@university.edu" required>
            <span class="field-error" id="signin-email-err" hidden></span>
          </div>

          <div class="field">
            <label class="field-label" for="signin-password">Password</label>
            <div class="input-group">
              <input id="signin-password" name="password" type="password" class="input" autocomplete="current-password" required>
              <button type="button" class="btn" id="toggle-pw-btn" aria-pressed="false" aria-label="Show password">
                ${icon("eye")}
              </button>
            </div>
            <span class="field-hint">Demo mock password: <code>officehours2026</code></span>
            <span class="field-error" id="signin-pw-err" hidden></span>
          </div>

          <button type="submit" class="btn btn--primary" id="signin-submit" style="width: 100%;">
            <span>Open Correspondence Desk</span>
            ${icon("arrow-right")}
          </button>
        </form>
      </div>
    </div>
  `;

  const form = document.getElementById("signin-form");
  const emailEl = document.getElementById("signin-email");
  const pwEl = document.getElementById("signin-password");
  const toggleBtn = document.getElementById("toggle-pw-btn");
  const errBox = document.getElementById("signin-error");
  const submitBtn = document.getElementById("signin-submit");

  toggleBtn.addEventListener("click", () => {
    const show = pwEl.type === "password";
    pwEl.type = show ? "text" : "password";
    toggleBtn.setAttribute("aria-pressed", show ? "true" : "false");
    toggleBtn.setAttribute("aria-label", show ? "Hide password" : "Show password");
    toggleBtn.innerHTML = show ? icon("eye-off") : icon("eye");
  });

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    errBox.hidden = true;
    const email = emailEl.value.trim();
    const password = pwEl.value;

    const emailErr = document.getElementById("signin-email-err");
    const pwErr = document.getElementById("signin-pw-err");
    emailErr.hidden = Boolean(email);
    emailErr.textContent = email ? "" : "Enter your instructor email.";
    emailEl.setAttribute("aria-invalid", email ? "false" : "true");

    pwErr.hidden = Boolean(password);
    pwErr.textContent = password ? "" : "Enter your password.";
    pwEl.setAttribute("aria-invalid", password ? "false" : "true");

    if (!email || !password) return;

    submitBtn.disabled = true;
    submitBtn.setAttribute("aria-busy", "true");
    submitBtn.textContent = "Signing in...";

    try {
      const session = await api.login({ email, password });
      store.set({ session });
      showToast("Signed in to the Correspondence Desk.", { tone: "success" });
      window.location.hash = "#/desk";
    } catch (err) {
      errBox.hidden = false;
      errBox.innerHTML = `<strong>${icon("alert")} Could not sign in</strong><p class="text-sm mt-2">${esc(err.message)}</p>`;
      submitBtn.disabled = false;
      submitBtn.removeAttribute("aria-busy");
      submitBtn.innerHTML = `<span>Open Correspondence Desk</span> ${icon("arrow-right")}`;
    }
  });
}
