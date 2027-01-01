# Security model and limitations

## Threat model

1. **Cross-tenant data leakage:** all retrieval/document APIs filter by tenant ID; conversation APIs filter by tenant AND user. Tests exercise unauthorized reads and deletion.
2. **Prompt injection in uploaded documents:** retrieval passages are explicitly marked untrusted and given no tool privileges. This is mitigation, **not a complete guarantee** against prompt injection.
3. **Secrets:** OpenAI credentials and tenant API keys are read from environment variables, never served to the browser. Only a user-pasted tenant key is stored in the browser's sessionStorage (not long-lived storage). For production, use an OIDC login with an HttpOnly cookie rather than browser-managed API keys.
4. **Upload abuse:** restrict to text/Markdown/PDF, 2 MiB, max 50 PDF pages, and max extracted character count. Reject corrupt PDFs and unsupported formats. Production needs malware scanning, resource quotas and untrusted-file isolation.
5. **Stored data:** SQLite files are local and excluded from Git. For real enterprise deployment, add encryption at rest, backup controls, retention policies and centralized tenant audit records.
6. **Retrieval safety:** answer instructions require citations or abstention. The current MVP does not technically prove citation faithfulness; planned evals will measure it.
7. **Denial of service:** current MVP lacks authentication rate limiting, concurrent model limits, and job queues. Keep non-demo deployment private until those controls exist.
8. **Output safety:** browser UI uses `textContent` rather than injecting unsanitized document/model HTML.

## Deployment boundary

The `DEMO_MODE=true` setting is allowed only in `APP_ENV=development`. Do not expose a demo instance to the internet. API key auth is only an MVP demonstration of tenant scoping; it is not production IAM.
