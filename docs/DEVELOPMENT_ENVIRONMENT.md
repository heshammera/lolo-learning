# Portable development environment
Status: configuration proposed, not yet built or tested in Codespaces. Python 3.12, Node 22, Java 21 match inspected CI versions. Dependencies use repository manifests and Android npm lockfile; Python ranges and container feature tags are not immutable locks.
## GitHub Codespaces
Open repository > Code > Codespaces > Create codespace on main (or the current task branch). Check account quota and billing first; stop the codespace when idle. Do not enable paid usage without owner consent. Setup installs dependencies and validates curriculum. Keep forwarded ports private. No production credentials are needed.
## Local alternative
Use VS Code Dev Containers with Docker, or install Python 3.12, Node 22, Java 21 locally and run bash .devcontainer/setup.sh. Run bash .devcontainer/smoke.sh. For student preview inside a private codespace use HOST=0.0.0.0 .venv/bin/python server.py and private port 4173; no live voice calls. Locally use default loopback binding. Do not make the preview public.
## Scope
No Android SDK, emulator, PostgreSQL service or Playwright browser is provisioned here. Use existing GitHub Actions for Android builds and isolated DB/browser integration tests; consult TEST_MATRIX.md. Smoke tests may skip DB-dependent tests without disposable DB configuration. Never substitute production DB. No signing keys, AI keys or child data in the container config.
## Resume
Read START_HERE.md and AGENTS.md, fetch latest refs, inspect open PRs, use a scoped branch and commit/push checkpoints. Stop the codespace after saving work. Deleting a codespace can lose unpushed changes. A model without terminal access can use an authorized GitHub connector but cannot claim local execution.
