# Office Hours Frontend — Full Project Audit

**Date:** 2026-12-22  
**Scope:** `office-hours-frontend/` (47 tracked files, commit `fdff585` on `main`)  
**Stack:** Semantic HTML5, hand-written CSS, vanilla ES modules, zero runtime dependencies, Playwright + `@axe-core/playwright` (devDependencies only)

---

## 1. Executive Summary

The **Office Hours** frontend implements all 11 required views (`#/signin`, `#/desk`, `#/letters`, `#/knowledge`, `#/voice`, `#/preview`, `#/channels`, `#/outcomes`, `#/settings`, `#/dev`, and 404/offline/401 system states) against a `localStorage`-backed mock API (`src/api/mock.js`) and a centralized endpoint contract (`src/api/endpoints.js`).

**Current Health:** **Needs 3 targeted fixes before release.**  
A live run of `npx playwright test` against the current codebase produced **9 passed, 3 failed** (see Section 4). In addition, a CSS design-refinement pass was applied to `src/css/*` while the corresponding JS templates in `src/js/*` are still on the v1 structure (see Section 5).

---

## 2. File Inventory & Footprint

- **Tracked files:** 47 files across `index.html`, `src/`, `docs/`, `tests/`, and root config (`package.json`, `playwright.config.js`, `.gitignore`, `README.md`).
- **JS footprint (`src/js/` + `src/api/`):** ~134 KB total across 24 ES module files (well under the 150 KB budget, with zero build step and zero runtime dependencies).
- **CSS footprint (`src/css/`):** ~35.6 KB across 6 files (`tokens.css`, `themes.css`, `base.css`, `layout.css`, `components.css`, `pages.css`).
- **Fixtures (`src/api/fixtures/`):** 5 JSON files (`channels.json`, `knowledge.json`, `messages.json` with 12 realistic Gmail/WhatsApp cases, `outcomes.json` with 7 audit entries, `voice.json` with 10 anonymized writing samples).
- **Documentation (`docs/`):** `API_CONTRACT.md` (marked `PROPOSED BY FRONTEND, PENDING CONFIRMATION`), `DESIGN_SYSTEM.md`, `HANDOFF.md`.

---

## 3. SRS & Functional Coverage Audit

| Requirement | Frontend Responsibility | Status | Evidence / Location |
| --- | --- | --- | --- |
| **FR-01 / AT-01** | Auth guard, sign-in/out, 401 redirect, connection isolation | **Implemented** | `src/js/router.js`, `src/js/pages/signin.js`, `src/api/client.js` |
| **FR-02 / AT-02** | Create, draft, publish, replace (`v+1` + diff), retire knowledge | **Implemented (1 test race)** | `src/js/pages/knowledge.js` |
| **FR-03 / AT-02** | 10 anonymized samples, style guide editor, email vs chat preview, publish | **Implemented** | `src/js/pages/voice.js` |
| **FR-04 / AT-03** | Review/Auto-send modes, empty initial allowlists, exceptions, pause | **Implemented** | `src/js/pages/channels.js`, `src/api/fixtures/channels.json` |
| **FR-05 / FR-06** | Email (`EMAIL`) & WhatsApp (`CHAT`) badges, Reply-To mismatch, attachment/group flags | **Implemented** | `src/js/ui/badges.js`, `src/js/pages/letters.js` |
| **FR-07 / FR-08** | Hold reasons, evidence margin notes, edit invalidates approval, approve exact rev, dismiss, takeover | **Implemented** | `src/js/pages/letters.js`, `src/api/mock.js` |
| **FR-09 / FR-10 / AT-05 / AT-06** | WhatsApp 24h window cutoff disables send; `unknown` delivery Reconcile drawer with no blind resend | **Implemented** | `src/js/pages/letters.js`, `src/js/pages/outcomes.js` |
| **NFR-04 / AT-07** | Keyboard navigation (`J`/`K`/`Enter`, roving tabs, focus trap), 360px & desktop, light & dark AA contrast | **Partial (2 regressions)** | See Section 4 |

---

## 4. Live Test & Accessibility Audit

Command run: `npx playwright test --reporter=list` (Duration: `1m 14s`, **9 passed / 3 failed**).

### Passing (9)
1. `flows.spec.js:11` — Sign-in guard & sign-out clears session
2. `a11y.spec.js:16` — Sign-in page passes axe WCAG 2.2 AA in light and dark
3. `flows.spec.js:22` — Review flow: edit invalidates approval, approve exact revision, dismiss, takeover
4. `flows.spec.js:55` — WhatsApp 24-hour window cutoff disables send when expired
5. `a11y.spec.js:30` — All 8 authenticated routes pass axe WCAG 2.2 AA in **light** theme
6. `flows.spec.js:92` — Voice preview on both channels & Channel Preview page
7. `flows.spec.js:105` — Channels settings & independent pause
8. `flows.spec.js:118` — Outcomes unknown-delivery reconcile panel has no blind resend
9. `flows.spec.js:140` — Keyboard-only navigation through tabs & global pause dialog

### Failing (3) — Root Causes

1. **Dark-mode contrast violation on `#/knowledge` (`tests/a11y.spec.js:30`)**
   - **Finding:** `.btn--secondary` ("Test retrieval") renders `color: #FFFFFF` on `background: var(--accent-blue)` (`#8EB6E6` in `html[data-theme="dark"]`), yielding a **2.1:1** contrast ratio (fails WCAG 2 AA `4.5:1`).
   - **Also affected by inspection:** `.btn--moss` (`#FFFFFF` on `#72B384` in dark mode) has the same issue.
   - **Fix:** Use dark text (`#14120D`) on lightened dark-mode fills, or define darker button-fill tokens (e.g., `--accent-blue-btn: #2B5284`, `--accent-moss-btn: #2F593B`) for white text in dark mode.

2. **360px horizontal overflow on `#/desk` (`tests/flows.spec.js:129`)**
   - **Finding:** `document.documentElement.scrollWidth > window.innerWidth + 1` at `360px` on `#/desk`.
   - **Root Cause:** `.letterhead-inner` in `src/css/layout.css` lost `flex-wrap: wrap;` during the header CSS edit, so the brand + `Pause everything` + `Theme` + `Sign out` controls exceed `360px` horizontally.
   - **Fix:** Add `flex-wrap: wrap;` to `.letterhead-inner` on small screens (`@media (max-width: 760px)`), or complete the header JS refactor to move theme/sign-out into the avatar menu.

3. **Knowledge create-draft test failure (`tests/flows.spec.js:65`)**
   - **Finding:** `ToContainText("Draft section created")` timed out; toast showed `"Enter both a title and course facts."`.
   - **Root Cause:** In `src/js/pages/knowledge.js`, clicking `#new-section-btn` while `load()` is still fetching sets `creating = true` before `load()` finishes or before `#sec-title` is rendered/bound cleanly, or `#new-section-btn` is clickable before initial data finishes loading.
   - **Fix:** Disable `#new-section-btn` until initial `load()` resolves (or guard `creating` state in `load()` and `renderNewForm()`), and ensure `tests/flows.spec.js` waits for `#knowledge-body .letter-card` before clicking `#new-section-btn`.

---

## 5. CSS vs. JS Alignment Audit

During the visual refinement pass, `src/css/*` (`tokens.css`, `themes.css`, `base.css`, `layout.css`, `components.css`, `pages.css`) was updated with new layout/component classes that are **not yet wired in `src/js/*`**:

| CSS Classes Added (`src/css/*`) | Current JS State (`src/js/*`) |
| --- | --- |
| `.avatar-wrap`, `.avatar-btn`, `.menu-popover`, `.pause-banner`, `.cmd-backdrop`, `.cmd-panel` | `shell.js` still renders the v1 header (`#global-pause-btn`, `#theme-cycle-btn`, `#signout-btn`); no avatar menu or `Ctrl/Cmd+K` palette yet. |
| `.folder-tab--more`, `[data-mobile-extra="true"]` | `shell.js` renders all 8 tabs without the 5-item mobile bar + "More" menu. |
| `.desk-greeting`, `.desk-next-card`, `.channel-rows`, `.outcome-row` | `desk.js` still renders `.desk-metrics` tiles and v1 outcome rows. |
| `.filter-popover`, `.sticky-action-bar`, `.mobile-back-btn`, `.letters-split--detail-open` | `letters.js` still renders `.letters-toolbar` (selects) and non-sticky action buttons. |
| `.stepper`, `.step-pill`, `.advanced-details` | `channels.js` still renders all allowlists/exceptions expanded without the 4-step onboarding stepper. |

---

## 6. Security, Privacy & Django Handoff Readiness

- **CSRF & Cookies (`src/api/client.js`):** Live mode uses `credentials: "include"` and attaches `X-CSRFToken` from the `csrftoken` cookie on `POST`/`PATCH`/`DELETE`.
- **XSS Safety:** All dynamic strings rendered via template literals pass through `esc()` in `src/js/utils/dom.js`.
- **PII Redaction:** Student emails and phone numbers default to `maskedAddress` / `recipientMasked` in lists and outcomes, with an explicit `Reveal` button on letter detail (`src/js/pages/letters.js`).
- **Contract Centralization:** All 26 endpoint paths live in `src/api/endpoints.js`, ready for confirmation by **Rahid**, **Hafizur**, and **Alvi** per `docs/API_CONTRACT.md`.

---

## 7. Prioritized Next Steps

- **P0 (Fix failing tests):**
  1. Fix `.btn--secondary` and `.btn--moss` dark-mode contrast in `src/css/themes.css` / `src/css/components.css`.
  2. Restore `flex-wrap: wrap` on `.letterhead-inner` at `<= 760px` in `src/css/layout.css`.
  3. Guard `#new-section-btn` during initial fetch in `src/js/pages/knowledge.js`.
- **P1 (Complete UI refinement):**
  4. Wire `shell.js` (avatar menu, `"Sending: On"` / `"Paused"` switch + slim pause banner, 5-tab mobile bar + `More`, `Ctrl/Cmd+K` command palette).
  5. Wire `desk.js` ("Next up" urgent letter card, compact channel rows, 3 quick actions) and `letters.js` (urgency sort, filter popover, sticky action bar, mobile back button, autosave + undo toast).
  6. Wire `channels.js` (4-step setup stepper + `<details class="advanced-details">` progressive disclosure) and sentence-case copy cleanup.
- **P2 (Re-verify & Push):**
  7. Re-run `npx playwright test` (target `12/12` passing) and visual checks at `360`, `768`, `1280`, and `1920px`, then commit and push to `origin/main`.
