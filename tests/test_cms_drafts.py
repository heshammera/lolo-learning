import os,sys,unittest,uuid
from pathlib import Path
from datetime import datetime,timedelta,timezone
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"admin-src"))
from cms_drafts import Drafts,validate
from admin_identity import AdminStore,FamilyError

def sample():
    return {"schemaVersion":1,"subjectId":"science","gradeId":"grade-1","title":"Synthetic science","units":[{"id":"unit-1","title":"Plants","lessons":[{"id":"lesson-1","title":"Plants","goal":"Identify water","activities":[{"id":"activity-1","type":"true-false","version":1,"prompt":"Plants need water","config":{"answer":True}}]}]}]}

class ValidationTests(unittest.TestCase):
    def test_server_contracts(self):
        d=sample();self.assertTrue(validate(d)["valid"])
        d["units"][0]["lessons"][0]["activities"][0]["type"]="science-simulation"
        self.assertFalse(validate(d)["valid"])

@unittest.skipUnless(os.environ.get("LOLO_TEST_ADMIN_DATABASE_URL"),"Disposable DB required")
class DraftTests(unittest.TestCase):
    def setUp(self):
        import pyotp
        from cryptography.fernet import Fernet
        dsn=os.environ["LOLO_TEST_ADMIN_DATABASE_URL"]
        self.assertNotEqual(dsn,os.environ.get("LOLO_ADMIN_DATABASE_URL"))
        self.assertNotEqual(dsn,os.environ.get("LOLO_DATABASE_URL"))
        self.now=datetime.now(timezone.utc)
        self.store=AdminStore(dsn,Fernet.generate_key(),lambda:self.now)
        self.store.migrate()
        self.users=[];self.tokens=[]
        for role in ("content-manager","teacher","owner"):
            email=str(uuid.uuid4())+"@example.test";secret=pyotp.random_base32();password="synthetic-long-password"
            self.users.append(self.store.provision(email,password,role,secret,pyotp.TOTP(secret).at(self.now)))
            self.now+=timedelta(seconds=30)
            self.tokens.append(self.store.login(email,password,pyotp.TOTP(secret).at(self.now))["token"])
        self.cms=Drafts(self.store)
    def tearDown(self):
        with self.store.connect() as db:
            for user in self.users:
                db.execute("DELETE FROM lolo_cms_delivery_sequence WHERE draft_id IN (SELECT id FROM lolo_cms_drafts WHERE created_by=%s)",(user,))
                db.execute("DELETE FROM lolo_cms_active_release WHERE draft_id IN (SELECT id FROM lolo_cms_drafts WHERE created_by=%s)",(user,))
                db.execute("DELETE FROM lolo_cms_releases WHERE draft_id IN (SELECT id FROM lolo_cms_drafts WHERE created_by=%s)",(user,))
                db.execute("DELETE FROM lolo_cms_drafts WHERE created_by=%s",(user,))
            for user in self.users:
                db.execute("DELETE FROM lolo_admin_audit WHERE actor_id=%s",(user,))
                db.execute("DELETE FROM lolo_admin_users WHERE id=%s",(user,))
    def test_large_source_upload_integrity_permission_and_cleanup(self):
        import base64,hashlib
        from unittest.mock import patch
        from source_uploads import handle,CHUNK,capabilities
        editor,teacher,owner=self.tokens
        raw=(b"synthetic document upload "*450000)[:10*CHUNK]
        self.assertEqual(len(raw),10*CHUNK)
        def call(token,action,body):return handle(self.store,token,action,body)
        def denied(fn,status):
            with self.assertRaises(FamilyError) as err:fn()
            self.assertEqual(err.exception.status,status)
        self.assertEqual(capabilities(self.store,editor),{"largeUploads":True,"maxBytes":10*CHUNK,"maxPdfPages":200})
        denied(lambda:capabilities(self.store,teacher),403)
        spec={"kind":"pdf","size":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
        denied(lambda:call(teacher,"begin",spec),403)
        denied(lambda:call(editor,"begin",{**spec,"size":10*CHUNK+1}),400)
        uid=call(editor,"begin",spec)["id"]
        denied(lambda:call(owner,"extract",{"id":uid,"start":1}),404)
        denied(lambda:call(editor,"extract",{"id":uid,"start":1}),409)
        for part in range(10):
            data=base64.b64encode(raw[part*CHUNK:(part+1)*CHUNK]).decode()
            body={"id":uid,"part":part,"data":data}
            self.assertEqual(call(editor,"chunk",body)["received"],part)
            if part==0:
                self.assertEqual(call(editor,"chunk",body)["received"],part)
                changed=base64.b64encode(b"x"*CHUNK).decode()
                denied(lambda:call(editor,"chunk",{**body,"data":changed}),409)
        with self.store.connect() as db:
            encrypted=db.execute("SELECT data FROM lolo_cms_source_chunks WHERE upload_id=%s AND part=0",(uid,)).fetchone()[0]
            self.assertNotIn(raw[:100],bytes(encrypted))
        with patch("source_uploads.inspect_raw",return_value={"reviewRequired":True}) as parser:
            self.assertTrue(call(editor,"extract",{"id":uid,"start":1})["reviewRequired"])
            parser.assert_called_once_with("pdf",raw,1)
        self.assertTrue(call(editor,"cancel",{"id":uid})["ok"])
        denied(lambda:call(editor,"extract",{"id":uid,"start":1}),404)
        with self.store.connect() as db:
            self.assertEqual(db.execute("SELECT count(*) FROM lolo_cms_source_chunks WHERE upload_id=%s",(uid,)).fetchone()[0],0)

    def test_ai_owner_consent_quota_and_no_retry(self):
        from ai_curriculum import generate,capabilities,configuration
        from unittest.mock import Mock
        editor,teacher,owner=self.tokens
        env={"LOLO_ADMIN_AI_ENABLED":"true","LOLO_ADMIN_AI_MODEL":"fixture/model","LOLO_ADMIN_AI_GATEWAY_KEY":"synthetic-test-key"}
        oidc={"LOLO_ADMIN_AI_ENABLED":"true","LOLO_ADMIN_AI_MODEL":"fixture/model","LOLO_ADMIN_AI_USE_OIDC":"true","VERCEL_ENV":"production","VERCEL_OIDC_TOKEN":"fixture-oidc"}
        self.assertEqual(configuration(oidc),("fixture/model","fixture-oidc"))
        self.assertIsNone(configuration({**oidc,"VERCEL_ENV":"preview"}))
        self.assertIsNone(configuration({**oidc,"LOLO_ADMIN_AI_USE_OIDC":"false"}))
        self.assertEqual(configuration({**oidc,"LOLO_ADMIN_AI_GATEWAY_KEY":"explicit"}),("fixture/model","explicit"))
        mock=Mock(return_value='{"fixture":true}')
        def body():
            uid=str(uuid.uuid4())
            return {"requestId":uid,"prompt":"Synthetic "+uid,"consent":True}
        def denied(fn,status):
            with self.assertRaises(FamilyError) as err:fn()
            self.assertEqual(err.exception.status,status)
        with self.store.connect() as db:
            db.execute("DELETE FROM lolo_cms_ai_requests")
        try:
            self.assertFalse(capabilities(self.store,editor,env)["enabled"])
            self.assertFalse(capabilities(self.store,owner,{})["enabled"])
            self.assertTrue(capabilities(self.store,owner,env)["enabled"])
            denied(lambda:generate(self.store,editor,body(),env,mock),403)
            denied(lambda:generate(self.store,owner,{**body(),"consent":False},env,mock),400)
            denied(lambda:generate(self.store,owner,body(),{},mock),503)
            mock.assert_not_called()
            one=body()
            self.assertEqual(generate(self.store,owner,one,env,mock)["result"],'{"fixture":true}')
            denied(lambda:generate(self.store,owner,one,env,mock),409)
            generate(self.store,owner,body(),env,mock)
            generate(self.store,owner,body(),env,mock)
            denied(lambda:generate(self.store,owner,body(),env,mock),429)
            self.assertEqual(mock.call_count,3)
        finally:
            with self.store.connect() as db:
                db.execute("DELETE FROM lolo_cms_ai_requests")
    def test_save_revision_and_permissions(self):
        editor,teacher,_=self.tokens
        content=sample()
        result=self.cms.save(editor,None,0,content)
        self.assertTrue(result["saved"]);ident=result["id"]
        self.assertEqual(self.cms.read(teacher,ident)["content"],content)
        self.assertIn(ident,[d["id"] for d in self.cms.list(editor)["drafts"]])
        with self.assertRaises(FamilyError) as e:self.cms.save(teacher,ident,1,content)
        self.assertEqual(e.exception.status,403)
        content["title"]="Updated"
        self.assertEqual(self.cms.save(editor,ident,1,content)["revision"],2)
        with self.assertRaises(FamilyError) as e:self.cms.save(editor,ident,1,content)
        self.assertEqual(e.exception.status,409)
        content["units"][0]["lessons"][0]["activities"][0]["version"]=999
        self.assertFalse(self.cms.save(editor,ident,2,content)["saved"])
        self.assertEqual(self.cms.read(editor,ident)["revision"],2)

    def test_review_release_rollback_and_conflicts(self):
        editor,teacher,owner=self.tokens
        d=sample();ident=self.cms.save(owner,None,0,d)["id"]
        def denied(fn,status):
            with self.assertRaises(FamilyError) as e:fn()
            self.assertEqual(e.exception.status,status)
        denied(lambda:self.cms.transition(owner,ident,1,"publish"),409)
        self.assertEqual(self.cms.transition(owner,ident,1,"submit")["status"],"review")
        denied(lambda:self.cms.save(owner,ident,2,d),409)
        denied(lambda:self.cms.transition(owner,ident,2,"approve"),403)
        denied(lambda:self.cms.transition(editor,ident,2,"approve"),403)
        self.assertEqual(self.cms.transition(teacher,ident,2,"approve")["status"],"approved")
        denied(lambda:self.cms.transition(teacher,ident,3,"publish"),403)
        first=self.cms.transition(owner,ident,3,"publish")["releaseId"]
        denied(lambda:self.cms.transition(owner,ident,3,"publish"),409)
        self.cms.transition(editor,ident,4,"reopen")
        d["title"]="Second version"
        self.assertEqual(self.cms.save(editor,ident,5,d)["revision"],6)
        self.cms.transition(editor,ident,6,"submit")
        self.cms.transition(teacher,ident,7,"approve")
        second=self.cms.transition(owner,ident,8,"publish")["releaseId"]
        history=self.cms.history(teacher,ident)["releases"]
        self.assertEqual([r["version"] for r in history],[2,1])
        self.assertEqual(history[0]["id"],second)
        self.assertTrue(history[0]["active"])
        denied(lambda:self.cms.rollback(editor,ident,first,second),403)
        denied(lambda:self.cms.rollback(owner,ident,first,first),409)
        self.assertEqual(self.cms.rollback(owner,ident,first,second)["activeReleaseId"],first)
        history=self.cms.history(teacher,ident)["releases"]
        self.assertTrue(history[1]["active"])
        self.assertEqual(self.cms.read(editor,ident)["content"]["title"],"Second version")
        with self.store.connect() as db:
            original=db.execute("SELECT content->>'title' FROM lolo_cms_releases WHERE id=%s",(first,)).fetchone()[0]
        self.assertEqual(original,"Synthetic science")

    def test_active_export_sequence_and_rollback(self):
        from content_packages import export_active
        from cryptography.hazmat.primitives.asymmetric import ec
        import base64,json
        editor,teacher,owner=self.tokens
        key=ec.generate_private_key(ec.SECP256R1())
        d=sample();ident=self.cms.save(editor,None,0,d)["id"]
        def export(token,release):
            return export_active(self.store,token,ident,release,"fixture",key)
        def denied(fn,status):
            with self.assertRaises(FamilyError) as e:fn()
            self.assertEqual(e.exception.status,status)
        def payload(envelope):
            s=envelope["payload"]
            return json.loads(base64.urlsafe_b64decode(s+"="*(-len(s)%4)))
        denied(lambda:export(owner,str(uuid.uuid4())),409)
        self.cms.transition(editor,ident,1,"submit")
        self.cms.transition(teacher,ident,2,"approve")
        first=self.cms.transition(owner,ident,3,"publish")["releaseId"]
        denied(lambda:export(editor,first),403)
        from export_request import sign_request
        from content_packages import public_jwk
        request={"format":1,"draftId":ident,"releaseId":first}
        denied(lambda:sign_request(self.store,owner,request,"fixture",key,{}),400)
        denied(lambda:sign_request(self.store,editor,request,"fixture",key,{"fixture":public_jwk(key)}),403)
        self.assertEqual(payload(sign_request(self.store,owner,request,"fixture",key,{"fixture":public_jwk(key)}))["sequence"],1)
        self.cms.transition(editor,ident,4,"reopen")
        d["title"]="Updated"
        self.cms.save(editor,ident,5,d)
        self.cms.transition(editor,ident,6,"submit")
        self.cms.transition(teacher,ident,7,"approve")
        second=self.cms.transition(owner,ident,8,"publish")["releaseId"]
        denied(lambda:export(owner,first),409)
        self.assertEqual(payload(export(owner,second))["sequence"],2)
        self.cms.rollback(owner,ident,first,second)
        restored=payload(export(owner,first))
        self.assertEqual((restored["version"],restored["sequence"],restored["content"]["title"]),(1,3,"Synthetic science"))
