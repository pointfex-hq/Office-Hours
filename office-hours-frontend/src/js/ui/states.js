import { esc } from "../utils/dom.js";
import { icon } from "./icons.js";

export function renderSkeleton(lines = 4) {
  return `
    <div class="sheet stack" role="status" aria-busy="true" aria-label="Loading content">
      ${Array.from({ length: lines }, (_, i) => `
        <div class="skeleton" style="width: ${92 - (i % 3) * 14}%"></div>
      `).join("")}
    </div>
  `;
}

export function renderEmpty({ title, body, actionLabel = "", actionHref = "" }) {
  return `
    <div class="state-box">
      <h3>${esc(title)}</h3>
      <p class="muted text-sm">${esc(body)}</p>
      ${actionLabel && actionHref ? `<a class="btn mt-2" href="${esc(actionHref)}">${esc(actionLabel)}</a>` : ""}
    </div>
  `;
}

export function renderError({ title = "Could not load this view", message, onRetryAttr = "data-retry" }) {
  return `
    <div class="callout callout--danger" role="alert">
      <div class="row row--between">
        <div>
          <strong>${icon("alert")} ${esc(title)}</strong>
          <p class="text-sm mt-2">${esc(message || "An unexpected error occurred. Check your connection and try again.")}</p>
        </div>
        <button type="button" class="btn btn--sm" ${onRetryAttr}>${icon("refresh")} Try again</button>
      </div>
    </div>
  `;
}
