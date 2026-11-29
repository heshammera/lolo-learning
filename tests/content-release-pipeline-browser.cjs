/* Real /api/content and actual browser WebCrypto/IndexedDB. Test-only public key. */
const fs=require('node:fs'),assert=require('node:assert/strict'),{chromium}=require('playwright');
(async()=>{
 const f=JSON.parse(fs.readFileSync(process.argv[2],'utf8'));
 const browser=await chromium.launch({headless:true});
 try{
  const context=await browser.newContext(),page=await context.newPage();
  await page.route(f.origin+'/release-test-harness',route=>route.fulfill({contentType:'text/html',body:'<!doctype html><script src="/activity-engine.js"></script><script src="/content-schema.js"></script><script src="/content-package.js"></script><script src="/content-client.js"></script><script src="/content-install.js"></script>'}));
  await page.goto(f.origin+'/release-test-harness');
  const result=await page.evaluate(async f=>{
   const client=LoloContentClient.create({request:fetch.bind(window),trustedKeys:f.keys});
   const list=await client.list();
   if(!list.valid||list.items.length!==1)throw Error('Catalog list failed '+JSON.stringify(list));
   const selected=list.items[0];
   const loaded=await client.download(selected);
   if(!loaded.valid)throw Error('Download rejected '+JSON.stringify(loaded));
   const db=LoloContentInstall.create({trustedKeys:f.keys});
   localStorage.setItem('lolo-mastered','["existing"]');
   const install=await db.install(loaded.envelope,f.draftId);
   const stale=await db.install(f.first,f.draftId);
   return {selected,install:install.code,stale:stale.code,package:loaded.package};
  },f);
  assert.equal(result.selected.draftId,f.draftId);assert.equal(result.selected.releaseId,f.expectedRelease);assert.equal(result.selected.sequence,3);
  assert.equal(result.install,'INSTALLED');assert.equal(result.stale,'STALE_PACKAGE');
  assert.equal(result.package.content.title,'علوم اختبار النشر');
  await context.setOffline(true);
  const offline=await page.evaluate(async f=>{
   const db=LoloContentInstall.create({trustedKeys:f.keys});
   const read=await db.read(f.draftId);
   return {valid:read.valid,sequence:read.package?.sequence,title:read.package?.content.title,progress:localStorage.getItem('lolo-mastered')};
  },f);
  assert.equal(offline.sequence,3);assert.equal(offline.title,'علوم اختبار النشر');assert.equal(offline.progress,'["existing"]');
  console.log('APPROVED_RELEASE_PIPELINE=PASS');
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1});
