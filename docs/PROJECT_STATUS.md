# Evidence-based project status
Snapshot 2026-12-02; baseline 1581b1c. Status dimensions are independent: implemented, merged, CI-tested, deployed, verified in production, blocked/unknown. Commit messages indicate historical work, not independently rerun tests.
| Area | Evidence / current status | Remaining verification |
|---|---|---|
| Built-in curriculum | README: 140 lessons, 48 foundation, 48 Connect Plus 1, 44 Math | Validate current catalog and school edition; complete question banks/accessibility |
| Voice tutor | README: Gemini/OpenAI realtime and startup fallback | Live provider behavior, mid-session recovery, pronunciation validity; README has inconsistent provider ordering, inspect code |
| Assessment | README: deterministic writing/math, versioned evidence, oral word matching | Open conversation independent assessment, mastery prerequisites and spaced repetition |
| Offline | docs/OFFLINE_ARCHITECTURE.md: bundled Android, browser service worker, local review and progress | Physical airplane-mode boot, update continuity, real device voice; no general cross-device sync verified |
| Android splash/signing | Historical commits describe approved full-screen splash and packaging; docs/ANDROID_SIGNING.md | Physical device and signer compatibility, signed release artifact |
| Admin mobile | a24a44a merged and production READY at snapshot | Actual owner workflow smoke test |
| Documents | 3f4c66e merge: encrypted chunked 10 MiB and PDF up to 200 pages; c851442 review | Production schema readiness, actual PDF/DOCX extraction quality; no claim of universal OCR |
| Curriculum authoring | 10814b3 multi-unit builder; c82405e reviewed AI handoff; 1581b1c direct generation merged | Production direct generation, provider/quota/consent, real source review |
| Catalog | e7e047f signed export bridge; c0b660a readiness/role boundaries | End-to-end production signed publication and client retrieval |
| Families/accounts | Historical commits describe isolated synthetic registration, recovery, email, sync, owner suspension | Real account activation, privacy, migration, isolation and cross-device sync |
| Teachers/homework | Historical commits describe grant-scoped synthetic authoring, eight deterministic types, deadlines, reports/notices | Production roles, end-to-end family/teacher pilot |
| Adaptive learning | Historical commits describe offline difficulty pilot, guided phoneme fixtures and hints | Educational validation and real-world evidence |
| Subscription | Historical commits describe synthetic renewal, prorated Plus-to-Family upgrade, expiry directory | Real billing/payment, entitlements, reconciliation, consent and commercial readiness |
| Security/operations | README warns per-process rate limiting; role-boundary commits exist | Central limits, backups/restoration, privacy, production observability |
Sources: README.md, OFFLINE_ARCHITECTURE.md, ANDROID_SIGNING.md, https://github.com/heshammera/lolo-learning/commits/main/ and Vercel deployment history. This audit did not run tests or access production data. No numerical completion percentage is an acceptance criterion.

## Continuity guard proposal (2026-12-02)
Added a PR path check and unit tests on development/documentation-guard. Requires HANDOVER and PROJECT_STATUS changes for non-documentation paths; checks file presence, not truth or completeness. CI execution and required branch protection are not yet verified. Portable environment PR #104 remains pending verification. Next: verify guard tests and CI before merge, then owner configures required check if approved.

## Portable development checkpoint (2026-12-02)
PR #104 adds Dev Container configuration and setup/smoke scripts. Owner screenshots show Portable development verification runs #1 and #2 successful before this documentation update. Recheck current PR checks after update. Actual Codespaces build, physical Android testing and external backups remain unverified. PR #105 guard and #106 recovery runbooks merged. Next: verify current checks, merge #104, test private Codespace and configure owner-approved branch rules.
