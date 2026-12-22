# Django Integration & Handoff Guide (`HANDOFF.md`)

## 1. Copying Static Assets into Django
All frontend assets use relative paths resolved from `window.__OFFICE_HOURS_CONFIG__.BASE_PATH` (default `"."`).

1. Copy `src/css/`, `src/js/`, `src/api/`, and `src/assets/` into your Django static directory, e.g. `backend/static/office_hours/`.
2. Move `index.html` into `backend/templates/office_hours/index.html` and replace `./src/...` stylesheet and script paths with Django `{% static 'office_hours/...' %}` tags.
3. Keep the inline `<svg hidden aria-hidden="true">` sprite in the base template so icons work without extra HTTP requests.

## 2. Switching `API_MODE` to `"live"`
In `index.html` (or your Django template), update the bootstrap config block:

```html
<script>
  window.__OFFICE_HOURS_CONFIG__ = {
    BASE_PATH: "/static/office_hours",
    API_MODE: "live",
    API_BASE_URL: "/api/v1"
  };
</script>
```

When `API_MODE === "live"`:
- `src/api/client.js` sends `credentials: "include"` on every request.
- Mutating requests (`POST`, `PATCH`, `DELETE`) read the `csrftoken` cookie and send it in `X-CSRFToken`. Make sure Django sets `CSRF_COOKIE_HTTPONLY = False` (Django default) so the browser JS can read it.
- `401` responses automatically redirect to `#/signin?reason=expired`.
- `403` and `409` responses surface the backend's `detail` message in the UI.
- The Dev Fixture Switcher (`/#/dev`) is automatically disabled.

## 3. Wiring `E4` (Knowledge & Voice) and `E9` (Review UI & Outcomes)
- All endpoint paths are centralized in `src/api/endpoints.js`.
- If Django uses slightly different URL paths (e.g., `/api/v1/knowledge/drafts/` instead of `/api/v1/knowledge/sections/`), update only `src/api/endpoints.js`.
- Ensure Django returns JSON matching the shapes in `docs/API_CONTRACT.md` and `src/api/fixtures/*.json`.
