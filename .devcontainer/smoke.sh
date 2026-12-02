#!/usr/bin/env bash
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
node --check app.js
node scripts/validate-curriculum.js
node tests/storage.test.cjs
node tests/assessment-engine.test.cjs
node tests/curriculum-engine.test.cjs
node tests/session-timers.test.cjs
.venv/bin/python -m py_compile server.py
.venv/bin/python -m unittest discover -s tests -v
