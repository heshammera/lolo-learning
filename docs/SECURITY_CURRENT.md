# Security continuation gates
Read SECURITY_AUDIT.md first; this overlay does not close historical findings. Baseline 1581b1c.
- Keep API keys and signing material server/private operator only; never read or print .env values, tokens or child audio/transcripts.
- Admin MFA, server-side role checks and revocable sessions are distinct from local parent PIN. Verify effective owner-only deployment; role enum alone is not proof.
- Family ownership and consent must be verified independently; synthetic pilot must remain isolated from real accounts and data. No real child data before review.
- SECURITY_AUDIT.md documents opt-in PostgreSQL shared admission limits (migration 015, LOLO_SHARED_REQUEST_BUDGET=required). Verify actual configuration and fail-closed behavior; admission count is not monetary cost or entitlement. Do not claim distributed limits absent merely because old README says process-local.
- Public catalog runtime must be SELECT-only, independent from admin and family; private signing and pinned trust; no unreviewed AI content.
- Before commercial release verify shared limits, quotas, provider data retention/consent, CSP and monitoring, backup/restore, least privilege, account isolation and payment webhook integrity.
No production permissions, secrets, consent or data were inspected or changed in this audit.
