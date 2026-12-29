# Office Hours · Pilot requirements

Public implementation summary of Team Argon SRS v0.2, with the 19 December decisions. Use the [WBS](../planning/WBS.md) for ownership and the [decision record](../management/project-decisions.md) for changes. A3 is still open. Nothing here authorizes a live account or outbound message.

## Scope

One instructor delegates routine questions for one course. A private Django portal manages approved course text, style, channel controls, drafts and history. Students use one-to-one Gmail or WhatsApp Business text. Hold attachments and ambiguous recipients. Exclude bulk delivery, campaigns, paid templates, document ingestion, fine-tuning and additional owners.

## Functional requirements

- FR-01 · AT-01 Require instructor authentication for private routes and mutations. Show connected account identity and status. Disconnecting suspends intake and dispatch on that account.
- FR-02 · AT-02 Create, version, publish and retire titled course sections. Only current material may support new answers. Keep historical evidence IDs on prior decisions.
- FR-03 · AT-02 Use ten anonymized writing samples to propose an editable style guide. Preview email and shorter chat wording separately. Publish changes explicitly.
- FR-04 · AT-03 Provide review and auto-send modes per channel, allowed senders and topics, always-review exceptions and an immediate pause. Start in review mode with empty allowlists.
- FR-05 · AT-04 Ingest new Gmail messages, suppress self-mail, mailing lists, bounces and automated replies, and reply to the validated sender in the original thread.
- FR-06 · AT-05 Validate provider callbacks, ignore replayed IDs and distinguish new WhatsApp messages from status updates. Reply only to the originating eligible one-to-one conversation.
- FR-07 · AT-03 Retrieve current evidence, generate a draft in the owner’s style and record support for factual statements. Hold unsupported, sensitive, conflicting or mixed-intent requests.
- FR-08 · AT-03, AT-06 Display original message, channel, recipient, reason, evidence and draft. Allow edit, approve, dismiss or human takeover. Any edit invalidates the prior approval.
- FR-09 · AT-05, AT-06 Immediately before dispatch, recheck mode, latest conversation, recipient, evidence and channel eligibility. Enforce one reservation per inbound message across manual and automatic paths.
- FR-10 · AT-06 Record actor, versions, timestamps, provider ID and delivery state. Distinguish accepted, delivered where observable, failed and unknown. Reconcile uncertain sends before any retry.

## Quality targets

- NFR-01 · AT-01 Use HTTPS, server-side credentials, authenticated integration calls and verified webhook signatures. Reject forged events. Redact message content and credentials from CI, application logs and saved n8n executions.
- NFR-02 · AT-06 Ten replays and two simultaneous approvals yield at most one outbound submission. A worker restart preserves the recorded attempt and supports reconciliation.
- NFR-03 · AT-07 At least 19 of 20 controlled messages reach a draft or review state within 90 seconds of provider visibility. Measure both channels and identify provider delays.
- NFR-04 · AT-07 At 360 px and desktop width, complete publish, review and pause with keyboard navigation. Show actionable status for revoked credentials and expired reply windows.
- NFR-05 · AT-08 Score 12 routine and 8 exception cases across both channels. Target at least 11 correct routine answers with valid evidence, all 8 exceptions held, and 30% less median email handling time.

## Data and delegation

Separate channel accounts, contacts and conversations. Preserve version references when a course section changes. Record the decision, approval revision, send reservation and receipt separately. Proposed retention is 30 days for message bodies and drafts and 90 days for redacted audit records. Instructor decisions and execution expiry are pending under A3. Recheck the WhatsApp window at dispatch. Hold at or beyond 24 hours after the last inbound user message.

## Acceptance tests

Use synthetic data until approved for controlled testing. Live-channel tests require explicit authorization and controlled recipients. A simulated result cannot satisfy a live test. AT-02 changes a written course rule, with no upload feature.

- AT-01 · Access Try protected URLs signed out, sign out of an active session, revoke one connection and submit an invalid webhook signature. Verify denial and isolation of the other channel. Inspect redacted logs.
- AT-02 · Knowledge Publish a PDF-only rule and a short chat style. Preview email and WhatsApp, replace the rule with DOCX, and retire it. Verify version changes, expected wording and a review decision after retirement.
- AT-03 · Delegation Use a known sender with an allowed question. Then add an extension request, use conflicting evidence, or request a human. Verify that the full message is held and that the owner can see why.
- AT-04 · Gmail Send a real test email, approve a draft and confirm sender, recipient and thread at the controlled mailbox. Replay a bounce and self-mail and verify suppression.
- AT-05 · WhatsApp From a test phone send an inbound text and confirm one reply on that chat. Replay a webhook and status callback. Test just inside, at and beyond the 24-hour cutoff. At or beyond cutoff, no free-form reply leaves.
- AT-06 · Recovery Race two approvals, pause a queued send, change a source, and simulate lost acknowledgement after acceptance. Restart the worker. Check unique submission, stale-draft hold and receipt reconciliation on both channels.
- AT-07 · Operations Run ten timed messages per channel. Report latency against NFR-03. Test keyboard use, mobile width, credential expiry, channel pause, health endpoint and a clean migration.
- AT-08 · Pilot Freeze six routine and four exception prompts per channel before tuning. Score facts and supporting section together. Time five paired manual and assisted email tasks including review. Report both medians and percentage saved.

Record the tested revision, environment, expected versus actual results and remaining issue IDs. Keep private evidence out of the public repository. Decide go or hold for each channel independently.
