"""Private operator bridge from hosted admin export request to signed envelope.
No public endpoint, no catalog writes, no private keys or credentials in Git.
"""
import argparse
import getpass
import json
import os
import re
import stat
import subprocess
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"admin-src"))
from admin_identity import AdminStore,FamilyError
from cms_drafts import draft_id
from content_packages import export_active,public_jwk
from content_catalog_db import verified_envelope,OTHER_DSNS

def read_request(path):
    with Path(path).open("rb") as f:raw=f.read(4097)
    if len(raw)>4096:raise ValueError("Request too large.")
    value=json.loads(raw)
    if not isinstance(value,dict) or set(value)!={"format","draftId","releaseId"} or type(value["format"]) is not int or value["format"]!=1:raise ValueError("Invalid export request.")
    return str(draft_id(value["draftId"])),str(draft_id(value["releaseId"]))

def trust_keys():
    result=subprocess.check_output(["node","-e","process.stdout.write(JSON.stringify(require('./content-trust.js')))"],cwd=ROOT,timeout=5)
    keys=json.loads(result)
    if not isinstance(keys,dict) or not keys:raise ValueError("Enroll public trust key first.")
    return keys

def load_key(path,key_id,keys):
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    path=Path(path)
    if path.is_symlink() or path.resolve().is_relative_to(ROOT):raise ValueError("Private key must be outside repository.")
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,"rb") as f:
        meta=os.fstat(f.fileno())
        if not stat.S_ISREG(meta.st_mode) or meta.st_mode&0o077 or meta.st_uid!=os.getuid():raise ValueError("Private key permissions required.")
        raw=f.read(16385)
    if len(raw)>16384:raise ValueError("Key too large.")
    key=serialization.load_pem_private_key(raw,password=None)
    if not isinstance(key,ec.EllipticCurvePrivateKey) or not isinstance(key.curve,ec.SECP256R1):raise ValueError("P-256 key required.")
    pinned=keys.get(key_id)
    if not isinstance(pinned,dict) or any(pinned.get(k)!=v for k,v in public_jwk(key).items()):raise ValueError("Signing key is not pinned in student build.")
    return key

def configured_store(env):
    from psycopg.conninfo import conninfo_to_dict
    dsn=env.get("LOLO_ADMIN_DATABASE_URL")
    others=[env.get(k) for k in OTHER_DSNS if k!="LOLO_ADMIN_DATABASE_URL"]
    others.extend(env.get(k) for k in ("LOLO_CONTENT_CATALOG_DATABASE_URL","LOLO_CONTENT_CATALOG_WRITER_DATABASE_URL"))
    if not dsn or dsn in others or conninfo_to_dict(dsn).get("sslmode")!="verify-full":raise ValueError("Independent verified-TLS admin database required.")
    return AdminStore(dsn,env.get("LOLO_ADMIN_ENCRYPTION_KEY"))

def sign_requested(store,token,request,key_id,key,keys):
    # Recheck against build-pinned trust before any sequence is allocated.
    if keys.get(key_id)!=public_jwk(key):raise ValueError("Signing key not trusted.")
    if store.inspect(token,"curriculum:publish")["role"]!="owner":raise FamilyError(403,"Owner required.")
    ident,release=request
    envelope=export_active(store,token,ident,release,key_id,key)
    meta=verified_envelope(envelope,keys)
    if meta["draftId"]!=ident or meta["releaseId"]!=release:raise ValueError("Unexpected exported release.")
    return envelope,meta

def output_path(value):
    path=Path(value).absolute()
    if path.is_symlink() or path.resolve().is_relative_to(ROOT) or path.exists() or not path.parent.is_dir():raise ValueError("Choose a new output outside repository.")
    return path

def write_new(path,envelope):
    path=output_path(path)
    raw=(json.dumps(envelope,ensure_ascii=True,separators=(",",":"))+"\n").encode()
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    try:
        with os.fdopen(fd,"wb") as f:
            f.write(raw);f.flush();os.fsync(f.fileno())
    except Exception:
        path.unlink(missing_ok=True)
        raise

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("request");p.add_argument("output")
    args=p.parse_args()
    if not sys.stdin.isatty() or not sys.stdout.isatty():raise ValueError("Private interactive terminal required.")
    if os.environ.get("LOLO_ADMIN_STAGING_EXPORT")!="true":raise ValueError("Signing explicitly disabled.")
    if os.environ.get("VERCEL") or os.environ.get("CI"):raise ValueError("Private operator machine required.")
    request=read_request(args.request);out=output_path(args.output);keys=trust_keys()
    key_id=os.environ["LOLO_ADMIN_SIGNING_KEY_ID"]
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}",key_id):raise ValueError("Invalid signing key ID.")
    key=load_key(os.environ["LOLO_ADMIN_SIGNING_KEY_FILE"],key_id,keys)
    store=configured_store(os.environ)
    print("Requested curriculum:",request[0],"release:",request[1])
    print("This signs the current approved active release only. It does not publish it.")
    print("Owner login revokes prior admin sessions, as with normal admin login.")
    if input("Confirm export (type SIGN): ")!="SIGN":raise ValueError("Cancelled.")
    email=input("Owner email: ");password=getpass.getpass("Owner password: ");code=getpass.getpass("Authenticator code: ")
    token=store.login(email,password,code)["token"]
    try:
        envelope,meta=sign_requested(store,token,request,key_id,key,keys)
        write_new(out,envelope)
        print("Verified signed envelope written privately. Sequence:",meta["sequence"])
        print("Separate catalog publication and confirmation required.")
    finally:
        try:store.logout(token)
        except FamilyError:pass

if __name__=="__main__":
    try:main()
    except Exception:
        print("Export refused. Check request, active approved release, owner authentication, pinned key and private configuration.",file=sys.stderr)
        sys.exit(1)
