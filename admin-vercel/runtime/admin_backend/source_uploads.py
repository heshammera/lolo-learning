"""Private bounded resumable uploads for document review. Explicit migration required."""
import base64
import hashlib
import re
import uuid
from .source_import import MAX_BYTES, MAX_PAGES, PAGE_BATCH, SourceError, inspect_raw
from .admin_identity import FamilyError

CHUNK=1024*1024
FIELDS={"begin":{"kind","size","sha256"},"chunk":{"id","part","data"},"extract":{"id","start"},"cancel":{"id"}}

def capabilities(store,token):
    """Read-only readiness check. Never migrate from a web request."""
    with store.connect() as db:
        store.authorize(db,token,"curriculum:edit")
        ready=db.execute("SELECT to_regclass('lolo_cms_source_uploads') IS NOT NULL AND to_regclass('lolo_cms_source_chunks') IS NOT NULL").fetchone()[0]
    return {"largeUploads":bool(ready),"maxBytes":MAX_BYTES if ready else 512*1024,"maxPdfPages":MAX_PAGES if ready else PAGE_BATCH}

def ident(value):
    try:
        if not isinstance(value,str) or str(uuid.UUID(value))!=value:raise ValueError()
        return value
    except ValueError:raise FamilyError(400,"Invalid upload.") from None

def handle(store,token,action,body):
    if action not in FIELDS or set(body)!=FIELDS[action]:raise FamilyError(400,"Invalid fields.")
    if action=="begin":
        kind,size,digest=body["kind"],body["size"],body["sha256"]
        if kind not in ("pdf","docx") or type(size) is not int or not 1<=size<=MAX_BYTES or not isinstance(digest,str) or not re.fullmatch(r"[0-9a-f]{64}",digest):
            raise FamilyError(400,"Invalid source.")
        with store.connect() as db:
            actor=store.authorize(db,token,"curriculum:edit")["id"]
            db.execute("SELECT pg_advisory_xact_lock(721804382)")
            db.execute("DELETE FROM lolo_cms_source_uploads WHERE expires_at<=clock_timestamp() OR actor_id=%s",(actor,))
            if db.execute("SELECT count(*) FROM lolo_cms_source_uploads").fetchone()[0]>=10:raise FamilyError(429,"Upload capacity reached.")
            uid=str(uuid.uuid4())
            db.execute("INSERT INTO lolo_cms_source_uploads VALUES (%s,%s,%s,%s,%s,clock_timestamp()+interval '30 minutes')",(uid,actor,kind,size,digest))
            return {"id":uid,"chunkSize":CHUNK}
    uid=ident(body["id"])
    with store.connect() as db:
        actor=store.authorize(db,token,"curriculum:edit")["id"]
        row=db.execute("SELECT kind,expected_bytes,expected_hash FROM lolo_cms_source_uploads WHERE id=%s AND actor_id=%s AND expires_at>clock_timestamp() FOR UPDATE",(uid,actor)).fetchone()
        if not row:raise FamilyError(404,"Upload unavailable.")
        kind,size,digest=row
        if action=="cancel":
            db.execute("DELETE FROM lolo_cms_source_uploads WHERE id=%s",(uid,))
            return {"ok":True}
        count=(size+CHUNK-1)//CHUNK
        if action=="chunk":
            part,data=body["part"],body["data"]
            if type(part) is not int or not 0<=part<count or not isinstance(data,str) or len(data)>((CHUNK+2)//3)*4:raise FamilyError(400,"Invalid chunk.")
            try:raw=base64.b64decode(data,validate=True)
            except ValueError:raise FamilyError(400,"Invalid chunk.") from None
            if len(raw)!=min(CHUNK,size-part*CHUNK):raise FamilyError(400,"Invalid chunk length.")
            sha=hashlib.sha256(raw).hexdigest()
            prior=db.execute("SELECT digest FROM lolo_cms_source_chunks WHERE upload_id=%s AND part=%s",(uid,part)).fetchone()
            if prior and prior[0]!=sha:raise FamilyError(409,"Chunk differs.")
            if not prior:db.execute("INSERT INTO lolo_cms_source_chunks VALUES (%s,%s,%s,%s)",(uid,part,store.cipher.encrypt(raw),sha))
            return {"received":part}
        start=body["start"]
        if type(start) is not int or not 1<=start<=MAX_PAGES or (start-1)%PAGE_BATCH or (kind=="docx" and start!=1):raise FamilyError(400,"Invalid range.")
        parts=db.execute("SELECT part,data FROM lolo_cms_source_chunks WHERE upload_id=%s ORDER BY part",(uid,)).fetchall()
        if [p[0] for p in parts]!=list(range(count)):raise FamilyError(409,"Upload incomplete.")
        raw=b"".join(store.cipher.decrypt(bytes(p[1])) for p in parts)
        if len(raw)!=size or hashlib.sha256(raw).hexdigest()!=digest:raise FamilyError(409,"File integrity failed.")
    try:result=inspect_raw(kind,raw,start)
    except SourceError:raise FamilyError(422,"Source extraction failed.") from None
    with store.connect() as db:
        actor=store.authorize(db,token,"curriculum:edit")["id"]
        if not db.execute("SELECT 1 FROM lolo_cms_source_uploads WHERE id=%s AND actor_id=%s AND expires_at>clock_timestamp()",(uid,actor)).fetchone():raise FamilyError(404,"Upload unavailable.")
    return result
