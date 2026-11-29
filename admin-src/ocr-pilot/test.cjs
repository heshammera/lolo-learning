const assert=require('node:assert/strict'),fs=require('node:fs'),{chromium}=require('playwright');
(async()=>{const browser=await chromium.launch({headless:true});try{
 const page=await browser.newPage({acceptDownloads:true});const external=[],errors=[];
 page.on('request',r=>{if(!r.url().startsWith('http://127.0.0.1:4191/')&&!r.url().startsWith('blob:')&&!r.url().startsWith('data:'))external.push(r.url());});page.on('pageerror',e=>errors.push(e.message));
 await page.goto('http://127.0.0.1:4191/');
 const image=await page.evaluate(()=>{const c=document.createElement('canvas');c.width=1500;c.height=420;const x=c.getContext('2d');x.fillStyle='white';x.fillRect(0,0,c.width,c.height);x.fillStyle='black';x.font='92px Arial';x.fillText('SCIENCE LESSON',80,130);x.font='86px "Noto Sans Arabic"';x.direction='rtl';x.textAlign='right';x.fillText('مدرسة العلوم',1400,310);return c.toDataURL('image/png').split(',')[1];});
 await page.locator('#file').setInputFiles({name:'scanned.png',mimeType:'image/png',buffer:Buffer.from(image,'base64')});
 await page.locator('#preview').click();
 await page.locator('#region').selectOption('top');await page.locator('#language').selectOption('eng');await page.locator('#layout').selectOption('7');
 await page.locator('#read').click();await page.waitForFunction(()=>!document.querySelector('#read').disabled,{},{timeout:180000});
 const english=await page.locator('#text').inputValue();assert.match(english,/SCIENCE\s+LESSON/i);
 await page.locator('#compared').check();await page.locator('#save').click();
 await page.locator('#region').selectOption('bottom');await page.locator('#language').selectOption('ara');await page.locator('#read').click();
 await page.waitForFunction(()=>!document.querySelector('#read').disabled,{},{timeout:180000});
 const arabic=await page.locator('#text').inputValue();assert.match(arabic,/مدرسة|العلوم/);
 await page.locator('#text').fill('مدرسة العلوم');await page.locator('#compared').check();await page.locator('#save').click();
 const [download]=await Promise.all([page.waitForEvent('download'),page.locator('#download').click()]);const report=JSON.parse(fs.readFileSync(await download.path(),'utf8'));
 assert.equal(report.reviewOnly,true);assert.equal(report.blocks.length,2);assert.equal(report.blocks.find(b=>b.region==='bottom').corrected,'مدرسة العلوم');assert.match(report.blocks.find(b=>b.region==='top').raw,/SCIENCE\s+LESSON/i);assert.ok(report.blocks.every(b=>b.manuallyCompared));assert.match(report.source.sha256,/^[a-f0-9]{64}$/);
 // Generate a valid PDF locally with a visual page and confirm native rendering.
 const fixture=await browser.newPage();await fixture.setContent('<html><body style="font-size:64px">PDF PAGE</body></html>');const pdf=await fixture.pdf();await fixture.close();
 await page.locator('#file').setInputFiles({name:'source.pdf',mimeType:'application/pdf',buffer:pdf});await page.locator('#preview').click();
 await page.waitForFunction(()=>!document.querySelector('#read').disabled);assert.ok(await page.locator('#canvas').evaluate(c=>c.width>100&&c.height>100));
 assert.deepEqual(external,[]);assert.deepEqual(errors,[]);console.log('OCR_PILOT=PASS');
 }finally{await browser.close();}})().catch(e=>{console.error(e);process.exitCode=1});
