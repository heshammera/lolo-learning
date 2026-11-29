import os,unittest,uuid
from datetime import datetime,timezone,timedelta
from pathlib import Path
from unittest.mock import patch
from family_accounts import FamilyStore,FamilyError
import billing
import billing_upgrade as upgrade
import billing_entitlements as entitlements
FLAGS={"LOLO_BILLING_STAGING":"true","LOLO_BILLING_UPGRADE_STAGING":"true"}
class Unit(unittest.TestCase):
 def test_integer_proration(self):
    start=datetime(2026,11,1,tzinfo=timezone.utc);end=start+timedelta(days=30)
    self.assertEqual(upgrade.credit_for(14900,start,end,start+timedelta(days=15)),7450)
    with self.assertRaises(FamilyError):upgrade.credit_for(14900,start,end,end)
@unittest.skipUnless(os.environ.get("LOLO_TEST_DATABASE_URL"),"Dedicated disposable database required")
class DB(unittest.TestCase):
 def test_quote_confirm_settle_replay_and_scope(self):
    dsn=os.environ["LOLO_TEST_DATABASE_URL"];self.assertEqual(dsn,"postgresql://lolo_test:disposable-ci-only@127.0.0.1:5432/lolo_test")
    self.assertNotEqual(dsn,os.environ.get("LOLO_DATABASE_URL"))
    store=FamilyStore(dsn);store.migrate();emails=[f"{uuid.uuid4()}@example.test" for _ in range(2)]
    try:
        with store.connect() as db:db.execute((Path(__file__).resolve().parents[1]/"database/billing-staging/001_upgrade_quotes.sql").read_text())
        for email in emails:store.provision(email,"synthetic-long-password")
        a,b=[store.login(e,"synthetic-long-password")["token"] for e in emails]
        with patch.dict(os.environ,FLAGS):
            with self.assertRaises(FamilyError):upgrade.quote(store,a,str(uuid.uuid4()))
            first=billing.create_order(store,a,"plus","monthly",str(uuid.uuid4()))
            billing.test_settle(store,first["id"],first["amountMinor"],"EGP")
            child=store.create_child(a,"Synthetic 1","7-9")["id"]
            entitlements.assign_slot(store,a,child)
            entitlements.reserve(store,a,child,"voice",20,str(uuid.uuid4()))
            op=str(uuid.uuid4());q=upgrade.quote(store,a,op)
            self.assertEqual(q,upgrade.quote(store,a,op))
            self.assertEqual(q["amountMinor"],q["familyPriceMinor"]-q["creditMinor"])
            self.assertGreater(q["creditMinor"],0)
            with self.assertRaises(FamilyError):upgrade.confirm(store,b,q["id"],q["amountMinor"])
            with self.assertRaises(FamilyError):upgrade.test_settle(store,q["id"],q["amountMinor"],"EGP")
            with self.assertRaises(FamilyError):upgrade.confirm(store,a,q["id"],q["amountMinor"]+1)
            self.assertEqual(upgrade.confirm(store,a,q["id"],q["amountMinor"])["status"],"confirmed")
            self.assertEqual(billing.test_subscription(store,a)["planId"],"plus")
            self.assertEqual(upgrade.history(store,b)["quotes"],[])
            with self.assertRaises(FamilyError):upgrade.test_settle(store,q["id"],q["amountMinor"],"USD")
            result=upgrade.test_settle(store,q["id"],q["amountMinor"],"EGP")
            self.assertEqual(upgrade.test_settle(store,q["id"],q["amountMinor"],"EGP"),result)
            self.assertEqual(billing.test_subscription(store,a)["planId"],"family")
            usage=entitlements.usage_status(store,a);self.assertEqual(usage["voiceUsed"],20);self.assertIn(child,usage["activeChildIds"])
            self.assertEqual(upgrade.history(store,a)["quotes"][0]["status"],"settled")
            with self.assertRaises(FamilyError):upgrade.quote(store,a,str(uuid.uuid4()))
    finally:
        with store.connect() as db:
            for email in emails:db.execute("DELETE FROM lolo_parents WHERE email=%s",(email,))
