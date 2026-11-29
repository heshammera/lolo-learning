import os,uuid,unittest
from pathlib import Path
from datetime import datetime,timezone,timedelta
from unittest.mock import Mock,patch
from family_accounts import FamilyStore,FamilyError
import homework_authoring as author
import homework_quiz as quiz
ITEMS=[{"id":"q1","type":"numeric","version":1,"prompt":"2 + 2","config":{"answer":4}}]
FLAGS={"LOLO_HOMEWORK_STORAGE_STAGING":"true","LOLO_HOMEWORK_CHILD_ASSIGNMENTS":"true","LOLO_HOMEWORK_QUIZ_STAGING":"true","LOLO_HOMEWORK_TEACHER_AUTHORING":"true"}
class GuardTests(unittest.TestCase):
 def test_disabled(self):
    with patch.dict(os.environ,{**FLAGS,"LOLO_HOMEWORK_TEACHER_AUTHORING":"false"}):
        with self.assertRaises(FamilyError):author.list_children(None,None,None)
@unittest.skipUnless(os.environ.get("LOLO_TEST_DATABASE_URL"),"Dedicated disposable database required")
class AuthorDB(unittest.TestCase):
 def test_scope_atomic_create_and_revocation(self):
    dsn=os.environ["LOLO_TEST_DATABASE_URL"];self.assertEqual(dsn,"postgresql://lolo_test:disposable-ci-only@127.0.0.1:5432/lolo_test")
    self.assertNotEqual(dsn,os.environ.get("LOLO_DATABASE_URL"))
    store=FamilyStore(dsn);store.migrate();email=f"{uuid.uuid4()}@example.test"
    teacher=str(uuid.uuid4());other=str(uuid.uuid4());operation=str(uuid.uuid4());ident="synthetic-"+operation.replace("-","")
    admin=Mock();admin.inspect.side_effect=lambda t:{"id":teacher if t=="teacher" else other,"role":"support" if t=="support" else "teacher"}
    try:
        store.provision(email,"synthetic-long-password");token=store.login(email,"synthetic-long-password")["token"]
        child=store.create_child(token,"Synthetic 1","7-9")["id"];sibling=store.create_child(token,"Synthetic 2","7-9")["id"]
        with store.connect() as db:
            root=Path(__file__).resolve().parents[1]/"database/homework-staging"
            for name in ("001_child_assignments.sql","002_quiz.sql","003_teacher_authoring.sql"):db.execute((root/name).read_text())
            db.execute("INSERT INTO lolo_homework_author_grants(child_id,reviewer_id) VALUES (%s,%s)",(child,teacher))
        with patch.dict(os.environ,FLAGS):
            self.assertEqual([c["id"] for c in author.list_children(store,admin,"teacher")["children"]],[child])
            self.assertEqual(author.list_children(store,admin,"other")["children"],[])
            due=(datetime.now(timezone.utc)+timedelta(days=1)).isoformat()
            for t,c in (("teacher",sibling),("other",child),("support",child)):
                with self.assertRaises(FamilyError):author.create_quiz(store,admin,t,c,"Quiz","Count",due,ITEMS,operation)
            self.assertEqual(author.create_quiz(store,admin,"teacher",child,"Quiz","Count",due,ITEMS,operation)["id"],ident)
            with self.assertRaises(FamilyError):author.create_quiz(store,admin,"teacher",child,"Quiz","Count",due,ITEMS,operation)
            self.assertEqual(quiz.submit(store,token,child,ident,{"q1":4},True)["result"]["correct"],1)
            self.assertEqual(author.list_authored(store,admin,"teacher")["assignments"][0]["result"],{"correct":1,"total":1})
            self.assertEqual(author.list_authored(store,admin,"other")["assignments"],[])
            with store.connect() as db:db.execute("DELETE FROM lolo_homework_author_grants WHERE child_id=%s AND reviewer_id=%s",(child,teacher))
            self.assertEqual(author.list_authored(store,admin,"teacher")["assignments"],[])
            with self.assertRaises(FamilyError):author.create_quiz(store,admin,"teacher",child,"Quiz","Count",due,ITEMS,str(uuid.uuid4()))
    finally:
        with store.connect() as db:
            db.execute("DELETE FROM lolo_parents WHERE email=%s",(email,))
            db.execute("DELETE FROM lolo_homework_assignments WHERE id=%s",(ident,))
