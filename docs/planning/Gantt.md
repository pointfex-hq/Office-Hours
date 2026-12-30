# Ten-day delivery schedule

19–28 December 2026 · Bangladesh time · [Activity criteria](WBS.md) · [Original planning workbook](Gantt.xlsx)

Start with the first unchecked activity whose prerequisites and previous lead task are complete. A dependency is one activity, even when the related issue spans multiple days. Hours are cumulative planning offsets from zero using an eight-hour day. They are not clock times or attendance records. See the WBS for the six shared handoffs.

The original workbook predates the PM decision to self-check A1 and A2. Use the review column here and the WBS for current assignments. Alvi has ten peer reviews. Each other contributor has twelve.

| Day | Hours | Activity | Package | Lead | Review | Needs | Previous for lead |
| ---: | ---: | --- | --- | --- | --- | --- | --- |
| 1 | 0–1 | **A1** Confirm assignments and daily availability | [1.7.1 · #1](https://github.com/pointfex-hq/Office-Hours/issues/1) | Shahariar | PM self-check | — | — |
| 1 | 1–3 | **A2** Submit intake, SRS and service inventory | [1.7.1 · #1](https://github.com/pointfex-hq/Office-Hours/issues/1) | Shahariar | PM self-check | A1 | A1 |
| 1 | 3–5 | **A3** Agree delegation and privacy settings with instructor | [1.7.2 · #2](https://github.com/pointfex-hq/Office-Hours/issues/2) | Shahariar | Hafizur | A1 | A2 |
| 1 | 3–5 | **A4** Verify repo access and document local configuration | [1.6.1 · #9](https://github.com/pointfex-hq/Office-Hours/issues/9) | Rahid | Shahariar | A2 | — |
| 1 | 3–5 | **A7** Connect a Gmail test mailbox | [1.1.1 · #13](https://github.com/pointfex-hq/Office-Hours/issues/13) | Alvi | Shahariar | A2 | — |
| 1 | 5–8 | **A11** Prepare the development knowledge pack | [1.3.1 · #19](https://github.com/pointfex-hq/Office-Hours/issues/19) | Hafizur | Rahid | A3 | — |
| 1 | 5–7 | **A5** Bootstrap Django and PostgreSQL | [1.6.1 · #9](https://github.com/pointfex-hq/Office-Hours/issues/9) | Rahid | Hafizur | A4 | A4 |
| 1 | 5–7 | **A8** Register WhatsApp Business test endpoints | [1.2.1 · #14](https://github.com/pointfex-hq/Office-Hours/issues/14) | Alvi | Shahariar | A2 | A7 |
| 2 | 8–10 | **A12** Seal evaluation set and answer key | [1.6.3 · #3](https://github.com/pointfex-hq/Office-Hours/issues/3) | Shahariar | Rahid | A3 | A3 |
| 2 | 8–10 | **A13** Prepare integration test data | [1.4.1 · #20](https://github.com/pointfex-hq/Office-Hours/issues/20) | Hafizur | Shahariar | A3 | A11 |
| 2 | 8–10 | **A6** Prove fresh clone, migration and CI | [1.6.1 · #9](https://github.com/pointfex-hq/Office-Hours/issues/9) | Rahid | Hafizur | A5 | A5 |
| 2 | 8–10 | **A9** Prove Gmail round trip | [1.1.1 · #13](https://github.com/pointfex-hq/Office-Hours/issues/13) | Alvi | Abed | A7 | A8 |
| 2 | 10–12 | **A10** Prove WhatsApp round trip | [1.2.1 · #14](https://github.com/pointfex-hq/Office-Hours/issues/14) | Alvi | Abed | A8 | A9 |
| 2 | 12–13 | **A14** Record Day 2 gate | [1.7.3 · #4](https://github.com/pointfex-hq/Office-Hours/issues/4) | Shahariar | Rahid | A6, A9, A10, A11, A12, A13 | A12 |
| 3 | 16–19 | **B1** Create connection, conversation and inbound schema | [1.5.1 · #10](https://github.com/pointfex-hq/Office-Hours/issues/10) | Rahid | Hafizur | A6, A13 | A6 |
| 3 | 16–19 | **B3** Normalize Gmail messages | [1.1.2 · #5](https://github.com/pointfex-hq/Office-Hours/issues/5) | Shahariar | Alvi | A9, A13 | A14 |
| 3 | 16–19 | **C1** Model versioned course sections | [1.3.1 · #19](https://github.com/pointfex-hq/Office-Hours/issues/19) | Hafizur | Rahid | A11, A6 | A13 |
| 3 | 19–21 | **D1** Protect owner pages and commands | [1.4.1 · #20](https://github.com/pointfex-hq/Office-Hours/issues/20) | Hafizur | Rahid | A13, A6 | C1 |
| 3 | 21–24 | **D2** Build source and style editors | [1.4.2 · #24](https://github.com/pointfex-hq/Office-Hours/issues/24) | Abed | Shahariar | D1 | — |
| 3 | 19–21 | **B2** Implement authenticated intake | [1.5.1 · #10](https://github.com/pointfex-hq/Office-Hours/issues/10) | Rahid | Hafizur | B1 | B1 |
| 3 | 19–21 | **B4** Filter automated and ambiguous email | [1.1.2 · #5](https://github.com/pointfex-hq/Office-Hours/issues/5) | Shahariar | Alvi | B3 | B3 |
| 3 | 21–23 | **C2** Build PostgreSQL full-text retrieval | [1.3.1 · #19](https://github.com/pointfex-hq/Office-Hours/issues/19) | Hafizur | Rahid | C1 | D1 |
| 4 | 24–27 | **B5** Validate WhatsApp webhook origin and event type | [1.2.2 · #15](https://github.com/pointfex-hq/Office-Hours/issues/15) | Alvi | Shahariar | A10, A13 | A10 |
| 4 | 24–26 | **C3** Derive and version the owner’s style guide | [1.3.2 · #21](https://github.com/pointfex-hq/Office-Hours/issues/21) | Hafizur | Abed | A11 | C2 |
| 4 | 24–26 | **D3** Build channel settings and pause controls | [1.4.3 · #25](https://github.com/pointfex-hq/Office-Hours/issues/25) | Abed | Shahariar | D1 | D2 |
| 4 | 26–29 | **C4** Implement structured model adapter | [1.3.2 · #21](https://github.com/pointfex-hq/Office-Hours/issues/21) | Hafizur | Rahid | C2, C3 | C3 |
| 4 | 26–29 | **D4** Build review queue and item detail | [1.4.3 · #25](https://github.com/pointfex-hq/Office-Hours/issues/25) | Abed | Alvi | D1 | D3 |
| 4 | 27–29 | **B6** Normalize WhatsApp conversations | [1.2.2 · #15](https://github.com/pointfex-hq/Office-Hours/issues/15) | Alvi | Rahid | B5 | B5 |
| 5 | 32–34 | **B7** Connect both workflows to intake | [1.5.2 · #16](https://github.com/pointfex-hq/Office-Hours/issues/16) | Alvi | Shahariar | B2, B4, B6 | B6 |
| 5 | 32–35 | **C5** Evaluate every intent before routing | [1.3.3 · #22](https://github.com/pointfex-hq/Office-Hours/issues/22) | Hafizur | Abed | C4, A3 | C4 |
| 5 | 34–36 | **B8** Version sanitized n8n workflows | [1.5.3 · #6](https://github.com/pointfex-hq/Office-Hours/issues/6) | Shahariar | Alvi | B7 | B4 |
| 5 | 35–37 | **C6** Check channel voice and evidence on development fixtures | [1.3.2 · #21](https://github.com/pointfex-hq/Office-Hours/issues/21) | Hafizur | Shahariar | C5 | C5 |
| 6 | 40–42 | **E1** Persist per-channel delegation | [1.5.4 · #11](https://github.com/pointfex-hq/Office-Hours/issues/11) | Rahid | Abed | B2, C5, D3 | B2 |
| 6 | 40–43 | **E3** Join retrieval and routing to live intake | [1.3.3 · #22](https://github.com/pointfex-hq/Office-Hours/issues/22) | Hafizur | Abed | C6, B7 | C6 |
| 6 | 40–43 | **E4** Connect editor UI to existing APIs | [1.4.2 · #24](https://github.com/pointfex-hq/Office-Hours/issues/24) | Abed | Hafizur | D2, C6 | D4 |
| 6 | 40–42 | **E5** Implement Gmail reply operation | [1.1.3 · #7](https://github.com/pointfex-hq/Office-Hours/issues/7) | Shahariar | Abed | B8 | B8 |
| 6 | 40–43 | **E6** Implement WhatsApp reply and window check | [1.2.3 · #17](https://github.com/pointfex-hq/Office-Hours/issues/17) | Alvi | Abed | B8 | B7 |
| 6 | 42–45 | **E2** Bind owner approval to a revision | [1.5.4 · #11](https://github.com/pointfex-hq/Office-Hours/issues/11) | Rahid | Alvi | B2, D4 | E1 |
| 7 | 48–50 | **E11** Test corrections and stale evidence | [1.3.3 · #22](https://github.com/pointfex-hq/Office-Hours/issues/22) | Hafizur | Rahid | E3, E4 | E3 |
| 7 | 48–51 | **E7** Implement atomic outbound reservation | [1.5.4 · #11](https://github.com/pointfex-hq/Office-Hours/issues/11) | Rahid | Alvi | E1, E2, E3 | E2 |
| 7 | 48–51 | **E9** Connect review UI and activity history | [1.4.3 · #25](https://github.com/pointfex-hq/Office-Hours/issues/25) | Abed | Hafizur | E1, E2, E3, D4 | E4 |
| 7 | 51–54 | **E10** Persist send receipts and reconcile unknown delivery | [1.5.5 · #18](https://github.com/pointfex-hq/Office-Hours/issues/18) | Alvi | Abed | E5, E6, E7 | E6 |
| 7 | 51–53 | **E8** Recheck state before dispatch | [1.5.4 · #11](https://github.com/pointfex-hq/Office-Hours/issues/11) | Rahid | Alvi | E7 | E7 |
| 8 | 56–58 | **E12** Implement approved retention settings | [1.5.6 · #23](https://github.com/pointfex-hq/Office-Hours/issues/23) | Hafizur | Rahid | A3, E3 | E11 |
| 8 | 56–58 | **E13** Redact workflow execution data | [1.5.5 · #18](https://github.com/pointfex-hq/Office-Hours/issues/18) | Alvi | Hafizur | E10 | E10 |
| 8 | 56–59 | **E14** Check both channels in the portal | [1.6.2 · #26](https://github.com/pointfex-hq/Office-Hours/issues/26) | Abed | Shahariar | E8, E9, E10, E11 | E9 |
| 8 | 56–58 | **E15** Test dispatch races and restart recovery | [1.5.4 · #11](https://github.com/pointfex-hq/Office-Hours/issues/11) | Rahid | Alvi | E8, E10 | E8 |
| 9 | 64–66 | **F1** Run AT-01 access and privacy checks | [1.4.1 · #20](https://github.com/pointfex-hq/Office-Hours/issues/20) | Hafizur | Rahid | E13, E14 | E12 |
| 9 | 66–68 | **F2** Run AT-02 and AT-03 on deployed dev | [1.3.3 · #22](https://github.com/pointfex-hq/Office-Hours/issues/22) | Hafizur | Rahid | E11, E14 | F1 |
| 9 | 64–66 | **F3** Run AT-04 Gmail delivery | [1.1.3 · #7](https://github.com/pointfex-hq/Office-Hours/issues/7) | Shahariar | Abed | E14 | E5 |
| 9 | 64–66 | **F4** Run AT-05 WhatsApp delivery | [1.2.3 · #17](https://github.com/pointfex-hq/Office-Hours/issues/17) | Alvi | Abed | E14 | E13 |
| 9 | 64–66 | **F5** Run AT-06 recovery on both channels | [1.5.4 · #11](https://github.com/pointfex-hq/Office-Hours/issues/11) | Rahid | Alvi | E14, E15 | E15 |
| 9 | 64–66 | **F6** Run AT-07 timing and accessibility | [1.6.2 · #26](https://github.com/pointfex-hq/Office-Hours/issues/26) | Abed | Shahariar | E14 | E14 |
| 9 | 66–69 | **F7** Run AT-08 blind quality evaluation | [1.6.3 · #3](https://github.com/pointfex-hq/Office-Hours/issues/3) | Shahariar | Abed | A12, E14 | F3 |
| 10 | 72–74 | **F10** Rehearse rollback and finalize DEPLOY.md | [1.6.4 · #12](https://github.com/pointfex-hq/Office-Hours/issues/12) | Rahid | Hafizur | E12, E13, F5 | F5 |
| 10 | 72–74 | **F8** Time five paired email tasks with the instructor | [1.6.3 · #3](https://github.com/pointfex-hq/Office-Hours/issues/3) | Shahariar | Hafizur | A12, E14 | F7 |
| 10 | 72–74 | **F9** Retest portal fixes and collect results | [1.6.2 · #26](https://github.com/pointfex-hq/Office-Hours/issues/26) | Abed | Shahariar | F1, F2, F3, F4, F5, F6, F7 | F6 |
| 10 | 74–75 | **F11** Record go/hold decision per channel | [1.7.3 · #4](https://github.com/pointfex-hq/Office-Hours/issues/4) | Shahariar | Hafizur | F8, F9, F10 | F8 |
| 10 | 75–76 | **F12** Verify approved promotion and live health | [1.6.4 · #12](https://github.com/pointfex-hq/Office-Hours/issues/12) | Rahid | Hafizur | F11 | F10 |
| 10 | 76–77 | **F13** Hand over pilot operations | [1.7.4 · #8](https://github.com/pointfex-hq/Office-Hours/issues/8) | Shahariar | Alvi | F12 | F11 |
