(()=>{'use strict';
const $=id=>document.getElementById(id),status=$('status');
let token='',generation=0,busy=false,controller=null,legacyAssignments=[],allocatedMode=false,assignments=[];
function clearImage(){$('confirm').checked=false;}
function showAssignment(){
 const a=assignments.find(x=>x.id===$('assignment').value);
 $('assignmentDetail').textContent=a?(a.instructions||'')+(a.dueAt?' · موعد التسليم: '+new Date(a.dueAt).toLocaleString('ar-EG'):'')+(a.closed?' · انتهى موعد التسليم':''):'لا توجد واجبات متاحة لهذا الملف.';
 $('confirm').disabled=!a||!!a.closed;
 if(!a||a.closed)clearImage();
}
function renderAssignments(items){
 assignments=items;$('assignment').replaceChildren();
 for(const a of items){const o=document.createElement('option');o.value=a.id;o.textContent=(a.title||a.id)+(a.closed?' (مغلق)':'');$('assignment').append(o);}
 const open=items.find(a=>!a.closed);if(open)$('assignment').value=open.id;
 showAssignment();
}
function clear(){legacyAssignments=[];allocatedMode=false;assignments=[];$('assignmentDetail').textContent='';generation++;controller?.abort();controller=null;busy=false;token='';clearImage();$('password').value='';$('assignment').replaceChildren();$('child').replaceChildren();$('submissions').replaceChildren();$('account').hidden=true;$('login').hidden=false;}
function message(text){status.textContent=text;}
async function call(body){const g=generation;controller=new AbortController();const headers={'Content-Type':'application/json'};if(token)headers.Authorization='Bearer '+token;
 const res=await fetch('/api',{method:'POST',headers,body:JSON.stringify(body),signal:controller.signal,cache:'no-store',credentials:'omit'});
 if(g!==generation)throw Error('انتهت الجلسة.');if(res.status===401){clear();throw Error('سجل الدخول مرة أخرى.');}
 if(!res.ok)throw Error('تعذر تنفيذ الطلب ('+res.status+').');const data=await res.json();if(g!==generation)throw Error('انتهت الجلسة.');return data;}
async function run(fn){if(busy)return;const g=generation;busy=true;document.querySelectorAll('button').forEach(b=>b.disabled=true);try{await fn();}catch(e){if(g===generation)message(e.message);}finally{if(g===generation){busy=false;controller=null;}document.querySelectorAll('button').forEach(b=>b.disabled=false);}}
async function refresh(){const childId=$('child').value;$('submissions').replaceChildren();renderAssignments([]);if(!childId)return;
 if(allocatedMode){const assigned=await call({action:'childAssignments',childId});if(childId!==$('child').value)return;if(assigned.testOnly!==true||assigned.allocatedMode!==true)throw Error('إعداد تخصيص الواجبات غير متاح.');renderAssignments(assigned.assignments);}
 else renderAssignments(legacyAssignments);
 const result=await call({action:'list',childId});if(childId!==$('child').value)return;
 for(const sub of result.submissions){const article=document.createElement('article'),label=document.createElement('p');label.textContent=sub.assignmentId+' — '+sub.createdAt;article.append(label);
 const detail=document.createElement('p');const feedback=document.createElement('button');feedback.type='button';feedback.textContent='نتيجة التصحيح';feedback.onclick=()=>run(async()=>{const value=await call({action:'feedback',childId,submissionId:sub.id});detail.textContent=({submitted:'قيد المراجعة',reviewed:'تم التصحيح',revise:'إعادة التسليم مطلوبة'}[value.status]||'غير متاح')+(value.score===null?'':' | '+value.score+'/100')+(value.feedback?' — '+value.feedback:'');});
 const remove=document.createElement('button');remove.type='button';remove.textContent='حذف';remove.onclick=()=>{if(confirm('حذف الواجب التجريبي؟'))run(async()=>{await call({action:'delete',childId,submissionId:sub.id});await refresh();});};article.append(feedback,remove,detail);$('submissions').append(article);}
 if(!result.submissions.length)message('لا توجد واجبات لهذا الملف.');}
$('login').onsubmit=e=>{e.preventDefault();run(async()=>{try{const result=await call({action:'login',email:$('email').value.trim(),password:$('password').value});if(!/^[A-Za-z0-9_-]{43}$/.test(result.token))throw Error('استجابة غير صالحة.');token=result.token;const assignments=await call({action:'assignments'});if(assignments.testOnly!==true)throw Error('بيئة الاختبار غير صالحة.');allocatedMode=assignments.allocatedMode===true;legacyAssignments=allocatedMode?[]:assignments.assignments;const children=await call({action:'children'});for(const c of children.children){const o=document.createElement('option');o.value=c.id;o.textContent=c.nickname;$('child').append(o);}$('login').hidden=true;$('account').hidden=false;message('تم تسجيل الدخول التجريبي.');await refresh();}catch(err){token='';$('child').replaceChildren();$('login').hidden=false;$('account').hidden=true;throw err;}finally{$('password').value='';}});};
$('upload').onsubmit=e=>{e.preventDefault();run(async()=>{const childId=$('child').value,assignmentId=$('assignment').value;if(!childId||!$('confirm').checked||!assignments.some(a=>a.id===assignmentId&&!a.closed)||!/^synthetic-[a-zA-Z0-9_-]{1,54}$/.test(assignmentId))throw Error('اختاري واجبًا تجريبيًا وأكدي التسليم.');await call({action:'submit',childId,assignmentId,confirmed:true});clearImage();await refresh();message('تم إرسال ورقة التدريب الاصطناعية.');});};
$('assignment').onchange=()=>{clearImage();showAssignment();};$('refresh').onclick=()=>run(refresh);$('child').onchange=()=>{clearImage();renderAssignments([]);$('submissions').replaceChildren();if(!busy)run(refresh);};$('logout').onclick=()=>run(async()=>{try{await call({action:'logout'});}finally{clear();message('تم تسجيل الخروج.');}});window.addEventListener('pagehide',clear);
})();