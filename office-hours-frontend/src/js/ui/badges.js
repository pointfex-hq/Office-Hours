import { icon } from "./icons.js";
import { esc } from "../utils/dom.js";

export function channelBadge(channel) {
  if (channel === "gmail") {
    return `<span class="channel-badge channel-badge--gmail">${icon("mail")} <span>EMAIL</span></span>`;
  }
  return `<span class="channel-badge channel-badge--whatsapp">${icon("chat")} <span>CHAT</span></span>`;
}

const STAMP_MAP = {
  held: { cls: "held", ico: "clock", text: "HELD" },
  approved: { cls: "approved", ico: "check", text: "APPROVED" },
  auto_sent: { cls: "auto-sent", ico: "check", text: "AUTO-SENT" },
  queued: { cls: "queued", ico: "clock", text: "QUEUED" },
  accepted: { cls: "accepted", ico: "check", text: "ACCEPTED" },
  delivered: { cls: "delivered", ico: "check", text: "DELIVERED" },
  failed: { cls: "failed", ico: "alert", text: "FAILED" },
  unknown: { cls: "unknown", ico: "question", text: "UNKNOWN" },
  dismissed: { cls: "dismissed", ico: "x", text: "DISMISSED" },
  taken_over: { cls: "taken-over", ico: "user", text: "TAKEN OVER" },
  paused: { cls: "paused", ico: "pause", text: "PAUSED" },
  revoked: { cls: "revoked", ico: "alert", text: "REVOKED" },
  pending_approval: { cls: "unknown", ico: "clock", text: "PENDING" },
  disconnected: { cls: "dismissed", ico: "x", text: "DISCONNECTED" },
  connected: { cls: "approved", ico: "check", text: "CONNECTED" },
  draft: { cls: "draft", ico: "edit", text: "DRAFT" },
  published: { cls: "approved", ico: "check", text: "PUBLISHED" },
  superseded: { cls: "superseded", ico: "book", text: "SUPERSEDED" },
  retired: { cls: "retired", ico: "x", text: "RETIRED" },
  suppressed: { cls: "dismissed", ico: "x", text: "SUPPRESSED" },
  not_observable: { cls: "dismissed", ico: "eye-off", text: "NOT OBSERVABLE" }
};

export function statusStamp(status) {
  const cfg = STAMP_MAP[status] || { cls: "draft", ico: "clock", text: String(status || "UNKNOWN").toUpperCase() };
  return `<span class="stamp stamp--${cfg.cls}">${icon(cfg.ico)} <span>${esc(cfg.text)}</span></span>`;
}
