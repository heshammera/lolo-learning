# Release management
Use existing deployment and signing runbooks. A release is not merely a successful commit or preview.
Before release: record exact main SHA, scope, required CI results, migration compatibility, offline and physical-device evidence where applicable, signer/version code, rollback plan and owner approval. Do not use paid AI or production data in automated tests.
After release: verify actual production deployment SHA and health, record artifact identifiers and checksums, update HANDOVER and PROJECT_STATUS, and record skipped checks. Keep Android signing continuity and signed catalog compatibility. Never commit secrets.
Rollback: use authorized Vercel rollback or a reviewed revert, not force push. Database recovery is a separate decision; do not blindly reverse destructive migrations. Android rollback may require a higher version code and same signer. Preserve local progress.
Release checklist is guidance only; no tags, releases, production deployments or backups were created by this document.
