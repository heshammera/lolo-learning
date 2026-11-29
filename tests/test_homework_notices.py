import os,uuid,unittest
from datetime import datetime,timezone,timedelta
from pathlib import Path
from unittest.mock import patch
from family_accounts import FamilyStore,FamilyError
from homework_assignments import allocate
import homework_quiz as quiz
import homework_notices as notices
FLAGS={"LOLO_HOMEWORK_STORAGE_STAGING":"true","LOLO_HOMEWORK_CHILD_ASSIGNMENTS":"true","LOLO_HOMEWORK_QUIZ_STAGING":"true","LOLO_HOMEWORK_NOTICES_STAGING":"true"}
PREFS={"assigned":True,"deadline":True,"result":True}
class NoticeUnit(unittest.TestCase):
 def test_priorities_and_recent_results(self):
    now=datetime(2026,11,29,tzinfo=timezone.utc);past=now-timedelta(hours=1);due=now+timedelta(hours=5)
    rows=[("q","Quiz",past,due,True,past,None,None,None,None),
          ("p","Photo",past,due,False,None,"id",past,"revise",past),
          ("old","Old",now-timedelta(days=9),now-timedelta(days=1),True,None,None,None,None,None)]
    results=notices.derive(rows,now,PREFS)
    self.assertEqual([(r["kind"],r["assignmentId"]) for r in results[:3]],[("deadline","p"),("revision","p"),("graded","q")])
    self.assertEqual(len(results),5)
    self.assertEqual(notices.derive(rows,now,notices.DEFAULTS),[])
    self.assertFalse(any("score" in r or "feedback" in r for r in results))
@unittest.skipUnless(os.environ.get("LOLO_TEST_DATABASE_URL"),"Dedicated disposable database required")
class NoticeDB(unittest.TestCase):
 def test_child_preferences_and_results(self):
    dsn=os.environ["LOLO_TEST_DATABASE_URL"];self.assertEqual(dsn,"postgresql://lolo_test:disposable-ci-only@127.0.0.1:5432/lolo_test")
    self.assertNotEqual(dsn,os.environ.get("LOLO_DATABASE_URL"))
    store=FamilyStore(dsn);store.migrate();emails=[f"{uuid.uuid4()}@example.test" for _ in range(2)]
    ident="synthetic-"+uuid.uuid4().hex
    try:
        for e in emails:store.provision(e,"synthetic-long-password")
        a,b=[store.login(e,"synthetic-long-password")["token"] for e in emails]
        child=store.create_child(a,"Synthetic 1","7-9")["id"];sibling=store.create_child(a,"Synthetic 2","7-9")["id"]
        with store.connect() as db:
            root=Path(__file__).resolve().parents[1]/"database/homework-staging"
            for name in ("001_child_assignments.sql","002_quiz.sql","004_notice_preferences.sql"):db.execute((root/name).read_text())
            db.execute("INSERT INTO lolo_homework_assignments(id,active) VALUES (%s,true)",(ident,))
        with patch.dict(os.environ,FLAGS):
            quiz.attach(store,ident,[{"id":"q1","type":"numeric","version":1,"prompt":"2 + 2","config":{"answer":4}}])
            allocate(store,child,ident,"Test quiz","Count",datetime.now(timezone.utc)+timedelta(hours=4))
            self.assertEqual(notices.feed(store,a,child)["notices"],[])
            for fn,args in ((notices.feed,()),(notices.save_preferences,(PREFS,))):
                with self.assertRaises(FamilyError):fn(store,b,child,*args)
            with self.assertRaises(FamilyError):notices.save_preferences(store,a,child,{"assigned":1,"deadline":True,"result":True})
            notices.save_preferences(store,a,child,PREFS)
            self.assertEqual([r["kind"] for r in notices.feed(store,a,child)["notices"]],["deadline","assigned"])
            self.assertEqual(notices.feed(store,a,sibling)["preferences"],notices.DEFAULTS)
            quiz.submit(store,a,child,ident,{"q1":4},True)
            self.assertEqual([r["kind"] for r in notices.feed(store,a,child)["notices"]],["graded","assigned"])
            notices.save_preferences(store,a,child,{"assigned":False,"deadline":True,"result":False})
            self.assertEqual(notices.feed(store,a,child)["notices"],[])
        with patch.dict(os.environ,{**FLAGS,"LOLO_HOMEWORK_NOTICES_STAGING":"false"}):
            with self.assertRaises(FamilyError):notices.feed(store,a,child)
    finally:
        with store.connect() as db:
            for e in emails:db.execute("DELETE FROM lolo_parents WHERE email=%s",(e,))
            db.execute("DELETE FROM lolo_homework_assignments WHERE id=%s",(ident,))
