import json,subprocess,sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"admin-src"))
from content_packages import sign_package,public_jwk
from test_cms_drafts import sample

class SigningTests(unittest.TestCase):
    def test_python_signature_verifies_in_actual_js_client(self):
        try:from cryptography.hazmat.primitives.asymmetric import ec
        except ImportError:self.skipTest("Admin signing dependencies not installed")
        key=ec.generate_private_key(ec.SECP256R1())
        d="11111111-1111-4111-8111-111111111111";r="22222222-2222-4222-8222-222222222222"
        envelope=sign_package("fixture",key,d,r,1,1,sample())
        body=json.dumps({"envelope":envelope,"trusted":{"fixture":public_jwk(key)}})
        script="const x=JSON.parse(require('fs').readFileSync(0,'utf8'));require('./content-package.js').verify(x.envelope,x.trusted,{subtle:require('crypto').webcrypto.subtle}).then(r=>{if(!r.valid){console.error(r.code);process.exit(1)}})"
        subprocess.run(["node","-e",script],input=body,text=True,check=True,timeout=10,cwd=Path(__file__).resolve().parents[1])

class OperatorBridgeTests(unittest.TestCase):
    def test_request_bounds_and_private_output(self):
        import tempfile,os
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
        from export_content import read_request,write_new
        d="11111111-1111-4111-8111-111111111111";r="22222222-2222-4222-8222-222222222222"
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"request.json";p.write_text(json.dumps({"format":1,"draftId":d,"releaseId":r}))
            self.assertEqual(read_request(p),(d,r))
            p.write_text(json.dumps({"format":True,"draftId":d,"releaseId":r}))
            with self.assertRaises(ValueError):read_request(p)
            p.write_bytes(b" "*4097)
            with self.assertRaises(ValueError):read_request(p)
            out=Path(tmp)/"signed.json";write_new(out,{"test":1})
            self.assertEqual(json.loads(out.read_text()),{"test":1})
            self.assertEqual(out.stat().st_mode&0o777,0o600)
            with self.assertRaises(ValueError):write_new(out,{"test":2})
    def test_untrusted_key_denied_and_actual_signed_export_verified(self):
        import tempfile
        from unittest.mock import Mock,patch
        try:from cryptography.hazmat.primitives.asymmetric import ec
        except ImportError:self.skipTest('Admin signing dependencies not installed; covered by catalog/admin CI')
        from cryptography.hazmat.primitives import serialization
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
        from export_content import sign_requested,load_key
        key=ec.generate_private_key(ec.SECP256R1());keys={"fixture":public_jwk(key)}
        d="11111111-1111-4111-8111-111111111111";r="22222222-2222-4222-8222-222222222222"
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"key.pem";p.write_bytes(key.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,serialization.NoEncryption()));p.chmod(0o600)
            self.assertEqual(public_jwk(load_key(p,"fixture",keys)),keys["fixture"])
            p.chmod(0o644)
            with self.assertRaises(ValueError):load_key(p,"fixture",keys)
        store=Mock();store.inspect.return_value={"role":"owner"}
        envelope=sign_package("fixture",key,d,r,1,1,sample())
        with patch("export_content.export_active",return_value=envelope) as export:
            with self.assertRaises(ValueError):sign_requested(store,"synthetic",(d,r),"fixture",key,{})
            export.assert_not_called()
            store.inspect.return_value={"role":"admin"}
            from admin_identity import FamilyError
            with self.assertRaises(FamilyError):sign_requested(store,"synthetic",(d,r),"fixture",key,keys)
            export.assert_not_called()
            store.inspect.return_value={"role":"owner"}
            result,meta=sign_requested(store,"synthetic",(d,r),"fixture",key,keys)
            self.assertEqual(result,envelope);self.assertEqual(meta["sequence"],1)
            export.assert_called_once_with(store,"synthetic",d,r,"fixture",key)
            with self.assertRaises(ValueError):sign_requested(store,"synthetic",(d,"33333333-3333-4333-8333-333333333333"),"fixture",key,keys)
