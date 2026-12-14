"""Local, dependency-free browser surface for the scoped teaching API.

No model load, external scripts, storage, or automatic training. All API
results are rendered as text; symbolic verification is never neural mastery.
"""
CSS = """
:root{color-scheme:light dark;font:16px system-ui,sans-serif;line-height:1.55}
*{box-sizing:border-box}body{margin:0;background:Canvas;color:CanvasText}
main{max-width:800px;margin:auto;padding:clamp(16px,4vw,40px)}
header{border-bottom:1px solid GrayText;padding-bottom:16px}
h1{font-size:clamp(1.7rem,4vw,2.4rem);margin:0}
h2{font-size:1.15rem;margin:0 0 12px}
p{margin:8px 0}section{border:1px solid GrayText;border-radius:14px;padding:18px;margin-top:18px}
label{display:block;font-weight:600;margin:10px 0 5px}
input,textarea,select,button{font:inherit;color:inherit;background:Canvas;border:1px solid GrayText;border-radius:8px;padding:10px;max-width:100%}
textarea,input{width:100%}textarea{resize:vertical}button{cursor:pointer;margin-top:10px;min-height:44px}
button.primary{background:#17654c;color:white;border-color:#17654c}button:disabled{opacity:.6;cursor:wait}
button:focus-visible,input:focus-visible,select:focus-visible,textarea:focus-visible{outline:3px solid #3289cc;outline-offset:2px}
[hidden]{display:none!important}#experimental{border-style:dashed}#draft-warning{font-weight:600}
input[type=checkbox]{width:auto}
small{display:block;color:GrayText}pre{white-space:pre-wrap;overflow-wrap:anywhere;font:inherit}
article{border-top:1px solid GrayText;margin-top:14px;padding-top:14px}
summary{cursor:pointer;font-weight:600}output{display:block;white-space:pre-wrap;overflow-wrap:anywhere;margin-top:10px}
"""
JS = """
'use strict';
const $=id=>document.getElementById(id);
const tr={
 fr:{scope:'Mode local : six compétences, calcul vérifié. Le laboratoire neuronal est séparé.',
 question:'Poser une question',query:'Question',ask:'Vérifier le calcul',practice:'S’entraîner',topic:'Compétence',level:'Niveau',count:'Exercices',start:'Créer les exercices',answer:'Ta réponse',check:'Vérifier',reveal:'Afficher la correction',hint:'Indice',working:'Calcul en cours…',error:'Demande non aboutie. Vérifie les données et le service local.',none:'Aucun exercice correspondant.',unsupported:'Question hors du périmètre ou formulation non reconnue. Aucune réponse inventée.',verified:'Calcul symbolique vérifié',knowledge:'Connaissance du périmètre local',correct:'Correct.',wrong:'Réessaie avec la valeur exacte et son unité.',solution:'Correction',language:'Langue',draftTitle:'Laboratoire neuronal V3',draftWarning:'Réponse expérimentale non vérifiée. Ne pas utiliser comme fait établi.',draftAsk:'Générer un brouillon',draftReady:'V3 chargé en mode expérimental, non certifié.',draftOffline:'LOGOS V3 neuronal non connecté. Le moteur symbolique reste utilisable.',draftConsent:'Je comprends que la réponse peut être incorrecte.'},
 en:{scope:'Local mode: six skills, verified calculations. The neural laboratory is separate.',
 question:'Ask a question',query:'Question',ask:'Verify calculation',practice:'Practice',topic:'Skill',level:'Level',count:'Exercises',start:'Create exercises',answer:'Your answer',check:'Check',reveal:'Show solution',hint:'Hint',working:'Working…',error:'Request failed. Check the input and local service.',none:'No matching exercises.',unsupported:'Unsupported or unrecognized question. No invented answer.',verified:'Verified symbolic calculation',knowledge:'Scoped local knowledge',correct:'Correct.',wrong:'Try again with the exact value and unit.',solution:'Solution',language:'Language',draftTitle:'V3 neural laboratory',draftWarning:'Unverified experimental answer. Do not use as established fact.',draftAsk:'Generate a draft',draftReady:'V3 loaded in experimental mode, not certified.',draftOffline:'Neural model unavailable. Symbolic teaching remains usable.',draftConsent:'I understand the answer may be incorrect.'}
};
const topics=[
 ['linear equation','Équations','Equations'],['arithmetic mean','Moyennes','Means'],
 ['fraction addition','Fractions','Fractions'],['kinetic energy','Énergie cinétique','Kinetic energy'],
 ['rectangle area','Aire du rectangle','Rectangle area'],['ohm law','Loi d’Ohm','Ohm’s law']
];
const queries={fr:['équation linéaire','moyenne arithmétique','addition de fractions','énergie cinétique','aire du rectangle','loi d’Ohm'],en:topics.map(t=>t[0])};
let lang='fr',revision=0,consentRevision=0,neuralReady=false,draftBusy=false,practiceBatch=null;
const seenPractice=new Map();
let previousPractice=null;
function syncDraft(){
 $('experimental').hidden=!neuralReady;
 $('model-status').textContent=word(neuralReady?'draftReady':'draftOffline');
 $('draft-ask').disabled=!neuralReady||draftBusy||!$('draft-consent').checked;
}
const word=k=>tr[lang][k];
function node(tag,text){const n=document.createElement(tag);n.textContent=text;return n;}
function translate(){
 lang=$('lang').value;revision++;document.documentElement.lang=lang;
 document.querySelectorAll('[data-t]').forEach(n=>n.textContent=word(n.dataset.t));
 const index=$('topic').selectedIndex;
 $('topic').replaceChildren(...topics.map((t,i)=>{const n=node('option',t[lang==='fr'?1:2]);n.value=String(i);return n;}));
 $('topic').selectedIndex=Math.max(0,index);
 $('question-result').replaceChildren();$('lessons').replaceChildren();practiceBatch=null;previousPractice=null;$('progression').replaceChildren();
 $('draft-result').replaceChildren();$('draft-consent').checked=false;syncDraft();
}
async function post(path,body){
 const r=await fetch(path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body),cache:'no-store',credentials:'same-origin'});
 if(!r.ok)throw new Error('HTTP '+r.status);return r.json();
}
$('lang').addEventListener('change',translate);
$('question-form').addEventListener('submit',async e=>{
 e.preventDefault();const rev=revision,out=$('question-result'),button=$('ask');button.disabled=true;out.textContent=word('working');
 try{
  const r=await post('/question',{question:$('question').value.trim(),language:lang});
  if(rev!==revision)return;
  if(r.neural_used!==false){out.textContent=word('error');return;}
  if(r.status==='verified_calculation'||r.status==='scoped_knowledge'){
   out.replaceChildren(node('strong',word(r.status==='verified_calculation'?'verified':'knowledge')),node('pre',String(r.answer)));
   const trace=r.pedagogical_trace;
   if(r.status==='verified_calculation'&&trace&&trace.language===lang&&trace.answer===r.answer&&typeof trace.method==='string'&&Array.isArray(trace.steps)){
    const lesson=node('section','');lesson.className='pedagogical-trace';
    lesson.append(node('h2',lang==='fr'?'Méthode expliquée':'Explained method'),node('p',trace.method));
    const list=node('ol','');
    for(const step of trace.steps){
     if(typeof step.explanation!=='string'||typeof step.calculation!=='string')continue;
     const item=node('li','');item.append(node('p',step.explanation),node('pre',step.calculation));list.append(item);
    }
    lesson.append(list);out.append(lesson);
   }
   if(r.proof){const details=node('details','');details.append(node('summary',lang==='fr'?'Trace du calcul':'Calculation trace'),node('pre',JSON.stringify(r.proof,null,2)));out.append(details);}
  }else out.textContent=word('unsupported');
 }catch{if(rev===revision)out.textContent=word('error');}finally{button.disabled=false;}
});
const progressionWords={
 fr:{insufficient_evidence:"Pas assez de premières réponses sans aide pour ajuster la difficulté.",challenge:"Essaie un niveau plus difficile.",consolidate:"Consolide les bases avec un niveau plus accessible.",maintain:"Continue à ce niveau.",level:"Niveau conseillé : ",apply:"Utiliser le niveau conseillé"},
 en:{insufficient_evidence:"Not enough unassisted first answers to adjust difficulty.",challenge:"Try a more challenging level.",consolidate:"Consolidate the basics at a more accessible level.",maintain:"Continue at this level.",level:"Recommended level: ",apply:"Use recommended level"}
};
async function updateProgression(batch){
 if(batch!==practiceBatch||batch.attempts.size!==batch.total)return;
 const out=$('progression');
 try{
  const result=await post('/practice/recommendation',{attempts:Array.from(batch.attempts.values())});
  if(batch!==practiceBatch||batch.rev!==revision)return;
  const words=progressionWords[lang],level=result.recommended_level;
  if(result.language!==lang||result.level!==batch.level||result.mastery_certified!==false||!Object.prototype.hasOwnProperty.call(words,result.reason)||!Number.isInteger(level)||level<1||level>3)throw new Error('progression contract');
  const stats=result.observations;
  if(!stats||!['correct','wrong','assisted','invalid'].every(k=>Number.isInteger(stats[k])&&stats[k]>=0)||stats.correct+stats.wrong+stats.assisted+stats.invalid!==batch.total||result.reasoning_inferred!==false||!Array.isArray(result.review_focus))throw new Error('summary contract');
  const fr=lang==='fr';
  const summary=node('section','');summary.className='practice-summary';
  summary.append(node('h2',fr?'Bilan de la série':'Practice summary'),
   node('p',fr?'Premières réponses : '+stats.correct+' correctes, '+stats.wrong+' incorrectes, '+stats.assisted+' assistées, '+stats.invalid+' non interprétables.':'First answers: '+stats.correct+' correct, '+stats.wrong+' incorrect, '+stats.assisted+' assisted, '+stats.invalid+' invalid.'));
  if(result.review_focus.length){
   const list=node('ul','');
   for(const focus of result.review_focus){
    if(typeof focus.hint!=='string'||!Number.isInteger(focus.matches)||focus.matches<1||focus.matches>stats.wrong)throw new Error('focus contract');
    list.append(node('li',focus.hint+' ('+focus.matches+(fr?' correspondance(s)':' matching answer(s)')+')'));
   }
   summary.append(node('h2',fr?'Pistes à retravailler':'Possible review focus'),list);
  }
  const plan=result.review_plan;
  if(!plan||plan.level!==batch.level||plan.retention_measured!==false||plan.reminders_scheduled!==false||plan.prefer_unseen_problems!==true||plan.examples_per_review!==3||!['three_correct','observed_error','limited_evidence'].includes(plan.basis)||!Array.isArray(plan.day_offsets)||plan.day_offsets.join(',')!==(plan.basis==='three_correct'?'3,7,14':'1,3,7'))throw new Error('review plan contract');
  const schedule=node('section','');schedule.className='review-plan';
  schedule.append(node('h2',fr?'Plan de révision espacée':'Spaced review plan'));
  const list=node('ol',''),today=new Date();
  for(const offset of plan.day_offsets){
   const due=new Date(today.getFullYear(),today.getMonth(),today.getDate()+offset);
   const date=due.toLocaleDateString(fr?'fr-FR':'en-GB',{year:'numeric',month:'long',day:'numeric'});
   list.append(node('li',date+' — '+(fr?'3 exercices au niveau ':'3 exercises at level ')+plan.level));
  }
  schedule.append(list,node('p',fr?'Privilégie de nouveaux exercices sans aide. Calendrier indicatif : aucun rappel automatique ni mesure de rétention. Note ces dates si tu souhaites revenir.':'Prefer new, unassisted exercises. Suggested dates only: no automatic reminders or retention measurement. Note these dates if you wish to return.'));
  summary.append(schedule);
  out.replaceChildren(summary,node('p',words[result.reason]));
  const again=node('button',fr?'Nouvelle série au même niveau':'New practice at the same level');again.type='button';
  again.addEventListener('click',()=>{
   if(batch!==practiceBatch||$('start').disabled)return;
   $('topic').value=String(batch.topic);$('level').value=String(batch.level);
   $('start').click();
  });
  out.append(again);
  const previous=previousPractice,current={topic:batch.topic,level:batch.level,language:lang,attempts:Array.from(batch.attempts.values())};
  previousPractice=current;
  if(previous&&previous.topic===current.topic&&previous.level===current.level&&previous.language===current.language&&previous.attempts.length===3&&current.attempts.length===3){
   const comparison=node('section','');comparison.className='autonomy-comparison';
   comparison.append(node('h2',fr?'Autonomie : comparaison des séries':'Autonomy: practice comparison'));
   summary.append(comparison);
   try{
    const c=await post('/practice/compare',{before:previous.attempts,after:current.attempts});
    if(batch!==practiceBatch||batch.rev!==revision)return;
    if(c.mastery_certified!==false||c.retention_measured!==false||c.causal_improvement_established!==false||c.language!==lang||c.level!==batch.level)throw new Error('comparison contract');
    if(c.comparable===true&&Number.isInteger(c.change_correct)&&c.before&&c.after&&[c.before.correct,c.after.correct].every(x=>Number.isInteger(x)&&x>=0&&x<=3)&&c.change_correct===c.after.correct-c.before.correct){
     comparison.append(node('p',(fr?'Premières réponses correctes sans aide : ':'Unassisted correct first answers: ')+c.before.correct+'/3 → '+c.after.correct+'/3'));
     comparison.append(node('p',fr?'Comparaison descriptive de deux séries distinctes ; ne prouve ni la maîtrise durable ni une amélioration causale.':'Descriptive comparison of two distinct batches; not proof of lasting mastery or causal improvement.'));
    }else if(c.comparable===false&&c.change_correct===null){
     comparison.append(node('p',fr?'Comparaison insuffisante : trois premières réponses interprétables sans aide dans chaque série sont nécessaires.':'Insufficient comparison: three interpretable unassisted first answers are needed in each batch.'));
    }else throw new Error('comparison evidence');
   }catch{if(batch===practiceBatch)comparison.append(node('p',fr?'Comparaison indisponible.':'Comparison unavailable.'));}
  }
  if(batch!==practiceBatch||batch.rev!==revision)return;
  if(result.reason!=='insufficient_evidence'){
   out.append(node('strong',words.level+level));
   if(level!==batch.level){
    const apply=node('button',words.apply);apply.type='button';
    apply.addEventListener('click',()=>{
     if(batch!==practiceBatch)return;
     $('topic').value=String(batch.topic);$('level').value=String(level);apply.disabled=true;
    });
    out.append(apply);
   }
  }
 }catch{if(batch===practiceBatch)out.textContent=word('error');}
}
function card(lesson,index,rev,batch){
 const a=node('article',''),q=node('p',String(index+1)+'. '+lesson.question),hint=node('details','');
 hint.append(node('summary',word('hint')),node('p',lesson.hint));a.append(q,hint);
 let helped=false,firstRecorded=false;
 hint.addEventListener('toggle',()=>{if(hint.open)helped=true;});
 hint.querySelector('summary').addEventListener('click',()=>{if(!hint.open)helped=true;});
 const form=node('form',''),label=node('label',word('answer')),input=node('input','');
 input.id='answer-'+index;input.maxLength=4096;input.required=true;label.htmlFor=input.id;
 const check=node('button',word('check'));check.type='submit';check.className='primary';
 const reveal=node('button',word('reveal'));reveal.type='button';
 const out=node('output','');out.setAttribute('aria-live','polite');
 form.append(label,input,check,reveal,out);a.append(form);
 async function submit(show){
  if(rev!==revision||!input.value.trim()) {input.reportValidity();return;}
  if(show||hint.open)helped=true;
  const answer=input.value.trim(),assisted=helped;
  check.disabled=reveal.disabled=true;
  out.textContent=word('working');
  try{
   const r=await post('/review',{lesson_id:lesson.id,answer:answer,reveal_solution:show});
   if(rev!==revision||!a.isConnected||batch!==practiceBatch)return;
   if(!firstRecorded){
    firstRecorded=true;batch.attempts.set(lesson.id,{lesson_id:lesson.id,answer:answer,assisted:assisted});
    void updateProgression(batch);
   }
   if(r.correct!==true)helped=true;
   out.replaceChildren(node('strong',word(r.correct?'correct':'wrong')));
   const adaptive=r.adaptive_feedback;
   if(!r.correct&&adaptive&&adaptive.reasoning_inferred===false&&typeof adaptive.hint==='string'){
    const hint=node('p',adaptive.hint);hint.className='adaptive-feedback';out.append(hint);
   }
   if(show&&r.solution_revealed===true&&typeof r.worked_solution==='string'){
    out.append(node('p',word('solution')),node('pre',r.worked_solution));
   }
  }catch{if(rev===revision&&a.isConnected)out.textContent=word('error');}
  finally{check.disabled=reveal.disabled=false;}
 }
 form.addEventListener('submit',e=>{e.preventDefault();submit(false);});
 reveal.addEventListener('click',()=>submit(true));return a;
}
$('lesson-form').addEventListener('submit',async e=>{
 e.preventDefault();const rev=revision,out=$('lessons'),button=$('start');button.disabled=true;out.textContent=word('working');
 practiceBatch=null;$('progression').replaceChildren();
 const topic=Number($('topic').value),level=Number($('level').value);
 const key=topic+':'+level,seen=seenPractice.get(key)||new Set();
 function exhausted(){
  out.replaceChildren(node('p',lang==='fr'?'Plus de nouveaux exercices dans cette série. Tu peux recommencer volontairement.':'No new exercises remain in this series. You may explicitly restart.'));
  const reset=node('button',lang==='fr'?'Réinitialiser cette série':'Reset this series');reset.type='button';
  reset.addEventListener('click',()=>{if(rev!==revision||!reset.isConnected)return;seenPractice.delete(key);previousPractice=null;out.replaceChildren(node('p',lang==='fr'?'Série réinitialisée. Crée de nouveaux exercices.':'Series reset. Create exercises again.'));});
  out.append(reset);
 }
 try{
  if(seen.size>=1200){exhausted();return;}
  const r=await post('/lesson',{query:queries[lang][topic],language:lang,level:level,examples:Math.min(Number($('count').value),1200-seen.size),exclude_ids:Array.from(seen)});
  if(rev!==revision)return;
  if(r.status==='practice_exhausted'){exhausted();return;}
  if(r.status!=='lesson'||!Array.isArray(r.lessons)||!r.lessons.length){out.textContent=word('none');return;}
  for(const lesson of r.lessons)seen.add(lesson.id);
  seenPractice.set(key,seen);
  const batch={rev,topic,level,total:r.lessons.length,attempts:new Map()};
  practiceBatch=batch;
  out.replaceChildren(...r.lessons.map((l,i)=>card(l,i,rev,batch)));
 }catch{if(rev===revision)out.textContent=word('error');}finally{button.disabled=false;}
});
translate();
async function checkNeural(){
 try{
  const r=await fetch('/health',{cache:'no-store',credentials:'same-origin'});
  if(!r.ok)throw new Error('health');
  const h=await r.json();neuralReady=h.status==='ready'&&h.neural_available===true&&h.neural_certified===false&&h.training_enabled===false;
 }catch{neuralReady=false;}
 syncDraft();
}
$('draft-consent').addEventListener('change',()=>{
 consentRevision++;
 if(!$('draft-consent').checked)$('draft-result').replaceChildren();
 syncDraft();
});
$('draft-form').addEventListener('submit',async e=>{
 e.preventDefault();
 if(!neuralReady||draftBusy||!$('draft-consent').checked)return;
 const q=$('draft-question').value.trim();
 if(!q)return;
 const rev=revision,consent=consentRevision,out=$('draft-result');draftBusy=true;syncDraft();out.textContent=word('working');
 try{
  const r=await post('/experimental/draft',{question:q,language:lang});
  if(rev!==revision||consent!==consentRevision||!$('draft-consent').checked)return;
  if(r.status!=='unverified_neural_draft'||r.provider!=='logos-v3-experimental'||r.verified!==false||r.external_validation!==false||r.eligible_for_teaching_as_fact!==false||typeof r.draft!=='string'||r.draft.length>4096)throw new Error('draft contract');
  out.replaceChildren(node('strong',word('draftWarning')),node('pre',r.draft));
 }catch{if(rev===revision&&consent===consentRevision&&$('draft-consent').checked)out.textContent=word('error');}
 finally{draftBusy=false;syncDraft();}
});
checkNeural();
"""
HTML = """<!doctype html>
<html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>LOGOS — Atelier pédagogique</title><link rel="stylesheet" href="/atelier.css"></head>
<body><main><header><h1>LOGOS · Atelier</h1><p data-t="scope">Mode local : calcul vérifié. Modèle neuronal non connecté.</p>
<p><a href="/workspace">Outils du professeur / Professor tools</a></p><p id="model-status" role="status"></p><label for="lang" data-t="language">Langue</label><select id="lang"><option value="fr">Français</option><option value="en">English</option></select></header>
<section><h2 data-t="question">Poser une question</h2><form id="question-form"><label for="question" data-t="query">Question</label><textarea id="question" rows="3" maxlength="1024" required>Résous 3x + 2 = 11.</textarea><button id="ask" class="primary" data-t="ask">Vérifier le calcul</button></form><output id="question-result" aria-live="polite"></output></section>
<section><h2 data-t="practice">S’entraîner</h2><form id="lesson-form"><label for="topic" data-t="topic">Compétence</label><select id="topic" required></select><label for="level" data-t="level">Niveau</label><select id="level"><option>1</option><option>2</option><option>3</option></select><label for="count" data-t="count">Exercices</label><select id="count"><option>1</option><option>2</option><option>3</option></select><br><button id="start" class="primary" data-t="start">Créer les exercices</button></form><div id="lessons" aria-live="polite"></div><div id="progression" aria-live="polite"></div></section>
<section id="experimental" hidden><h2 data-t="draftTitle">Laboratoire neuronal V3</h2><p id="draft-warning" data-t="draftWarning">Réponse expérimentale non vérifiée.</p><form id="draft-form"><label for="draft-question" data-t="query">Question</label><textarea id="draft-question" rows="3" maxlength="1024" required></textarea><label><input id="draft-consent" type="checkbox"> <span data-t="draftConsent">Je comprends que la réponse peut être incorrecte.</span></label><button id="draft-ask" disabled data-t="draftAsk">Générer un brouillon</button></form><output id="draft-result" aria-live="polite"></output></section>
</main><script src="/atelier.js" defer></script></body></html>"""

HEADERS={"Content-Security-Policy":"default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'",
         "X-Content-Type-Options":"nosniff","Referrer-Policy":"no-referrer","Cache-Control":"no-store"}
