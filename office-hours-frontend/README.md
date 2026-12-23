# Office Hours frontend

The Next.js App Router and JavaScript frontend uses a browser-local demo workspace. The landing page links to a ready-to-use sample workspace and a separate registration walkthrough.

## Run locally

Use Node.js 22 and npm from this directory.

```sh
npm ci
npm run dev
```

Open [localhost:3000](http://localhost:3000) and select **Explore the demo**. To go through onboarding, choose a package, create a demo profile, then use **Fill sample details** in the channel guide.

| Area | Routes |
| --- | --- |
| Public | `/`, `/sign-up/`, `/sign-in/` |
| Workspace | `/workspace/`, `/workspace/plans/`, `/workspace/setup/`, `/workspace/channels/` |
| Review | `/workspace/inbox/`, `/workspace/preview/`, `/workspace/activity/` |
| Configuration | `/workspace/behavior/`, `/workspace/voice/`, `/workspace/knowledge/`, `/workspace/settings/` |

Sample accounts, replies, connection status and audit events are stored in the browser for this demo. Sample passwords and access tokens are discarded. Package selection is free in the demo, and approvals or Autopilot record only simulated deliveries. The BRR Tokens counter uses a provisional demo rule of one token per sample draft set generated in **Reply preview**.

## Check the production export

```sh
npm run build
npx playwright install chromium
npm test
```

The build exports static files to `out/`. Run `npm start` to inspect the export directly. Playwright starts its own preview server on port 3000. Its tests cover account setup, both channels, approval, Autopilot, pause, expired reply windows, knowledge and accessibility at 360px and 1440px.

The original pilot from `abed-frontend` remains available via `npm run start:legacy` on port 4173 and `npm run test:legacy`. Its fixtures and icon sprite also supply the new workspace.
