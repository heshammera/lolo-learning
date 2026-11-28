"""Synthetic deterministic homework. The server owns all answer keys."""
import json
import os
import re
from family_accounts import FamilyError
from homework_assignments import require_enabled, assignment, synthetic_child, require_allocated
from pronunciation_contract import safe_text
ID=re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}")
TYPES={"choice","true-false","numeric"}
def enabled():
    return os.environ.get("LOLO_HOMEWORK_STORAGE_STAGING")=="true" and os.environ.get("LOLO_HOMEWORK_CHILD_ASSIGNMENTS")=="true" and os.environ.get("LOLO_HOMEWORK_QUIZ_STAGING")=="true"
def gate():
    require_enabled()
    if not enabled():raise FamilyError(503,"Quiz staging disabled.")
def integer(v):return type(v) is int and abs(v)<=1000000
def valid_id(v):return isinstance(v,str) and ID.fullmatch(v)
def validate(items):
    if not isinstance(items,list) or not 1<=len(items)<=10:raise FamilyError(400,"Invalid quiz size.")
    seen=set()
    for q in items:
        if type(q) is not dict or set(q)!={"id","type","version","prompt","config"} or not valid_id(q["id"]) or q["id"] in seen or type(q["type"]) is not str or q["type"] not in TYPES or type(q["version"]) is not int or q["version"]!=1 or not safe_text(q["prompt"],200):raise FamilyError(400,"Invalid activity.")
        seen.add(q["id"]);config=q["config"]
        if type(config) is not dict:raise FamilyError(400,"Invalid activity configuration.")
        if q["type"]=="choice":
            options=config.get("options")
            if set(config)!={"options","answer"} or not isinstance(options,list) or not 2<=len(options)<=8 or not all(type(o) is dict and set(o)=={"id","label"} and valid_id(o["id"]) and safe_text(o["label"],120) for o in options):raise FamilyError(400,"Invalid options.")
            ids=[o["id"] for o in options];labels=[o["label"].strip() for o in options]
            if len(set(ids))!=len(ids) or len(set(labels))!=len(labels) or config["answer"] not in ids:raise FamilyError(400,"Invalid key.")
        elif set(config)!={"answer"} or (q["type"]=="numeric" and not integer(config["answer"])) or (q["type"]=="true-false" and type(config["answer"]) is not bool):raise FamilyError(400,"Invalid key.")
    if len(json.dumps(items,ensure_ascii=False).encode())>24000:raise FamilyError(400,"Quiz too large.")
    return items

def public_items(items):
    return [{**{k:q[k] for k in ("id","type","version","prompt")},"config":{"options":q["config"]["options"]} if q["type"]=="choice" else {}} for q in validate(items)]

def grade(items,answers):
    validate(items)
    if type(answers) is not dict or set(answers)!={q["id"] for q in items}:raise FamilyError(400,"Answer every question exactly once.")
    results=[]
    for q in items:
        v=answers[q["id"]];config=q["config"]
        valid=(isinstance(v,str) and v in [o["id"] for o in config["options"]]) if q["type"]=="choice" else type(v) is bool if q["type"]=="true-false" else integer(v)
        if not valid:raise FamilyError(400,"Unresolved answer.")
        results.append({"id":q["id"],"correct":v==config["answer"]})
    return {"correct":sum(r["correct"] for r in results),"total":len(results),"items":results}

def attach(store,assignment_id,items):
    """Trusted operator only; one immutable quiz per active synthetic assignment."""
    gate();ident=assignment(assignment_id);validate(items)
    from psycopg.types.json import Jsonb
    with store.connect() as db:
        if not db.execute("SELECT id FROM lolo_homework_assignments WHERE id=%s AND active=true FOR UPDATE",(ident,)).fetchone():raise FamilyError(404,"Assignment not found.")
        if db.execute("SELECT 1 FROM lolo_homework_child_assignments WHERE assignment_id=%s LIMIT 1",(ident,)).fetchone():raise FamilyError(409,"Attach quiz before allocating assignment.")
        row=db.execute("INSERT INTO lolo_homework_quizzes(assignment_id,items) VALUES (%s,%s) ON CONFLICT DO NOTHING RETURNING assignment_id",(ident,Jsonb(items))).fetchone()
        if not row:raise FamilyError(409,"Quiz already exists.")

def quiz_context(db,store,token,child_id,assignment_id,lock=False):
    child=store.owned_progress_child(db,token,child_id,lock=lock);synthetic_child(db,child)
    ident=assignment(assignment_id)
    query="""SELECT q.items,a.due_at<=clock_timestamp() FROM lolo_homework_quizzes q
        JOIN lolo_homework_child_assignments a ON a.assignment_id=q.assignment_id
        JOIN lolo_homework_assignments h ON h.id=q.assignment_id
        WHERE a.child_id=%s AND q.assignment_id=%s AND h.active=true"""
    if lock:query+=" FOR SHARE OF h,q"
    row=db.execute(query,(child,ident)).fetchone()
    if not row:raise FamilyError(404,"Quiz not allocated.")
    return child,ident,row

def open_quiz(store,token,child_id,assignment_id):
    gate()
    with store.connect() as db:
        child,ident,row=quiz_context(db,store,token,child_id,assignment_id)
        result=db.execute("SELECT result FROM lolo_homework_quiz_results WHERE child_id=%s AND assignment_id=%s",(child,ident)).fetchone()
        return {"testOnly":True,"closed":row[1],"items":[] if result or row[1] else public_items(row[0]),"result":result[0] if result else None}

def submit(store,token,child_id,assignment_id,answers,confirmed):
    gate()
    if confirmed is not True:raise FamilyError(400,"Explicit confirmation required.")
    from psycopg.types.json import Jsonb
    with store.connect() as db:
        child,ident,row=quiz_context(db,store,token,child_id,assignment_id,lock=True)
        require_allocated(db,child,ident)
        if db.execute("SELECT 1 FROM lolo_homework_quiz_results WHERE child_id=%s AND assignment_id=%s",(child,ident)).fetchone():raise FamilyError(409,"Quiz already submitted.")
        result=grade(row[0],answers)
        db.execute("INSERT INTO lolo_homework_quiz_results(child_id,assignment_id,result) VALUES (%s,%s,%s)",(child,ident,Jsonb(result)))
        return {"testOnly":True,"result":result}
