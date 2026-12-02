import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location("guard", Path(__file__).resolve().parents[1] / "scripts/check_handover.py")
guard = importlib.util.module_from_spec(spec)
spec.loader.exec_module(guard)

class HandoverGuardTests(unittest.TestCase):
    def test_docs_only(self):
        self.assertEqual(guard.missing(["docs/ROADMAP.md", "README.md"]), [])
    def test_runtime(self):
        self.assertEqual(set(guard.missing(["app.js"])), guard.REQUIRED)
    def test_partial(self):
        self.assertEqual(guard.missing(["server.py", "docs/HANDOVER.md"]), ["docs/PROJECT_STATUS.md"])
    def test_complete(self):
        self.assertEqual(guard.missing(["app.js", *guard.REQUIRED]), [])
    def test_migration_and_workflow(self):
        for path in ["database/migrations/001_family.sql", ".github/workflows/build-android.yml", "tests/test_example.py"]:
            self.assertEqual(set(guard.missing([path])), guard.REQUIRED)
