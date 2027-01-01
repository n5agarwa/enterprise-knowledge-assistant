# Instructions for AI coding agents

This is an independently implemented *portfolio prototype* of an enterprise conversational knowledge assistant. Prefer a working, testable milestone to cosmetic commit activity.

- Read `README.md` and `ROADMAP.md` before selecting work.
- Pick one unfinished roadmap issue and verify it isn't in an open PR.
- Use Python >=3.11; run `pytest -q` and `ruff check app tests scripts` before claiming validation.
- Use no employer secrets, private documents, production Jira/Confluence endpoints, or sensitive personal data.
- Never bypass tenant isolation, weaken authorization, or mix tenant data in retrieval.
- Changes to authentication, document permissions, prompt safety or deletion require additional adversarial tests.
- Use feature branches and draft PRs. Do not merge into `main` without explicit approval.
- Present actual files, commands, outputs, and limitations; do not fabricate results.
- Extend the existing application before adding unnecessary frameworks.
