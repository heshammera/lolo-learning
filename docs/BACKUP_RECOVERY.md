# Backup and recovery
Status: operator runbook, not an executed backup or restore. Never store private data, credentials, signing keys or database dumps in this public repository.
## Source and history
On a trusted machine with Git installed:
```sh
git clone --mirror https://github.com/heshammera/lolo-learning.git lolo-learning.git
git -C lolo-learning.git fsck --full
git -C lolo-learning.git bundle create ../lolo-learning.bundle --all
git -C lolo-learning.git bundle verify ../lolo-learning.bundle
```
Store the bundle encrypted in an independent owner-controlled location. Refresh the mirror with git remote update before subsequent bundles. Use dated filenames; retain previous verified copies. A bundle contains Git objects and refs, not GitHub issues, PR discussion, Actions artifacts, LFS payloads, secrets or external databases. Export those separately if applicable and authorized. Test by cloning the bundle into a separate directory and comparing main SHA and expected refs. Never overwrite production to test recovery.
## External state
Inventory each actual Vercel project, database, DNS/domain, provider account and Android signer; record identifiers and access owners privately. Export configuration names and nonsecret settings, never secret values into Git. Back up each actual database with its provider-supported encrypted backup or compatible pg_dump; restore only into isolated disposable databases, check migrations, row counts and representative authorized workflows. Separate family/admin/catalog databases and credentials. Restrict retention/access for child data; comply with deletion requirements. Do not assume synthetic pilot data is production.
## Android
Preserve the original signing key and recovery credentials in separate encrypted owner-controlled storage. Record public certificate fingerprint and application ID com.heshammera.lolo. Verify signer and version code before release; test same-signature upgrade on a spare device. Do not uninstall a user's app as a recovery shortcut.
## Suggested cadence (owner approval required)
Source bundle after each release and weekly during active development; database backups based on agreed RPO/RTO and provider capabilities; isolated restore drill before launch and periodically thereafter. No automated schedule or external backup destination has been configured.
## Recovery order
Contain incident, preserve evidence, recover owner access, verify trusted source SHA, restore isolated DB and configuration, test application and signed content, obtain owner approval before production recovery. Record actual backup date, checksum, location reference (not credentials), restore result and remaining gaps privately.
