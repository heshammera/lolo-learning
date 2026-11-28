"""Synthetic homework allocation and deadline gate. Never imported into public student routes."""
import os
import re
from datetime import datetime,timezone,timedelta
from family_accounts import FamilyError
from homework_storage import require_staging,identifier
from pronunciation_contract import safe_text
ASSIGNMENT=re.compile(r"synthetic-[a-zA-Z0-9_-]{1,54}")
EMAIL=re.compile(r"[a-zA-Z0-9._+-]{1,100}@example\.test")
MAX_ASSIGNMENTS=100

def enabled():
    return os.environ.get("LOLO_HOMEWORK_STORAGE_STAGING")=="true" and os.environ.get("LOLO_HOMEWORK_CHILD_ASSIGNMENTS")=="true"

def require_enabled():
    require_staging()
    if not enabled():raise FamilyError(503,"Child assignment staging disabled.")

def assignment(value):
    if not isinstance(value,str) or not ASSIGNMENT.fullmatch(value):raise FamilyError(400,"Synthetic assignment required.")
    return value

def synthetic_child(db,child,lock=False):
    query="""SELECT p.email FROM lolo_children c JOIN lolo_parents p ON p.id=c.parent_id
        WHERE c.id=%s AND p.disabled_at IS NULL"""
    if lock:query+=" FOR UPDATE OF c"
    row=db.execute(query,(child,)).fetchone()
    if not row or not EMAIL.fullmatch(row[0]):raise FamilyError(404,"Synthetic child not found.")

def allocate(store,child_id,assignment_id,title,instructions,due_at):
    """Trusted operator only; no public assignment grant or real student account."""
    require_enabled()
    child=identifier(child_id);ident=assignment(assignment_id)
    if not safe_text(title,120) or not safe_text(instructions,500) or not isinstance(due_at,datetime) or due_at.tzinfo is None:
        raise FamilyError(400,"Invalid assignment metadata.")
    with store.connect() as db:
        synthetic_child(db,child,lock=True)
        now=db.execute("SELECT clock_timestamp()").fetchone()[0]
        if not now<due_at<=now+timedelta(days=90):raise FamilyError(400,"Deadline must be within 90 days.")
        if not db.execute("SELECT id FROM lolo_homework_assignments WHERE id=%s AND active=true FOR SHARE",(ident,)).fetchone():
            raise FamilyError(404,"Assignment not found.")
        if db.execute("SELECT count(*) FROM lolo_homework_child_assignments WHERE child_id=%s",(child,)).fetchone()[0]>=MAX_ASSIGNMENTS:
            raise FamilyError(409,"Assignment limit reached.")
        row=db.execute("""INSERT INTO lolo_homework_child_assignments(child_id,assignment_id,title,instructions,due_at)
          VALUES (%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING RETURNING assignment_id""",(child,ident,title.strip(),instructions.strip(),due_at)).fetchone()
        if not row:raise FamilyError(409,"Assignment already allocated.")
        return {"id":ident,"dueAt":due_at.astimezone(timezone.utc).isoformat(),"testOnly":True}

def list_assignments(store,token,child_id):
    require_enabled()
    with store.connect() as db:
        child=store.owned_progress_child(db,token,child_id)
        synthetic_child(db,child)
        rows=db.execute("""SELECT a.assignment_id,a.title,a.instructions,a.due_at,a.due_at<=clock_timestamp()
            FROM lolo_homework_child_assignments a JOIN lolo_homework_assignments h ON h.id=a.assignment_id
            WHERE a.child_id=%s AND h.active=true ORDER BY a.due_at,a.assignment_id LIMIT 100""",(child,)).fetchall()
        return [{"id":r[0],"title":r[1],"instructions":r[2],"dueAt":r[3].isoformat(),"closed":r[4]} for r in rows]

def require_allocated(db,child,assignment_id):
    """Called inside submit transaction after ownership lock, before storing image."""
    require_enabled();assignment(assignment_id);synthetic_child(db,child)
    row=db.execute("""SELECT due_at FROM lolo_homework_child_assignments
        WHERE child_id=%s AND assignment_id=%s FOR UPDATE""",(child,assignment_id)).fetchone()
    if not row:raise FamilyError(404,"Assignment not allocated.")
    if row[0]<=db.execute("SELECT clock_timestamp()").fetchone()[0]:raise FamilyError(409,"Assignment deadline passed.")
