# Cross-session checkpoint
As of handover merge 0ca5c5701bf7783c4232e298be156c06c21820ea, no new runtime work is recorded by this documentation change. Check live open PRs and branches before assuming none exist.
## Checkpoint protocol
At start: record task, base SHA, working branch, scope and acceptance checks in the task PR or this file on the working branch. After each coherent change, commit and push to that branch; record last commit, tests actually run, failures, pending changes, next exact action and PR link. Never commit secrets or private data. If interrupted, resume from remote commits and PR, not from assumed chat memory. Uncommitted local changes cannot be recovered by another device automatically. Avoid concurrent edits to the same files; reconcile current main before merging. Do not force-push shared history.
At completion: update canonical handover/status and close the checkpoint only after evidence is recorded. A PR template is guidance, not enforced branch protection.
