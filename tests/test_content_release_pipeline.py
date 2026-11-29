"""Disposable two-database release pipeline, actual student API and Chromium.
Only this test bypasses TLS for loopback PostgreSQL. No production environment.
"""
import json,os,sys,subprocess,tempfile,threading,unittest,uuid
from datetime import datetime,timedelta,timezone
from pathlib import Path
from unittest.mock import patch
from http.server import ThreadingHTTPServer

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"admin-src"))
sys.path.insert(0,str(ROOT/"scripts"))
from admin_identity import AdminStore,FamilyError
from cms_drafts import Drafts
from content_packages import public_jwk
from export_content import sign_requested
import content_catalog_db as catalog
import server

ADMIN="postgresql://release_admin_test:disposable-release-admin-only@127.0.0.1:5433/release_admin_test"
CATALOG="postgresql://catalog_test:disposable-catalog-only@127.0.0.1:5432/catalog_test"

@unittest.skipUnless(os.environ.get("LOLO_TEST_RELEASE_ADMIN_DATABASE_URL") and os.environ.get("LOLO_TEST_CATALOG_DATABASE_URL"),"Separate disposable databases required")
class ReleasePipeline(unittest.TestCase):
    def test_approved_release_catalog_api_and_offline_storage(self):
        import pyotp
        from cryptography.fernet import Fernet
        from cryptography.hazmat.primitives.asymmetric import ec
        self.assertEqual(os.environ["LOLO_TEST_RELEASE_ADMIN_DATABASE_URL"],ADMIN)
        self.assertEqual(os.environ["LOLO_TEST_CATALOG_DATABASE_URL"],CATALOG)
        self.assertNotIn(ADMIN,[os.environ.get("LOLO_ADMIN_DATABASE_URL"),os.environ.get("LOLO_DATABASE_URL")])
        self.assertNotIn(CATALOG,[os.environ.get("LOLO_CONTENT_CATALOG_DATABASE_URL"),os.environ.get("LOLO_CONTENT_CATALOG_WRITER_DATABASE_URL")])
        now=datetime.now(timezone.utc)
        store=AdminStore(ADMIN,Fernet.generate_key(),lambda:now)
        store.migrate()
        with catalog.connect(CATALOG) as db:
            db.execute((ROOT/"database/content-catalog/001_catalog.sql").read_text())
            db.execute("DELETE FROM lolo_public_content_catalog")
        tokens=[]
        for role in ("content-manager","teacher","owner"):
            secret=pyotp.random_base32();email=str(uuid.uuid4())+"@example.test";pw="synthetic-release-test-password"
            store.provision(email,pw,role,secret,pyotp.TOTP(secret).at(now))
            now+=timedelta(seconds=30)
            tokens.append(store.login(email,pw,pyotp.TOTP(secret).at(now))["token"])
        editor,teacher,owner=tokens
        draft={"schemaVersion":1,"subjectId":"science","gradeId":"grade-1","title":"علوم اختبار النشر","units":[{"id":"plants","title":"النباتات","lessons":[{"id":"water","title":"الماء","goal":"احتياجات النبات","activities":[{"id":"a1","type":"true-false","version":1,"prompt":"النبات يحتاج الماء.","config":{"answer":True}}]}]}]}
        cms=Drafts(store);ident=cms.save(editor,None,0,draft)["id"]
        key=ec.generate_private_key(ec.SECP256R1());keys={"fixture":public_jwk(key)}
        with self.assertRaises(FamilyError):sign_requested(store,owner,(ident,str(uuid.uuid4())),"fixture",key,keys)
        cms.transition(editor,ident,1,"submit")
        cms.transition(teacher,ident,2,"approve")
        release=cms.transition(owner,ident,3,"publish")["releaseId"]
        envelope,meta=sign_requested(store,owner,(ident,release),"fixture",key,keys)
        self.assertEqual(meta["sequence"],1)
        self.assertEqual(catalog.publish(CATALOG,envelope,keys,0,False)["status"],"published")
        cms.transition(editor,ident,4,"reopen")
        draft["title"]="علوم اختبار النشر - تحديث"
        cms.save(editor,ident,5,draft);cms.transition(editor,ident,6,"submit")
        cms.transition(teacher,ident,7,"approve")
        release2=cms.transition(owner,ident,8,"publish")["releaseId"]
        second,meta2=sign_requested(store,owner,(ident,release2),"fixture",key,keys)
        self.assertEqual(catalog.publish(CATALOG,second,keys,1,False)["sequence"],2)
        cms.rollback(owner,ident,release,release2)
        restored,meta3=sign_requested(store,owner,(ident,release),"fixture",key,keys)
        self.assertEqual((meta3["version"],meta3["sequence"]),(1,3))
        self.assertEqual(catalog.publish(CATALOG,restored,keys,2,False)["sequence"],3)
        with self.assertRaises(ValueError):catalog.publish(CATALOG,envelope,keys,3,False)
        actual_read=catalog.read_catalog
        def test_reader(dsn,require_tls=True):
            self.assertEqual(dsn,CATALOG);self.assertTrue(require_tls)
            return actual_read(dsn,False)
        httpd=ThreadingHTTPServer(("127.0.0.1",0),server.Handler)
        thread=threading.Thread(target=httpd.serve_forever,daemon=True);thread.start()
        try:
            with tempfile.TemporaryDirectory() as tmp,patch.object(server,"CONTENT_DELIVERY_ENABLED",True),patch.object(server,"CONTENT_DELIVERY_LIMITER",server.SlidingWindowRateLimiter()),patch.object(server,"CONTENT_DELIVERY_GLOBAL",server.SlidingWindowRateLimiter()),patch.dict(os.environ,{"LOLO_CONTENT_CATALOG_BACKEND":"database","LOLO_CONTENT_CATALOG_DATABASE_URL":CATALOG,"LOLO_CONTENT_CATALOG_WRITER_DATABASE_URL":""}),patch.object(catalog,"read_catalog",side_effect=test_reader):
                fixture=Path(tmp)/"browser.json"
                fixture.write_text(json.dumps({"origin":f"http://127.0.0.1:{httpd.server_port}","draftId":ident,"keys":keys,"first":envelope,"expectedRelease":release,"expectedSequence":3}))
                subprocess.run(["node",str(ROOT/"tests/content-release-pipeline-browser.cjs"),str(fixture)],cwd=ROOT,check=True,timeout=90)
        finally:
            httpd.shutdown();httpd.server_close();thread.join(timeout=2)
