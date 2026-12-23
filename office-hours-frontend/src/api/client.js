import { ENDPOINTS } from "./endpoints.js";
import { mockApi } from "./mock.js";

function getConfig() {
  return window.__OFFICE_HOURS_CONFIG__ || {
    BASE_PATH: ".",
    API_MODE: "mock",
    API_BASE_URL: "/api/v1"
  };
}

function getCookie(name) {
  const match = document.cookie.match(new RegExp(`(^|;\\s*)${name}=([^;]*)`));
  return match ? decodeURIComponent(match[2]) : "";
}

async function liveRequest(path, { method = "GET", body } = {}) {
  const { API_BASE_URL } = getConfig();
  const headers = { Accept: "application/json" };
  if (body !== undefined) {
    headers["Content-Type"] = "application/json";
  }
  if (!["GET", "HEAD", "OPTIONS"].includes(method.toUpperCase())) {
    const csrf = getCookie("csrftoken");
    if (csrf) headers["X-CSRFToken"] = csrf;
  }

  const res = await fetch(`${API_BASE_URL}${path}`, {
    method,
    credentials: "include",
    headers,
    body: body !== undefined ? JSON.stringify(body) : undefined
  });

  if (res.status === 401) {
    window.location.hash = "#/signin?reason=expired";
    const err = new Error("Your session has expired. Please sign in again.");
    err.status = 401;
    throw err;
  }

  let data = null;
  try {
    data = await res.json();
  } catch {
    data = null;
  }

  if (!res.ok) {
    const message =
      (data && (data.detail || data.error || data.message)) ||
      (res.status === 403
        ? "You do not have permission to perform this action."
        : res.status === 409
          ? "This item changed while you were reviewing it. Refresh and review again."
          : `Request failed (${res.status}).`);
    const err = new Error(message);
    err.status = res.status;
    err.data = data;
    throw err;
  }
  return data;
}

const liveApi = {
  getSession: () => liveRequest(ENDPOINTS.authSession),
  login: (creds) => liveRequest(ENDPOINTS.authLogin, { method: "POST", body: creds }),
  logout: () => liveRequest(ENDPOINTS.authLogout, { method: "POST" }),
  getDeskSummary: () => liveRequest(ENDPOINTS.deskSummary),
  setGlobalPause: (paused) => liveRequest(ENDPOINTS.globalPause, { method: "POST", body: { paused } }),
  listLetters: (filters = {}) => {
    const qs = new URLSearchParams(filters).toString();
    return liveRequest(`${ENDPOINTS.lettersList}${qs ? `?${qs}` : ""}`);
  },
  getLetter: (id) => liveRequest(ENDPOINTS.letterDetail(id)),
  editLetterDraft: (id, draftBody) => liveRequest(ENDPOINTS.letterEditDraft(id), { method: "PATCH", body: { draftBody } }),
  approveLetter: (id, revision) => liveRequest(ENDPOINTS.letterApprove(id), { method: "POST", body: { revision } }),
  dismissLetter: (id, note) => liveRequest(ENDPOINTS.letterDismiss(id), { method: "POST", body: { note } }),
  takeoverLetter: (id) => liveRequest(ENDPOINTS.letterTakeover(id), { method: "POST" }),
  listKnowledge: () => liveRequest(ENDPOINTS.knowledgeList),
  createKnowledge: (data) => liveRequest(ENDPOINTS.knowledgeCreate, { method: "POST", body: data }),
  updateKnowledgeDraft: (id, data) => liveRequest(ENDPOINTS.knowledgeUpdateDraft(id), { method: "PATCH", body: data }),
  publishKnowledge: (id) => liveRequest(ENDPOINTS.knowledgePublish(id), { method: "POST" }),
  replaceKnowledge: (id, data) => liveRequest(ENDPOINTS.knowledgeReplace(id), { method: "POST", body: data }),
  retireKnowledge: (id) => liveRequest(ENDPOINTS.knowledgeRetire(id), { method: "POST" }),
  askKnowledgeTest: (question) => liveRequest(ENDPOINTS.knowledgeAskTest, { method: "POST", body: { question } }),
  getVoice: () => liveRequest(ENDPOINTS.voiceGet),
  proposeVoice: (samples) => liveRequest(ENDPOINTS.voicePropose, { method: "POST", body: { samples } }),
  saveVoiceDraft: (draft) => liveRequest(ENDPOINTS.voiceSaveDraft, { method: "PATCH", body: draft }),
  publishVoice: () => liveRequest(ENDPOINTS.voicePublish, { method: "POST" }),
  runPreview: (question) => liveRequest(ENDPOINTS.previewRun, { method: "POST", body: { question } }),
  listChannels: () => liveRequest(ENDPOINTS.channelsList),
  updateChannelPolicy: (channel, updates) => liveRequest(ENDPOINTS.channelUpdatePolicy(channel), { method: "PATCH", body: updates }),
  pauseChannel: (channel, paused) => liveRequest(ENDPOINTS.channelPause(channel), { method: "POST", body: { paused } }),
  connectChannel: (channel) => liveRequest(ENDPOINTS.channelConnect(channel), { method: "POST" }),
  disconnectChannel: (channel) => liveRequest(ENDPOINTS.channelDisconnect(channel), { method: "POST" }),
  listOutcomes: (filters = {}) => {
    const qs = new URLSearchParams(filters).toString();
    return liveRequest(`${ENDPOINTS.outcomesList}${qs ? `?${qs}` : ""}`);
  },
  reconcileOutcome: (attemptId, resolution) => liveRequest(ENDPOINTS.outcomeReconcile(attemptId), { method: "POST", body: { resolution } }),
  getSettings: () => liveRequest(ENDPOINTS.settingsGet)
};

export function isMockMode() {
  return getConfig().API_MODE === "mock";
}

export const api = new Proxy({}, {
  get(_target, prop) {
    const impl = isMockMode() ? mockApi : liveApi;
    if (typeof impl[prop] === "function") {
      return impl[prop].bind(impl);
    }
    return undefined;
  }
});
