# Provider Setup & Execution Privacy Guide (Alvi · WBS A7–A10, B5–B7, E6, E10, E13, F4)

Use this checklist to complete live sandbox provider setup and record redacted evidence without committing secrets or personal data.

## 1. Gmail Test Mailbox (A7 & A9)

1. In Google Cloud Console, create an OAuth 2.0 Client ID (Web application) for the n8n OAuth callback URL (`https://<n8n-host>/rest/oauth2-credential/callback`).
2. Restrict the OAuth consent screen to **Testing** mode and add only the test instructor mailbox and controlled student receiver.
3. In n8n, create the `Gmail Test Mailbox OAuth2` credential and authorize the test mailbox.
4. **Evidence to record on Issue A7 / A9 (redacted):**
   - Callback URL owner & n8n credential ID (no client secret / refresh token).
   - OAuth test account reference (`demo-mail` or redacted alias).
   - Controlled receiver alias.
   - Inbound Gmail message ID + outbound in-thread reply ID (redacted) + recipient confirmation.

## 2. WhatsApp Business Cloud Test Endpoints (A8 & A10)

1. In Meta for Developers, create a Business App and enable the **WhatsApp** product.
2. Note the **Test Business Phone Number ID** (used as `account_ref` in `ChannelAccount`), **App Secret** (`WHATSAPP_APP_SECRET`), and **Verify Token** (`WHATSAPP_VERIFY_TOKEN`).
3. Configure the Webhook Callback URL in Meta:
   - Callback URL: `https://<django-host>/api/webhooks/whatsapp/<account_ref>`
   - Verify Token: matches `WHATSAPP_VERIFY_TOKEN` in Render/local `.env`.
   - Subscribe to the `messages` webhook field.
4. Add the controlled test phone number to the Meta recipient allowlist.
5. **Evidence to record on Issue A8 / A10 (redacted):**
   - Who can modify the Meta webhook configuration (owner name / role).
   - Test Business Phone Number ID (or opaque `account_ref`).
   - Inbound message ID + outbound reply `wamid` (redacted) + test phone confirmation.

## 3. n8n Workflow Import & Execution Privacy (B7, E13)

1. Import the sanitized workflows from `integrations/n8n/`:
   - `whatsapp-intake.json`
   - `whatsapp-reply.json`
   - `gmail-intake.json`
2. Configure n8n environment variables:
   - `EXECUTIONS_DATA_PRUNE=true`
   - `EXECUTIONS_DATA_MAX_AGE=720` (30 days, matching approved retention)
   - `EXECUTIONS_DATA_SAVE_ON_SUCCESS=none`
   - `EXECUTIONS_DATA_SAVE_ON_ERROR=all`
3. Before sharing any failed execution export or log, run `messaging.services.redaction.redact_payload` / `sanitize_n8n_workflow` to strip message bodies, bearer/OAuth tokens, and phone numbers.
