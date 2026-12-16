# Project continuity

- At the start of work, read [LOGBOOK.md](LOGBOOK.md), especially Current handoff and Open plans. Consult the linked feature documents when relevant.
- After a meaningful build, fix, plan, verification pass, or deployment, update the logbook's current handoff and add a dated history entry. Record the outcome, relevant files/docs, checks actually run, limitations, and next step. Documentation-only work needs an entry too.
- Give build entries `B` IDs and plan entries `P` IDs. Keep existing IDs stable. Update a plan's status when implementation or verification changes it, and link it to the corresponding build entry.
- Clearly distinguish planned, implemented locally, verified locally, deployed, and verified live. Test counts and deployment evidence must include their date; do not present earlier checks as newly run.
- Preserve existing user changes and historical entries. Correct inaccurate history with an explicit correction rather than silently rewriting it. Never store credentials, tokens, or private message content in the logbook.
- Treat the logbook as a navigation and handoff record. Keep detailed specifications and setup instructions in their existing documents and link to them.
