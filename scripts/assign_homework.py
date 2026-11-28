"""Allocate an existing synthetic assignment from a private trusted operator terminal."""
import argparse,os,sys
from datetime import datetime
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from family_accounts import FamilyStore
from homework_assignments import allocate,require_enabled

def main():
    p=argparse.ArgumentParser()
    p.add_argument("child_id");p.add_argument("assignment_id");p.add_argument("--title",required=True);p.add_argument("--instructions",required=True);p.add_argument("--due-at",required=True)
    a=p.parse_args();require_enabled()
    if not sys.stdin.isatty() or not sys.stdout.isatty():raise ValueError()
    dsn=os.environ.get("LOLO_HOMEWORK_STAGING_DATABASE_URL")
    if not dsn or dsn in [os.environ.get(k) for k in ("LOLO_DATABASE_URL","DATABASE_URL","POSTGRES_URL","LOLO_ADMIN_DATABASE_URL","LOLO_FAMILY_PILOT_DATABASE_URL","LOLO_BUDGET_DATABASE_URL","LOLO_CONTENT_CATALOG_DATABASE_URL")]:raise ValueError()
    store=FamilyStore(dsn,synthetic_only=True)
    with store.connect() as db:
        db.execute("SET TRANSACTION READ ONLY")
        if db.execute("SELECT EXISTS(SELECT 1 FROM lolo_parents WHERE email NOT LIKE '%@example.test')").fetchone()[0]:raise ValueError()
    if input("Confirm dedicated disposable synthetic homework database (type ASSIGN): ")!="ASSIGN":raise ValueError()
    result=allocate(store,a.child_id,a.assignment_id,a.title,a.instructions,datetime.fromisoformat(a.due_at))
    print("Synthetic allocation created; deadline",result["dueAt"])
if __name__=="__main__":
    try:main()
    except Exception:
        print("Allocation refused. Verify isolated staging, explicit flags, existing synthetic assignment and deadline privately.",file=sys.stderr)
        sys.exit(1)
