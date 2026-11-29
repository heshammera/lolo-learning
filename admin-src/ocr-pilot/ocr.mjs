import * as pdfjs from './vendor/pdf/pdf.mjs';
pdfjs.GlobalWorkerOptions.workerSrc=new URL('./vendor/pdf/pdf.worker.mjs',import.meta.url).href;
const $=id=>document.getElementById(id);
const MAX_BYTES=10*1024*1024,MAX_PAGES=200,MAX_PIXELS=8000000,MAX_CHARS=500000;
let epoch=0,doc=null,loadTask=null,source=null,bitmap=null,renderTask=null,worker=null,busy=false,shown=0,result=null,rows=new Map();
const url=p=>new URL(p,import.meta.url).href;
const status=s=>$('status').textContent=s;
function controls(){
 const ready=!!source&&!busy;
 $('page').disabled=!ready||source.kind!=='pdf';$('preview').disabled=!ready;
 $('read').disabled=!ready||!shown||shown!==Number($('page').value);$('cancel').disabled=!busy;
 $('language').disabled=busy;$('region').disabled=busy||!shown;$('layout').disabled=busy; $('regionOutline').hidden=!shown;$('regionOutline').dataset.region=$('region').value;$('text').disabled=!result||busy;$('compared').disabled=!result||busy;
 $('save').disabled=!result||busy||!$('compared').checked;$('download').disabled=busy||!rows.size;
 $('count').textContent=rows.size+' منطقة محفوظة مؤقتًا في التقرير';
}
function clearResult(){result=null;$('text').value='';$('confidence').textContent='';$('compared').checked=false;}
async function invalidate(){
 epoch++;busy=false;shown=0;clearResult();
 if(renderTask){try{renderTask.cancel();}catch{}renderTask=null;}
 if(worker){const old=worker;worker=null;try{await old.terminate();}catch{}}
 $('progress').hidden=true;controls();
}
function active(g){if(g!==epoch)throw Error('cancelled');}
function setProgress(n){$('progress').hidden=false;$('progress').value=Math.max(0,Math.min(100,n));}
async function reset(){
 await invalidate();
 if(loadTask){try{await loadTask.destroy();}catch{}loadTask=null;}
 doc=null;if(bitmap){bitmap.close();bitmap=null;}source=null;rows.clear();$('page').value=1;
 $('canvas').width=$('canvas').height=1;controls();
}
$('file').onchange=async()=>{
 const file=$('file').files[0];$('file').disabled=true;await reset();const g=++epoch;
 if(!file){$('file').disabled=false;return;}
 busy=true;controls();status('جارٍ فتح الملف…');
 try{
  const ext=file.name.toLowerCase().split('.').pop();
  if(!['pdf','png','jpg','jpeg'].includes(ext)||file.size<1||file.size>MAX_BYTES)throw Error('نوع أو حجم غير مدعوم.');
  const bytes=new Uint8Array(await file.arrayBuffer());active(g);
  const hash=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes)),b=>b.toString(16).padStart(2,'0')).join('');active(g);
  if(ext==='pdf'){
   if(new TextDecoder().decode(bytes.subarray(0,5))!=='%PDF-')throw Error('ملف PDF غير صالح.');
   loadTask=pdfjs.getDocument({data:bytes,isEvalSupported:false,enableXfa:false,disableFontFace:false,
      cMapUrl:url('./vendor/pdf/cmaps/'),cMapPacked:true,standardFontDataUrl:url('./vendor/pdf/standard_fonts/'),
      wasmUrl:url('./vendor/pdf/wasm/'),maxImageSize:MAX_PIXELS,stopAtErrors:true});
   doc=await loadTask.promise;active(g);
   if(doc.numPages<1||doc.numPages>MAX_PAGES)throw Error('الحد الأقصى 200 صفحة.');
   source={kind:'pdf',sha256:hash,pages:doc.numPages};
  }else{
   const png=bytes[0]===137&&bytes[1]===80&&bytes[2]===78&&bytes[3]===71;
   const jpg=bytes[0]===255&&bytes[1]===216&&bytes[2]===255;
   if(!(png||jpg))throw Error('صورة غير صالحة.');
   bitmap=await createImageBitmap(new Blob([bytes],{type:png?'image/png':'image/jpeg'}));active(g);
   if(bitmap.width*bitmap.height>40000000)throw Error('أبعاد الصورة أكبر من الحد.');
   source={kind:'image',sha256:hash,pages:1};
  }
  $('page').max=source.pages;status('تم فتح الملف: '+source.pages+' صفحة. اختر الصفحة واعرضها.');
 }catch(e){if(g===epoch){source=null;status('تعذر فتح الملف: '+(e.message||'خطأ غير معروف'));}}
 finally{$('file').disabled=false;if(g===epoch){busy=false;controls();}}
};
$('page').oninput=()=>{shown=0;clearResult();controls();};
for(const id of ['language','region','layout'])$(id).onchange=()=>{clearResult();controls();};
function rectangle(canvas,region){
 const width=canvas.width,height=canvas.height,halfW=Math.floor(width/2),halfH=Math.floor(height/2);
 switch(region){case 'top':return {left:0,top:0,width,height:halfH};case 'bottom':return {left:0,top:halfH,width,height:height-halfH};case 'left':return {left:0,top:0,width:halfW,height};case 'right':return {left:halfW,top:0,width:width-halfW,height};default:return {left:0,top:0,width,height};}
}
$('preview').onclick=async()=>{
 if(!source||busy)return;const number=Number($('page').value);
 if(!Number.isInteger(number)||number<1||number>source.pages){status('رقم صفحة غير صالح.');return;}
 const g=++epoch;busy=true;shown=0;clearResult();controls();status('جارٍ عرض الصفحة…');
 try{
  const canvas=$('canvas'),ctx=canvas.getContext('2d',{alpha:false});
  if(doc){
   const p=await doc.getPage(number);active(g);const native=p.getViewport({scale:1});
   const scale=Math.min(3,Math.sqrt(MAX_PIXELS/(native.width*native.height)),3200/Math.max(native.width,native.height));
   const v=p.getViewport({scale});canvas.width=Math.ceil(v.width);canvas.height=Math.ceil(v.height);
   renderTask=p.render({canvasContext:ctx,viewport:v,background:'white'});await renderTask.promise;active(g);p.cleanup();
  }else{
   const scale=Math.min(1,Math.sqrt(MAX_PIXELS/(bitmap.width*bitmap.height)),3200/Math.max(bitmap.width,bitmap.height));
   canvas.width=Math.max(1,Math.floor(bitmap.width*scale));canvas.height=Math.max(1,Math.floor(bitmap.height*scale));
   ctx.fillStyle='white';ctx.fillRect(0,0,canvas.width,canvas.height);ctx.drawImage(bitmap,0,0,canvas.width,canvas.height);
  }
  shown=number;status('الصفحة '+number+' جاهزة للقراءة.');
 }catch(e){if(g===epoch)status('تعذر عرض الصفحة.');}
 finally{if(g===epoch){renderTask=null;busy=false;controls();}}
};
$('read').onclick=async()=>{
 if(!source||busy||!shown||shown!==Number($('page').value))return;
 const g=++epoch,lang=$('language').value,region=$('region').value,layout=$('layout').value;busy=true;clearResult();controls();setProgress(0);status('جارٍ تجهيز محرك القراءة…');
 let own=null;
 try{
  own=await window.Tesseract.createWorker(lang.split('+'),1,{
   workerPath:url('./vendor/worker.min.js'),corePath:url('./vendor/core/'),langPath:url('./vendor/lang/'),
   workerBlobURL:false,cacheMethod:'none',gzip:true,logger:m=>{if(g===epoch){setProgress(m.status==='recognizing text'?35+65*(m.progress||0):Math.min(35,35*(m.progress||0)));}}
  });
  active(g);worker=own;
  await own.setParameters({tessedit_pageseg_mode:layout,preserve_interword_spaces:'1'});active(g);
  const canvas=$('canvas'),rect=rectangle(canvas,region);
  const crop=document.createElement('canvas');crop.width=rect.width;crop.height=rect.height;
  crop.getContext('2d',{alpha:false}).drawImage(canvas,rect.left,rect.top,rect.width,rect.height,0,0,rect.width,rect.height);
  const response=await own.recognize(crop);active(g);crop.width=crop.height=1;
  const raw=response.data.text||'';
  if(raw.length>MAX_CHARS)throw Error('تجاوز حد النص.');
  const confidence=Number(response.data.confidence);
  result={ref:'page:'+shown+(region==='whole'?'':'/region:'+region),page:shown,region,layout,language:lang,raw,confidence:Number.isFinite(confidence)?confidence:null};
  $('text').value=raw;$('confidence').textContent=result.confidence===null?'درجة الثقة غير متاحة.':'ثقة المحرك التقريبية: '+result.confidence.toFixed(1)+'% — ليست قياسًا لدقة النص.';
  setProgress(100);status(raw.trim()?'تمت القراءة؛ راجع النص وصحح الأخطاء.':'لا يوجد نص مقروء؛ راجع جودة الصورة.');
 }catch(e){if(g===epoch){$('progress').hidden=true;status('تعذرت قراءة الصفحة. جرّب صورة أوضح أو لغة واحدة.');}}
 finally{if(own){if(worker===own)worker=null;try{await own.terminate();}catch{}}if(g===epoch){busy=false;controls();}}
};
$('cancel').onclick=async()=>{await invalidate();status('أُلغيت العملية. أعد عرض الصفحة عند الحاجة.');};
$('compared').onchange=controls;
$('text').oninput=()=>{$('compared').checked=false;controls();};
$('save').onclick=()=>{
 if(busy||!result||!$('compared').checked)return;
 const corrected=$('text').value,other=[...rows.values()].filter(x=>x.ref!==result.ref).reduce((n,x)=>n+x.raw.length+x.corrected.length,0);
 if(other+result.raw.length+corrected.length>MAX_CHARS){status('تجاوز حد التقرير؛ نزّل التقرير الحالي قبل بدء دفعة أخرى.');return;}
 rows.set(result.ref,{...result,corrected,manuallyCompared:true});status('حُفظت المنطقة في التقرير المؤقت فقط.');controls();
};
$('download').onclick=()=>{
 if(!source||!rows.size||busy)return;
 const report={format:1,reviewOnly:true,method:'local-ocr',source,blocks:[...rows.values()].sort((a,b)=>a.page-b.page||a.ref.localeCompare(b.ref))};
 const u=URL.createObjectURL(new Blob([JSON.stringify(report,null,2)],{type:'application/json'})),a=document.createElement('a');a.href=u;a.download='lolo-ocr-review.json';a.click();setTimeout(()=>URL.revokeObjectURL(u),1000);
};
controls();
