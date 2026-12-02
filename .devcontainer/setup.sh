#!/usr/bin/env bash
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt -r requirements-homework-staging.txt -r admin-src/requirements.txt
npm ci --prefix android-apk
node scripts/validate-curriculum.js
printf '\nLOLO dependencies installed. Run bash .devcontainer/smoke.sh for deterministic checks.\n'
