import { esc } from "../utils/dom.js";
import { icon } from "./icons.js";

function getFocusable(container) {
  return Array.from(
    container.querySelectorAll('a[href], button:not(:disabled), input:not(:disabled), select:not(:disabled), textarea:not(:disabled), [tabindex]:not([tabindex="-1"])')
  );
}

function setupModalFocus(panel, onClose) {
  const opener = document.activeElement;
  const focusable = getFocusable(panel);
  if (focusable.length) {
    focusable[0].focus();
  } else {
    panel.setAttribute("tabindex", "-1");
    panel.focus();
  }

  const onKeyDown = (e) => {
    if (e.key === "Escape") {
      e.preventDefault();
      onClose();
      return;
    }
    if (e.key === "Tab") {
      const list = getFocusable(panel);
      if (!list.length) return;
      const first = list[0];
      const last = list[list.length - 1];
      if (e.shiftKey && document.activeElement === first) {
        e.preventDefault();
        last.focus();
      } else if (!e.shiftKey && document.activeElement === last) {
        e.preventDefault();
        first.focus();
      }
    }
  };

  document.addEventListener("keydown", onKeyDown);
  return () => {
    document.removeEventListener("keydown", onKeyDown);
    if (opener && typeof opener.focus === "function") {
      opener.focus();
    }
  };
}

export function confirmDialog({
  title,
  body,
  confirmLabel = "Confirm",
  cancelLabel = "Cancel",
  tone = "primary",
  destructive = false,
  inputLabel = null,
  inputPlaceholder = ""
}) {
  return new Promise((resolve) => {
    const root = document.getElementById("dialog-root");
    const role = destructive ? "alertdialog" : "dialog";
    const titleId = `dlg-title-${Date.now()}`;
    const descId = `dlg-desc-${Date.now()}`;

    root.innerHTML = `
      <div class="dialog-backdrop" data-backdrop>
        <div class="dialog-panel" role="${role}" aria-modal="true" aria-labelledby="${titleId}" aria-describedby="${descId}">
          <div class="row row--between mb-2">
            <h2 id="${titleId}">${esc(title)}</h2>
            <button type="button" class="btn btn--ghost btn--sm" data-cancel aria-label="Close dialog">${icon("x")}</button>
          </div>
          <p id="${descId}" class="text-sm">${esc(body)}</p>
          ${inputLabel ? `
            <div class="field mt-4">
              <label class="field-label" for="dlg-input">${esc(inputLabel)}</label>
              <input id="dlg-input" class="input" type="text" placeholder="${esc(inputPlaceholder)}">
            </div>
          ` : ""}
          <div class="dialog-actions">
            <button type="button" class="btn" data-cancel>${esc(cancelLabel)}</button>
            <button type="button" class="btn btn--${tone}" data-confirm>${esc(confirmLabel)}</button>
          </div>
        </div>
      </div>
    `;

    const panel = root.querySelector(".dialog-panel");
    const cleanupFocus = setupModalFocus(panel, () => finish(false));

    function finish(confirmed) {
      const val = inputLabel ? root.querySelector("#dlg-input")?.value ?? "" : null;
      cleanupFocus();
      root.innerHTML = "";
      resolve(confirmed ? (inputLabel ? { confirmed: true, value: val } : true) : false);
    }

    root.querySelectorAll("[data-cancel]").forEach((b) => b.addEventListener("click", () => finish(false)));
    root.querySelector("[data-confirm]").addEventListener("click", () => finish(true));
    root.querySelector("[data-backdrop]").addEventListener("click", (e) => {
      if (e.target.hasAttribute("data-backdrop")) finish(false);
    });
  });
}

export function openDrawer({ title, bodyHtml }) {
  const root = document.getElementById("dialog-root");
  const titleId = `drw-title-${Date.now()}`;
  root.innerHTML = `
    <div class="drawer-backdrop" data-backdrop>
      <div class="drawer-panel" role="dialog" aria-modal="true" aria-labelledby="${titleId}">
        <div class="sheet-header">
          <h2 id="${titleId}">${esc(title)}</h2>
          <button type="button" class="btn btn--ghost btn--sm" data-close aria-label="Close drawer">${icon("x")} Close</button>
        </div>
        <div class="drawer-body">${bodyHtml}</div>
      </div>
    </div>
  `;

  const panel = root.querySelector(".drawer-panel");
  const close = () => {
    cleanupFocus();
    root.innerHTML = "";
  };
  const cleanupFocus = setupModalFocus(panel, close);

  root.querySelector("[data-close]").addEventListener("click", close);
  root.querySelector("[data-backdrop]").addEventListener("click", (e) => {
    if (e.target.hasAttribute("data-backdrop")) close();
  });
  return close;
}
