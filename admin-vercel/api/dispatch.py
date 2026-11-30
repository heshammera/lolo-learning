"""Dedicated Vercel admin API. Disabled until independently configured and approved."""
import json
import logging
import os
import re
import sys
from pathlib import Path
from http.cookies import SimpleCookie,CookieError
from http.server import BaseHTTPRequestHandler
from urllib.parse import urlsplit,parse_qs
ROOT=Path(__file__).resolve().parents[1]/"runtime"
sys.path.insert(0,str(ROOT.parent))
from runtime.admin_backend.admin_identity import AdminStore, FamilyError
from runtime.admin_backend.cms_drafts import Drafts
from runtime.admin_backend.hosted_validator import library
from runtime.admin_backend.source_import import inspect_source, SourceError
from runtime.admin_backend.ai_curriculum import capabilities as ai_capabilities, generate as ai_generate
from runtime.admin_backend.source_uploads import handle as handle_source_upload, FIELDS as SOURCE_FIELDS, capabilities as source_capabilities

COOKIE="__Host-lolo_admin_session"
CSP="default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'; object-src 'none'"
POST_FIELDS={
 "/api/draft/ai/generate":{"requestId","prompt","consent"},
 "/api/login":{"email","password","code"}, "/api/logout":set(),
 "/api/draft/source":{"kind","data"}, "/api/draft/read":{"id"}, "/api/draft/check":{"content"},
 "/api/draft/save":{"id","revision","content"},
 "/api/draft/transition":{"id","revision","action"},
 "/api/draft/history":{"id"}, "/api/draft/rollback":{"id","target","expectedActive"}
}
POST_FIELDS.update({"/api/draft/source/"+k:v for k,v in SOURCE_FIELDS.items()})
GET_PATHS={"/api/draft/ai/capabilities","/api/draft/source/capabilities","/api/session","/api/library","/api/drafts","/activity-engine.js"}
DISABLED_PREFIX=("/api/family-pilot/","/api/billing/","/api/settings/")
OTHER_DSNS=("LOLO_DATABASE_URL","LOLO_FAMILY_PILOT_DATABASE_URL","LOLO_BUDGET_DATABASE_URL","LOLO_BILLING_STAGING_DATABASE_URL","LOLO_HOMEWORK_STAGING_DATABASE_URL","DATABASE_URL","POSTGRES_URL")

# Never emit exception messages, request payloads, credentials, DSNs or cookies.
# Classify only operational failures in private Vercel runtime logs.
LOG=logging.getLogger("lolo.admin")
def report_failure(stage,exc):
    status=getattr(exc,"status",503)
    if status<500:return
    message=str(exc).lower()
    known={
        "admin activation pending.":"activation",
        "origin configuration required.":"origin",
        "independent administration database required.":"database_configuration",
        "verified database tls required.":"tls_policy",
        "mixed database rejected.":"mixed_database",
        "owner enrollment pending.":"owner_missing",
    }
    reason=known.get(message,"other")
    if reason=="other":
        if "certificate" in message or "sslrootcert" in message:reason="certificate"
        elif "timeout" in message or "timed out" in message:reason="timeout"
        elif "password authentication failed" in message:reason="database_auth"
        elif "could not translate host" in message or "name or service not known" in message:reason="dns"
        elif "invalid connection option" in message or "invalid dsn" in message:reason="dsn"
        elif "fernet" in message or type(exc).__name__=="InvalidToken":reason="encryption_key"
    state=getattr(exc,"sqlstate",None)
    if not isinstance(state,str) or not re.fullmatch(r"[A-Z0-9]{5}",state):state="-"
    LOG.warning("ADMIN_DIAGNOSTIC stage=%s reason=%s type=%s sqlstate=%s",stage,reason,type(exc).__name__,state)

class HostedAdminStore(AdminStore):
    def connect(self):
        # The serverless libpq runtime may not have a usable system CA file.
        # Use the bundled Mozilla trust store for the explicit system setting.
        # Keep strict hostname and certificate verification on every connection.
        import certifi
        import psycopg
        from psycopg.conninfo import conninfo_to_dict
        params=conninfo_to_dict(self.dsn)
        if params.get("sslmode")!="verify-full":
            raise FamilyError(503,"Verified database TLS required.")
        options={"connect_timeout":5}
        if params.get("sslrootcert")=="system":
            options["sslrootcert"]=certifi.where()
        return psycopg.connect(self.dsn,**options)

def config(env):
    if env.get("VERCEL_ENV")!="production" or env.get("LOLO_ADMIN_SERVERLESS_ENABLED")!="true":
        raise FamilyError(503,"Admin activation pending.")
    origin=env.get("LOLO_ADMIN_ORIGIN","")
    if not re.fullmatch(r"https://(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}",origin):
        raise FamilyError(503,"Origin configuration required.")
    dsn=env.get("LOLO_ADMIN_DATABASE_URL")
    if not dsn or dsn in [env.get(k) for k in OTHER_DSNS] or not env.get("LOLO_ADMIN_ENCRYPTION_KEY"):
        raise FamilyError(503,"Independent administration database required.")
    return origin,HostedAdminStore(dsn,env["LOLO_ADMIN_ENCRYPTION_KEY"])

def checked_store(store):
    # No migration, credential issuance or app DB fallback in a public request.
    with store.connect() as db:
        db.execute("SET TRANSACTION READ ONLY")
        db.execute("SET LOCAL statement_timeout='3s'")
        if db.info.get_parameters().get("sslmode")!="verify-full" or not db.pgconn.ssl_in_use:
            raise FamilyError(503,"Verified database TLS required.")
        mixed=db.execute("""SELECT EXISTS(SELECT 1 FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
          WHERE n.nspname NOT IN ('pg_catalog','information_schema') AND c.relname IN
          ('lolo_parents','lolo_children','lolo_child_progress','lolo_billing_orders','lolo_shared_request_budget'))""").fetchone()[0]
        if mixed:raise FamilyError(503,"Mixed database rejected.")
        if not db.execute("SELECT EXISTS(SELECT 1 FROM lolo_admin_users WHERE role='owner' AND disabled_at IS NULL)").fetchone()[0]:
            raise FamilyError(503,"Owner enrollment pending.")
    return store

def route_value(path):
    # Vercel preserves the public path and injects rewrite metadata.
    parts=urlsplit(path)
    if parts.scheme or parts.netloc or parts.fragment:return ""
    if not parts.query:
        return parts.path if parts.path!="/api/dispatch" else ""
    q=parse_qs(parts.query,keep_blank_values=True)
    if set(q) not in ({"route"},{"route","path"}) or any(len(v)!=1 for v in q.values()):return ""
    value=q["route"][0]
    if not value or q.get("path",[value])[0]!=value:return ""
    target="/activity-engine.js" if value=="activity-engine.js" else "/api/"+value
    if target not in POST_FIELDS and target not in GET_PATHS and not target.startswith(DISABLED_PREFIX) and target!="/api/draft/export":return ""
    if parts.path not in ("/api/dispatch",target):return ""
    return target

def cookie(token,age):
    return f"{COOKIE}={token}; Secure; HttpOnly; SameSite=Strict; Path=/; Max-Age={age}"

class handler(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def reply(self,status,value,content_type="application/json; charset=utf-8",session=None):
        data=json.dumps(value,ensure_ascii=False).encode() if isinstance(value,dict) else value
        self.send_response(status)
        for key,val in (("Content-Type",content_type),("Content-Length",str(len(data))),("Cache-Control","no-store"),("X-Content-Type-Options","nosniff"),("X-Frame-Options","DENY"),("Referrer-Policy","no-referrer"),("Strict-Transport-Security","max-age=31536000"),("Content-Security-Policy",CSP),("Permissions-Policy","camera=(), microphone=(), geolocation=()")):self.send_header(key,val)
        if session:self.send_header("Set-Cookie",session)
        self.end_headers();self.wfile.write(data)
    def token(self):
        try:
            jar=SimpleCookie();jar.load(self.headers.get("Cookie",""))
            return jar[COOKIE].value if COOKIE in jar else ""
        except CookieError:return ""
    def body(self,maximum):
        if self.headers.get("Content-Type","").split(";",1)[0].strip().lower()!="application/json":raise FamilyError(415,"JSON required.")
        lengths=self.headers.get_all("Content-Length") or []
        if len(lengths)!=1 or self.headers.get("Transfer-Encoding") or not re.fullmatch(r"[0-9]{1,7}",lengths[0]):raise FamilyError(400,"Invalid length.")
        length=int(lengths[0])
        if not 1<=length<=maximum:raise FamilyError(400,"Invalid length.")
        try:
            raw=self.rfile.read(length)
            if len(raw)!=length:raise ValueError()
            result=json.loads(raw)
            if not isinstance(result,dict):raise ValueError()
            return result
        except (ValueError,RecursionError,TimeoutError):raise FamilyError(400,"Invalid JSON.") from None
    def do_GET(self):self.dispatch(False)
    def do_POST(self):self.dispatch(True)
    def dispatch(self,post):
        stage="route"
        try:
            path=route_value(self.path)
            if path.startswith(DISABLED_PREFIX) or path=="/api/draft/export":
                raise FamilyError(503,"Pilot-only feature is not connected to hosted admin.")
            if path not in (POST_FIELDS if post else GET_PATHS):raise FamilyError(404,"Unknown endpoint.")
            stage="configuration"
            origin,store=config(os.environ)
            stage="request_validation"
            if self.headers.get_all("Host")!=[origin.removeprefix("https://")]:raise FamilyError(403,"Invalid host.")
            if post and (self.headers.get_all("Origin")!=[origin] or self.headers.get("Sec-Fetch-Site","same-origin")!="same-origin"):raise FamilyError(403,"Invalid origin.")
            if post:
                body=self.body(1450000 if path=="/api/draft/source/chunk" else 720000 if path=="/api/draft/source" else 262144 if path.startswith("/api/draft/") else 4096)
                if set(body)!=POST_FIELDS[path]:raise FamilyError(400,"Invalid fields.")
            stage="database_preflight"
            store=checked_store(store)
            stage="endpoint"
            token=self.token();drafts=Drafts(store)
            if path=="/api/login":
                stage="login_admission"
                if not store.admit_proxy_login():raise FamilyError(429,"Too many requests.")
                stage="authentication"
                result=store.login(body["email"],body["password"],body["code"])
                session=cookie(result.pop("token"),1800)
                return self.reply(200,result,session=session)
            if path=="/api/logout":
                try:store.logout(token)
                except FamilyError as exc:
                    if exc.status!=401:raise
                return self.reply(200,{"ok":True},session=cookie("",0))
            if path=="/api/session":return self.reply(200,store.inspect(token))
            if path=="/api/library":
                store.inspect(token,"library:read");return self.reply(200,{"activities":library()})
            if path=="/activity-engine.js":
                store.inspect(token,"library:read")
                return self.reply(200,(ROOT/"activity-engine.js").read_bytes(),"text/javascript; charset=utf-8")
            if path in ("/api/draft/ai/capabilities","/api/draft/ai/generate"):
                ai_env=dict(os.environ)
                # Vercel provides its request-scoped OIDC credential via the platform header.
                # Only this fixed provider endpoint consumes it; never return/log it or accept a key in the request body.
                if ai_env.get("VERCEL_ENV")=="production" and ai_env.get("LOLO_ADMIN_AI_USE_OIDC")=="true":
                    oidc=self.headers.get("x-vercel-oidc-token","")
                    if oidc:ai_env["VERCEL_OIDC_TOKEN"]=oidc
                if path.endswith("/capabilities"):return self.reply(200,ai_capabilities(store,token,ai_env))
                return self.reply(200,ai_generate(store,token,body,ai_env))
            if path=="/api/draft/source/capabilities":return self.reply(200,source_capabilities(store,token))
            if path=="/api/drafts":return self.reply(200,drafts.list(token))
            if path=="/api/draft/read":return self.reply(200,drafts.read(token,body["id"]))
            if path.startswith("/api/draft/source/"):
                return self.reply(200,handle_source_upload(store,token,path.removeprefix("/api/draft/source/"),body))
            if path=="/api/draft/source":
                store.inspect(token,"curriculum:edit")
                try:result=inspect_source(body["kind"],body["data"])
                except SourceError:raise FamilyError(422,"Source extraction failed.") from None
                store.inspect(token,"curriculum:edit")
                return self.reply(200,result)
            if path=="/api/draft/check":return self.reply(200,drafts.check(token,body["content"]))
            if path=="/api/draft/save":
                result=drafts.save(token,body["id"],body["revision"],body["content"])
                return self.reply(200 if result["saved"] else 422,result)
            if path=="/api/draft/transition":return self.reply(200,drafts.transition(token,body["id"],body["revision"],body["action"]))
            if path=="/api/draft/history":return self.reply(200,drafts.history(token,body["id"]))
            if path=="/api/draft/rollback":return self.reply(200,drafts.rollback(token,body["id"],body["target"],body["expectedActive"]))
            raise FamilyError(404,"Unknown endpoint.")
        except FamilyError as exc:
            report_failure(stage,exc)
            self.reply(exc.status,{"error":"خدمة الإدارة غير متاحة أو الطلب غير مسموح."})
        except Exception as exc:
            report_failure(stage,exc)
            self.reply(503,{"error":"خدمة الإدارة غير متاحة حاليًا."})
