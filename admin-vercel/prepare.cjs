// Deploy the dedicated admin shell only. No student app or database files in public.
const fs=require('node:fs'),path=require('node:path');
// Fail the build if the private function payload was filtered out.
for(const name of ['__init__.py','family_accounts.py','activity-engine.js','activity-pilot.js','content-schema.js','admin_backend/__init__.py','admin_backend/admin_identity.py','admin_backend/cms_drafts.py','admin_backend/hosted_validator.py','admin_backend/source_import.py','admin_backend/source_uploads.py','admin_backend/ai_curriculum.py','admin_backend/activity-library.cjs']){
 if(!fs.statSync(path.join(__dirname,'runtime',name)).isFile())throw Error('Missing admin runtime file: '+name);
}
const out=path.join(__dirname,'public');
fs.rmSync(out,{recursive:true,force:true});fs.mkdirSync(out);
for(const name of ['index.html','admin.js','admin.css','cms-editor.js']){
 let source=fs.readFileSync(path.join(__dirname,'web',name),'utf8');
 if(name==='index.html')source=source.replace('بيئة اختبار محلية','بيئة إدارة محمية — Vercel').replace('data-hosted="false"','data-hosted="true"');
 fs.writeFileSync(path.join(out,name),source);
}
console.log('LOLO_ADMIN_STATIC=PASS: 4 allowlisted assets.');
