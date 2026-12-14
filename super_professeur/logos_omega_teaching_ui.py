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
small{display:block;color:GrayText}pre{white-space:pre-wrap;overflow-wrap:anywhere;font:inherit}
article{border-top:1px solid GrayText;margin-top:14px;padding-top:14px}
summary{cursor:pointer;font-weight:600}output{display:block;white-space:pre-wrap;overflow-wrap:anywhere;margin-top:10px}
"""
JS = """
'use strict';
const $=id=>document.getElementById(id);
const tr={
 fr:{scope:'Mode local : six compétences, calcul vérifié. LOGOS V3 neuronal non connecté et non certifié.',
 question:'Poser une question',query:'Question',ask:'Vérifier le calcul',practice:'S’entraîner',topic:'Compétence',level:'Niveau',count:'Exercices',start:'Créer les exercices',answer:'Ta réponse',check:'Vérifier',reveal:'Afficher la correction',hint:'Indice',working:'Calcul en cours…',error:'Demande non aboutie. Vérifie les données et le service local.',none:'Aucun exercice correspondant.',unsupported:'Question hors du périmètre ou formulation non reconnue. Aucune réponse inventée.',verified:'Calcul symbolique vérifié',knowledge:'Connaissance du périmètre local',correct:'Correct.',wrong:'Réessaie avec la valeur exacte et son unité.',solution:'Correction',language:'Langue'},
 en:{scope:'Local mode: six skills, verified calculations. Neural LOGOS V3 is not connected or certified.',
 question:'Ask a question',query:'Question',ask:'Verify calculation',practice:'Practice',topic:'Skill',level:'Level',count:'Exercises',start:'Create exercises',answer:'Your answer',check:'Check',reveal:'Show solution',hint:'Hint',working:'Working…',error:'Request failed. Check the input and local service.',none:'No matching exercises.',unsupported:'Unsupported or unrecognized question. No invented answer.',verified:'Verified symbolic calculation',knowledge:'Scoped local knowledge',correct:'Correct.',wrong:'Try again with the exact value and unit.',solution:'Solution',language:'Language'}
};
const topics=[
 ['linear equation','Équations','Equations'],['arithmetic mean','Moyennes','Means'],
 ['fraction addition','Fractions','Fractions'],['kinetic energy','Énergie cinétique','Kinetic energy'],
 ['rectangle area','Aire du rectangle','Rectangle area'],['ohm law','Loi d’Ohm','Ohm’s law']
];
const queries={fr:['équation linéaire','moyenne arithmétique','addition de fractions','énergie cinétique','aire du rectangle','loi d’Ohm'],en:topics.map(t=>t[0])};
let lang='fr',revision=0;
const word=k=>tr[lang][k];
function node(tag,text){const n=document.createElement(tag);n.textContent=text;return n;}
function translate(){
 lang=$('lang').value;revision++;document.documentElement.lang=lang;
 document.querySelectorAll('[data-t]').forEach(n=>n.textContent=word(n.dataset.t));
 const index=$('topic').selectedIndex;
 $('topic').replaceChildren(...topics.map((t,i)=>{const n=node('option',t[lang==='fr'?1:2]);n.value=String(i);return n;}));
 $('topic').selectedIndex=Math.max(0,index);
 $('question-result').replaceChildren();$('lessons').replaceChildren();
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
   if(r.proof){const details=node('details','');details.append(node('summary',lang==='fr'?'Trace du calcul':'Calculation trace'),node('pre',JSON.stringify(r.proof,null,2)));out.append(details);}
  }else out.textContent=word('unsupported');
 }catch{if(rev===revision)out.textContent=word('error');}finally{button.disabled=false;}
});
function card(lesson,index,rev){
 const a=node('article',''),q=node('p',String(index+1)+'. '+lesson.question),hint=node('details','');
 hint.append(node('summary',word('hint')),node('p',lesson.hint));a.append(q,hint);
 const form=node('form',''),label=node('label',word('answer')),input=node('input','');
 input.id='answer-'+index;input.maxLength=4096;input.required=true;label.htmlFor=input.id;
 const check=node('button',word('check'));check.type='submit';check.className='primary';
 const reveal=node('button',word('reveal'));reveal.type='button';
 const out=node('output','');out.setAttribute('aria-live','polite');
 form.append(label,input,check,reveal,out);a.append(form);
 async function submit(show){
  if(rev!==revision||!input.value.trim()) {input.reportValidity();return;}
  check.disabled=reveal.disabled=true;
  out.textContent=word('working');
  try{
   const r=await post('/review',{lesson_id:lesson.id,answer:input.value.trim(),reveal_solution:show});
   if(rev!==revision||!a.isConnected)return;
   out.replaceChildren(node('strong',word(r.correct?'correct':'wrong')));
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
 try{
  const r=await post('/lesson',{query:queries[lang][Number($('topic').value)],language:lang,level:Number($('level').value),examples:Number($('count').value)});
  if(rev!==revision)return;
  if(r.status!=='lesson'||!Array.isArray(r.lessons)||!r.lessons.length){out.textContent=word('none');return;}
  out.replaceChildren(...r.lessons.map((l,i)=>card(l,i,rev)));
 }catch{if(rev===revision)out.textContent=word('error');}finally{button.disabled=false;}
});
translate();
"""
HTML = """<!doctype html>
<html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>LOGOS — Atelier pédagogique</title><link rel="stylesheet" href="/atelier.css"></head>
<body><main><header><h1>LOGOS · Atelier</h1><p data-t="scope">Mode local : calcul vérifié. Modèle neuronal non connecté.</p>
<label for="lang" data-t="language">Langue</label><select id="lang"><option value="fr">Français</option><option value="en">English</option></select></header>
<section><h2 data-t="question">Poser une question</h2><form id="question-form"><label for="question" data-t="query">Question</label><textarea id="question" rows="3" maxlength="1024" required>Résous 3x + 2 = 11.</textarea><button id="ask" class="primary" data-t="ask">Vérifier le calcul</button></form><output id="question-result" aria-live="polite"></output></section>
<section><h2 data-t="practice">S’entraîner</h2><form id="lesson-form"><label for="topic" data-t="topic">Compétence</label><select id="topic" required></select><label for="level" data-t="level">Niveau</label><select id="level"><option>1</option><option>2</option><option>3</option></select><label for="count" data-t="count">Exercices</label><select id="count"><option>1</option><option>2</option><option>3</option></select><br><button id="start" class="primary" data-t="start">Créer les exercices</button></form><div id="lessons" aria-live="polite"></div></section>
</main><script src="/atelier.js" defer></script></body></html>"""

HEADERS={"Content-Security-Policy":"default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'",
         "X-Content-Type-Options":"nosniff","Referrer-Policy":"no-referrer","Cache-Control":"no-store"}
