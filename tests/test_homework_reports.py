import os,uuid,unittest
from datetime import datetime,timezone,timedelta
from pathlib import Path
from unittest.mock import patch,Mock
from family_accounts import FamilyStore,FamilyError
from homework_assignments import allocate
from homework_storage import submit as submit_photo
from homework_review import grant_for_staging,review
import homework_quiz as quiz
import homework_reports as reports
from test_homework_storage import image_bytes
FLAGS={"LOLO_HOMEWORK_STORAGE_STAGING":"true","LOLO_HOMEWORK_CHILD_ASSIGNMENTS":"true","LOLO_HOMEWORK_QUIZ_STAGING":"true","LOLO_HOMEWORK_REPORTS_STAGING":"true"}
class ReportUnit(unittest.TestCase):
 def test_cohort_and_separate_scores(self):
    now=datetime(2026,11,29,tzinfo=timezone.utc);past=now-timedelta(hours=2);due=now+timedelta(hours=2)
    rows=[("q","Quiz",past,due,True,past,{"correct":2,"total":3},None,None,None),
          ("p","Photo",past,due,False,None,None,past,"reviewed",90),
          ("r","Revise",past,due,False,None,None,past,"revise",None),
          ("o","Closed",past,now,True,None,None,None,None,None),
          ("x","Old",now-timedelta(days=8),due,True,None,None,None,None,None)]
    r=reports.derive(rows,now,7);self.assertEqual(r["assigned"],4)
    self.assertEqual(r["quiz"]["percent"],67);self.assertEqual(r["photo"]["average"],90)
    self.assertEqual(r["counts"]["revision"],1);self.assertEqual(r["counts"]["closedNoRecord"],1)
    self.assertEqual(sum(r["counts"].values()),r["assigned"])
    self.assertIsNone(reports.derive([],now,7)["quiz"]["percent"])
    for invalid in (True,0,2,"7"):
        with self.assertRaises(FamilyError):reports.derive([],now,invalid)

@unittest.skipUnless(os.environ.get("LOLO_TEST_DATABASE_URL"),"Dedicated disposable database required")
class ReportDB(unittest.TestCase):
 def test_owned_cohort_review_retention_and_quiz(self):
    dsn=os.environ["LOLO_TEST_DATABASE_URL"];self.assertEqual(dsn,"postgresql://lolo_test:disposable-ci-only@127.0.0.1:5432/lolo_test")
    self.assertNotEqual(dsn,os.environ.get("LOLO_DATABASE_URL"))
    store=FamilyStore(dsn);store.migrate()
    emails=[f"{uuid.uuid4()}@example.test" for _ in range(2)];ids=["synthetic-"+uuid.uuid4().hex for _ in range(2)]
    try:
        for e in emails:store.provision(e,"synthetic-long-password")
        a,b=[store.login(e,"synthetic-long-password")["token"] for e in emails]
        child=store.create_child(a,"Synthetic 1","7-9")["id"];sibling=store.create_child(a,"Synthetic 2","7-9")["id"]
        with store.connect() as db:
            root=Path(__file__).resolve().parents[1]/"database/homework-staging"
            for name in ("001_child_assignments.sql","002_quiz.sql"):db.execute((root/name).read_text())
            for ident in ids:db.execute("INSERT INTO lolo_homework_assignments(id,active) VALUES (%s,true)",(ident,))
        with patch.dict(os.environ,FLAGS):
            quiz.attach(store,ids[0],[{"id":"q","type":"numeric","version":1,"prompt":"2 + 2","config":{"answer":4}}])
            due=datetime.now(timezone.utc)+timedelta(hours=4)
            for ident in ids:allocate(store,child,ident,"Test","Count",due)
            self.assertEqual(reports.report(store,a,child,7)["counts"]["openNoRecord"],2)
            self.assertEqual(reports.report(store,a,sibling,7)["assigned"],0)
            with self.assertRaises(FamilyError):reports.report(store,b,child,7)
            quiz.submit(store,a,child,ids[0],{"q":4},True)
            sub=submit_photo(store,a,child,ids[1],image_bytes(),True)["id"]
            self.assertEqual(reports.report(store,a,child,7)["counts"]["pendingReview"],1)
            teacher=str(uuid.uuid4());admin=Mock();admin.inspect.return_value={"id":teacher,"role":"teacher"}
            grant_for_staging(store,child,ids[1],teacher)
            review(store,admin,"token",sub,"reviewed",80,"Good")
            r=reports.report(store,a,child,7)
            self.assertEqual(r["quiz"]["percent"],100);self.assertEqual(r["photo"]["average"],80)
            self.assertNotIn("feedback",str(r))
            with store.connect() as db:db.execute("UPDATE lolo_homework_submissions SET created_at=clock_timestamp()-interval '8 days',expires_at=clock_timestamp()-interval '1 day' WHERE id=%s",(sub,))
            r=reports.report(store,a,child,7);self.assertEqual(r["counts"]["openNoRecord"],1);self.assertIsNone(r["photo"]["average"])
        with patch.dict(os.environ,{**FLAGS,"LOLO_HOMEWORK_REPORTS_STAGING":"false"}):
            with self.assertRaises(FamilyError):reports.report(store,a,child,7)
    finally:
        with store.connect() as db:
            for e in emails:db.execute("DELETE FROM lolo_parents WHERE email=%s",(e,))
            for ident in ids:db.execute("DELETE FROM lolo_homework_assignments WHERE id=%s",(ident,))
