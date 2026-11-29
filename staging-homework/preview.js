(()=>{'use strict';
const $=id=>document.getElementById(id),status=$('status');
let token='',generation=0,busy=false,controller=null,legacyAssignments=[],allocatedMode=false,assignments=[];
function clearQuiz(){$('quizPanel').hidden=true;$('quizQuestions').replaceChildren();$('quizResult').textContent='';}
function clearImage(){$('confirm').checked=false;clearQuiz();}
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
function clearNotices(){$('noticeList').replaceChildren();$('noticePanel').hidden=true;for(const key of ['Assigned','Deadline','Result'])$('notice'+key).checked=false;}
function clearReports(){$('homeworkReportResults').replaceChildren();}
function clear(){clearReports();clearNotices();legacyAssignments=[];allocatedMode=false;assignments=[];$('assignmentDetail').textContent='';generation++;controller?.abort();controller=null;busy=false;token='';clearImage();$('password').value='';$('assignment').replaceChildren();$('child').replaceChildren();$('submissions').replaceChildren();$('account').hidden=true;$('login').hidden=false;}
function message(text){status.textContent=text;}
async function call(body){const g=generation;controller=new AbortController();const headers={'Content-Type':'application/json'};if(token)headers.Authorization='Bearer '+token;
 const res=await fetch('/api',{method:'POST',headers,body:JSON.stringify(body),signal:controller.signal,cache:'no-store',credentials:'omit'});
 if(g!==generation)throw Error('انتهت الجلسة.');if(res.status===401){clear();throw Error('سجل الدخول مرة أخرى.');}
 if(!res.ok)throw Error('تعذر تنفيذ الطلب ('+res.status+').');const data=await res.json();if(g!==generation)throw Error('انتهت الجلسة.');return data;}
async function run(fn){if(busy)return;const g=generation;busy=true;document.querySelectorAll('button').forEach(b=>b.disabled=true);try{await fn();}catch(e){if(g===generation)message(e.message);}finally{if(g===generation){busy=false;controller=null;}document.querySelectorAll('button').forEach(b=>b.disabled=false);}}
async function refresh(){clearReports();const childId=$('child').value;$('submissions').replaceChildren();renderAssignments([]);if(!childId)return;
 if(allocatedMode){const assigned=await call({action:'childAssignments',childId});if(childId!==$('child').value)return;if(assigned.testOnly!==true||assigned.allocatedMode!==true)throw Error('إعداد تخصيص الواجبات غير متاح.');renderAssignments(assigned.assignments);}
 else renderAssignments(legacyAssignments);
 const result=await call({action:'list',childId});if(childId!==$('child').value)return;
 for(const sub of result.submissions){const article=document.createElement('article'),label=document.createElement('p');label.textContent=sub.assignmentId+' — '+sub.createdAt;article.append(label);
 const detail=document.createElement('p');const feedback=document.createElement('button');feedback.type='button';feedback.textContent='نتيجة التصحيح';feedback.onclick=()=>run(async()=>{const value=await call({action:'feedback',childId,submissionId:sub.id});detail.textContent=({submitted:'قيد المراجعة',reviewed:'تم التصحيح',revise:'إعادة التسليم مطلوبة'}[value.status]||'غير متاح')+(value.score===null?'':' | '+value.score+'/100')+(value.feedback?' — '+value.feedback:'');});
 const remove=document.createElement('button');remove.type='button';remove.textContent='حذف';remove.onclick=()=>{if(confirm('حذف الواجب التجريبي؟'))run(async()=>{await call({action:'delete',childId,submissionId:sub.id});await refresh();});};article.append(feedback,remove,detail);$('submissions').append(article);}
 if(!result.submissions.length)message('لا توجد واجبات لهذا الملف.');}
$('login').onsubmit=e=>{e.preventDefault();run(async()=>{try{const result=await call({action:'login',email:$('email').value.trim(),password:$('password').value});if(!/^[A-Za-z0-9_-]{43}$/.test(result.token))throw Error('استجابة غير صالحة.');token=result.token;const assignments=await call({action:'assignments'});if(assignments.testOnly!==true)throw Error('بيئة الاختبار غير صالحة.');allocatedMode=assignments.allocatedMode===true;legacyAssignments=allocatedMode?[]:assignments.assignments;const children=await call({action:'children'});for(const c of children.children){const o=document.createElement('option');o.value=c.id;o.textContent=c.nickname;$('child').append(o);}$('login').hidden=true;$('account').hidden=false;message('تم تسجيل الدخول التجريبي.');await refresh();}catch(err){token='';$('child').replaceChildren();$('login').hidden=false;$('account').hidden=true;throw err;}finally{$('password').value='';}});};
$('upload').onsubmit=e=>{e.preventDefault();run(async()=>{const childId=$('child').value,assignmentId=$('assignment').value;if(!childId||!$('confirm').checked||!assignments.some(a=>a.id===assignmentId&&!a.closed)||!/^synthetic-[a-zA-Z0-9_-]{1,54}$/.test(assignmentId))throw Error('اختاري واجبًا تجريبيًا وأكدي التسليم.');await call({action:'submit',childId,assignmentId,confirmed:true});clearImage();await refresh();message('تم إرسال ورقة التدريب الاصطناعية.');});};
$('openQuiz').onclick=()=>run(async()=>{
 const childId=$('child').value,assignmentId=$('assignment').value;clearQuiz();
 if(!childId||!assignmentId)throw Error('اختاري الواجب.');
 const value=await call({action:'openQuiz',childId,assignmentId});
 if(childId!==$('child').value||assignmentId!==$('assignment').value)return;
 if(value.testOnly!==true)throw Error('بيئة الاختبار غير صالحة.');
 $('quizPanel').hidden=false;
 if(value.result){$('quizResult').textContent='النتيجة المحفوظة: '+value.result.correct+' / '+value.result.total;$('quizSubmit').hidden=true;return;}
 if(value.closed){$('quizResult').textContent='انتهى موعد التسليم.';$('quizSubmit').hidden=true;return;}
 const items=value.items;if(!Array.isArray(items)||!items.length||items.length>10)throw Error('واجب غير صالح.');
 const controls=[];
 const select=options=>{const el=document.createElement('select');el.required=true;el.append(new Option('اختاري الإجابة',''));for(const o of options)el.append(new Option(o.label,o.id));return el;};
 const readInput=el=>{if(!el.value.trim()||!el.checkValidity())throw Error('أجيبي على جميع الأسئلة.');return el.value;};
 for(const q of items){
  const section=document.createElement('fieldset'),heading=document.createElement('legend');heading.textContent=q.prompt;section.append(heading);
  const c=q.config;let read;
  if(q.type==='numeric'||q.type==='fill-blank'){
   const input=document.createElement('input');input.required=true;input.setAttribute('aria-label',q.prompt);
   if(q.type==='numeric'){input.type='number';input.min='-1000000';input.max='1000000';input.step='1';}
   else input.maxLength=200;
   section.append(input);read=()=>q.type==='numeric'?Number(readInput(input)):readInput(input);
  }else if(q.type==='choice'||q.type==='true-false'){
   const input=select(q.type==='true-false'?[{id:'true',label:'صح'},{id:'false',label:'خطأ'}]:c.options);
   input.setAttribute('aria-label',q.prompt);section.append(input);read=()=>q.type==='true-false'?readInput(input)==='true':readInput(input);
  }else if(q.type==='multi-choice'){
   const choices=c.options.map(o=>{const label=document.createElement('label'),input=document.createElement('input');input.type='checkbox';label.append(input,document.createTextNode(o.label));section.append(label);return [o.id,input];});
   read=()=>{const selected=choices.filter(x=>x[1].checked).map(x=>x[0]);if(!selected.length)throw Error('اختاري إجابة واحدة على الأقل.');return selected;};
  }else if(q.type==='sequence'){
   const inputs=c.items.map((_,i)=>{const label=document.createElement('label');label.textContent='الترتيب '+(i+1);const input=select(c.items);label.append(input);section.append(label);return input;});
   read=()=>{const values=inputs.map(readInput);if(new Set(values).size!==values.length)throw Error('استخدمي كل عنصر مرة واحدة.');return values;};
  }else if(q.type==='match'||q.type==='classify'){
   const pairs=(q.type==='match'?c.left:c.items).map(o=>{const label=document.createElement('label');label.textContent=o.label;const input=select(q.type==='match'?c.right:c.groups);label.append(input);section.append(label);return [o.id,input];});
   read=()=>{const values=Object.fromEntries(pairs.map(([id,input])=>[id,readInput(input)]));if(q.type==='match'&&new Set(Object.values(values)).size!==pairs.length)throw Error('استخدمي كل اختيار مرة واحدة.');return values;};
  }else throw Error('نوع سؤال غير مدعوم.');
  $('quizQuestions').append(section);controls.push([q,read]);
 }
 $('quizSubmit').hidden=false;
 $('quizSubmit').onclick=()=>run(async()=>{
  if(childId!==$('child').value||assignmentId!==$('assignment').value||$('quizPanel').hidden)return;
  const answers=Object.create(null);
  for(const [q,read] of controls)answers[q.id]=read();
  if(!confirm('تسليم الإجابات للتصحيح؟ لا يمكن تغييرها بعد التسليم.'))return;
  const result=await call({action:'submitQuiz',childId,assignmentId,answers,confirmed:true});
  if(childId!==$('child').value||assignmentId!==$('assignment').value)return;
  if(result.testOnly!==true||!result.result)throw Error('نتيجة غير صالحة.');
  clearReports();$('quizQuestions').replaceChildren();$('quizSubmit').hidden=true;$('quizResult').textContent='النتيجة: '+result.result.correct+' / '+result.result.total+' — تدريب تجريبي مستقل.';
 });
});
async function refreshNotices(){
 const childId=$('child').value;clearNotices();if(!childId||!allocatedMode)return;
 const data=await call({action:'homeworkNotices',childId});
 if(childId!==$('child').value)return;
 if(data.testOnly!==true||!Array.isArray(data.notices)||data.notices.length>30||!data.preferences)throw Error('إشعارات غير صالحة.');
 const labels={assigned:'واجب جديد',deadline:'التسليم خلال 24 ساعة',graded:'ظهرت نتيجة التصحيح الآلي',reviewed:'تمت مراجعة الواجب',revision:'طلب المعلم إعادة التسليم'};
 for(const key of ['Assigned','Deadline','Result'])$('notice'+key).checked=data.preferences[key.toLowerCase()]===true;
 for(const item of data.notices){
  if(!Object.hasOwn(labels,item.kind))continue;
  const row=document.createElement('article'),p=document.createElement('p');p.textContent=labels[item.kind]+' — '+item.title+' · '+new Date(item.at).toLocaleString('ar-EG');row.append(p);$('noticeList').append(row);
 }
 if(!data.notices.length)$('noticeList').textContent='لا توجد إشعارات حسب الإعدادات الحالية.';
 $('noticePanel').hidden=false;
}
async function refreshReport(){
 const childId=$('child').value,days=Number($('homeworkReportPeriod').value);clearReports();
 if(!childId||!allocatedMode)return;
 const r=await call({action:'homeworkReport',childId,days});
 if(childId!==$('child').value||days!==Number($('homeworkReportPeriod').value))return;
 if(r.testOnly!==true||r.days!==days||!Array.isArray(r.assignments)||r.assignments.length>100||!r.counts||!r.quiz||!r.photo)throw Error('تقرير غير صالح.');
 const root=$('homeworkReportResults'),labels={graded:'تم التصحيح الآلي',reviewed:'تمت مراجعة المعلم',pendingReview:'بانتظار المراجعة',revision:'مطلوب إعادة التسليم',openNoRecord:'مفتوح دون تسليم محفوظ',closedNoRecord:'انتهى الموعد دون تسليم محفوظ'};
 const add=(parent,text)=>{const p=document.createElement('p');p.textContent=text;parent.append(p);};
 add(root,'الواجبات المعيّنة خلال الفترة: '+r.assigned);
 for(const [k,label] of Object.entries(labels))add(root,label+': '+r.counts[k]);
 add(root,'الواجبات التفاعلية: '+(r.quiz.percent===null?'لا توجد درجات محفوظة':r.quiz.correct+'/'+r.quiz.total+' ('+r.quiz.percent+'%)'));
 add(root,'مراجعة الصور: '+(r.photo.average===null?'لا توجد درجات محفوظة':r.photo.average+'/100 من '+r.photo.reviewedWithScore+' واجب'));
 for(const item of r.assignments){
  const row=document.createElement('article'),title=document.createElement('strong');title.textContent=item.title;row.append(title);
  add(row,labels[item.status]+' · '+new Date(item.dueAt).toLocaleString('ar-EG'));
  if(item.result)add(row,item.kind==='quiz'?item.result.correct+'/'+item.result.total:item.result.score+'/100');
  root.append(row);
 }
}
$('homeworkReportOpen').onclick=()=>run(refreshReport);
$('homeworkReportPeriod').onchange=()=>{clearReports();if(!busy)run(refreshReport);};
$('noticeOpen').onclick=()=>run(refreshNotices);
$('noticeSave').onclick=()=>run(async()=>{
 const childId=$('child').value;if(!childId||$('noticePanel').hidden)return;
 const preferences={assigned:$('noticeAssigned').checked,deadline:$('noticeDeadline').checked,result:$('noticeResult').checked};
 const data=await call({action:'noticePreferences',childId,preferences});
 if(data.testOnly!==true)throw Error('تعذر حفظ الإعدادات.');
 if(childId!==$('child').value)return;
 await refreshNotices();message('تم حفظ تفضيلات الإشعارات لهذا الملف.');
});
$('assignment').onchange=()=>{clearImage();showAssignment();};$('refresh').onclick=()=>run(refresh);$('child').onchange=()=>{clearReports();clearNotices();clearImage();renderAssignments([]);$('submissions').replaceChildren();if(!busy)run(refresh);};$('logout').onclick=()=>run(async()=>{try{await call({action:'logout'});}finally{clear();message('تم تسجيل الخروج.');}});window.addEventListener('pagehide',clear);document.addEventListener('visibilitychange',()=>{if(document.hidden)clear();});
})();