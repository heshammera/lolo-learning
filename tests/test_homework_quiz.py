import os,unittest,uuid
from datetime import datetime,timezone,timedelta
from pathlib import Path
from unittest.mock import patch
from family_accounts import FamilyStore,FamilyError
import homework_quiz as quiz
from homework_assignments import allocate
ITEMS=[
 {"id":"q1","type":"choice","version":1,"prompt":"Choose 2","config":{"options":[{"id":"a","label":"1"},{"id":"b","label":"2"}],"answer":"b"}},
 {"id":"q2","type":"true-false","version":1,"prompt":"2 + 2 = 4","config":{"answer":True}},
 {"id":"q3","type":"numeric","version":1,"prompt":"2 + 3","config":{"answer":5}},
]
ANS={"q1":"b","q2":False,"q3":5}
class QuizUnitTest(unittest.TestCase):
 def test_keys_and_types(self):
    self.assertEqual(quiz.grade(ITEMS,ANS)["correct"],2)
    for item in quiz.public_items(ITEMS):self.assertNotIn("answer",item["config"])
    for answers in ({**ANS,"q2":1},{**ANS,"q3":True},{**ANS,"q1":"unknown"},{"q1":"b"},{**ANS,"score":100}):
        with self.assertRaises(FamilyError):quiz.grade(ITEMS,answers)
    for bad in ([{**ITEMS[0],"type":"free-text"}],[ITEMS[0],ITEMS[0]],[{**ITEMS[2],"version":True}]):
        with self.assertRaises(FamilyError):quiz.validate(bad)
@unittest.skipUnless(os.environ.get("LOLO_TEST_DATABASE_URL"),"Dedicated disposable database required")
class QuizDBTest(unittest.TestCase):
 def test_ownership_deadline_single_submit(self):
    dsn=os.environ["LOLO_TEST_DATABASE_URL"]
    self.assertEqual(dsn,"postgresql://lolo_test:disposable-ci-only@127.0.0.1:5432/lolo_test")
    self.assertNotEqual(dsn,os.environ.get("LOLO_DATABASE_URL"))
    store=FamilyStore(dsn);store.migrate()
    email=f"{uuid.uuid4()}@example.test";other=f"{uuid.uuid4()}@example.test";ident="synthetic-"+uuid.uuid4().hex
    try:
        for e in (email,other):store.provision(e,"synthetic-long-password")
        token=store.login(email,"synthetic-long-password")["token"];foreign=store.login(other,"synthetic-long-password")["token"]
        child=store.create_child(token,"Synthetic learner","7-9")["id"];sibling=store.create_child(token,"Synthetic sibling","7-9")["id"]
        with store.connect() as db:
            root=Path(__file__).resolve().parents[1]/"database/homework-staging"
            for f in ("001_child_assignments.sql","002_quiz.sql"):db.execute((root/f).read_text())
            db.execute("INSERT INTO lolo_homework_assignments(id,active) VALUES (%s,true)",(ident,))
        with patch.dict(os.environ,{"LOLO_HOMEWORK_STORAGE_STAGING":"true","LOLO_HOMEWORK_CHILD_ASSIGNMENTS":"true","LOLO_HOMEWORK_QUIZ_STAGING":"true"}):
            quiz.attach(store,ident,ITEMS)
            due=datetime.now(timezone.utc)+timedelta(days=2)
            allocate(store,child,ident,"Quiz","Choose answers",due)
            for t,c in ((foreign,child),(token,sibling)):
                with self.assertRaises(FamilyError):quiz.open_quiz(store,t,c,ident)
                with self.assertRaises(FamilyError):quiz.submit(store,t,c,ident,ANS,True)
            self.assertEqual(quiz.open_quiz(store,token,child,ident)["items"],quiz.public_items(ITEMS))
            with self.assertRaises(FamilyError):quiz.submit(store,token,child,ident,ANS,False)
            self.assertEqual(quiz.submit(store,token,child,ident,ANS,True)["result"]["correct"],2)
            with self.assertRaises(FamilyError):quiz.submit(store,token,child,ident,ANS,True)
            self.assertEqual(quiz.open_quiz(store,token,child,ident)["result"]["correct"],2)
            self.assertEqual(quiz.open_quiz(store,token,child,ident)["items"],[])
            allocate(store,sibling,ident,"Quiz","Choose answers",due)
            with store.connect() as db:db.execute("UPDATE lolo_homework_child_assignments SET assigned_at=clock_timestamp()-interval '2 days',due_at=clock_timestamp()-interval '1 day' WHERE child_id=%s",(sibling,))
            with self.assertRaises(FamilyError):quiz.submit(store,token,sibling,ident,ANS,True)
            self.assertTrue(quiz.open_quiz(store,token,sibling,ident)["closed"])
    finally:
        with store.connect() as db:
            db.execute("DELETE FROM lolo_parents WHERE email IN (%s,%s)",(email,other))
            db.execute("DELETE FROM lolo_homework_assignments WHERE id=%s",(ident,))
