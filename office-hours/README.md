# Office Hours frontend

The instructor portal is built with React, TypeScript, Vite, Tailwind CSS and
shadcn/ui components. Django remains the API/authentication host; Vite outputs
production assets into `../office_hours/static/build` for WhiteNoise.

```powershell
npm ci
npm run lint
npm run build
```

Add and maintain shared UI primitives with the shadcn CLI, for example
`npx shadcn@latest add button`. Keep application behavior in the existing
Django APIs; do not add browser-side database credentials.
