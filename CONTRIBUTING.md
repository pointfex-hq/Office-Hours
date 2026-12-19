# Contributing to Office Hours

1. Find your [work package](docs/planning/WBS.md) and check the [activity dependencies](docs/planning/Gantt.md). Use the existing issue for each package. Open a new issue only for a distinct defect or agreed scope change.
2. Start from current `dev` with a clean working tree. Use your GitHub-linked identity. Example for B3 after its prerequisites pass:

   ```sh
   git switch dev
   git pull --ff-only origin dev
   git switch -c feature/5-b3-gmail-normalization
   ```

3. Stage only your own files by path. Inspect `git diff --cached` and `git diff --cached --check`. Keep credentials, raw messages, private documents, local environments and unsanitized n8n exports out of commits. Use descriptive commits such as `feat(gmail): normalize inbound messages (B3, refs #5)`.
4. Push your branch with `git push -u origin HEAD`. Open a PR to `dev`. Reference the issue and activity without automatically closing a multi-activity package. Include redacted verification evidence, configuration and migration impact. Use the implemented deployment guide for runtime checks once the backend lands.
5. The activity verifier checks results. Rahid coordinates technical review and obtains independent review for his own code. The PM reviews team PRs and merges after required approvals and green CI. PM-authored work also needs independent review. Preserve individual authorship on shared work. Record any reassignment and remaining scope before takeover.
6. Check off verified activities individually. Close a package only when every activity has evidence. Publish a redacted summary rather than private evidence. Only the PM or DevOps promotes tested `dev` to `main` after release approval. Never push directly to shared branches.

## Interface changes

Propose the change in the owning issue. Include an example before and after, affected producers and consumers, and any compatibility or migration steps. Update the contract and fixtures together. Confirm handoffs before merging.
