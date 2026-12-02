# Deployment and rollback
Baseline 1581b1c. Read AGENTS.md and ANDROID_SIGNING.md. No deployment executed by this audit.
1. Identify current main SHA, exact CI runs, deployment target and currently serving SHA; capture last known good deployment and migration state.
2. Review scoped diff and regression evidence. Preview READY is not production verification. Owner approval required for production promotion, live paid calls, signing and destructive operations.
3. Vercel: verify correct project/root, runtime packaging, environment variable names only, redacted readiness and role boundaries. Admin URL https://lolo-admin-mu.vercel.app. Do not copy secrets between environments.
4. Content: reviewed draft -> approved release -> private export/signing -> independent catalog -> client verification/install. Inspect scripts/export_content.py, scripts/publish_content.py and scripts/check_content_readiness.py before execution. No production write without authorization.
5. Android: existing Build Lolo Android APK workflow; debug test-only, signed release explicit main dispatch with operator-controlled signer. Preserve com.heshammera.lolo; verify same signer and increasing versionCode; back up signed artifacts and test upgrade without data loss.
6. Rollback: stop rollout, identify exact failing SHA and last good deployment; use authorized Vercel rollback or reviewed revert as appropriate. Do not force push main. Database rollback is separate; inspect migration compatibility, backup and restore plan first. Do not blindly reverse migrations or uninstall Android. Verify restored service and data integrity.
7. Record SHA, CI/deployment links, smoke checks, skipped checks, incidents and next task in HANDOVER.md.
