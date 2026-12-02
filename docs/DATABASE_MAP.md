# Database map — schema source index
Baseline 1581b1c. Static migration inspection only; no production DB access or migration performed. This is not an exhaustive schema dump.
| Boundary | Source | Observed contract |
|---|---|---|
| Family | database/migrations/001_family.sql | lolo_parents, lolo_parent_sessions, lolo_children; parent FK, hashed sessions, expiry/revocation, coarse age bands |
| Progress | database/migrations/002_progress.sql | lolo_child_progress: child PK/FK, revision >=1, JSONB snapshot, last_operation UUID |
| Consent/homework/billing | database/migrations/003_voice_consent.sql, 004_homework_staging.sql, 005_homework_review.sql, 006_billing_staging.sql, 010_discount_coupons.sql | paths discovered; inspect full SQL and runtime before claiming production status |
| Pilot | database/pilot/001_credentials.sql, database/homework-staging/002_quiz.sql | isolated synthetic migration tracks; never apply blindly to production |
| Admin | admin-src/migrations/001_admin.sql | lolo_admin_users, sessions, audit; role enum, TOTP fields, lockout, hashed session tokens |
| CMS | admin-src/migrations/002_cms_drafts.sql through 006_source_uploads.sql | draft, review, delivery, proxy login, uploads; inspect each migration |
| AI requests | admin-src/migrations/007_ai_requests.sql | request ID, actor and timestamp only; no prompt/result storage |
| Public catalog | database/content-catalog/001_catalog.sql | lolo_public_content_catalog: draft UUID, bounded sequence, signed envelope JSONB; PUBLIC revoked; separate SELECT-only student role |
Operator rules: inspect database/bootstrap-neon.sql and current migration runners, verify actual DB/role identity and schema readiness without secrets, use disposable DBs for tests, review backup/restore and rollback before migration. Do not infer isolation from different DSN strings. Do not expose child records or run production SQL without explicit authorization. See FAMILY_BACKEND.md and current code for exact flags and procedures.
