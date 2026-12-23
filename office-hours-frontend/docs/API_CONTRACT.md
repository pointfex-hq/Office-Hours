# Office Hours — API Contract

**PROPOSED BY FRONTEND, PENDING CONFIRMATION**

All endpoint paths and field names are centralized in [`src/api/endpoints.js`](../src/api/endpoints.js) so renaming them requires editing one file and zero page code.

## Global Conventions

- **Base URL:** `/api/v1` (configured via `window.__OFFICE_HOURS_CONFIG__.API_BASE_URL`)
- **Auth & CSRF:** Session cookie (`credentials: "include"`). All mutating requests (`POST`, `PATCH`, `DELETE`) send `X-CSRFToken` read from the `csrftoken` cookie.
- **Error Responses:** `{ "detail": "Human-readable explanation", "code": "optional_machine_code" }`
  - `401`: Unauthenticated or session expired → frontend redirects to `#/signin?reason=expired`
  - `403`: Forbidden → frontend displays readable permission message
  - `409`: Conflict (stale revision, closed WhatsApp 24h window, paused channel) → frontend surfaces actionable message and "Review again" path.

---

## 1. Authentication & Session (`Owner: Hafizur`)

| Method | Path | Purpose | Request | Response | Errors |
| --- | --- | --- | --- | --- | --- |
| `GET` | `/auth/session/` | Check active instructor session | — | `{ "authenticated": true, "expired": false, "user": { "name", "email", "courseCode" } }` | `200` |
| `POST` | `/auth/login/` | Sign in instructor | `{ "email": "...", "password": "..." }` | `{ "authenticated": true, "user": { ... } }` | `400`, `401` |
| `POST` | `/auth/logout/` | Invalidate session | — | `{ "ok": true }` | `200` |

---

## 2. Desk & Global Controls (`Owners: Rahid, Alvi`)

| Method | Path | Purpose | Request | Response | Errors |
| --- | --- | --- | --- | --- | --- |
| `GET` | `/desk/summary/` | Held count, oldest age, channel health, last 5 outcomes, alerts | — | `{ "globalPaused": bool, "heldCount": int, "oldestAgeMinutes": int, "channels": [...], "recentOutcomes": [...], "alerts": [...] }` | `401` |
| `POST` | `/controls/pause/` | Toggle global pause across all channels | `{ "paused": true }` | `{ "globalPaused": true }` | `401`, `403` |

---

## 3. Letters / Review Queue (`Owner: Rahid`)

| Method | Path | Purpose | Request | Response | Errors |
| --- | --- | --- | --- | --- | --- |
| `GET` | `/letters/?channel=&status=&reason=&age=` | List inbound messages & decisions | Query params | `MessageDecision[]` (includes `whatsappWindow` for WhatsApp) | `401` |
| `GET` | `/letters/:id/` | Single letter detail | — | `MessageDecision` | `401`, `404` |
| `PATCH` | `/letters/:id/draft/` | Save edited draft (increments `draftRevision`, invalidates prior approval) | `{ "draftBody": "..." }` | `{ "letter": MessageDecision, "cancelledPriorApproval": bool }` | `401`, `404` |
| `POST` | `/letters/:id/approve/` | Approve exact revision & reserve outbound send | `{ "revision": 2 }` | `{ "letter": MessageDecision, "attempt": DispatchAttempt }` | `401`, `409` (`revision_conflict`, `window_closed`, `stale_decision`) |
| `POST` | `/letters/:id/dismiss/` | Dismiss without sending | `{ "note": "..." }` | `MessageDecision` | `401`, `404` |
| `POST` | `/letters/:id/takeover/` | Hand conversation to human instructor | — | `MessageDecision` | `401`, `404` |

### Example `MessageDecision`
```json
{
  "id": "msg_02",
  "channel": "gmail",
  "account": "cs204-staff@university.edu",
  "providerMessageId": "gmail_193a8f104d",
  "conversationId": "thr_9902",
  "subject": "PS3 format + 48-hour extension request",
  "sender": {
    "contactId": "ct_gm_jordan",
    "name": "Jordan Patel",
    "address": "jp519@university.edu",
    "maskedAddress": "jp***@university.edu"
  },
  "replyTo": "jp519@university.edu",
  "replyToMismatch": false,
  "hasAttachment": false,
  "isGroupMail": false,
  "receivedAt": "2026-12-18T00:45:00Z",
  "body": "...",
  "whatsappWindow": null,
  "decision": {
    "status": "held",
    "mode": "review",
    "draftRevision": 1,
    "intents": ["submission_format", "extension_request"],
    "holdReasonCode": "mixed_intent",
    "holdReason": "Held because this message also asks for an extension. Only you can decide that.",
    "evidence": [{ "sectionId": "sec_sub_fmt", "title": "Assignment Submission Format", "version": 3, "excerpt": "..." }],
    "draftBody": "...",
    "approval": null,
    "staleReason": null
  }
}
```

---

## 4. Knowledge Sections (`Owner: Hafizur`)

| Method | Path | Purpose | Request | Response | Errors |
| --- | --- | --- | --- | --- | --- |
| `GET` | `/knowledge/sections/` | List all sections with version history | — | `KnowledgeSection[]` | `401` |
| `POST` | `/knowledge/sections/` | Create new draft section | `{ "title", "body" }` | `KnowledgeSection` | `400`, `401` |
| `PATCH` | `/knowledge/sections/:id/` | Update draft text | `{ "title", "body" }` | `KnowledgeSection` | `400`, `404` |
| `POST` | `/knowledge/sections/:id/publish/` | Publish draft | — | `KnowledgeSection` | `404`, `409` |
| `POST` | `/knowledge/sections/:id/replace/` | Create & publish new version (supersedes previous) | `{ "title", "body" }` | `KnowledgeSection` | `404` |
| `POST` | `/knowledge/sections/:id/retire/` | Retire section (excluded from future retrieval; history preserved) | — | `KnowledgeSection` | `404` |
| `POST` | `/knowledge/test-retrieve/` | Sample question retrieval test | `{ "question": "..." }` | `{ "question", "matchedSection", "note" }` | `400`, `401` |

---

## 5. Voice & Channel Preview (`Owner: Hafizur`)

| Method | Path | Purpose | Request | Response | Errors |
| --- | --- | --- | --- | --- | --- |
| `GET` | `/voice/` | Get samples, published guide, and draft guide | — | `VoiceState` | `401` |
| `POST` | `/voice/propose/` | Propose style guide from up to 10 anonymized samples | `{ "samples": string[] }` | `VoiceState` | `400`, `401` |
| `PATCH` | `/voice/draft/` | Save draft style edits (preview only) | `{ "greeting", "typicalLength", "warmth", "directness", "formality", "signOff", "avoidPhrases" }` | `VoiceState` | `400`, `401` |
| `POST` | `/voice/publish/` | Publish new style version | — | `VoiceState` | `401` |
| `POST` | `/preview/` | Generate side-by-side Email & Chat preview + delegation verdict | `{ "question": "..." }` | `{ "question", "section", "voiceVersion", "email": { "draft", "wouldAutoSend", "reason" }, "whatsapp": { ... } }` | `400`, `401` |

---

## 6. Channels & Delegation Policy (`Owners: Alvi, Rahid`)

| Method | Path | Purpose | Request | Response | Errors |
| --- | --- | --- | --- | --- | --- |
| `GET` | `/channels/` | List Gmail & WhatsApp connection + policy state | — | `ChannelConnection[]` | `401` |
| `PATCH` | `/channels/:channel/policy/` | Update mode (`review` \| `auto_send`) and allowlists/exceptions | `{ "mode"?, "policy"? }` | `ChannelConnection` | `400`, `404` |
| `POST` | `/channels/:channel/pause/` | Independent pause/resume per channel | `{ "paused": bool }` | `ChannelConnection` | `404` |
| `POST` | `/channels/:channel/connect/` | Connect / reconnect channel | — | `ChannelConnection` | `404` |
| `POST` | `/channels/:channel/disconnect/` | Disconnect channel (stops intake & dispatch) | — | `ChannelConnection` | `404` |

---

## 7. Outcomes & Reconciliation (`Owners: Rahid, Alvi`)

| Method | Path | Purpose | Request | Response | Errors |
| --- | --- | --- | --- | --- | --- |
| `GET` | `/outcomes/?channel=&deliveryState=` | Chronological ledger of decisions & dispatch attempts | Query params | `DispatchAttempt[]` | `401` |
| `POST` | `/outcomes/:attemptId/reconcile/` | Reconcile `unknown` delivery state | `{ "resolution": "confirm_delivered" \| "mark_failed" }` | `DispatchAttempt` | `404`, `409` |

---

## 8. Settings (`Owner: Hafizur`)

| Method | Path | Purpose | Request | Response | Errors |
| --- | --- | --- | --- | --- | --- |
| `GET` | `/settings/` | Owner profile, proposed retention, model budget, session timeout | — | `SettingsObject` | `401` |
