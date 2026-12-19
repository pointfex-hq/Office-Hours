# Office Hours — Team Argon work breakdown structure

**19 December 2026 · Working plan · 60 tasks · 10 working days · 133 estimated person-hours**

Deliver a one-course, one-instructor pilot that answers eligible requests on Gmail and WhatsApp Business. Use Django for the portal and authorization, PostgreSQL for evidence and durable state, a hosted model for drafting, and n8n for channel integration.

## Deliverable hierarchy

One instructor, one course, two reply channels. The 133 estimated hours are distributed across 7 deliverables and 26 single-owner work packages. Each of the 60 scheduled activities contributes to exactly one package. Hours measure estimated effort.

| WBS code | Deliverable or work package | Owner | Hours | Activity IDs |
| --- | --- | --- | ---: | --- |
| **1** | **Office Hours pilot** | Team Argon | **133** | All |
| **1.1** | **Gmail replies** | | **13** | |
| [1.1.1 · #13](https://github.com/pointfex-hq/Office-Hours/issues/13) | Test mailbox connection | Alvi | 4 | A7, A9 |
| [1.1.2 · #5](https://github.com/pointfex-hq/Office-Hours/issues/5) | Inbound email adapter | Shahariar | 5 | B3, B4 |
| [1.1.3 · #7](https://github.com/pointfex-hq/Office-Hours/issues/7) | Threaded reply service | Shahariar | 4 | E5, F3 |
| **1.2** | **WhatsApp replies** | | **14** | |
| [1.2.1 · #14](https://github.com/pointfex-hq/Office-Hours/issues/14) | Business number connection | Alvi | 4 | A8, A10 |
| [1.2.2 · #15](https://github.com/pointfex-hq/Office-Hours/issues/15) | Verified inbound webhook | Alvi | 5 | B5, B6 |
| [1.2.3 · #17](https://github.com/pointfex-hq/Office-Hours/issues/17) | Service-window reply adapter | Alvi | 5 | E6, F4 |
| **1.3** | **Knowledge and reply generation** | | **25** | |
| [1.3.1 · #19](https://github.com/pointfex-hq/Office-Hours/issues/19) | Course evidence index | Hafizur | 8 | A11, C1, C2 |
| [1.3.2 · #21](https://github.com/pointfex-hq/Office-Hours/issues/21) | Voice profile and model adapter | Hafizur | 7 | C3, C4, C6 |
| [1.3.3 · #22](https://github.com/pointfex-hq/Office-Hours/issues/22) | Evidence-backed reply decisions | Hafizur | 10 | C5, E3, E11, F2 |
| **1.4** | **Instructor portal** | | **20** | |
| [1.4.1 · #20](https://github.com/pointfex-hq/Office-Hours/issues/20) | Owner access and integration fixtures | Hafizur | 6 | A13, D1, F1 |
| [1.4.2 · #24](https://github.com/pointfex-hq/Office-Hours/issues/24) | Knowledge and style editor | Abed | 6 | D2, E4 |
| [1.4.3 · #25](https://github.com/pointfex-hq/Office-Hours/issues/25) | Channel controls and review queue | Abed | 8 | D3, D4, E9 |
| **1.5** | **Messaging platform** | | **30** | |
| [1.5.1 · #10](https://github.com/pointfex-hq/Office-Hours/issues/10) | Inbound data service | Rahid | 5 | B1, B2 |
| [1.5.2 · #16](https://github.com/pointfex-hq/Office-Hours/issues/16) | Channel intake workflows | Alvi | 2 | B7 |
| [1.5.3 · #6](https://github.com/pointfex-hq/Office-Hours/issues/6) | Portable workflow exports | Shahariar | 2 | B8 |
| [1.5.4 · #11](https://github.com/pointfex-hq/Office-Hours/issues/11) | Dispatch authorization service | Rahid | 14 | E1, E2, E7, E8, E15, F5 |
| [1.5.5 · #18](https://github.com/pointfex-hq/Office-Hours/issues/18) | Delivery receipts and execution privacy | Alvi | 5 | E10, E13 |
| [1.5.6 · #23](https://github.com/pointfex-hq/Office-Hours/issues/23) | Data retention controls | Hafizur | 2 | E12 |
| **1.6** | **Release and pilot evidence** | | **23** | |
| [1.6.1 · #9](https://github.com/pointfex-hq/Office-Hours/issues/9) | Deployable application baseline | Rahid | 6 | A4, A5, A6 |
| [1.6.2 · #26](https://github.com/pointfex-hq/Office-Hours/issues/26) | Integrated acceptance report | Abed | 7 | E14, F6, F9 |
| [1.6.3 · #3](https://github.com/pointfex-hq/Office-Hours/issues/3) | Pilot evaluation results | Shahariar | 7 | A12, F7, F8 |
| [1.6.4 · #12](https://github.com/pointfex-hq/Office-Hours/issues/12) | Deployment and recovery runbook | Rahid | 3 | F10, F12 |
| **1.7** | **Project management** | | **8** | |
| [1.7.1 · #1](https://github.com/pointfex-hq/Office-Hours/issues/1) | Project plan and service intake | Shahariar | 3 | A1, A2 |
| [1.7.2 · #2](https://github.com/pointfex-hq/Office-Hours/issues/2) | Delegation and privacy agreement | Shahariar | 2 | A3 |
| [1.7.3 · #4](https://github.com/pointfex-hq/Office-Hours/issues/4) | Readiness and release decisions | Shahariar | 2 | A14, F11 |
| [1.7.4 · #8](https://github.com/pointfex-hq/Office-Hours/issues/8) | Operations handover | Shahariar | 1 | F13 |

The [MVP milestone](https://github.com/pointfex-hq/Office-Hours/milestone/1) tracks **26 work packages**. Each code above links to its issue. The **60 Gantt activities** are checkboxes inside those issues. Issue numbers identify packages and do not indicate execution order. A1 and A2 are complete by PM confirmation. Issue #1 is closed. [A3](https://github.com/pointfex-hq/Office-Hours/issues/2) is in progress.


## Who owns what

| Member | GitHub | Responsibility | Planned effort (h) |
| --- | --- | --- | ---: |
| Shahariar | shahariarreign | PM, Gmail workflows, pilot evaluation and release | 26.6 |
| Rahid | fhrahid | Backend lead, Django, PostgreSQL, approvals and dispatch | 26.6 |
| Alvi | arifurrahman2021 | WhatsApp, provider setup, intake and delivery recovery | 26.6 |
| Abed | Abed-Hossain01 | Frontend only, portal screens, accessibility and browser tests | 26.6 |
| Hafizur | Hafizur-Rahman-SD | AI backend, retrieval, model integration, access and retention | 26.6 |

The schedule totals 133 hours of planned work. Reviews, meetings and unplanned fixes are additional. Shahariar self-checks A1 and A2. The other 58 activities retain peer review. Shahariar takes over Gmail from Alvi after Day 2. The instructor approves content and permissions.

## Daily assignment board

A dagger (†) marks a shared task. Count each task once. The package owner coordinates delivery. The table below shows who does each part, in order.

| Day | Shahariar | Rahid | Alvi | Abed | Hafizur |
| ---: | --- | --- | --- | --- | --- |
| 1 | A1, A2, A3, A11† | A4, A5 | A7, A8 | — | A11† |
| 2 | A12, A14 | A6 | A9, A10 | A13† | A13† |
| 3 | B3, B4 | B1, B2 | — | D2 | C1, C2, D1 |
| 4 | — | — | B5, B6 | D3, D4 | C3, C4 |
| 5 | B8 | — | B7 | C6† | C5, C6† |
| 6 | E5 | E1, E2† | E6 | E2†, E4 | E3 |
| 7 | — | E7, E8 | E10, E11† | E9 | E11† |
| 8 | — | E15 | E13 | E14 | E12 |
| 9 | F3, F7 | F5 | F4 | F2†, F6 | F1, F2† |
| 10 | F8, F11, F13 | F10, F12 | — | F9 | — |

## Shared work in execution order

| Task | First contributor | Second contributor |
| --- | --- | --- |
| A11 | Shahariar (0.6 h) — Confirm instructor approval and select samples. | Hafizur (2.4 h) — Anonymize samples and label approved passages. |
| A13 | Hafizur (0.4 h) — Define the test payload and expected delivery states. | Abed (1.6 h) — Build mock review cards for email and chat. |
| C6 | Hafizur (1 h) — Generate both drafts and test missing evidence. | Abed (1 h) — Compare email and chat previews and flag display issues. |
| E2 | Rahid (1.6 h) — Bind approval to a revision and invalidate stale actions. | Abed (1.4 h) — Show when an edit cancels approval in the review screen. |
| E11 | Hafizur (0.4 h) — Replace and retire the rule and check audit references. | Alvi (1.6 h) — Replay both channel workflows after source changes. |
| F2 | Abed (1.6 h) — Run the portal scenarios and capture visible results. | Hafizur (0.4 h) — Check routing decisions against expected evidence. |

## Evidence reviews

Abed checks only what users see in the portal, inbox or chat. Implementers supply technical test results. Rahid coordinates technical review and obtains independent review of his own code.

- **Shahariar** — A4, A7, A8, A13, B5, B7, C6, D2, D3, E14, F6, F9
- **Rahid** — A11, A12, A14, B6, C1, C2, C4, D1, E11, E12, F1, F2
- **Alvi** — B3, B4, B8, D4, E2, E7, E8, E15, F5, F13
- **Abed** — A9, A10, C3, C5, E1, E3, E5, E6, E10, F3, F4, F7
- **Hafizur** — A3, A5, A6, B1, B2, E4, E9, E13, F8, F10, F11, F12

## Activity register by delivery stage

Each row is one checklist item in its package issue. The first named person coordinates delivery. The second verifies evidence. Follow the listed prerequisites and the Gantt workbook’s previous task for the same lead. Check the predecessor activity itself, even when its package stays open for later work. For example, C5 follows C4 and A3. C6 then follows C5. Waiting for all of #21 or #22 would deadlock this handoff.

### A. Kickoff and feasibility

| ID | Day | Owner / verifier | Hours | Needs | Task | Evidence required to close |
| --- | ---: | --- | ---: | --- | --- | --- |
| A1 | 1 | Shahariar / PM self-check | 1 | - | Confirm assignments and daily availability | Five members confirm their roles, review coverage and working-day capacity in the kickoff record. |
| A2 | 1 | Shahariar / PM self-check | 2 | A1 | Submit intake, SRS and service inventory | DevOps receives hosting, PostgreSQL, persistent n8n, HTTPS callbacks, model quota and release contacts. Track provisioning owners and due dates. |
| A3 | 1 | Shahariar / Hafizur | 2 | A1 | Agree delegation and privacy settings with instructor | Record allowed contacts/topics, exceptions, human handoff, review defaults, proposed 30/90-day retention and approved model/data budget. |
| A4 | 1 | Rahid / Shahariar | 2 | A2 | Verify repo access and document local configuration | All five can access dev. README and DEPLOY list pinned runtimes, commands and placeholder variables. Git and Docker ignore local secrets. |
| A5 | 1 | Rahid / Hafizur | 2 | A4 | Bootstrap Django and PostgreSQL | Compose postgres profile uses pinned PostgreSQL 16, named volume and health check. Dockerfile starts Django on 0.0.0.0:$PORT. |
| A6 | 2 | Rahid / Hafizur | 2 | A5 | Prove fresh clone, migration and CI | Run migration twice on empty DB, GET /health returns 200 with DB ready, and Linux CI runs build and Django tests on a PR to dev. |
| A7 | 1 | Alvi / Shahariar | 2 | A2 | Connect a Gmail test mailbox | Authorize sandbox OAuth and record callback ownership, account identity and a controlled receiver. |
| A8 | 1 | Alvi / Shahariar | 2 | A2 | Register WhatsApp Business test endpoints | Configure Meta app, test business number, callback and test phone. Record who can change the webhook. |
| A9 | 2 | Alvi / Abed | 2 | A7 | Prove Gmail round trip | Receive one email, obtain owner approval and reply in-thread. Save redacted IDs and recipient confirmation. |
| A10 | 2 | Alvi / Abed | 2 | A8 | Prove WhatsApp round trip | Receive one text, obtain owner approval and reply in the same chat. Save redacted provider ID and recipient confirmation. |
| A11 | 1 | Hafizur / Rahid | 3 | A3 | Prepare the development knowledge pack | One approved course brief with titled passages plus ten anonymized writing examples are available privately for development. Shahariar (0.6 h) — Confirm instructor approval and select samples. Hafizur (2.4 h) — Anonymize samples and label approved passages. |
| A12 | 2 | Shahariar / Rahid | 2 | A3 | Seal evaluation set and answer key | Store six routine and four exception prompts per channel plus five paired email tasks. Limit access until evaluation. |
| A13 | 2 | Hafizur / Shahariar | 2 | A3 | Prepare integration test data | Provide paired Gmail/chat examples with sender, conversation, evidence, draft revision, reason and delivery state. Rahid and Alvi agree the interface. Hafizur (0.4 h) — Define the test payload and expected delivery states. Abed (1.6 h) — Build mock review cards for email and chat. |
| A14 | 2 | Shahariar / Rahid | 1 | A6, A9, A10, A11, A12, A13 | Record Day 2 gate | Capture build and both real receipts. If approval is pending, mark channel blocked and assign escalation. Fixtures can support development but cannot close the live gate. |

### B. Channel adapters and inbound data

| ID | Day | Owner / verifier | Hours | Needs | Task | Evidence required to close |
| --- | ---: | --- | ---: | --- | --- | --- |
| B1 | 3 | Rahid / Hafizur | 3 | A6, A13 | Create connection, conversation and inbound schema | Migration enforces unique channel/account/provider ID. The same contact on different channels remains separate. |
| B2 | 3 | Rahid / Hafizur | 2 | B1 | Implement authenticated intake | Authenticated callback persists once before acknowledgment. An invalid integration credential fails and a replay returns the existing ID. |
| B3 | 3 | Shahariar / Alvi | 3 | A9, A13 | Normalize Gmail messages | n8n polling fetches the new body, sender, recipients, thread and message ID and maps them to the agreed payload. |
| B4 | 3 | Shahariar / Alvi | 2 | B3 | Filter automated and ambiguous email | Fixtures suppress self-mail, list mail, auto-replies and bounces. Attachments, Reply-To mismatch and group mail go to review. |
| B5 | 4 | Alvi / Shahariar | 3 | A10, A13 | Validate WhatsApp webhook origin and event type | Verify subscription challenge and signature on original payload. Reject forged events. Split inbound texts and status callbacks. |
| B6 | 4 | Alvi / Rahid | 2 | B5 | Normalize WhatsApp conversations | Map inbound timestamp, business account, contact and message ID. A media-only message requests owner handling. |
| B7 | 5 | Alvi / Shahariar | 2 | B2, B4, B6 | Connect both workflows to intake | Replay one event per channel twice. Database shows one inbound item per channel with the correct conversation. |
| B8 | 5 | Shahariar / Alvi | 2 | B7 | Version sanitized n8n workflows | Export both workflows, remove credentials and sample bodies, and verify test import and credential persistence across restart. |

### C. Evidence, voice and decisions

| ID | Day | Owner / verifier | Hours | Needs | Task | Evidence required to close |
| --- | ---: | --- | ---: | --- | --- | --- |
| C1 | 3 | Hafizur / Rahid | 3 | A11, A6 | Model versioned course sections | Create draft, publish, supersede and retire operations. Prior decisions can still reference their original section version. |
| C2 | 3 | Hafizur / Rahid | 2 | C1 | Build PostgreSQL full-text retrieval | A known question returns the approved section ID. Retired sections are absent from new results. |
| C3 | 4 | Hafizur / Abed | 2 | A11 | Derive and version the owner’s style guide | Owner edits greeting, length and sign-off. Draft edits affect preview only until published. |
| C4 | 4 | Hafizur / Rahid | 3 | C2, C3 | Implement structured model adapter | Send selected passages, current message and published style. Parse body, intents and evidence IDs. Invalid output and timeout return review reasons. |
| C5 | 5 | Hafizur / Abed | 3 | C4, A3 | Evaluate every intent before routing | Fixtures cover a supported question, conflicting evidence, sensitive content, human request and mixed extension/format request. Mixed cases hold the whole message. |
| C6 | 5 | Hafizur / Shahariar | 2 | C5 | Check channel voice and evidence on development fixtures | Produce an email and a shorter chat response for one fact. Missing or invalid evidence holds the response. Hand fixture results to Rahid. Hafizur (1 h) — Generate both drafts and test missing evidence. Abed (1 h) — Compare email and chat previews and flag display issues. |

### D. Instructor portal against fixtures

| ID | Day | Owner / verifier | Hours | Needs | Task | Evidence required to close |
| --- | ---: | --- | ---: | --- | --- | --- |
| D1 | 3 | Hafizur / Rahid | 2 | A13, A6 | Protect owner pages and commands | Signed-out requests fail on page and action routes. Signing out invalidates access. |
| D2 | 3 | Abed / Shahariar | 3 | D1 | Build source and style editors | Owner can edit, preview each channel, publish and retire a sample source against the fixture contract. |
| D3 | 4 | Abed / Shahariar | 2 | D1 | Build channel settings and pause controls | Show connected identity, health, mode, allowed contacts/topics, exceptions, disconnect and independent pause controls. |
| D4 | 4 | Abed / Alvi | 3 | D1 | Build review queue and item detail | Show source, original text, reason, recipient and revision. Edit, approve, dismiss and take over each have a distinct result; empty and error states render. |

### E. Integration and send controls

| ID | Day | Owner / verifier | Hours | Needs | Task | Evidence required to close |
| --- | ---: | --- | ---: | --- | --- | --- |
| E1 | 6 | Rahid / Abed | 2 | B2, C5, D3 | Persist per-channel delegation | New channels start in review with empty allowlists. Pausing or disconnecting one leaves the other available. |
| E2 | 6 | Rahid / Alvi | 3 | B2, D4 | Bind owner approval to a revision | Store revision, recipient, actor and action. Editing invalidates approval. Dismissal and takeover cancel pending work. Rahid (1.6 h) — Bind approval to a revision and invalidate stale actions. Abed (1.4 h) — Show when an edit cancels approval in the review screen. |
| E3 | 6 | Hafizur / Abed | 3 | C6, B7 | Join retrieval and routing to live intake | Persist draft, channel style, intents, source versions and reasons. Email and chat fixtures produce inspectable decisions. |
| E4 | 6 | Abed / Hafizur | 3 | D2, C6 | Connect editor UI to existing APIs | Publish and replace a source, change style, and preview both channels on the real backend. |
| E5 | 6 | Shahariar / Abed | 2 | B8 | Implement Gmail reply operation | Reply uses the authorized message ID and validated sender. Controlled recipient observes correct From, To and thread. |
| E6 | 6 | Alvi / Abed | 3 | B8 | Implement WhatsApp reply and window check | Send to the originating business conversation. Immediately before dispatch, refuse free-form delivery at or beyond 24 hours from latest inbound text. |
| E7 | 7 | Rahid / Alvi | 3 | E1, E2, E3 | Implement atomic outbound reservation | Manual and auto paths share one durable claim. Parallel claims cannot both submit. Save actor, policy and evidence versions. |
| E8 | 7 | Rahid / Alvi | 2 | E7 | Recheck state before dispatch | Revalidate sender/topic, active channel, pause, current conversation and evidence. A new inbound or prior manual response holds stale work. |
| E9 | 7 | Abed / Hafizur | 3 | E1, E2, E3, D4 | Connect review UI and activity history | UI shows queued, accepted, delivered when observable, failed and unknown. A stale approval gives an actionable message. |
| E10 | 7 | Alvi / Abed | 3 | E5, E6, E7 | Persist send receipts and reconcile unknown delivery | Simulate a lost acknowledgment. Check provider evidence where available; otherwise leave unknown for owner resolution. No blind resend. |
| E11 | 7 | Hafizur / Rahid | 2 | E3, E4 | Test corrections and stale evidence | Change the submission format rule from PDF to DOCX and retire it. New drafts cite the right version, queued stale answers are held and old audit IDs remain readable. Hafizur (0.4 h) — Replace and retire the rule and check audit references. Alvi (1.6 h) — Replay both channel workflows after source changes. |
| E12 | 8 | Hafizur / Rahid | 2 | A3, E3 | Implement approved retention settings | Expire seeded bodies/drafts and audit metadata on their respective cutoffs. Verify active records remain. |
| E13 | 8 | Alvi / Hafizur | 2 | E10 | Redact workflow execution data | Inspect a failed execution, export and logs. Redact bodies, tokens and phone numbers and configure approved execution expiry. |
| E14 | 8 | Abed / Shahariar | 3 | E8, E9, E10, E11 | Check both channels in the portal | In deployed dev demonstrate routine auto-send, edited review send, mixed-intent hold, human handoff and channel pause. Record redacted outcomes. |
| E15 | 8 | Rahid / Alvi | 2 | E8, E10 | Test dispatch races and restart recovery | Ten replays and concurrent approvals cause at most one submission per message. Restart during uncertain delivery and verify held/reconciled state. |

### F. Acceptance, release and handover

| ID | Day | Owner / verifier | Hours | Needs | Task | Evidence required to close |
| --- | ---: | --- | ---: | --- | --- | --- |
| F1 | 9 | Hafizur / Rahid | 2 | E13, E14 | Run AT-01 access and privacy checks | Check session expiry, revoked grant isolation, forged callbacks and redacted CI, backend and n8n logs. Include migration and health checks for AT-07. |
| F2 | 9 | Hafizur / Rahid | 2 | E11, E14 | Run AT-02 and AT-03 on deployed dev | Publish/replace/retire a source, compare channel styles, request an extension and ask for a human. Attach expected versus actual decisions. Abed (1.6 h) — Run the portal scenarios and capture visible results. Hafizur (0.4 h) — Check routing decisions against expected evidence. |
| F3 | 9 | Shahariar / Abed | 2 | E14 | Run AT-04 Gmail delivery | Inspect actual recipient mailbox and thread. Replay self-mail and bounce fixtures. Record original and outbound IDs privately with redacted evidence on issue. |
| F4 | 9 | Alvi / Abed | 2 | E14 | Run AT-05 WhatsApp delivery | Test a real text round trip, duplicate webhook and status callback. Test just inside, exactly at and beyond cutoff using controlled timestamps. |
| F5 | 9 | Rahid / Alvi | 2 | E14, E15 | Run AT-06 recovery on both channels | Repeat double approval, pause, source change and restart after lost acknowledgment on each adapter. Verify dispatch counts and audit records. |
| F6 | 9 | Abed / Shahariar | 2 | E14 | Run AT-07 timing and accessibility | Time ten messages per channel from provider visibility to the portal. At least 19/20 show a draft or review within 90 s. Test keyboard navigation at 360 px and desktop. |
| F7 | 9 | Shahariar / Abed | 3 | A12, E14 | Run AT-08 blind quality evaluation | Score six routine and four exception prompts per channel against sealed key. Record per-channel counts, at least 11/12 correct with evidence and 8/8 held. |
| F8 | 10 | Shahariar / Hafizur | 2 | A12, E14 | Time five paired email tasks with the instructor | Include review time, alternate order and record raw times. Compute 100 × (manual median − assisted median) / manual median against the 30% target. |
| F9 | 10 | Abed / Shahariar | 2 | F1, F2, F3, F4, F5, F6, F7 | Retest portal fixes and collect results | Retest portal defects in the browser. Each implementing owner fixes and retests their own defects and supplies build IDs, fix PR and result. Link these reports and leave failed checks open. |
| F10 | 10 | Rahid / Hafizur | 2 | E12, E13, F5 | Rehearse rollback and finalize DEPLOY.md | Pause sends, reconcile pending attempts, rehearse compatible rollback in staging and verify health. Document commands, migration order, external services and escalation contact. |
| F11 | 10 | Shahariar / Hafizur | 1 | F8, F9, F10 | Record go/hold decision per channel | Attach tested commit, redacted acceptance results, timing gaps and owner authorization. Identify each channel’s enabled mode and any outstanding release blocker. |
| F12 | 10 | Rahid / Hafizur | 1 | F11 | Verify approved promotion and live health | PM or DevOps merges tested dev into main only for approved release. Verify deployed build, /health, DB migration and authorized channel settings. On hold, record blocker instead. |
| F13 | 10 | Shahariar / Alvi | 1 | F12 | Hand over pilot operations | Instructor demonstrates pause and takeover. Name on-call integration owner, unresolved-send reviewer and next review date. Link release record and open follow-up issues. |

## PM checkpoints and schedule dependencies

- **Day 2 · A14.** Confirm fresh-clone CI and real, owner-approved round trips for Gmail and WhatsApp. Escalate unavailable accounts to DevOps. Mark a live proof pending while independent fixture-based work proceeds.
- **Day 5 · B8, C6 and D4.** Confirm normalized provider events, evidence and voice outputs, and the review-screen contract. Check the handoffs together before integrating.
- **Day 8 · E14 and E15.** Inspect a complete decision, approval, reservation and receipt. Verify pause, stale evidence and restart behavior before pilot evaluation.
- **Day 10 · F11–F13.** Record actual results and a separate go/hold decision for each channel. Confirm who monitors unknown deliveries and who can pause automation.

Critical paths from the SRS are A → B → E → F and A → C → E → F. Each spans ten working days. Portal work D has one day of float. If provider access or available hours change, Shahariar re-estimates the affected tasks and records the revised milestone.

## SRS coverage

| Requirement | Implementation | Acceptance evidence |
| --- | --- | --- |
| FR-01, NFR-01 · access, connection isolation and privacy | B2, B5, D1, D3, E1, E13 | F1 / AT-01 |
| FR-02, FR-03 · evidence and voice | A11, C1–C4, D2, E4, E11 | F2 / AT-02 |
| FR-04, FR-07, FR-08 · delegation and review | C5–C6, D3–D4, E1–E3, E9 | F2 / AT-03 and F5 / AT-06 |
| FR-05 · Gmail | B3–B4, B7, E5 | F3 / AT-04 |
| FR-06 · WhatsApp | B5–B7, E6 | F4 / AT-05 |
| FR-09, FR-10, NFR-02 · send controls and recovery | E7–E10, E15 | F4–F5 / AT-05–06 |
| NFR-03, NFR-04 · latency and accessibility | D1–D4, E9, E14 | F6 / AT-07 |
| NFR-05 · accuracy, escalation and time saved | A12, C4–C6 | F7–F8 / AT-08 |

## How to run this WBS in GitHub

1. **Plan.** Track the ten working days in MVP. Use one issue per work package with its numeric code and title. Assign the package owner. Each activity checkbox includes its ID, day, hours, predecessors, verifier, contributor where applicable and closure criteria. Use the SRS coverage table for traceability. Track Backlog → Ready → In progress → In review → Done.
2. **Build.** Each contributor branches from updated `dev` using `feature/<issue>-<activity>-<task>`, commits under their own account and opens a PR to `dev`. Reference the package with `Refs #5` and the activity ID, for example B3. Avoid auto-closing a multi-activity issue. Attach redacted checks and migration or configuration impact. For E7 include the concurrent-claim test showing one reservation.
3. **Review and integrate.** The named verifier checks each activity. Rahid coordinates technical review with independent review of his own changes. The PM reviews team PRs and merges after green CI and required approvals. PM-authored changes also need independent review. Record each contributor’s commits and PRs. Check off verified activities individually and close the issue only after all its criteria pass. Record partial work and any explicit reassignment before transferring responsibility.
4. **Release.** PM or DevOps merges tested `dev` into `main` after PM approval. DevOps manages production secrets. Notify DevOps early of new services, migrations or environment variable names, and update README, DEPLOY and .env.example when relevant.
5. **Maintain.** Each morning, confirm owner, blocker and next handoff. Each evening, record issue/PR links, actual hours and remaining effort. Split oversized tasks into child IDs. For scope changes, update impacted WBS IDs, requirements, estimates, dependencies and tests together.

## Related documents

[Schedule](Gantt.md) · [Requirements and acceptance tests](../requirements/SRS.md) · [Contribution guide](../../CONTRIBUTING.md)
