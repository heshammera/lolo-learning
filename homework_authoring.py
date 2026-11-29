"""Synthetic, grant-scoped teacher authoring. Not a public production service."""
import os
import uuid
from datetime import datetime,timedelta,timezone
from family_accounts import FamilyError
from homework_storage import identifier
from homework_assignments import synthetic_child,MAX_ASSIGNMENTS
from homework_review import teacher_id
from homework_quiz import gate,validate
from pronunciation_contract import safe_text

def enabled():
    return os.environ.get("LOLO_HOMEWORK_TEACHER_AUTHORING")=="true"

def require_authoring():
    gate()
    if not enabled():raise FamilyError(503,"Teacher authoring disabled.")

def list_children(store,admin,token):
    require_authoring();reviewer=teacher_id(admin,token)
    with store.connect() as db:
        rows=db.execute("""SELECT c.id,c.nickname FROM lolo_homework_author_grants g
          JOIN lolo_children c ON c.id=g.child_id JOIN lolo_parents p ON p.id=c.parent_id
          WHERE g.reviewer_id=%s AND p.disabled_at IS NULL AND p.email LIKE '%%@example.test'
          ORDER BY c.id LIMIT 100""",(reviewer,)).fetchall()
        return {"testOnly":True,"children":[{"id":str(r[0]),"nickname":r[1]} for r in rows]}

def create_quiz(store,admin,token,child_id,title,instructions,due,items,operation_id):
    require_authoring();reviewer=teacher_id(admin,token);child=identifier(child_id)
    operation=identifier(operation_id)
    if not safe_text(title,120) or not safe_text(instructions,500) or not isinstance(due,str) or len(due)>40:
        raise FamilyError(400,"Invalid metadata.")
    try:deadline=datetime.fromisoformat(due.replace("Z","+00:00"))
    except ValueError:raise FamilyError(400,"Invalid deadline.") from None
    if deadline.tzinfo is None:raise FamilyError(400,"Timezone required.")
    validate(items)
    from psycopg.types.json import Jsonb
    with store.connect() as db:
        synthetic_child(db,child,lock=True)
        if not db.execute("SELECT 1 FROM lolo_homework_author_grants WHERE child_id=%s AND reviewer_id=%s FOR UPDATE",(child,reviewer)).fetchone():
            raise FamilyError(404,"Child not granted.")
        # A caller-generated operation UUID makes retry safe; never overwrite existing work.
        ident="synthetic-"+str(operation).replace("-","")
        if db.execute("SELECT 1 FROM lolo_homework_assignments WHERE id=%s",(ident,)).fetchone():
            raise FamilyError(409,"Operation already exists; check assigned work.")
        now=db.execute("SELECT clock_timestamp()").fetchone()[0]
        if not now<deadline<=now+timedelta(days=90):raise FamilyError(400,"Deadline outside allowed window.")
        if db.execute("SELECT count(*) FROM lolo_homework_child_assignments WHERE child_id=%s",(child,)).fetchone()[0]>=MAX_ASSIGNMENTS:
            raise FamilyError(409,"Assignment limit.")
        db.execute("INSERT INTO lolo_homework_assignments(id,active) VALUES (%s,true)",(ident,))
        db.execute("INSERT INTO lolo_homework_quizzes(assignment_id,items) VALUES (%s,%s)",(ident,Jsonb(items)))
        db.execute("""INSERT INTO lolo_homework_child_assignments(child_id,assignment_id,title,instructions,due_at)
          VALUES (%s,%s,%s,%s,%s)""",(child,ident,title.strip(),instructions.strip(),deadline))
        db.execute("INSERT INTO lolo_homework_authored_quizzes(assignment_id,reviewer_id) VALUES (%s,%s)",(ident,reviewer))
        return {"testOnly":True,"id":ident,"dueAt":deadline.astimezone(timezone.utc).isoformat()}

def list_authored(store,admin,token):
    require_authoring();reviewer=teacher_id(admin,token)
    with store.connect() as db:
        rows=db.execute("""SELECT a.assignment_id,a.title,a.due_at,r.result,r.submitted_at
          FROM lolo_homework_authored_quizzes t JOIN lolo_homework_child_assignments a ON a.assignment_id=t.assignment_id
          JOIN lolo_homework_author_grants g ON g.child_id=a.child_id AND g.reviewer_id=t.reviewer_id
          JOIN lolo_homework_assignments h ON h.id=a.assignment_id
          JOIN lolo_children c ON c.id=a.child_id JOIN lolo_parents p ON p.id=c.parent_id
          LEFT JOIN lolo_homework_quiz_results r ON r.child_id=a.child_id AND r.assignment_id=a.assignment_id
          WHERE t.reviewer_id=%s AND h.active=true AND p.disabled_at IS NULL AND p.email LIKE '%%@example.test'
          ORDER BY a.assigned_at DESC,a.assignment_id LIMIT 100""",(reviewer,)).fetchall()
        return {"testOnly":True,"assignments":[{"id":r[0],"title":r[1],"dueAt":r[2].isoformat(),"result":None if r[3] is None else {"correct":r[3]["correct"],"total":r[3]["total"]},"submittedAt":r[4].isoformat() if r[4] else None} for r in rows]}
