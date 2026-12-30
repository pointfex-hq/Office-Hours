# Cross-Page Accessibility & Admin Console Regression (Issue #36)

## Scope & Environment

- Routes reviewed in code and local production build (`tsc --noEmit`, `eslint .`, `vite build`):
  `/`, `/login`, `/register`, `/pending`, `/dashboard`, `/dashboard/inbox`, `/dashboard/history`, `/onboarding`, `/dashboard/settings`, `/packages`, `/cms`.
- No production data, live sends, real credentials, or deployment changes were used.

## Passed Checks

1. **Admin console (`/cms`)**
   - Global autopilot safeguard displays explicit `Enabled` / `Paused` text alongside the switch and requires explicit two-step confirmation (`Confirm enable` / `Confirm pause` / `Cancel`) before toggling.
   - Account rows show explicit role (`admin` / `instructor` badge) and approval status (`Approved` / `Pending` badge), wrap long names/emails cleanly (`overflow-wrap: anywhere`), and require explicit confirmation before revoking approved access.
   - Loading skeleton, empty state (`No accounts found`), and error banner with `role="alert"` and `Retry` action are present.

2. **Landmarks, Skip Links & Navigation Consistency**
   - Public landing (`/`) uses `<header>`, `<nav aria-label="Primary">`, `<main id="main-content">`, and `<footer>`, plus a skip-to-main-content link.
   - Auth (`/login`, `/register`) uses `<aside>` + `<main>` landmarks and inline `role="alert"` error announcements.
   - Pending (`/pending`) uses `<main className="pending-page">`.
   - Authenticated portal (`Shell`) provides a skip link, `<aside>`, `<header>`, `<main id="main-content">`, `<footer>`, `aria-current="page"` on active links (including `/packages`), and matching topbar breadcrumbs.

3. **Keyboard, Focus, Status & Responsive**
   - Visible `:focus-visible` outlines (`2px solid #2849b8`) on links, buttons, inputs, textareas, selects, tabs, and switches.
   - Status cues pair color with explicit text/icons (`Approved`/`Pending`, `Enabled`/`Paused`, `All systems operational`).
   - `@media (prefers-reduced-motion: reduce)` disables smooth scroll and transitions.
   - `.admin-user-row` stacks cleanly below `640px` (`375px` mobile), avoiding horizontal overflow at `375px`, `1024x576`, and desktop.

## Notes / Blockers

- Automated headless browser rendering against live Django fixtures was not executed in this environment; all static TypeScript, ESLint, and Vite production build checks passed.
