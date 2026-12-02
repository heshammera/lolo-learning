# Feature registry — handover index
Baseline 1581b1c (2026-12-02). This supplements MASTER_REQUIREMENTS_STATUS.md; do not erase its milestone history. Runtime capability must be derived from code, not this index.
| Domain | Existing capability/evidence | Open boundary |
|---|---|---|
| Learning scope | lesson/unit/curriculum, persisted resume; COMPLETED_TASKS.md | verify boundaries on device |
| Curriculum | versioned 140 built-in lessons, subject/skill registry | current school editions, educator-reviewed prerequisites, question banks |
| Local learning | profile isolation, review, achievements, deterministic assessment | mastery limited to evidence; no broad pronunciation claim |
| Voice | Gemini/OpenAI, setup fallback, timers and safety limits | mid-session failover, real provider consent and shared limits |
| Admin | independent CMS, identity/MFA, draft/review/release, visual editor, mobile workspace | owner production smoke and permission audit |
| Documents | PDF/DOCX, 10 MiB chunks, 200-page PDF, extraction review | production schema, scanned-source quality, actual source validation |
| AI authoring | reviewed-source multi-unit draft and direct generation merged | production readiness, consent, quotas and review |
| Delivery | signed packages, private export, independent catalog, offline install | real trust configuration and end-to-end production |
| Families | local profiles, isolated hosted synthetic identity/recovery/sync | real consent, production accounts and sync |
| Homework | synthetic teacher grants, allocations, deadlines, eight deterministic grading types, reports/notices | real uploads and production workflow |
| Billing | synthetic renewals, upgrade quote, expiry directory | real payment and reconciliation |
## Activity library
Source: admin-src/activity-library.cjs; actual support and version derived from activity-engine.js, not authoring labels. 29 definitions observed: choice, true-false, multi-choice, sequence, match, numeric, classify, fill-blank, free-text, image-hotspot, drag-drop, speech-repeat, phoneme-score, dictation, conversation, trace, free-drawing, coloring, number-line, fractions, geometry, equations, science-simulation, interactive-story, reading-aloud, memory-game, puzzle, maze, homework-upload.
Run catalog()/audit() against actual runtime to establish implemented count and compatibility. Do not treat definitions as proof of support. phoneme-score is an evidence contract, homework-upload synthetic only. Free-text is accepted short-answer matching, conversation is scripted, reading-aloud and speech-repeat do not measure pronunciation, trace is not handwriting recognition. New runtime types require client compatibility and potentially new APK; content using existing supported versions does not inherently require APK rebuild.
