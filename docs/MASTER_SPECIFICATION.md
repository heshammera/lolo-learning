# Master specification — continuation index
This is a consolidated navigation and acceptance contract, not a replacement for the original master prompt. Original full prompt has not been independently recovered in this audit. Preserve all requirements in MASTER_REQUIREMENTS_STATUS.md and IMPLEMENTATION_PLAN.md, including their numbered sections and approved expansions.
## Product
Child-friendly multi-subject learning with age-appropriate activities, voice tutor, parent-controlled lesson/unit/full-course scope, automatic continuation within scope, progress and reports. Parent and child flows must remain usable offline for supported local activities; cloud voice requires connectivity. Separate owner CMS, mobile responsive, not bundled in student APK. Teacher/family and commercial functionality remain gated until verified.
## Content
Reviewed authorized school sources, PDF/DOCX, 10 MiB and up to 200 PDF pages within supported extraction limits; review extraction, create multi-unit draft manually or AI-assisted, validate against actual activity registry and target client versions, review/approve, privately sign and publish, parent-controlled install. Never publish unreviewed generated content or unsupported activities. Keep stable IDs and historical evidence versions.
## Identity and safety
Local PIN is a device barrier, not server authentication. Server-side ownership/RBAC, MFA for admin, least privilege, separate synthetic pilots, explicit consent for child services, minimal data and no audio/transcript logging. No secrets in public repo. Owner controls release and paid calls.
## Quality
Deterministic assessment where supported; model claims untrusted; ASR token match is not pronunciation or comprehension. Age-specific placement, educator-authored banks, prerequisite graph and evidence-specific mastery remain goals. Preserve approved brand/splash/progress, app ID, offline continuity and accessible interaction.
## Source map
AGENTS.md (rules), MASTER_REQUIREMENTS_STATUS.md (historical requirement trace), IMPLEMENTATION_PLAN.md (original milestones), FEATURE_REGISTRY.md (current index), PROJECT_STATUS.md (snapshot), ROADMAP.md (next gates), HANDOVER.md (resume point). Resolve conflicts against code/tests and owner decisions; do not silently narrow scope.
