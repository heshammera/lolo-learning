# Verification matrix
Baseline 1581b1c. Inspected workflow definitions; no tests rerun for this documentation audit. Historical pass evidence is in COMPLETED_TASKS.md and MASTER_REQUIREMENTS_STATUS.md; verify current SHA separately.
| Area | Existing verification entry | Acceptance / outstanding |
|---|---|---|
| Student core | build-android.yml: Python unittest discovery, storage, assessment, curriculum, learning, timers, parent gate, syntax checks | no regression, stable IDs, corrupt storage handling |
| Activities | activity-engine.test.cjs, activity-library.test.cjs, visual-assessment.test.cjs | registry compatibility, invalid inputs rejected, deterministic grading |
| Offline | offline.test.cjs, browser-offline.cjs, content-install-browser.cjs, content-e2e-browser.cjs | offline reload, scoped resume, tamper rejection; physical airplane-mode test outstanding |
| Android | build-android.yml: npm ci, prepare:web, cap sync, Gradle debug/release, verify_apk_assets.py, test_android_signing.sh | actual device splash, mic, signer and upgrade preservation outstanding |
| Admin | admin-identity.yml: disposable PostgreSQL admin and pilot, test_admin*.py, test_cms_drafts.py, admin-visual-browser.cjs | role isolation, MFA, draft revisions, browser flow; production owner smoke outstanding |
| Catalog | content-catalog.yml: disposable catalog/admin DBs, test_content_catalog_db.py, test_content_delivery.py, test_admin_content_packages.py, test_content_release_pipeline.py | actual loopback API/browser release; production publication and trust outstanding |
| Family/homework/billing | discover current family and staging workflows, run relevant DB and browser tests | ownership, consent, revision conflicts, replay, synthetic isolation; real accounts/payment not verified |
| Voice | deterministic mocked transport and lifecycle tests | explicit owner consent for paid live smoke; no child audio/transcript logging |
| Operations | manual staging readiness, restore rehearsal, exact deployment SHA | production acceptance requires actual evidence |
Workflow path filters mean docs-only pushes may not run application checks. Do not report skipped as passed. Record command, SHA, environment, outcome, run URL and limitations. Never use production DB or paid AI in automated tests.
