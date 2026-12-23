/**
 * Single source of truth for API endpoint paths and field mappings.
 * Change paths here to align with the Django backend without touching page code.
 *
 * Owners:
 * - Auth / Access: Hafizur
 * - Knowledge / Style / Preview: Hafizur
 * - Review Queue / Approvals / Dispatch: Rahid
 * - Channels / Receipts / Reconciliation: Alvi
 */

export const ENDPOINTS = {
  // Auth (Owner: Hafizur)
  authSession: "/auth/session/",
  authLogin: "/auth/login/",
  authLogout: "/auth/logout/",

  // Desk & Global Pause (Owners: Rahid, Alvi)
  deskSummary: "/desk/summary/",
  globalPause: "/controls/pause/",

  // Letters / Review Queue (Owner: Rahid)
  lettersList: "/letters/",
  letterDetail: (id) => `/letters/${encodeURIComponent(id)}/`,
  letterEditDraft: (id) => `/letters/${encodeURIComponent(id)}/draft/`,
  letterApprove: (id) => `/letters/${encodeURIComponent(id)}/approve/`,
  letterDismiss: (id) => `/letters/${encodeURIComponent(id)}/dismiss/`,
  letterTakeover: (id) => `/letters/${encodeURIComponent(id)}/takeover/`,

  // Knowledge Sections (Owner: Hafizur)
  knowledgeList: "/knowledge/sections/",
  knowledgeCreate: "/knowledge/sections/",
  knowledgeUpdateDraft: (id) => `/knowledge/sections/${encodeURIComponent(id)}/`,
  knowledgePublish: (id) => `/knowledge/sections/${encodeURIComponent(id)}/publish/`,
  knowledgeReplace: (id) => `/knowledge/sections/${encodeURIComponent(id)}/replace/`,
  knowledgeRetire: (id) => `/knowledge/sections/${encodeURIComponent(id)}/retire/`,
  knowledgeAskTest: "/knowledge/test-retrieve/",

  // Voice / Style Guide (Owner: Hafizur)
  voiceGet: "/voice/",
  voicePropose: "/voice/propose/",
  voiceSaveDraft: "/voice/draft/",
  voicePublish: "/voice/publish/",

  // Channel Preview (Owner: Hafizur)
  previewRun: "/preview/",

  // Channels & Delegation Policy (Owners: Alvi, Rahid)
  channelsList: "/channels/",
  channelUpdatePolicy: (channel) => `/channels/${encodeURIComponent(channel)}/policy/`,
  channelPause: (channel) => `/channels/${encodeURIComponent(channel)}/pause/`,
  channelConnect: (channel) => `/channels/${encodeURIComponent(channel)}/connect/`,
  channelDisconnect: (channel) => `/channels/${encodeURIComponent(channel)}/disconnect/`,

  // Outcomes & Reconciliation (Owners: Rahid, Alvi)
  outcomesList: "/outcomes/",
  outcomeReconcile: (attemptId) => `/outcomes/${encodeURIComponent(attemptId)}/reconcile/`,

  // Settings (Owner: Hafizur)
  settingsGet: "/settings/"
};
