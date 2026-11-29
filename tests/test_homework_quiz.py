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


EXTENDED=[
 {"id":"m","type":"multi-choice","version":1,"prompt":"Choose even numbers","config":{"options":[{"id":"a","label":"2"},{"id":"b","label":"4"},{"id":"c","label":"3"}],"answers":["a","b"]}},
 {"id":"s","type":"sequence","version":1,"prompt":"Order","config":{"items":[{"id":"b","label":"2"},{"id":"a","label":"1"}],"answer":["a","b"]}},
 {"id":"p","type":"match","version":1,"prompt":"Match","config":{"left":[{"id":"l1","label":"One"},{"id":"l2","label":"Two"}],"right":[{"id":"r2","label":"2"},{"id":"r1","label":"1"}],"pairs":{"l1":"r1","l2":"r2"}}},
 {"id":"c","type":"classify","version":1,"prompt":"Classify","config":{"items":[{"id":"a","label":"Apple"},{"id":"b","label":"Dog"}],"groups":[{"id":"g1","label":"Fruit"},{"id":"g2","label":"Animal"}],"assignments":{"a":"g1","b":"g2"}}},
 {"id":"f","type":"fill-blank","version":1,"prompt":"Complete","config":{"answers":["Hello world","Hi world"]}},
]
GOOD={"m":["b","a"],"s":["a","b"],"p":{"l1":"r1","l2":"r2"},"c":{"a":"g1","b":"g2"},"f":" HELLO   WORLD "}
WRONG={"m":["c"],"s":["b","a"],"p":{"l1":"r2","l2":"r1"},"c":{"a":"g2","b":"g2"},"f":"Bye"}
class ExtendedQuizTests(unittest.TestCase):
 def test_new_types_and_projection(self):
    self.assertEqual(quiz.grade(EXTENDED,GOOD)["correct"],5)
    self.assertEqual(quiz.grade(EXTENDED,WRONG)["correct"],0)
    for item in quiz.public_items(EXTENDED):
        self.assertFalse(set(item["config"]) & {"answer","answers","pairs","assignments"})
    for key,value in [("m",["a","a"]),("m",[{}]),("s",["a","a"]),("p",{"l1":"r1","l2":"r1"}),("p",{"l1":"r1"}),("c",{"a":"g1","b":"unknown"}),("f"," "),("f",True)]:
        with self.assertRaises(FamilyError):quiz.grade(EXTENDED,{**GOOD,key:value})
    for index,config in [(0,{"options":EXTENDED[0]["config"]["options"],"answers":["a","a"]}),(2,{**EXTENDED[2]["config"],"pairs":{"l1":"r1","l2":"r1"}}),(4,{"answers":["Hello"," hello "]})]:
        with self.assertRaises(FamilyError):quiz.validate([{**EXTENDED[index],"config":config}])
 def test_representative_browser_parity(self):
    import json,shutil,subprocess
    if not shutil.which("node"):self.skipTest("Node unavailable")
    root=Path(__file__).resolve().parents[1]
    cases=[]
    for q in EXTENDED:
        for v in (GOOD[q["id"]],WRONG[q["id"]],None):
            try:r=quiz.grade([q],{q["id"]:v});expected="correct" if r["correct"] else "incorrect"
            except FamilyError:expected="unresolved"
            cases.append({"activity":q,"response":v,"expected":expected})
    script="const e=require('./activity-engine.js');const cases=JSON.parse(require('fs').readFileSync(0,'utf8'));process.stdout.write(JSON.stringify(cases.map(c=>e.evaluate(c.activity,c.response).status)));"
    actual=json.loads(subprocess.check_output(["node","-e",script],input=json.dumps(cases),text=True,cwd=root,timeout=10))
    self.assertEqual(actual,[c["expected"] for c in cases])
