"""Derived, private, synthetic in-app homework notices. No push or background delivery."""
import os
from datetime import timedelta
from family_accounts import FamilyError
from homework_assignments import synthetic_child
from homework_quiz import gate

KEYS=("assigned","deadline","result")
DEFAULTS={k:False for k in KEYS}
def enabled():
    return os.environ.get("LOLO_HOMEWORK_NOTICES_STAGING")=="true"
def require_notices():
    gate()
    if not enabled():raise FamilyError(503,"Homework notices disabled.")

def preferences(db,child):
    row=db.execute("SELECT assigned,deadline,result FROM lolo_homework_notice_preferences WHERE child_id=%s",(child,)).fetchone()
    return dict(zip(KEYS,row)) if row else dict(DEFAULTS)

def save_preferences(store,token,child_id,value):
    require_notices()
    if type(value) is not dict or set(value)!=set(KEYS) or any(type(v) is not bool for v in value.values()):
        raise FamilyError(400,"Invalid notice preferences.")
    with store.connect() as db:
        child=store.owned_progress_child(db,token,child_id,lock=True)
        synthetic_child(db,child)
        db.execute("""INSERT INTO lolo_homework_notice_preferences(child_id,assigned,deadline,result)
            VALUES (%s,%s,%s,%s) ON CONFLICT(child_id) DO UPDATE SET
            assigned=EXCLUDED.assigned,deadline=EXCLUDED.deadline,result=EXCLUDED.result""",(child,*(value[k] for k in KEYS)))
        return {"testOnly":True,"preferences":dict(value)}

def derive(rows,now,prefs):
    """Rows are server-derived; no raw answers, images, scores or teacher feedback."""
    notices=[]
    for ident,title,assigned,due,is_quiz,quiz_at,photo_id,photo_at,outcome,reviewed_at in rows:
        if prefs["assigned"] and now-timedelta(days=7)<=assigned<=now:
            notices.append(("assigned",ident,title,assigned))
        # A revision request is not a completed submission. An unreviewed photo is.
        submitted=quiz_at is not None if is_quiz else photo_at is not None and outcome!="revise"
        if prefs["deadline"] and not submitted and now<due<=now+timedelta(hours=24):
            notices.append(("deadline",ident,title,due))
        if prefs["result"]:
            if is_quiz and quiz_at and now-timedelta(days=7)<=quiz_at<=now:
                notices.append(("graded",ident,title,quiz_at))
            elif not is_quiz and photo_id and reviewed_at and now-timedelta(days=7)<=reviewed_at<=now and outcome in ("reviewed","revise"):
                notices.append(("revision" if outcome=="revise" else "reviewed",ident,title,reviewed_at))
    order={"deadline":0,"revision":1,"graded":2,"reviewed":2,"assigned":3}
    notices.sort(key=lambda n:(order[n[0]],n[3] if n[0]=="deadline" else -n[3].timestamp(),n[1]))
    return [{"kind":kind,"assignmentId":ident,"title":title,"at":at.isoformat()} for kind,ident,title,at in notices[:30]]

def feed(store,token,child_id):
    require_notices()
    with store.connect() as db:
        child=store.owned_progress_child(db,token,child_id)
        synthetic_child(db,child)
        prefs=preferences(db,child)
        if not any(prefs.values()):return {"testOnly":True,"preferences":prefs,"notices":[]}
        now=db.execute("SELECT clock_timestamp()").fetchone()[0]
        rows=db.execute("""SELECT a.assignment_id,a.title,a.assigned_at,a.due_at,q.assignment_id IS NOT NULL,
          qr.submitted_at,s.id,s.created_at,s.outcome,s.reviewed_at
          FROM lolo_homework_child_assignments a
          JOIN lolo_homework_assignments h ON h.id=a.assignment_id AND h.active=true
          LEFT JOIN lolo_homework_quizzes q ON q.assignment_id=a.assignment_id
          LEFT JOIN lolo_homework_quiz_results qr ON qr.child_id=a.child_id AND qr.assignment_id=a.assignment_id
          LEFT JOIN LATERAL (
            SELECT p.id,p.created_at,r.outcome,r.reviewed_at FROM lolo_homework_submissions p
            LEFT JOIN lolo_homework_reviews r ON r.submission_id=p.id
            WHERE p.child_id=a.child_id AND p.assignment_id=a.assignment_id AND p.expires_at>%s
            ORDER BY p.created_at DESC,p.id DESC LIMIT 1
          ) s ON true
          WHERE a.child_id=%s AND left(a.assignment_id,10)='synthetic-'
          ORDER BY a.due_at,a.assignment_id LIMIT 100""",(now,child)).fetchall()
        return {"testOnly":True,"preferences":prefs,"notices":derive(rows,now,prefs)}
