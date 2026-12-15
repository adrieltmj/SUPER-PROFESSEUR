"""Authenticated learning and library workspaces; fixed local API paths only."""
STYLE=r"""
.learning-toolbar{display:flex;gap:8px;flex-wrap:wrap;align-items:end}
.learning-toolbar label{flex:1;min-width:130px}
.learning-list{display:grid;gap:12px;margin:16px 0}
.learning-item{background:var(--field);border:1px solid var(--line);border-radius:12px;padding:16px;min-width:0}
.learning-item h3{margin:0 0 8px;font-size:17px}
.learning-item p{white-space:pre-wrap;overflow-wrap:anywhere;margin:8px 0}
#learning-question{font-size:19px;color:var(--ink)}
#library-results{max-height:65vh;overflow:auto}
#instrument-search{margin-bottom:12px}
"""
LEARNING="""<section id="professional-learning"><p class="eyebrow">ATHENA · APPRENTISSAGE</p><h1>Apprendre à ton rythme</h1><p>Un parcours adapté aux exercices récents. Les scores ne certifient ni la maîtrise ni l'intelligence.</p><div class="learning-toolbar"><label>Durée du parcours<select id="learning-minutes"><option value="10">10 minutes</option><option value="20" selected>20 minutes</option><option value="40">40 minutes</option></select></label><button id="learning-plan" disabled>Préparer mon parcours</button></div><div id="learning-activities" class="learning-list"></div><div class="learning-item"><h3>Exercice en cours</h3><p id="learning-question">Choisis une activité.</p><label for="learning-answer">Réponse numérique (entier, décimal ou fraction)</label><input id="learning-answer" maxlength="64" disabled><button id="learning-check" disabled>Vérifier ma réponse</button><button id="learning-hint" disabled>Demander un indice</button><p id="learning-feedback" role="status"></p></div><p id="learning-status" role="status">Connecte-toi pour accéder au parcours.</p></section>"""
LIBRARY="""<section id="professional-library"><p class="eyebrow">ALEXANDRIA · BIBLIOTHÈQUE</p><h1>Explorer les connaissances</h1><p>80 fiches originales du catalogue local. Elles ne sont pas encore validées par une expertise indépendante ; les références proposées ne sont pas vérifiées en direct.</p><label for="library-query">Sujet ou mot-clé</label><input id="library-query" maxlength="300" placeholder="Ex. énergie, équation, logique"><button id="library-search" disabled>Rechercher</button><p id="library-status" role="status"></p><div id="library-results" class="learning-list"></div></section>"""
def decorate(html):
    html=html.replace('<button type="button" data-screen="instruments">Instruments</button>','<button type="button" data-screen="learning">Apprentissage</button><button type="button" data-screen="library">Bibliothèque</button><button type="button" data-screen="instruments">Instruments</button>')
    html=html.replace('<button type="button" data-screen="instruments"><strong>','<button type="button" data-screen="learning"><strong>Apprentissage</strong><small>Parcours et exercices personnalisés</small></button><button type="button" data-screen="library"><strong>Bibliothèque</strong><small>Catalogue local de connaissances</small></button><button type="button" data-screen="instruments"><strong>')
    html=html.replace('<section id="studio-instruments">',LEARNING+LIBRARY+'<section id="studio-instruments">')
    return html.replace('<div id="tool-shortcuts"></div>','<label for="instrument-search">Filtrer les instruments</label><input id="instrument-search" maxlength="80" placeholder="Rechercher"><div id="tool-shortcuts"></div>')
SCRIPT=r"""
let activeExercise=null,learningTasks=[];
async function localRead(path){
 const response=await fetch(path,{headers:{Authorization:'Bearer '+token},credentials:'omit',redirect:'error',cache:'no-store'});
 const data=await response.json();if(!response.ok){if(response.status===401)session(null);throw Error('HTTP '+response.status);}return data;
}
function learningItem(parent,title,body){
 const article=document.createElement('article');article.className='learning-item';
 const h=document.createElement('h3');h.textContent=title;const p=document.createElement('p');p.textContent=body;article.append(h,p);parent.append(article);return article;
}
function learningReset(){
 activeExercise=null;learningTasks=[];el('learning-activities').replaceChildren();el('learning-question').textContent='Choisis une activité.';el('learning-answer').value='';el('learning-feedback').textContent='';el('learning-status').textContent=token?'Prépare ton parcours.':'Connecte-toi pour accéder au parcours.';
 el('library-query').value='';el('library-results').replaceChildren();el('library-status').textContent='';
}
const learningSession=session;
session=function(t){learningSession(t);learningReset();controls();};
const learningControls=controls;
controls=function(){
 learningControls();
 for(const id of ['learning-plan','learning-minutes','library-query','library-search'])el(id).disabled=busy||!token;
 for(const b of el('learning-activities').querySelectorAll('button'))b.disabled=busy||!token||!!activeExercise;
 for(const b of el('library-results').querySelectorAll('button'))b.disabled=busy||!token;
 el('learning-answer').disabled=el('learning-hint').disabled=busy||!token||!activeExercise;
 el('learning-check').disabled=busy||!token||!activeExercise||!el('learning-answer').value.trim();
};
async function learningWork(status,fn){if(busy||!token)return;lock(true);try{await fn();}catch(e){if(token)el(status).textContent=e.message;}finally{lock(false);}}
el('learning-plan').onclick=()=>learningWork('learning-status',async()=>{
 const p=await localRead('/v3/athena/tutor/plan?minutes='+encodeURIComponent(el('learning-minutes').value));
 learningTasks=p.activities;const list=el('learning-activities');list.replaceChildren();
 for(const activity of learningTasks){
  const c=learningItem(list,activity.title,activity.minutes+' min · Niveau '+activity.level+' · '+(activity.reason==='review_due'?'Révision conseillée':'Consolidation'));
  const b=document.createElement('button');b.type='button';b.textContent='Commencer';c.append(b);
  b.onclick=()=>learningWork('learning-status',async()=>{
   if(activeExercise)return;
   const r=await request('/v3/athena/exercises',{skill:activity.skill,level:activity.level},true);
   activeExercise=r.id;el('learning-question').textContent=r.question;el('learning-answer').value='';el('learning-feedback').textContent='';el('learning-status').textContent='Une tentative notée ; exercice valable 15 minutes.';
  });
 }
 el('learning-status').textContent=learningTasks.length+' activité(s) recommandée(s).';
});
el('learning-answer').addEventListener('input',controls);
el('learning-hint').onclick=()=>learningWork('learning-status',async()=>{
 try{const r=await request('/v3/athena/exercises/'+encodeURIComponent(activeExercise)+'/hint',{},true);el('learning-feedback').textContent='Indice : '+r.hint+' (tentative assistée)';}
 catch(e){if(e.message.startsWith('HTTP 404')){activeExercise=null;el('learning-status').textContent='Exercice expiré.';}else throw e;}
});
el('learning-check').onclick=()=>learningWork('learning-status',async()=>{
 try{
  const r=await request('/v3/athena/exercises/'+encodeURIComponent(activeExercise)+'/answer',{response:el('learning-answer').value.trim()},true);
  activeExercise=null;el('learning-feedback').textContent=(r.correct?'Correct.':'À revoir. Réponse attendue : '+r.expected)+'\nMéthode : '+r.method+(r.assisted?'\nTentative assistée.':'');el('learning-status').textContent='Tentative enregistrée. Choisis une nouvelle activité.';
 }catch(e){if(e.message.startsWith('HTTP 404')){activeExercise=null;el('learning-status').textContent='Exercice expiré.';}else throw e;}
});
function noteCard(note,withPath){
 const card=learningItem(el('library-results'),note.title,note.domain+' · Fiche non validée\n\n'+note.body+'\n\nRéférence proposée : '+note.source);
 if(withPath){const b=document.createElement('button');b.type='button';b.textContent='Parcours de lecture';card.append(b);b.onclick=()=>learningWork('library-status',async()=>{
  const r=await localRead('/v3/alexandria/grand/path/'+encodeURIComponent(note.id));
  el('library-results').replaceChildren();for(const n of r.notes)noteCard(n,false);
  el('library-status').textContent='Ordre des prérequis déclarés ; exhaustivité non vérifiée.';
 });}
}
el('library-search').onclick=()=>learningWork('library-status',async()=>{
 const q=el('library-query').value.trim();if(!q){el('library-status').textContent='Saisis un sujet.';return;}
 const r=await localRead('/v3/alexandria/grand/notes?limit=10&q='+encodeURIComponent(q));
 el('library-results').replaceChildren();for(const n of r.results)noteCard(n,true);
 el('library-status').textContent=r.results.length+' fiche(s) · recherche lexicale locale.';
});
el('instrument-search').addEventListener('input',()=>{const q=el('instrument-search').value.trim().toLocaleLowerCase('fr');for(const b of toolButtons)b.hidden=!b.textContent.toLocaleLowerCase('fr').includes(q);});
learningReset();controls();
"""
