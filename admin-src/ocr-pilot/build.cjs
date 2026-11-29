const fs=require('node:fs'),p=require('node:path');
const root=__dirname,mods=p.join(root,'node_modules'),out=p.join(root,'dist');
fs.rmSync(out,{recursive:true,force:true});fs.mkdirSync(out,{recursive:true});
function cp(from,to){const target=p.join(out,to);fs.mkdirSync(p.dirname(target),{recursive:true});fs.cpSync(from,target,{recursive:true});}
for(const n of ['index.html','ocr.css','ocr.mjs'])cp(p.join(root,n),n);
for(const n of ['tesseract.min.js','worker.min.js'])cp(p.join(mods,'tesseract.js','dist',n),'vendor/'+n);
for(const n of fs.readdirSync(p.join(mods,'tesseract.js-core')).filter(n=>/\.wasm(?:\.js)?$/.test(n)))cp(p.join(mods,'tesseract.js-core',n),'vendor/core/'+n);
for(const lang of ['ara','eng']){
 const base=p.join(mods,'@tesseract.js-data',lang);
 const candidates=['files/4.0.0_best_int','4.0.0_best_int','files/4.0.0','4.0.0'];
 const found=candidates.map(d=>p.join(base,d,lang+'.traineddata.gz')).find(x=>fs.existsSync(x));
 if(!found)throw Error('Missing language model: '+lang);
 cp(found,'vendor/lang/'+lang+'.traineddata.gz');
}
for(const n of ['pdf.mjs','pdf.worker.mjs'])cp(p.join(mods,'pdfjs-dist','legacy','build',n),'vendor/pdf/'+n);
for(const n of ['cmaps','standard_fonts','wasm'])cp(p.join(mods,'pdfjs-dist',n),'vendor/pdf/'+n);
for(const [module,tag] of [['pdfjs-dist','pdfjs'],['tesseract.js','tesseract'],['tesseract.js-core','tesseract-core']]){
 const dir=p.join(mods,module);for(const file of fs.readdirSync(dir).filter(n=>/^LICENSE|^NOTICE/i.test(n)))cp(p.join(dir,file),'licenses/'+tag+'-'+file);
}
for(const lang of ['ara','eng']){const dir=p.join(mods,'@tesseract.js-data',lang);for(const file of fs.readdirSync(dir).filter(n=>/^LICENSE|^NOTICE/i.test(n)))cp(p.join(dir,file),'licenses/'+lang+'-'+file);}
console.log('OCR pilot built, assets self-hosted.');
