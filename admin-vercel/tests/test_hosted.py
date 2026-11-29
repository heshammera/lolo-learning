import importlib.util
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location("lolo_hosted_dispatch",ROOT/"api/dispatch.py")
api=importlib.util.module_from_spec(spec);spec.loader.exec_module(api)
from runtime.admin_backend.hosted_validator import validate,library
class HostedTests(unittest.TestCase):
    def test_hosted_shell_declares_capabilities(self):
        source=(ROOT/"web/index.html").read_text()
        built=(ROOT/"public/index.html").read_text()
        self.assertIn('data-hosted="false"',source)
        self.assertIn('data-hosted="true"',built)
        for ident in ("cmsOverview","cmsCount","cmsReviewCount","cmsPublishedCount","draftSearch","draftFilter","draftCount"):
            self.assertEqual(built.count('id="'+ident+'"'),1)
    def test_runtime_packaging(self):
        self.assertEqual(api.AdminStore.__module__, "runtime.admin_backend.admin_identity")
        self.assertEqual(api.Drafts.__module__, "runtime.admin_backend.cms_drafts")
        self.assertFalse((ROOT/"runtime/admin-src").exists())
        for name in ("admin_identity.py", "cms_drafts.py", "hosted_validator.py", "activity-library.cjs"):
            self.assertTrue((ROOT/"runtime/admin_backend"/name).is_file())
    def test_disabled_and_routes(self):
        with self.assertRaises(api.FamilyError):api.config({})
        self.assertEqual(api.route_value("/api/dispatch?route=draft%2Fsave"),"/api/draft/save")
        self.assertEqual(api.route_value("/api/dispatch?route=activity-engine.js"),"/activity-engine.js")
        self.assertEqual(api.route_value("/api/dispatch?route=login&route=session"),"")
        self.assertIn("Secure",api.cookie("fixture",1800))
    def test_vercel_rewrite_routes(self):
        for route in (*api.POST_FIELDS,*api.GET_PATHS):
            value=route.removeprefix("/api/").removeprefix("/")
            self.assertEqual(api.route_value(f"{route}?route={value}&path={value}"),route)
            self.assertEqual(api.route_value(f"/api/dispatch?route={value}&path={value}"),route)
        for malformed in (
            "/api/login?route=session&path=session",
            "/api/login?route=login&path=session",
            "/api/login?route=login&path=login&path=login",
            "/api/login?route=login&other=login",
            "/api/login?route=login&route=login",
            "/api/dispatch?route=unknown&path=unknown",
            "/api/login?path=login",
        ):
            self.assertEqual(api.route_value(malformed),"")
    def test_diagnostics_redact_exception_details(self):
        with self.assertLogs("lolo.admin",level="WARNING") as logs:
            api.report_failure("database_preflight",RuntimeError("certificate failed: confidential-marker"))
            api.report_failure("database_preflight",api.FamilyError(503,"Owner enrollment pending."))
        joined=" ".join(logs.output)
        self.assertIn("reason=certificate",joined)
        self.assertIn("reason=owner_missing",joined)
        self.assertNotIn("confidential-marker",joined)
        with patch.object(api.LOG,"warning") as log:
            api.report_failure("authentication",api.FamilyError(401,"Invalid credentials."))
            log.assert_not_called()
    def test_hosted_tls_bundle_and_policy(self):
        import certifi
        from cryptography.fernet import Fernet
        key=Fernet.generate_key()
        dsn="host=admin.example.test dbname=fixture sslmode=verify-full sslrootcert=system"
        store=api.HostedAdminStore(dsn,key)
        self.assertTrue(Path(certifi.where()).is_file())
        with patch("psycopg.connect") as connect:
            store.connect()
            connect.assert_called_once_with(dsn,connect_timeout=5,sslrootcert=certifi.where())
        with patch("psycopg.connect") as connect:
            bad=api.HostedAdminStore("host=admin.example.test sslmode=require",key)
            with self.assertRaises(api.FamilyError):bad.connect()
            connect.assert_not_called()
    def test_catalog_and_exact_validator(self):
        entries=library()
        self.assertEqual(len(entries),29)
        implemented=[e for e in entries if e["status"]=="implemented"]
        self.assertEqual(len(implemented),27)
        content={"schemaVersion":1,"subjectId":"science","gradeId":"grade-1","title":"منهج تجريبي","units":[{"id":"u","title":"Unit","lessons":[{"id":"l","title":"Lesson","goal":"Goal","activities":[e["example"] for e in implemented]}]}]}
        self.assertTrue(validate(content)["valid"])
        content["units"][0]["lessons"][0]["activities"][0]["config"]={}
        self.assertFalse(validate(content)["valid"])
    def test_rejects_shared_database_and_preview(self):
        from cryptography.fernet import Fernet
        env={"VERCEL_ENV":"production","LOLO_ADMIN_SERVERLESS_ENABLED":"true","LOLO_ADMIN_ORIGIN":"https://admin.example.test","LOLO_ADMIN_DATABASE_URL":"fixture-dsn","LOLO_ADMIN_ENCRYPTION_KEY":Fernet.generate_key().decode()}
        self.assertEqual(api.config(env)[1].dsn,"fixture-dsn")
        for changes in ({"LOLO_DATABASE_URL":"fixture-dsn"},{"VERCEL_ENV":"preview"},{"DATABASE_URL":"fixture-dsn"},{"LOLO_ADMIN_ORIGIN":"http://admin.example.test"}):
            with self.assertRaises(api.FamilyError):api.config({**env,**changes})
