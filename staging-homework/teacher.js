(()=>{'use strict';
const $=id=>document.getElementById(id),status=$('status');let token='',generation=0,controller=null,busy=false,selected=null,url=null;
function close(){if(url)URL.revokeObjectURL(url);url=null;selected=null;$('image').removeAttribute('src');$('review').hidden=true;$('feedback').value='';$('score').value='';$('outcome').value='reviewed';$('score').required=true;$('scoreLabel').hidden=false;}
function clearAuthor(){$('authorForm').hidden=true;$('authorChild').replaceChildren();$('authorQuestions').replaceChildren();$('authorResults').replaceChildren();$('authorTitle').value='';$('authorInstructions').value='';$('authorDue').value='';}
function clear(){clearAuthor();generation++;controller?.abort();controller=null;token='';busy=false;close();$('list').replaceChildren();$('account').hidden=true;$('login').hidden=false;$('password').value='';$('code').value='';status.textContent='';}
async function call(body){const g=generation;controller=new AbortController();const headers={'Content-Type':'application/json'};if(token)headers.Authorization='Bearer '+token;const res=await fetch('/teacher-api',{method:'POST',headers,body:JSON.stringify(body),credentials:'omit',cache:'no-store',signal:controller.signal});if(g!==generation)throw Error('انتهت الجلسة.');if(res.status===401){clear();throw Error('انتهت الجلسة.');}if(!res.ok)throw Error('تعذر تنفيذ الطلب ('+res.status+').');const data=await res.json();if(g!==generation)throw Error('انتهت الجلسة.');return data;}
async function run(fn){if(busy)return;const g=generation;busy=true;document.querySelectorAll('button').forEach(b=>b.disabled=true);try{await fn();}catch(e){if(g===generation)status.textContent=e.message;}finally{if(g===generation){busy=false;controller=null;}document.querySelectorAll('button').forEach(b=>b.disabled=false);}}
async function refresh(){close();$('list').replaceChildren();const value=await call({action:'list'});for(const item of value.submissions){const row=document.createElement('article'),text=document.createElement('p');text.textContent=item.assignmentId+' — '+({submitted:'قيد المراجعة',reviewed:'تم التصحيح',revise:'إعادة التسليم'}[item.status]||'غير متاح');row.append(text);if(item.status==='submitted'){const b=document.createElement('button');b.type='button';b.textContent='مراجعة';b.onclick=()=>run(async()=>{close();const image=await call({action:'image',submissionId:item.id});if(typeof image.image!=='string'||image.image.length>2796204)throw Error('صورة غير صالحة.');const raw=atob(image.image),bytes=Uint8Array.from(raw,c=>c.charCodeAt(0));url=URL.createObjectURL(new Blob([bytes],{type:'image/jpeg'}));$('image').src=url;selected=item.id;$('review').hidden=false;});row.append(b);}$('list').append(row);}status.textContent=value.submissions.length?'تم تحديث القائمة.':'لا توجد واجبات متاحة.';}
$('login').onsubmit=e=>{e.preventDefault();run(async()=>{try{const r=await call({action:'login',email:$('email').value.trim(),password:$('password').value,code:$('code').value});if(r.role!=='teacher'||!/^[A-Za-z0-9_-]{43}$/.test(r.token))throw Error('حساب غير صالح.');token=r.token;$('login').hidden=true;$('account').hidden=false;await refresh();}catch(err){clear();status.textContent=err.message;}finally{$('password').value='';$('code').value='';}});};
$('outcome').onchange=()=>{const scored=$('outcome').value==='reviewed';$('scoreLabel').hidden=!scored;$('score').required=scored;if(!scored)$('score').value='';};
$('review').onsubmit=e=>{e.preventDefault();run(async()=>{if(!selected)throw Error('اختاري واجبًا.');const outcome=$('outcome').value,score=outcome==='reviewed'?Number($('score').value):null,feedback=$('feedback').value.trim();if(!feedback||outcome==='reviewed'&&(!$('score').value||!Number.isInteger(score)||score<0||score>100))throw Error('راجعي الدرجة والملاحظات.');await call({action:'review',submissionId:selected,outcome,score,feedback});await refresh();status.textContent='تم حفظ التصحيح.';});};

function addQuestion(){
 const root=$('authorQuestions');if(root.children.length>=5)return;
 const row=document.createElement('article'),kind=document.createElement('select'),prompt=document.createElement('input'),fields=document.createElement('div');
 for(const [v,t] of [['choice','اختيار من متعدد'],['true-false','صح أو خطأ'],['numeric','إجابة رقمية'],['multi-choice','اختيار أكثر من إجابة'],['sequence','ترتيب'],['match','توصيل'],['classify','تصنيف'],['fill-blank','أكمل الفراغ']])kind.append(new Option(t,v));
 prompt.placeholder='نص السؤال';prompt.maxLength=200;prompt.required=true;
 const input=(p)=>{const e=document.createElement('input');e.placeholder=p;e.required=true;e.maxLength=120;return e;};
 function render(){
  fields.replaceChildren();
  if(kind.value==='choice'){fields.append(input('الاختيار الأول'),input('الاختيار الثاني'));const answer=document.createElement('select');answer.append(new Option('الأول صحيح','a'),new Option('الثاني صحيح','b'));fields.append(answer);}
  else if(kind.value==='true-false'){const answer=document.createElement('select');answer.append(new Option('صح','true'),new Option('خطأ','false'));fields.append(answer);}
  else if(kind.value==='numeric'){const answer=input('الإجابة الصحيحة');answer.type='number';answer.min=-1000000;answer.max=1000000;answer.step=1;fields.append(answer);}
  else if(kind.value==='fill-blank'){fields.append(input('الإجابة المقبولة'));}
  else if(kind.value==='multi-choice'){
   for(let i=0;i<3;i++)fields.append(input('اختيار '+(i+1)));
   for(let i=0;i<3;i++){const label=document.createElement('label'),check=document.createElement('input');check.type='checkbox';label.append(check,document.createTextNode('الاختيار '+(i+1)+' صحيح'));fields.append(label);}
  }else if(kind.value==='sequence'){for(let i=0;i<3;i++)fields.append(input('العنصر في الترتيب الصحيح '+(i+1)));}
  else if(kind.value==='match'){for(let i=0;i<3;i++){fields.append(input('عنصر '+(i+1)),input('المقابل الصحيح '+(i+1)));}}
  else if(kind.value==='classify'){
   fields.append(input('المجموعة الأولى'),input('المجموعة الثانية'));
   for(let i=0;i<3;i++){const group=document.createElement('select');group.append(new Option('المجموعة الأولى','g1'),new Option('المجموعة الثانية','g2'));fields.append(input('عنصر '+(i+1)),group);}
  }
 }
 kind.onchange=render;render();
 const remove=document.createElement('button');remove.type='button';remove.textContent='حذف السؤال';remove.onclick=()=>{if(root.children.length>1)row.remove();};
 row.append(kind,prompt,fields,remove);root.append(row);
}
$('authorOpen').onclick=()=>run(async()=>{
 clearAuthor();const r=await call({action:'authorChildren'});
 if(r.testOnly!==true||!Array.isArray(r.children))throw Error('قائمة غير صالحة.');
 for(const child of r.children)$('authorChild').append(new Option(child.nickname,child.id));
 if(!r.children.length){status.textContent='لا توجد صلاحيات تعيين واجبات.';return;}
 addQuestion();$('authorForm').hidden=false;
});
$('authorAdd').onclick=addQuestion;
$('authorForm').onsubmit=e=>{e.preventDefault();run(async()=>{
 const items=Array.from($('authorQuestions').children,(row,i)=>{
  const [kind,prompt,fields]=row.children;const f=fields.children;
  const entry=(id,index)=>({id,label:f[index].value.trim()});
  let config;
  switch(kind.value){
   case 'choice':config={options:[entry('a',0),entry('b',1)],answer:f[2].value};break;
   case 'true-false':config={answer:f[0].value==='true'};break;
   case 'numeric':config={answer:Number(f[0].value)};break;
   case 'fill-blank':config={answers:[f[0].value.trim()]};break;
   case 'multi-choice':{
    const options=['a','b','c'].map(entry),answers=options.filter((_,i)=>f[i+3].querySelector('input').checked).map(o=>o.id);
    if(answers.length<2)throw Error('حددي إجابتين صحيحتين على الأقل.');
    config={options,answers};break;
   }
   case 'sequence':config={items:['a','b','c'].map(entry),answer:['a','b','c']};break;
   case 'match':config={left:['l1','l2','l3'].map((id,i)=>entry(id,2*i)),right:['r1','r2','r3'].map((id,i)=>entry(id,2*i+1)),pairs:{l1:'r1',l2:'r2',l3:'r3'}};break;
   case 'classify':config={groups:[entry('g1',0),entry('g2',1)],items:['a','b','c'].map((id,i)=>entry(id,2+2*i)),assignments:{a:f[3].value,b:f[5].value,c:f[7].value}};break;
   default:throw Error('نوع سؤال غير مدعوم.');
  }
  return {id:'q'+(i+1),type:kind.value,version:1,prompt:prompt.value.trim(),config};
 });
 if(!items.length||!confirm('تأكيد إنشاء واجب تجريبي غير قابل للتعديل لهذا الطالب؟'))return;
 const due=new Date($('authorDue').value);if(!Number.isFinite(due.getTime()))throw Error('موعد غير صالح.');
 const request={action:'authorQuiz',childId:$('authorChild').value,title:$('authorTitle').value.trim(),instructions:$('authorInstructions').value.trim(),dueAt:due.toISOString(),items,operationId:crypto.randomUUID()};
 // Preserve the operation ID across a lost response by refusing automatic retry.
 if(new TextEncoder().encode(JSON.stringify(request)).length>4096)throw Error('اختصري نصوص الأسئلة.');
 $('authorForm').hidden=true;
 try{const r=await call(request);if(r.testOnly!==true)throw Error('نتيجة غير صالحة.');clearAuthor();status.textContent='تم إنشاء الواجب التجريبي.';}
 catch(err){clearAuthor();throw Error('تحققي من قائمة الواجبات قبل إعادة الإنشاء. '+err.message);}
 });};
$('authorList').onclick=()=>run(async()=>{
 const r=await call({action:'authorList'});if(r.testOnly!==true||!Array.isArray(r.assignments))throw Error('قائمة غير صالحة.');
 $('authorResults').replaceChildren();
 for(const a of r.assignments){const p=document.createElement('p');p.textContent=a.title+' — '+new Date(a.dueAt).toLocaleString('ar-EG')+' — '+(a.result?a.result.correct+'/'+a.result.total:'لم يسلم بعد');$('authorResults').append(p);}
 if(!r.assignments.length)$('authorResults').textContent='لا توجد واجبات منشأة.';
});
$('close').onclick=close;$('refresh').onclick=()=>run(refresh);$('logout').onclick=()=>run(async()=>{try{await call({action:'logout'});}finally{clear();status.textContent='تم تسجيل الخروج.';}});window.addEventListener('pagehide',clear);document.addEventListener('visibilitychange',()=>{if(document.hidden)clear();});
})();