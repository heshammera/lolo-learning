"""Private read-only readiness probe. Never migrates, signs, publishes or prints secrets."""
import json,os,sys,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"admin-src"))
from export_request import separate_store
from content_catalog_db import configured_dsn,connect,boundary,role_boundary,rows,verified_envelope

def probe(env):
    results={}
    try:
        keys=json.loads(subprocess.check_output(["node","-e","process.stdout.write(JSON.stringify(require('./content-trust.js')))"],cwd=ROOT,timeout=5))
        results["BUILD_TRUST"]="PASS" if isinstance(keys,dict) and keys else "MISSING"
    except Exception:
        keys={};results["BUILD_TRUST"]="FAILED"
    try:
        store=separate_store(env)
        with store.connect() as db:
            db.execute("SET TRANSACTION READ ONLY")
            db.execute("SET LOCAL statement_timeout='5s'")
            required=["lolo_cms_drafts","lolo_cms_releases","lolo_cms_active_release","lolo_cms_delivery_sequence"]
            ready=all(db.execute("SELECT to_regclass(%s) IS NOT NULL",(name,)).fetchone()[0] for name in required)
            results["ADMIN_RELEASE_SCHEMA"]="PASS" if ready else "MISSING"
            required=["lolo_cms_source_uploads","lolo_cms_source_chunks"]
            ready=all(db.execute("SELECT to_regclass(%s) IS NOT NULL",(name,)).fetchone()[0] for name in required)
            results["LARGE_DOCUMENT_SCHEMA"]="PASS" if ready else "MISSING"
            results["OPTIONAL_AI_SCHEMA"]="PASS" if db.execute("SELECT to_regclass('lolo_cms_ai_requests') IS NOT NULL").fetchone()[0] else "MISSING"
    except Exception:
        results["ADMIN_RELEASE_SCHEMA"]="FAILED"
        results["LARGE_DOCUMENT_SCHEMA"]="UNKNOWN"
        results["OPTIONAL_AI_SCHEMA"]="UNKNOWN"
    for writer,label in [(False,"CATALOG_READER"),(True,"CATALOG_WRITER")]:
        try:
            # Operator may hold both dedicated credentials privately; student runtime may not.
            scope=dict(env)
            if not writer:scope.pop("LOLO_CONTENT_CATALOG_WRITER_DATABASE_URL",None)
            dsn=configured_dsn(scope,writer=writer)
            with connect(dsn) as db:
                db.execute("SET TRANSACTION READ ONLY")
                boundary(db,True);role_boundary(db,writer)
                entries=rows(db)
                if keys:
                    for meta,envelope in entries.values():verified_envelope(envelope,keys)
            results[label]="PASS"
        except Exception:results[label]="FAILED"
    results["DELIVERY_FLAG"]="ENABLED" if env.get("LOLO_CONTENT_DELIVERY_ENABLED")=="true" else "DISABLED"
    results["CATALOG_BACKEND"]="DATABASE" if env.get("LOLO_CONTENT_CATALOG_BACKEND")=="database" else "NOT_DATABASE"
    return results

if __name__=="__main__":
    results=probe(os.environ)
    for key,value in results.items():print(key+"="+value)
    critical=("BUILD_TRUST","ADMIN_RELEASE_SCHEMA","CATALOG_READER","CATALOG_WRITER")
    print("Operator still must verify matching physical catalog, key custody, backups and device readiness.")
    sys.exit(0 if all(results.get(k)=="PASS" for k in critical) else 1)
