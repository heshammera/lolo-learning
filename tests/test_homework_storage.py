import io
import os
import unittest
import uuid
from unittest.mock import patch
from PIL import Image, PngImagePlugin
from family_accounts import FamilyStore, FamilyError
from homework_storage import sanitize_image, submit, list_owned, read_owned, delete_owned, purge_expired, MAX_INPUT


def image_bytes():
    out=io.BytesIO()
    metadata=PngImagePlugin.PngInfo()
    metadata.add_text("private","synthetic metadata")
    Image.new("RGB",(32,32),"white").save(out,format="PNG",pnginfo=metadata)
    return out.getvalue()


class HomeworkImageTests(unittest.TestCase):
    def test_reencode_and_reject(self):
        result=sanitize_image(image_bytes())
        with Image.open(io.BytesIO(result)) as im:
            self.assertEqual(im.format,"JPEG")
            self.assertEqual(im.size,(32,32))
            self.assertNotIn("private",im.info)
            self.assertFalse(im.getexif())
        for raw in [b"",b"<svg/>",b"%PDF-1.7",b"x"*(MAX_INPUT+1),image_bytes()[:20]]:
            with self.assertRaises(FamilyError):
                sanitize_image(raw)
        out=io.BytesIO()
        Image.new("RGB",(3001,1)).save(out,format="PNG")
        with self.assertRaises(FamilyError):
            sanitize_image(out.getvalue())

    def test_disabled_default(self):
        with patch.dict(os.environ,{"LOLO_HOMEWORK_STORAGE_STAGING":"false"}):
            with self.assertRaises(FamilyError) as error:
                submit(None,None,None,None,b"",True)
            self.assertEqual(error.exception.status,503)


@unittest.skipUnless(os.environ.get("LOLO_TEST_DATABASE_URL"),"Dedicated PostgreSQL test database not configured")
class HomeworkDatabaseTests(unittest.TestCase):
    def setUp(self):
        dsn=os.environ["LOLO_TEST_DATABASE_URL"]
        if dsn==os.environ.get("LOLO_DATABASE_URL"):
            self.fail("Never test against configured application database")
        self.store=FamilyStore(dsn)
        self.store.migrate()
        self.emails=[f"{uuid.uuid4()}@example.test" for _ in range(2)]
        self.assignment="synthetic-"+uuid.uuid4().hex
        for email in self.emails:
            self.store.provision(email,"synthetic-long-password")
        self.a,self.b=[self.store.login(e,"synthetic-long-password")["token"] for e in self.emails]
        self.child=self.store.create_child(self.a,"Synthetic learner","7-9")["id"]
        with self.store.connect() as db:
            db.execute("INSERT INTO lolo_homework_assignments(id,active) VALUES (%s,true)",(self.assignment,))

    def tearDown(self):
        with self.store.connect() as db:
            for email in self.emails:
                db.execute("DELETE FROM lolo_parents WHERE email=%s",(email,))
            db.execute("DELETE FROM lolo_homework_assignments WHERE id=%s",(self.assignment,))

    def test_owner_confirmation_quota_expiry_and_delete(self):
        with patch.dict(os.environ,{"LOLO_HOMEWORK_STORAGE_STAGING":"true"}):
            with self.assertRaises(FamilyError):
                submit(self.store,self.a,self.child,self.assignment,image_bytes(),False)
            with self.assertRaises(FamilyError):
                submit(self.store,self.a,self.child,"missing",image_bytes(),True)
            first=submit(self.store,self.a,self.child,self.assignment,image_bytes(),True)
            self.assertEqual(first["status"],"submitted")
            self.assertEqual(list_owned(self.store,self.a,self.child)[0]["id"],first["id"])
            self.assertTrue(read_owned(self.store,self.a,self.child,first["id"]).startswith(b"\xff\xd8"))
            for fn,args in [(list_owned,()),(read_owned,(first["id"],)),(delete_owned,(first["id"],)),(submit,(self.assignment,image_bytes(),True))]:
                with self.assertRaises(FamilyError) as denied:
                    fn(self.store,self.b,self.child,*args)
                self.assertEqual(denied.exception.status,404)
            for _ in range(9):
                submit(self.store,self.a,self.child,self.assignment,image_bytes(),True)
            with self.assertRaises(FamilyError) as full:
                submit(self.store,self.a,self.child,self.assignment,image_bytes(),True)
            self.assertEqual(full.exception.status,409)
            delete_owned(self.store,self.a,self.child,first["id"])
            with self.assertRaises(FamilyError):
                read_owned(self.store,self.a,self.child,first["id"])
            with self.store.connect() as db:
                db.execute("UPDATE lolo_homework_submissions SET created_at=CURRENT_TIMESTAMP-INTERVAL '8 days',expires_at=CURRENT_TIMESTAMP-INTERVAL '1 day' WHERE child_id=%s",(self.child,))
            self.assertEqual(list_owned(self.store,self.a,self.child),[])
            self.assertEqual(purge_expired(self.store),9)

    def test_teacher_grant_review_parent_feedback_and_revocation(self):
        from unittest.mock import Mock
        from homework_review import grant_for_staging, revoke_for_staging, read_for_review, review, parent_feedback
        teacher=str(uuid.uuid4())
        other=str(uuid.uuid4())
        admin=Mock()
        admin.inspect.side_effect=lambda token: {"id":teacher if token=="teacher" else other,"role":"support" if token=="support" else "teacher"}
        with patch.dict(os.environ,{"LOLO_HOMEWORK_STORAGE_STAGING":"true"}):
            first=submit(self.store,self.a,self.child,self.assignment,image_bytes(),True)["id"]
            self.assertEqual(parent_feedback(self.store,self.a,self.child,first)["status"],"submitted")
            with self.assertRaises(FamilyError):
                read_for_review(self.store,admin,"teacher",first)
            grant_for_staging(self.store,self.child,self.assignment,teacher)
            for token,status in [("other",404),("support",403)]:
                with self.assertRaises(FamilyError) as denied:
                    read_for_review(self.store,admin,token,first)
                self.assertEqual(denied.exception.status,status)
            self.assertTrue(read_for_review(self.store,admin,"teacher",first).startswith(b"\xff\xd8"))
            for outcome,score in [("reviewed",True),("reviewed",101),("revise",50)]:
                with self.assertRaises(FamilyError):
                    review(self.store,admin,"teacher",first,outcome,score,"Try again")
            self.assertEqual(review(self.store,admin,"teacher",first,"revise",None,"Try again")["status"],"revise")
            self.assertEqual(parent_feedback(self.store,self.a,self.child,first),{"status":"revise","score":None,"feedback":"Try again"})
            with self.assertRaises(FamilyError) as denied:
                parent_feedback(self.store,self.b,self.child,first)
            self.assertEqual(denied.exception.status,404)
            with self.assertRaises(FamilyError) as duplicate:
                review(self.store,admin,"teacher",first,"reviewed",90,"Good")
            self.assertEqual(duplicate.exception.status,409)
            second=submit(self.store,self.a,self.child,self.assignment,image_bytes(),True)["id"]
            self.assertEqual(review(self.store,admin,"teacher",second,"reviewed",90,"Good")["score"],90)
            revoke_for_staging(self.store,self.child,self.assignment,teacher)
            with self.assertRaises(FamilyError):
                read_for_review(self.store,admin,"teacher",second)

    def test_child_allocation_deadline_and_isolation(self):
        from datetime import datetime,timezone,timedelta
        from pathlib import Path
        from homework_assignments import allocate,list_assignments
        self.assertEqual(self.store.dsn,"postgresql://lolo_test:disposable-ci-only@127.0.0.1:5432/lolo_test")
        with self.store.connect() as db:
            db.execute((Path(__file__).resolve().parents[1]/"database/homework-staging/001_child_assignments.sql").read_text())
        other=self.store.create_child(self.a,"Synthetic sibling","7-9")["id"]
        with patch.dict(os.environ,{"LOLO_HOMEWORK_STORAGE_STAGING":"true","LOLO_HOMEWORK_CHILD_ASSIGNMENTS":"true"}):
            due=datetime.now(timezone.utc)+timedelta(days=2)
            with self.assertRaises(FamilyError):submit(self.store,self.a,self.child,self.assignment,image_bytes(),True)
            with self.assertRaises(FamilyError):allocate(self.store,self.child,self.assignment,"Title","Instructions",datetime.now(timezone.utc)-timedelta(days=1))
            allocate(self.store,self.child,self.assignment,"Counting practice","Count the objects",due)
            self.assertEqual(list_assignments(self.store,self.a,self.child)[0]["title"],"Counting practice")
            self.assertFalse(list_assignments(self.store,self.a,self.child)[0]["closed"])
            self.assertEqual(list_assignments(self.store,self.a,other),[])
            with self.assertRaises(FamilyError):list_assignments(self.store,self.b,self.child)
            with self.assertRaises(FamilyError):submit(self.store,self.a,other,self.assignment,image_bytes(),True)
            with self.assertRaises(FamilyError):allocate(self.store,self.child,self.assignment,"Changed","Instructions",due)
            self.assertEqual(submit(self.store,self.a,self.child,self.assignment,image_bytes(),True)["status"],"submitted")
            with self.store.connect() as db:
                db.execute("UPDATE lolo_homework_child_assignments SET assigned_at=clock_timestamp()-interval '2 days',due_at=clock_timestamp()-interval '1 day' WHERE child_id=%s",(self.child,))
            self.assertTrue(list_assignments(self.store,self.a,self.child)[0]["closed"])
            with self.assertRaises(FamilyError) as e:submit(self.store,self.a,self.child,self.assignment,image_bytes(),True)
            self.assertEqual(e.exception.status,409)
            self.assertEqual(len(list_owned(self.store,self.a,self.child)),1)
