# System architecture · proposed MVP

```mermaid
flowchart LR
    G[Gmail] <-->|Polling and threaded replies| N[n8n]
    W[WhatsApp Business] <-->|Verified events and service replies| N
    N <-->|Authenticated intake, dispatch and receipts| D[Django]
    I[Instructor] <-->|Private portal| D
    D <-->|Versions, decisions and reservations| P[(PostgreSQL)]
    D <-->|Limited input and structured draft| M[Groq]
```

1. n8n checks the channel event, separates delivery callbacks and normalizes incoming text. Gmail suppresses self-mail, bounces, lists and automatic messages. WhatsApp validates the original signed payload before parsing.
2. Django authenticates the integration, scopes the conversation by channel and account, and stores each provider message once before acknowledging it.
3. Retrieve active course sections with PostgreSQL full-text search. Use only the minimum authorized text, excerpts and published style. Validate model output and evidence IDs. The model cannot authorize a send.
4. Hold mixed, sensitive, unsupported or ambiguous requests for the instructor. Editing cancels approval. Human takeover cancels queued automation for the conversation.
5. Django validates the revision, recipient, policy, evidence, latest inbound and pause state. Manual and automatic paths compete for one durable reservation. Enforce the WhatsApp window immediately before submission.
6. n8n returns a receipt. Keep unknown outcomes on hold until reconciled. Never blindly retry an uncertain submission.

See [example contracts](api-contracts.md) and [infrastructure decisions](../management/project-decisions.md).
