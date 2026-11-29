"""Synthetic deterministic homework. The server owns all answer keys."""
import json
import os
import re
import unicodedata
import secrets
from family_accounts import FamilyError
from homework_assignments import require_enabled, assignment, synthetic_child, require_allocated
from pronunciation_contract import safe_text
ID=re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}")
TYPES={"choice","true-false","numeric","multi-choice","sequence","match","classify","fill-blank"}
def enabled():
    return os.environ.get("LOLO_HOMEWORK_STORAGE_STAGING")=="true" and os.environ.get("LOLO_HOMEWORK_CHILD_ASSIGNMENTS")=="true" and os.environ.get("LOLO_HOMEWORK_QUIZ_STAGING")=="true"
def gate():
    require_enabled()
    if not enabled():raise FamilyError(503,"Quiz staging disabled.")
def integer(v):return type(v) is int and abs(v)<=1000000
def valid_id(v):return isinstance(v,str) and ID.fullmatch(v)
def exact(obj,keys):return type(obj) is dict and set(obj)==set(keys)
def ids_for(entries,maximum=8):
    if not isinstance(entries,list) or not 2<=len(entries)<=maximum or not all(exact(o,("id","label")) and valid_id(o["id"]) and safe_text(o["label"],120) for o in entries):
        raise FamilyError(400,"Invalid activity entries.")
    ids=[o["id"] for o in entries]
    if len(set(ids))!=len(ids) or len({o["label"].strip() for o in entries})!=len(ids):raise FamilyError(400,"Duplicate entries.")
    return ids
def subset(values,allowed,minimum=1):
    return type(values) is list and minimum<=len(values)<=len(allowed) and all(isinstance(v,str) and v in allowed for v in values) and len(set(values))==len(values)
def permutation(values,allowed):return subset(values,allowed,len(allowed))
def mapping(value,keys,allowed,unique=False):
    return exact(value,keys) and all(isinstance(v,str) and v in allowed for v in value.values()) and (not unique or len(set(value.values()))==len(keys))
# Same conservative NFC/case/whitespace approach as activity-engine.js; no diacritic folding.
def normalized(v):return " ".join(unicodedata.normalize("NFC",v).split()).lower()
def valid_text(v):return safe_text(v,200) and bool(normalized(v))

def validate(items):
    if not isinstance(items,list) or not 1<=len(items)<=10:raise FamilyError(400,"Invalid quiz size.")
    seen=set()
    for q in items:
        if not exact(q,("id","type","version","prompt","config")) or not valid_id(q["id"]) or q["id"] in seen or type(q["type"]) is not str or q["type"] not in TYPES or type(q["version"]) is not int or q["version"]!=1 or not safe_text(q["prompt"],200):raise FamilyError(400,"Invalid activity.")
        seen.add(q["id"]);c=q["config"];kind=q["type"]
        valid=False
        if kind in ("choice","multi-choice"):
            key="answer" if kind=="choice" else "answers"
            if exact(c,("options",key)):
                ids=ids_for(c["options"])
                valid=c[key] in ids if kind=="choice" else subset(c[key],ids,2)
        elif kind=="sequence":
            if exact(c,("items","answer")):valid=permutation(c["answer"],ids_for(c["items"]))
        elif kind=="match":
            if exact(c,("left","right","pairs")):
                left,right=ids_for(c["left"]),ids_for(c["right"])
                valid=len(left)==len(right) and mapping(c["pairs"],left,right,True)
        elif kind=="classify":
            if exact(c,("items","groups","assignments")):valid=mapping(c["assignments"],ids_for(c["items"]),ids_for(c["groups"],6))
        elif kind=="fill-blank":
            if exact(c,("answers",)):
                keys=c["answers"]
                valid=type(keys) is list and 1<=len(keys)<=8 and all(valid_text(v) for v in keys) and len({normalized(v) for v in keys})==len(keys)
        elif exact(c,("answer",)):
            valid=integer(c["answer"]) if kind=="numeric" else type(c["answer"]) is bool
        if not valid:raise FamilyError(400,"Invalid key.")
    if len(json.dumps(items,ensure_ascii=False).encode())>24000:raise FamilyError(400,"Quiz too large.")
    return items

def shuffled(entries):
    result=list(entries);secrets.SystemRandom().shuffle(result);return result
def public_items(items):
    output=[]
    for q in validate(items):
        c=q["config"];kind=q["type"]
        if kind in ("choice","multi-choice"):public={"options":c["options"]}
        elif kind=="sequence":public={"items":shuffled(c["items"])}
        elif kind=="match":public={"left":c["left"],"right":shuffled(c["right"])}
        elif kind=="classify":public={"items":c["items"],"groups":c["groups"]}
        else:public={}
        output.append({**{k:q[k] for k in ("id","type","version","prompt")},"config":public})
    return output

def grade(items,answers):
    validate(items)
    if type(answers) is not dict or set(answers)!={q["id"] for q in items}:raise FamilyError(400,"Answer every question exactly once.")
    results=[]
    for q in items:
        v=answers[q["id"]];c=q["config"];kind=q["type"]
        if kind=="choice":valid=isinstance(v,str) and v in ids_for(c["options"]);correct=valid and v==c["answer"]
        elif kind=="multi-choice":valid=subset(v,ids_for(c["options"]));correct=valid and set(v)==set(c["answers"])
        elif kind=="sequence":valid=permutation(v,ids_for(c["items"]));correct=valid and v==c["answer"]
        elif kind=="match":valid=mapping(v,ids_for(c["left"]),ids_for(c["right"]),True);correct=valid and v==c["pairs"]
        elif kind=="classify":valid=mapping(v,ids_for(c["items"]),ids_for(c["groups"],6));correct=valid and v==c["assignments"]
        elif kind=="fill-blank":valid=valid_text(v);correct=valid and normalized(v) in [normalized(a) for a in c["answers"]]
        else:valid=type(v) is bool if kind=="true-false" else integer(v);correct=valid and v==c["answer"]
        if not valid:raise FamilyError(400,"Unresolved answer.")
        results.append({"id":q["id"],"correct":bool(correct)})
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
