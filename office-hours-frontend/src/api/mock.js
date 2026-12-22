const STORAGE_KEY = "office_hours_mock_v1";

const DEFAULT_SETTINGS = {
  ownerName: "Dr. Elena Vance",
  ownerEmail: "elena.vance@university.edu",
  courseCode: "CS 204 — Algorithms & Data Structures",
  pilotWindow: "10-day pilot (1 instructor, 1 course, 2 channels)",
  retention: {
    bodiesAndDraftsDays: 30,
    redactedAuditDays: 90,
    note: "Proposed retention: 30 days for message bodies/drafts and 90 days for redacted audit events. Confirm with the instructor before live use."
  },
  modelBudget: {
    provider: "Hosted Model Adapter (Python)",
    dailyCapUsd: 15.0,
    usedUsd: 2.4,
    dataTerms: "Zero retention on API boundary; only selected text, approved excerpts and style guide cross the boundary."
  },
  sessionTimeoutMinutes: 60
};

let memoryCache = null;

function getBasePath() {
  return (window.__OFFICE_HOURS_CONFIG__ && window.__OFFICE_HOURS_CONFIG__.BASE_PATH) || ".";
}

async function fetchJson(relPath) {
  const res = await fetch(`${getBasePath()}/src/api/fixtures/${relPath}`);
  if (!res.ok) throw new Error(`Failed to load fixture ${relPath}: ${res.status}`);
  return res.json();
}

function normalizeMessageTimestamps(messages) {
  const now = Date.now();
  return messages.map((m) => {
    if (typeof m.hoursAgo === "number") {
      return {
        ...m,
        receivedAt: new Date(now - m.hoursAgo * 3600 * 1000).toISOString()
      };
    }
    return m;
  });
}

async function loadInitialState() {
  const [channels, knowledge, voice, rawMessages, outcomes] = await Promise.all([
    fetchJson("channels.json"),
    fetchJson("knowledge.json"),
    fetchJson("voice.json"),
    fetchJson("messages.json"),
    fetchJson("outcomes.json")
  ]);

  return {
    session: { authenticated: false, user: null, expired: false },
    globalPaused: false,
    networkProfile: "normal", // normal | slow | error
    activeScenario: "default",
    channels,
    knowledge,
    voice,
    messages: normalizeMessageTimestamps(rawMessages),
    outcomes,
    settings: DEFAULT_SETTINGS
  };
}

async function getState() {
  if (memoryCache) return memoryCache;
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (raw) {
      memoryCache = JSON.parse(raw);
      return memoryCache;
    }
  } catch {
    // ignore storage errors
  }
  memoryCache = await loadInitialState();
  saveState(memoryCache);
  return memoryCache;
}

function saveState(state) {
  memoryCache = state;
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(state));
  } catch {
    // ignore storage quota errors
  }
}

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

async function simulateNetwork(state) {
  if (state.networkProfile === "slow") {
    await sleep(1600);
  } else {
    const delay = 200 + Math.floor(Math.random() * 250);
    await sleep(delay);
  }
  if (state.networkProfile === "error") {
    const err = new Error("Simulated network/server error (503). Reset network profile in /#/dev or retry.");
    err.status = 503;
    throw err;
  }
}

function requireAuth(state) {
  if (state.session?.expired) {
    const err = new Error("Your session has expired. Please sign in again.");
    err.status = 401;
    err.code = "session_expired";
    throw err;
  }
  if (!state.session?.authenticated) {
    const err = new Error("Authentication required.");
    err.status = 401;
    err.code = "unauthenticated";
    throw err;
  }
}

function computeWhatsAppWindow(receivedAtIso) {
  const receivedMs = new Date(receivedAtIso).getTime();
  const cutoffMs = receivedMs + 24 * 3600 * 1000;
  const remainingMs = cutoffMs - Date.now();
  return {
    isOpen: remainingMs > 0,
    remainingMs,
    cutoffAt: new Date(cutoffMs).toISOString()
  };
}

function buildDraftForChannel(question, channel, section, voice) {
  const pub = voice.published;
  const greeting = pub.greeting.replace("{first_name}", "there");
  const core = section
    ? section.body
    : "I did not find an approved course section matching this question, so it will be held for instructor review.";
  if (channel === "whatsapp") {
    const shortCore = core.length > 180 ? `${core.slice(0, 177).trim()}...` : core;
    return `${greeting.replace(",", " —")} ${shortCore}`;
  }
  return `${greeting}\n\n${core}\n\n${pub.signOff}`;
}

export const mockApi = {
  async getSession() {
    const state = await getState();
    await sleep(120);
    return { ...state.session };
  },

  async login({ email, password }) {
    const state = await getState();
    await simulateNetwork(state);
    const normalized = String(email || "").trim().toLowerCase();
    if (!normalized || !password) {
      const err = new Error("Enter both your instructor email and password.");
      err.status = 400;
      throw err;
    }
    if (password !== "officehours2026" && password !== "argon2026") {
      const err = new Error("Email or password did not match. Try elena.vance@university.edu / officehours2026.");
      err.status = 401;
      throw err;
    }
    state.session = {
      authenticated: true,
      expired: false,
      user: {
        name: state.settings.ownerName,
        email: normalized,
        courseCode: state.settings.courseCode
      }
    };
    saveState(state);
    return state.session;
  },

  async logout() {
    const state = await getState();
    await sleep(150);
    state.session = { authenticated: false, expired: false, user: null };
    saveState(state);
    return { ok: true };
  },

  async getDeskSummary() {
    const state = await getState();
    await simulateNetwork(state);
    requireAuth(state);

    const held = state.messages.filter((m) => m.decision.status === "held");
    let oldestAgeMinutes = 0;
    if (held.length > 0) {
      const oldestMs = Math.min(...held.map((m) => new Date(m.receivedAt).getTime()));
      oldestAgeMinutes = Math.max(1, Math.round((Date.now() - oldestMs) / 60000));
    }

    const expiringWindows = state.messages.filter((m) => {
      if (m.channel !== "whatsapp" || m.decision.status !== "held") return false;
      const w = computeWhatsAppWindow(m.receivedAt);
      return w.isOpen && w.remainingMs < 3 * 3600 * 1000;
    });

    const alerts = [];
    for (const ch of state.channels) {
      if (ch.status === "revoked") {
        alerts.push({
          tone: "danger",
          title: `${ch.channel === "gmail" ? "Gmail" : "WhatsApp Business"} credential revoked`,
          detail: ch.errorDetail || "Reconnect the account in Channels before intake or sending can resume.",
          route: "/channels"
        });
      }
      if (ch.status === "pending_approval") {
        alerts.push({
          tone: "warn",
          title: `${ch.channel === "gmail" ? "Gmail" : "WhatsApp Business"} pending provider approval`,
          detail: "Live sending is blocked until provider approval completes.",
          route: "/channels"
        });
      }
    }
    if (expiringWindows.length > 0) {
      alerts.push({
        tone: "warn",
        title: `${expiringWindows.length} WhatsApp 24-hour window(s) expiring soon`,
        detail: "Review and send before the 24-hour service window closes.",
        route: "/letters"
      });
    }

    return {
      globalPaused: state.globalPaused,
      heldCount: held.length,
      oldestAgeMinutes,
      channels: state.channels,
      recentOutcomes: state.outcomes.slice(0, 5),
      alerts,
      activeScenario: state.activeScenario
    };
  },

  async setGlobalPause(paused) {
    const state = await getState();
    await simulateNetwork(state);
    requireAuth(state);
    state.globalPaused = Boolean(paused);
    saveState(state);
    return { globalPaused: state.globalPaused };
  },

  async listLetters(filters = {}) {
    const state = await getState();
    await simulateNetwork(state);
    requireAuth(state);
    let items = [...state.messages];
    if (filters.channel && filters.channel !== "all") {
      items = items.filter((m) => m.channel === filters.channel);
    }
    if (filters.status && filters.status !== "all") {
      items = items.filter((m) => m.decision.status === filters.status);
    }
    if (filters.reason && filters.reason !== "all") {
      items = items.filter((m) => m.decision.holdReasonCode === filters.reason);
    }
    items.sort((a, b) => {
      const ta = new Date(a.receivedAt).getTime();
      const tb = new Date(b.receivedAt).getTime();
      return filters.age === "oldest" ? ta - tb : tb - ta;
    });
    return items.map((m) => ({
      ...m,
      whatsappWindow: m.channel === "whatsapp" ? computeWhatsAppWindow(m.receivedAt) : null
    }));
  },

  async getLetter(id) {
    const state = await getState();
    await simulateNetwork(state);
    requireAuth(state);
    const item = state.messages.find((m) => m.id === id);
    if (!item) {
      const err = new Error("Letter not found.");
      err.status = 404;
      throw err;
    }
    return {
      ...item,
      whatsappWindow: item.channel === "whatsapp" ? computeWhatsAppWindow(item.receivedAt) : null
    };
  },

  async editLetterDraft(id, draftBody) {
    const state = await getState();
    await simulateNetwork(state);
    requireAuth(state);
    const item = state.messages.find((m) => m.id === id);
    if (!item) {
      const err = new Error("Letter not found.");
      err.status = 404;
      throw err;
    }
    const hadApproval = Boolean(item.decision.approval) || item.decision.status === "approved";
    item.decision.draftBody = draftBody;
    item.decision.draftRevision += 1;
    item.decision.approval = null;
    item.decision.staleReason = null;
    if (item.decision.status === "approved") {
      item.decision.status = "held";
    }
    item.decision.holdReason = hadApproval
      ? "Edit cancelled the earlier approval. Approve this new revision to send."
      : item.decision.holdReason;
    saveState(state);
    return {
      letter: {
        ...item,
        whatsappWindow: item.channel === "whatsapp" ? computeWhatsAppWindow(item.receivedAt) : null
      },
      cancelledPriorApproval: hadApproval
    };
  },

  async approveLetter(id, expectedRevision) {
    const state = await getState();
    await simulateNetwork(state);
    requireAuth(state);
    const item = state.messages.find((m) => m.id === id);
    if (!item) {
      const err = new Error("Letter not found.");
      err.status = 404;
      throw err;
    }
    if (state.globalPaused) {
      const err = new Error("All sending is currently paused. Resume sending from the letterhead before approving dispatch.");
      err.status = 409;
      throw err;
    }
    const ch = state.channels.find((c) => c.channel === item.channel);
    if (ch?.paused || ch?.status !== "connected") {
      const err = new Error(`${item.channel === "gmail" ? "Gmail" : "WhatsApp"} is paused or disconnected. Check Channels before sending.`);
      err.status = 409;
      throw err;
    }
    if (item.decision.staleReason) {
      const err = new Error(item.decision.staleReason);
      err.status = 409;
      err.code = "stale_decision";
      throw err;
    }
    if (expectedRevision !== item.decision.draftRevision) {
      const err = new Error(`Revision mismatch: you viewed revision ${expectedRevision}, but revision ${item.decision.draftRevision} is now current. Review again before approving.`);
      err.status = 409;
      err.code = "revision_conflict";
      throw err;
    }
    if (item.channel === "whatsapp") {
      const win = computeWhatsAppWindow(item.receivedAt);
      if (!win.isOpen) {
        const err = new Error("WhatsApp 24-hour service window has closed. No free-form reply can leave until the student writes again.");
        err.status = 409;
        err.code = "window_closed";
        throw err;
      }
    }

    const nowIso = new Date().toISOString();
    item.decision.status = "approved";
    item.decision.approval = {
      revision: item.decision.draftRevision,
      actor: state.session.user?.name || state.settings.ownerName,
      approvedAt: nowIso
    };
    item.decision.holdReason = `Approved revision ${item.decision.draftRevision} by ${item.decision.approval.actor}.`;

    const attempt = {
      id: `att_${Date.now()}`,
      messageId: item.id,
      channel: item.channel,
      recipientMasked: item.sender.maskedAddress,
      recipientFull: item.sender.address,
      actor: item.decision.approval.actor,
      action: "approved",
      draftRevision: item.decision.draftRevision,
      evidenceSummary: item.decision.evidence.map((e) => `${e.sectionId} (v${e.version})`).join(", ") || "—",
      reservationState: "committed",
      providerId: `${item.channel === "gmail" ? "gmail_out_" : "wamid.out."}${Math.floor(10000 + Math.random() * 90000)}`,
      deliveryState: item.channel === "gmail" ? "accepted" : "delivered",
      deliveryNote: item.channel === "gmail"
        ? "Accepted by Gmail API; thread delivery confirmed on next poll."
        : "Delivered to WhatsApp recipient.",
      timestamp: nowIso
    };
    state.outcomes.unshift(attempt);
    saveState(state);
    return {
      letter: {
        ...item,
        whatsappWindow: item.channel === "whatsapp" ? computeWhatsAppWindow(item.receivedAt) : null
      },
      attempt
    };
  },

  async dismissLetter(id, note = "") {
    const state = await getState();
    await simulateNetwork(state);
    requireAuth(state);
    const item = state.messages.find((m) => m.id === id);
    if (!item) {
      const err = new Error("Letter not found.");
      err.status = 404;
      throw err;
    }
    const nowIso = new Date().toISOString();
    item.decision.status = "dismissed";
    item.decision.approval = null;
    item.decision.holdReason = note ? `Dismissed: ${note}` : "Dismissed by instructor. No reply will be sent.";
    state.outcomes.unshift({
      id: `att_${Date.now()}`,
      messageId: item.id,
      channel: item.channel,
      recipientMasked: item.sender.maskedAddress,
      recipientFull: item.sender.address,
      actor: state.session.user?.name || state.settings.ownerName,
      action: "dismissed",
      draftRevision: item.decision.draftRevision,
      evidenceSummary: "—",
      reservationState: "cancelled",
      providerId: "—",
      deliveryState: "not_observable",
      deliveryNote: note || "Dismissed without sending.",
      timestamp: nowIso
    });
    saveState(state);
    return item;
  },

  async takeoverLetter(id) {
    const state = await getState();
    await simulateNetwork(state);
    requireAuth(state);
    const item = state.messages.find((m) => m.id === id);
    if (!item) {
      const err = new Error("Letter not found.");
      err.status = 404;
      throw err;
    }
    const nowIso = new Date().toISOString();
    item.decision.status = "taken_over";
    item.decision.approval = null;
    item.decision.holdReason = "Taken over by human instructor. Automated drafting and sending cancelled.";
    state.outcomes.unshift({
      id: `att_${Date.now()}`,
      messageId: item.id,
      channel: item.channel,
      recipientMasked: item.sender.maskedAddress,
      recipientFull: item.sender.address,
      actor: state.session.user?.name || state.settings.ownerName,
      action: "taken_over",
      draftRevision: item.decision.draftRevision,
      evidenceSummary: "—",
      reservationState: "cancelled",
      providerId: "—",
      deliveryState: "not_observable",
      deliveryNote: "Instructor took over conversation directly.",
      timestamp: nowIso
    });
    saveState(state);
    return item;
  },

  async listKnowledge() {
    const state = await getState();
    await simulateNetwork(state);
    requireAuth(state);
    return [...state.knowledge];
  },

  async createKnowledge({ title, body }) {
    const state = await getState();
    await simulateNetwork(state);
    requireAuth(state);
    const nowIso = new Date().toISOString();
    const sec = {
      id: `sec_${Date.now().toString(36)}`,
      title: title.trim(),
      version: 1,
      status: "draft",
      owner: state.settings.ownerName,
      updatedAt: nowIso,
      body: body.trim(),
      previousVersion: null,
      history: [{ version: 1, status: "draft", updatedAt: nowIso, body: body.trim() }]
    };
    state.knowledge.unshift(sec);
    saveState(state);
    return sec;
  },

  async updateKnowledgeDraft(id, { title, body }) {
    const state = await getState();
    await simulateNetwork(state);
    requireAuth(state);
    const sec = state.knowledge.find((s) => s.id === id);
    if (!sec) throw new Error("Section not found.");
    sec.title = title.trim();
    sec.body = body.trim();
    sec.updatedAt = new Date().toISOString();
    if (sec.history[0] && sec.history[0].version === sec.version) {
      sec.history[0].body = sec.body;
      sec.history[0].updatedAt = sec.updatedAt;
    }
    saveState(state);
    return sec;
  },

  async publishKnowledge(id) {
    const state = await getState();
    await simulateNetwork(state);
    requireAuth(state);
    const sec = state.knowledge.find((s) => s.id === id);
    if (!sec) throw new Error("Section not found.");
    sec.status = "published";
    sec.updatedAt = new Date().toISOString();
    if (sec.history[0]) {
      sec.history[0].status = "published";
      sec.history[0].updatedAt = sec.updatedAt;
    }
    saveState(state);
    return sec;
  },

  async replaceKnowledge(id, { title, body }) {
    const state = await getState();
    await simulateNetwork(state);
    requireAuth(state);
    const sec = state.knowledge.find((s) => s.id === id);
    if (!sec) throw new Error("Section not found.");
    const nowIso = new Date().toISOString();
    sec.previousVersion = {
      version: sec.version,
      status: "superseded",
      updatedAt: sec.updatedAt,
      body: sec.body
    };
    if (sec.history[0]) sec.history[0].status = "superseded";
    sec.version += 1;
    sec.title = title.trim();
    sec.body = body.trim();
    sec.status = "published";
    sec.updatedAt = nowIso;
    sec.history.unshift({ version: sec.version, status: "published", updatedAt: nowIso, body: sec.body });
    saveState(state);
    return sec;
  },

  async retireKnowledge(id) {
    const state = await getState();
    await simulateNetwork(state);
    requireAuth(state);
    const sec = state.knowledge.find((s) => s.id === id);
    if (!sec) throw new Error("Section not found.");
    sec.status = "retired";
    sec.updatedAt = new Date().toISOString();
    if (sec.history[0]) {
      sec.history[0].status = "retired";
      sec.history[0].updatedAt = sec.updatedAt;
    }
    saveState(state);
    return sec;
  },

  async askKnowledgeTest(question) {
    const state = await getState();
    await simulateNetwork(state);
    requireAuth(state);
    const q = String(question || "").toLowerCase();
    const published = state.knowledge.filter((s) => s.status === "published");
    const match = published.find((s) => {
      const words = s.title.toLowerCase().split(/\s+/).concat(s.body.toLowerCase().split(/\s+/));
      return q.split(/\s+/).some((tok) => tok.length > 3 && words.includes(tok));
    }) || published[0] || null;
    return {
      question,
      matchedSection: match,
      note: match
        ? `Matched active section ${match.id} (v${match.version}). Retired sections are excluded from retrieval.`
        : "No published course section matched. Incoming messages on this topic would be held for review."
    };
  },

  async getVoice() {
    const state = await getState();
    await simulateNetwork(state);
    requireAuth(state);
    return state.voice;
  },

  async proposeVoice(samples) {
    const state = await getState();
    await simulateNetwork(state);
    requireAuth(state);
    state.voice.samples = samples.slice(0, 10);
    state.voice.draft = {
      greeting: "Hi {first_name},",
      typicalLength: "concise",
      warmth: 75,
      directness: 85,
      formality: 40,
      signOff: "Best,\nDr. Vance",
      avoidPhrases: ["As an AI", "Please be advised", "Hope this helps!"]
    };
    saveState(state);
    return state.voice;
  },

  async saveVoiceDraft(draft) {
    const state = await getState();
    await simulateNetwork(state);
    requireAuth(state);
    state.voice.draft = { ...state.voice.draft, ...draft };
    saveState(state);
    return state.voice;
  },

  async publishVoice() {
    const state = await getState();
    await simulateNetwork(state);
    requireAuth(state);
    state.voice.published = { ...state.voice.draft };
    state.voice.publishedVersion += 1;
    state.voice.updatedAt = new Date().toISOString();
    saveState(state);
    return state.voice;
  },

  async runPreview(question) {
    const state = await getState();
    await simulateNetwork(state);
    requireAuth(state);
    const q = String(question || "").toLowerCase();
    const published = state.knowledge.filter((s) => s.status === "published");
    const match = published.find((s) => {
      const hay = `${s.title} ${s.body}`.toLowerCase();
      return q.split(/\s+/).some((tok) => tok.length > 3 && hay.includes(tok));
    }) || null;

    const isExtensionOrGrade = /extension|late|regrade|grade|personal|human|doctor/.test(q);
    const gmailCh = state.channels.find((c) => c.channel === "gmail");
    const waCh = state.channels.find((c) => c.channel === "whatsapp");

    const decideOutcome = (ch) => {
      if (state.globalPaused || ch?.paused) return { wouldAutoSend: false, reason: "Paused: sending is currently paused." };
      if (!match) return { wouldAutoSend: false, reason: "Held: no published course evidence matched." };
      if (isExtensionOrGrade) return { wouldAutoSend: false, reason: "Held: matches an always-review exception (extension, grade, or human request)." };
      if (ch?.mode !== "auto_send") return { wouldAutoSend: false, reason: "Held: channel is in Review mode." };
      return { wouldAutoSend: true, reason: "Eligible for Auto-send under current policy." };
    };

    return {
      question,
      section: match,
      voiceVersion: state.voice.publishedVersion,
      email: {
        draft: buildDraftForChannel(question, "gmail", match, state.voice),
        ...decideOutcome(gmailCh)
      },
      whatsapp: {
        draft: buildDraftForChannel(question, "whatsapp", match, state.voice),
        ...decideOutcome(waCh)
      }
    };
  },

  async listChannels() {
    const state = await getState();
    await simulateNetwork(state);
    requireAuth(state);
    return [...state.channels];
  },

  async updateChannelPolicy(channel, updates) {
    const state = await getState();
    await simulateNetwork(state);
    requireAuth(state);
    const ch = state.channels.find((c) => c.channel === channel);
    if (!ch) throw new Error("Channel not found.");
    if (updates.mode) ch.mode = updates.mode;
    if (updates.policy) {
      ch.policy = {
        ...ch.policy,
        ...updates.policy,
        version: (ch.policy.version || 1) + 1
      };
    }
    saveState(state);
    return ch;
  },

  async pauseChannel(channel, paused) {
    const state = await getState();
    await simulateNetwork(state);
    requireAuth(state);
    const ch = state.channels.find((c) => c.channel === channel);
    if (!ch) throw new Error("Channel not found.");
    ch.paused = Boolean(paused);
    saveState(state);
    return ch;
  },

  async connectChannel(channel) {
    const state = await getState();
    await simulateNetwork(state);
    requireAuth(state);
    const ch = state.channels.find((c) => c.channel === channel);
    if (!ch) throw new Error("Channel not found.");
    ch.status = "connected";
    ch.errorDetail = null;
    ch.lastEventAt = new Date().toISOString();
    saveState(state);
    return ch;
  },

  async disconnectChannel(channel) {
    const state = await getState();
    await simulateNetwork(state);
    requireAuth(state);
    const ch = state.channels.find((c) => c.channel === channel);
    if (!ch) throw new Error("Channel not found.");
    ch.status = "disconnected";
    ch.paused = true;
    saveState(state);
    return ch;
  },

  async listOutcomes(filters = {}) {
    const state = await getState();
    await simulateNetwork(state);
    requireAuth(state);
    let items = [...state.outcomes];
    if (filters.channel && filters.channel !== "all") {
      items = items.filter((o) => o.channel === filters.channel);
    }
    if (filters.deliveryState && filters.deliveryState !== "all") {
      items = items.filter((o) => o.deliveryState === filters.deliveryState);
    }
    return items;
  },

  async reconcileOutcome(attemptId, resolution) {
    const state = await getState();
    await simulateNetwork(state);
    requireAuth(state);
    const item = state.outcomes.find((o) => o.id === attemptId);
    if (!item) throw new Error("Outcome record not found.");
    if (resolution === "confirm_delivered") {
      item.deliveryState = "delivered";
      item.reservationState = "committed";
      item.deliveryNote = "Reconciled: provider confirmed message was delivered. No resend needed.";
    } else {
      item.deliveryState = "failed";
      item.reservationState = "released";
      item.deliveryNote = "Reconciled: provider has no record of delivery. Safe to review and send again from Letters.";
    }
    saveState(state);
    return item;
  },

  async getSettings() {
    const state = await getState();
    await simulateNetwork(state);
    requireAuth(state);
    return state.settings;
  },

  // Dev Fixture Switcher helpers (mock mode only)
  async getDevState() {
    const state = await getState();
    return {
      activeScenario: state.activeScenario,
      networkProfile: state.networkProfile
    };
  },

  async setNetworkProfile(profile) {
    const state = await getState();
    state.networkProfile = profile;
    saveState(state);
    return { networkProfile: state.networkProfile };
  },

  async applyScenario(scenario) {
    const fresh = await loadInitialState();
    const current = await getState();
    fresh.session = current.session;
    fresh.activeScenario = scenario;

    if (scenario === "empty") {
      fresh.messages = [];
      fresh.outcomes = [];
    } else if (scenario === "revoked_gmail") {
      const gm = fresh.channels.find((c) => c.channel === "gmail");
      gm.status = "revoked";
      gm.errorDetail = "Gmail OAuth refresh token was revoked. Reconnect cs204-staff@university.edu.";
    } else if (scenario === "stale_approval") {
      const m = fresh.messages[0];
      m.decision.staleReason = "Evidence section sec_sub_fmt was updated to v4 after this draft was generated. Review again before sending.";
    } else if (scenario === "session_expired") {
      fresh.session.expired = true;
    } else if (scenario === "auto_send_ready") {
      fresh.channels.forEach((c) => {
        c.mode = "auto_send";
        c.policy.allowedTopics = ["submission_format", "office_hours"];
      });
    } else if (scenario === "slow_network") {
      fresh.networkProfile = "slow";
    } else if (scenario === "api_failure") {
      fresh.networkProfile = "error";
    }
    saveState(fresh);
    return fresh;
  },

  async resetFixtures() {
    const fresh = await loadInitialState();
    const current = await getState();
    fresh.session = current.session;
    saveState(fresh);
    return fresh;
  }
};
