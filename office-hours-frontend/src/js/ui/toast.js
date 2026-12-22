import { esc } from "../utils/dom.js";
import { icon } from "./icons.js";

let toastCounter = 0;

export function showToast(message, { tone = "info", duration = 4500 } = {}) {
  const region = document.getElementById("toast-region");
  if (!region) return;

  const id = `toast-${++toastCounter}`;
  const toast = document.createElement("div");
  toast.id = id;
  toast.className = `toast toast--${tone}`;
  toast.setAttribute("role", "status");
  toast.innerHTML = `
    <div>${esc(message)}</div>
    <button type="button" class="btn btn--ghost btn--sm" aria-label="Dismiss notification">${icon("x")}</button>
  `;

  const remove = () => {
    if (toast.parentNode) toast.parentNode.removeChild(toast);
  };

  toast.querySelector("button").addEventListener("click", remove);
  region.appendChild(toast);

  if (duration > 0) {
    setTimeout(remove, duration);
  }
}
