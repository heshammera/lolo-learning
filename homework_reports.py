"""Private, synthetic, read-only assignment cohort report; never public production API."""
import os
from datetime import timedelta
from family_accounts import FamilyError
from homework_assignments import synthetic_child
from homework_quiz import gate

def require_reports():
    gate()
    if os.environ.get("LOLO_HOMEWORK_REPORTS_STAGING")!="true":raise FamilyError(503,"Homework reports disabled.")

def valid_days(days):
    if type(days) is not int or days not in (1,7,30):raise FamilyError(400,"Invalid report period.")

def derive(rows,now,days):
    valid_days(days)
    counts=dict.fromkeys(("graded","reviewed","pendingReview","revision","openNoRecord","closedNoRecord"),0)
    qcorrect=qtotal=qcount=photo_count=photo_sum=0
    items=[]
    for ident,title,assigned,due,is_quiz,quiz_at,quiz_result,photo_at,outcome,photo_score in rows:
        if not now-timedelta(days=days)<assigned<=now:continue
        result=None
        if is_quiz and quiz_at is not None:
            status="graded"
            if type(quiz_result) is dict:
                correct,total=quiz_result.get("correct"),quiz_result.get("total")
                if type(correct) is int and type(total) is int and 0<=correct<=total<=10 and total>0:
                    qcount+=1;qcorrect+=correct;qtotal+=total
                    result={"correct":correct,"total":total}
        elif not is_quiz and photo_at is not None:
            status={"reviewed":"reviewed","revise":"revision"}.get(outcome,"pendingReview")
            if status=="reviewed" and type(photo_score) is int and 0<=photo_score<=100:
                photo_count+=1;photo_sum+=photo_score;result={"score":photo_score}
        else:status="openNoRecord" if due>now else "closedNoRecord"
        counts[status]+=1
        items.append({"assignmentId":ident,"title":title,"assignedAt":assigned.isoformat(),"dueAt":due.isoformat(),
                      "kind":"quiz" if is_quiz else "photo","status":status,"result":result})
    return {"testOnly":True,"days":days,"asOf":now.isoformat(),"assigned":len(items),"counts":counts,
            "quiz":{"gradedWithScore":qcount,"correct":qcorrect,"total":qtotal,"percent":round(100*qcorrect/qtotal) if qtotal else None},
            "photo":{"reviewedWithScore":photo_count,"average":round(photo_sum/photo_count) if photo_count else None},
            "assignments":items}

def report(store,token,child_id,days):
    require_reports();valid_days(days)
    with store.connect() as db:
        db.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        child=store.owned_progress_child(db,token,child_id)
        synthetic_child(db,child)
        now=db.execute("SELECT clock_timestamp()").fetchone()[0]
        rows=db.execute("""SELECT a.assignment_id,a.title,a.assigned_at,a.due_at,q.assignment_id IS NOT NULL,
          qr.submitted_at,qr.result,s.created_at,s.outcome,s.score
          FROM lolo_homework_child_assignments a
          JOIN lolo_homework_assignments h ON h.id=a.assignment_id AND h.active=true
          LEFT JOIN lolo_homework_quizzes q ON q.assignment_id=a.assignment_id
          LEFT JOIN lolo_homework_quiz_results qr ON qr.child_id=a.child_id AND qr.assignment_id=a.assignment_id
          LEFT JOIN LATERAL (
            SELECT p.created_at,r.outcome,r.score FROM lolo_homework_submissions p
            LEFT JOIN lolo_homework_reviews r ON r.submission_id=p.id
            WHERE p.child_id=a.child_id AND p.assignment_id=a.assignment_id AND p.expires_at>%s
            ORDER BY p.created_at DESC,p.id DESC LIMIT 1
          ) s ON true
          WHERE a.child_id=%s AND left(a.assignment_id,10)='synthetic-' AND a.assigned_at>%s AND a.assigned_at<=%s
          ORDER BY a.assigned_at DESC,a.assignment_id LIMIT 100""",(now,child,now-timedelta(days=days),now)).fetchall()
        return derive(rows,now,days)
