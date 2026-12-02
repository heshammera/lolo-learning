"""Check changed paths for continuity documentation; no network or secrets."""
import argparse
import subprocess
from pathlib import PurePosixPath

REQUIRED = {"docs/HANDOVER.md", "docs/PROJECT_STATUS.md"}

def requires_handover(path):
    p = PurePosixPath(path)
    if path.startswith(("docs/", ".devcontainer/")):
        return False
    if path in {"AGENTS.md", "START_HERE.md", "CLAUDE.md", "GEMINI.md", "README.md", ".github/copilot-instructions.md", ".github/pull_request_template.md"}:
        return False
    return True

def missing(paths):
    paths = set(paths)
    return sorted(REQUIRED - paths) if any(map(requires_handover, paths)) else []

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("base")
    parser.add_argument("head")
    args = parser.parse_args()
    raw = subprocess.check_output(["git", "diff", "--no-renames", "--name-only", "-z", args.base, args.head, "--"])
    paths = [p.decode("utf-8", "surrogateescape") for p in raw.split(b"\0") if p]
    absent = missing(paths)
    if absent:
        print("Update continuity documentation: " + ", ".join(absent))
        return 1
    # Deleting a required document is not an acceptable update.
    for path in REQUIRED:
        if subprocess.run(["git", "cat-file", "-e", args.head + ":" + path], capture_output=True).returncode:
            print("Missing required file: " + path)
            return 1
    print("Handover path check passed; reviewer must verify content and evidence.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
