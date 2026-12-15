"""Professional home and a bounded question workspace backed by the existing SAPIENS API."""
STYLE=r"""
[hidden]{display:none!important}
main>aside{grid-row:1/-1}
.studio-nav button{background:transparent;text-align:left;border-color:transparent;margin:0}
.studio-nav button[aria-current=page]{background:var(--accent);color:var(--gold);border-color:var(--gold)}
#professional-home{padding:clamp(22px,4vw,48px)}
.home-intro{max-width:700px;margin-bottom:26px}
.home-intro h1{font-size:clamp(26px,4vw,42px)}
.professional-tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,200px),1fr));gap:14px}
.professional-tiles button{white-space:normal;min-height:104px;text-align:left;padding:18px;margin:0;border-color:var(--line)}
.professional-tiles strong,.professional-tiles small{display:block}
.professional-tiles strong{font-size:17px;margin-bottom:8px}
#professor-question{min-height:100px;font-family:inherit;resize:vertical}
#professor-thread{display:grid;gap:14px;max-height:55vh;overflow:auto;margin:18px 0}
.prof-turn{padding:16px;border:1px solid var(--line);border-radius:12px;white-space:pre-wrap;overflow-wrap:anywhere}
.prof-turn.user{background:var(--field);margin-left:12%}
.prof-turn.teacher{background:var(--panel);margin-right:8%}
.prof-turn strong{display:block;font-size:12px;color:var(--gold);margin-bottom:8px}
.prof-turn details{margin-top:12px}
#professor-examples{display:flex;gap:8px;flex-wrap:wrap}
#professor-examples button{font-size:13px;margin:0}
#professor-send{background:var(--ink);color:var(--bg)}
#professional-scope{max-width:720px}
@media(max-width:900px){nav.studio-nav{display:grid;grid-template-columns:repeat(2,minmax(0,1fr))}main>aside{grid-row:auto}}
"""
HOME="""<section id="professional-home"><div class="home-intro"><p class="eyebrow">SUPER PROFESSEUR · ESPACE INTELLECTUEL</p><h1>Que souhaites-tu comprendre aujourd'hui ?</h1><p>Explore un problème, découvre la méthode de résolution ou construis un projet. Choisis un espace de travail.</p></div><div class="professional-tiles"><button type="button" data-screen="professor"><strong>Professeur</strong><small>Questions et raisonnement contrôlé</small></button><button type="button" data-screen="instruments"><strong>Laboratoire et instruments</strong><small>13 outils de calcul, simulation et conception</small></button><button type="button" data-screen="documents"><strong>Projets et documents</strong><small>Notes, code, formules et tableur</small></button></div><p id="professional-scope">Les outils actuels sont déterministes. Les capacités neuronales généralistes et multimodales ne sont pas activées dans cet espace.</p></section>"""
PROFESSOR="""<section id="professional-professor"><p class="eyebrow">LOGOS · SAPIENS</p><h1>Le professeur</h1><p>Pose une question de calcul ou de raisonnement prise en charge. Chaque question est traitée indépendamment, sans mémoire conversationnelle ni modèle généraliste.</p><div id="professor-examples"><button type="button">Calcule 2+3*4</button><button type="button">Résous 2x + 3 = 11</button><button type="button">Énergie cinétique de 2 kg à 3 m/s</button></div><div id="professor-thread" role="log" aria-live="polite" aria-label="Échanges avec le professeur"></div><label for="professor-question">Ta question</label><textarea id="professor-question" maxlength="300" placeholder="Écris une question..." spellcheck="true"></textarea><button id="professor-send" type="button" disabled>Envoyer</button><button id="professor-clear" type="button">Effacer les échanges</button><p id="professor-status" role="status">Connecte-toi pour poser une question.</p></section>"""
def decorate(html):
    html=html.replace('<nav class="studio-nav" aria-label="Navigation"><a href="#studio-instruments">Instruments</a><a href="#studio-documents">Documents et tableur</a></nav>', '<nav class="studio-nav" aria-label="Navigation"><button type="button" data-screen="home">Accueil</button><button type="button" data-screen="professor">Professeur</button><button type="button" data-screen="instruments">Instruments</button><button type="button" data-screen="documents">Projets et tableur</button></nav>')
    html=html.replace('<h2>Instruments disponibles</h2><div id="tool-shortcuts"></div>','<details id="professional-tools"><summary>13 instruments scientifiques</summary><div id="tool-shortcuts"></div></details>')
    return html.replace('<section id="studio-instruments">',HOME+PROFESSOR+'<section id="studio-instruments">')
SCRIPT=r"""
const screens={home:el('professional-home'),professor:el('professional-professor'),instruments:el('studio-instruments'),documents:el('studio-documents'),learning:el('professional-learning'),library:el('professional-library'),lab:el('professional-lab'),design:el('professional-design'),history:el('professional-history'),system:el('professional-system'),update:el('professional-update')};
function showProfessional(name){
 if(!Object.hasOwn(screens,name))return;
 for(const [key,node] of Object.entries(screens))node.hidden=key!==name;
 for(const b of document.querySelectorAll('.studio-nav button[data-screen]')){
  if(b.dataset.screen===name)b.setAttribute('aria-current','page');else b.removeAttribute('aria-current');
 }
 if(name==='instruments')el('professional-tools').open=true;
 else stopMesh();
 document.dispatchEvent(new CustomEvent('omega-screen-change',{detail:name}));
 window.scrollTo(0,0);
}
for(const b of document.querySelectorAll('button[data-screen]'))b.onclick=()=>showProfessional(b.dataset.screen);
for(const b of toolButtons){const prev=b.onclick;b.onclick=()=>{if(!busy){showProfessional('instruments');prev();}};}
function addProfessor(role,label,message,trace){
 const thread=el('professor-thread'),turn=document.createElement('div'),heading=document.createElement('strong'),body=document.createElement('div');
 turn.className='prof-turn '+role;heading.textContent=label;body.textContent=message;turn.append(heading,body);
 if(trace){const details=document.createElement('details'),summary=document.createElement('summary'),pre=document.createElement('pre');summary.textContent='Trace du moteur';pre.textContent=JSON.stringify(trace,null,2);details.append(summary,pre);turn.append(details);}
 thread.append(turn);while(thread.children.length>40)thread.firstElementChild.remove();
 thread.scrollTop=thread.scrollHeight;
}
function resetProfessor(){el('professor-thread').replaceChildren();el('professor-question').value='';el('professor-status').textContent=token?'Questions indépendantes · moteur local':'Connecte-toi pour poser une question.';}
const professionalSession=session;
session=function(t){professionalSession(t);resetProfessor();controls();};
const professionalControls=controls;
controls=function(){professionalControls();el('professor-send').disabled=busy||!token||!el('professor-question').value.trim();el('professor-question').disabled=busy;el('professor-clear').disabled=busy;};
el('professor-question').addEventListener('input',controls);
for(const b of el('professor-examples').querySelectorAll('button'))b.onclick=()=>{if(!busy){el('professor-question').value=b.textContent;controls();el('professor-question').focus();}};
el('professor-clear').onclick=()=>{resetProfessor();controls();};
el('professor-send').onclick=async()=>{
 const question=el('professor-question').value.trim();if(busy||!token||!question)return;
 addProfessor('user','Toi',question);el('professor-question').value='';lock(true);
 try{
  const reply=await request('/v1/sapiens/ask',{question},true);
  if(!token)return;
  if(reply.status==='solved'&&reply.verified===true)addProfessor('teacher','Professeur · modèle contrôlé',String(reply.answer)+'\nPortée : '+String(reply.verification_scope||'modèle reconnu'),reply.trace);
  else addProfessor('teacher','Professeur · limite du moteur','Je ne peux pas résoudre cette question avec le moteur actuel. '+String(reply.reason||reply.status||''),reply.trace);
  el('professor-status').textContent='Réponse du moteur local. Aucun modèle généraliste utilisé.';
 }catch(e){if(token)addProfessor('teacher','Erreur',e.message);}
 finally{lock(false);}
};
showProfessional('home');controls();
"""
