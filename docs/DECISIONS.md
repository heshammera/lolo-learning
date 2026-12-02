# Decision register — continuation
Baseline 1581b1c, 2026-12-02. Sources: AGENTS.md, README.md, IMPLEMENTATION_PLAN.md, OFFLINE_ARCHITECTURE.md, ANDROID_SIGNING.md, SECURITY_AUDIT.md. Reasons below summarize documented constraints; do not infer owner approval for new proposals.
| ID | Decision | Reason / change gate |
|---|---|---|
| D01 | Stable main, preserve backup/pre-lolo-v2 | Protect working version; scoped branches and reviewed changes; owner authorizes production |
| D02 | Incremental modular monolith | Preserve behavior; no wholesale rewrite without evidence and approval |
| D03 | Bundle Android public shell and curriculum | Offline cold start; native updates require rebuild; preserve app ID and storage origin |
| D04 | Separate owner CMS from student runtime | Security boundary; no admin assets or credentials in APK |
| D05 | Version curriculum, lessons, evidence and activity contracts | Historical results and compatibility must not silently change |
| D06 | Deterministic assessment where possible | Model correctness and ASR are not independent mastery or pronunciation |
| D07 | Private signing, pinned public trust, separate catalog | Reject tampered/unsupported content; student role read-only |
| D08 | Isolated synthetic pilots for accounts, homework and billing | Prevent unreviewed real child data and charges |
| D09 | Server-only keys, minimal child data | Avoid exposure; consent and provider retention review required |
| D10 | Stable Android signer and versionCode | Upgrade continuity; verify backup before any reinstall |
| D11 | Direct AI authoring with review and quota | Generated output untrusted; no unreviewed publication or unauthorized paid calls |
Record future decisions with date, evidence, alternatives, owner approval where required, impact and rollback. Do not retroactively invent approval.
