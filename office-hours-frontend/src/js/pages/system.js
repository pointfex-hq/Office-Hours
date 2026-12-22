import { esc } from "../utils/dom.js";

export function renderNotFound(main, route) {
  main.innerHTML = `
    <div class="state-box">
      <h1>Page not found (404)</h1>
      <p class="muted text-sm mt-2">No correspondence desk route matches <code>${esc(route)}</code>.</p>
      <a class="btn btn--primary mt-4" href="#/desk">Return to Desk</a>
    </div>
  `;
}
