# Office Hours — Frontend (Team Argon)

Private instructor correspondence desk for **Office Hours** (10-day AI pilot: 1 instructor, 1 course, Gmail + WhatsApp Business).
Built with semantic HTML5, hand-written modern CSS, and vanilla ES modules with zero runtime dependencies.

## Quick Start

```bash
npm install
npm start
```

Open `http://localhost:4173` in your browser.

- **Demo sign-in:** `elena.vance@university.edu` / `officehours2026`
- **Dev Fixture Switcher (mock mode only):** `http://localhost:4173/#/dev`

## Testing (Playwright + Axe Accessibility)

```bash
# Install Chromium if not already installed:
npx playwright install chromium

# Run all E2E + accessibility tests (360px & 1280px):
npm test

# Run only accessibility scans (light & dark themes on every route):
npm run test:a11y
```

## Project Structure

- `index.html` — Semantic shell, inline SVG sprite, config (`BASE_PATH`, `API_MODE`, `API_BASE_URL`)
- `src/css/` — `tokens.css`, `themes.css`, `base.css`, `layout.css`, `components.css`, `pages.css`
- `src/js/` — `app.js`, `router.js`, `store.js`, `ui/`, `pages/`, `utils/`
- `src/api/` — `endpoints.js` (single path map), `client.js` (mock/live switcher + CSRF), `mock.js`, `fixtures/*.json`
- `docs/` — `API_CONTRACT.md` (proposed endpoints), `DESIGN_SYSTEM.md`, `HANDOFF.md`
- `tests/` — Playwright functional & `@axe-core/playwright` accessibility specs
