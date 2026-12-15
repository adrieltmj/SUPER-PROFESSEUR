"""Local browser workbench: fixed routes, memory-only token, no third-party resources."""
from fastapi.responses import HTMLResponse
from . import omega_ultimate_ui as ultimate
from . import omega_studio as studio
from . import omega_professional as professional
from . import omega_learning_ui as learning
from . import omega_lab_ui as lab
from . import omega_project_ui as project_ui
from . import omega_system_ui as system_ui
from . import omega_update_ui as update_ui

STYLE="""*{box-sizing:border-box}body{margin:0;font:16px system-ui,sans-serif;background:#101721;color:#e6edf5}header{padding:18px 24px;border-bottom:1px solid #344255;display:flex;justify-content:space-between;align-items:center;gap:12px}header strong{letter-spacing:.08em}main{max-width:1200px;margin:auto;padding:20px;display:grid;grid-template-columns:260px minmax(0,1fr);gap:20px}section,aside{background:#172333;border:1px solid #344255;border-radius:12px;padding:18px}h1{font-size:24px;margin-top:0}h2{font-size:16px}label{display:block;margin:12px 0 5px}input,textarea,select,button{font:inherit;color:inherit;border:1px solid #536681;border-radius:6px;padding:10px;background:#101721;max-width:100%}input,textarea,select{width:100%}textarea{min-height:180px;resize:vertical;font-family:monospace}button{cursor:pointer;background:#254c65;margin:6px 4px 6px 0}button:disabled{opacity:.45;cursor:default}pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#101721;padding:12px;border-radius:6px;max-height:520px;overflow:auto}small,p{color:#b7c7d8;line-height:1.5}button:focus-visible,input:focus-visible,textarea:focus-visible,select:focus-visible{outline:2px solid #7dd3fc;outline-offset:2px}.workspace{grid-column:1/-1}.workspace-grid{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,2fr);gap:16px}.sheet-output{overflow:auto}.sheet-output table{border-collapse:collapse;width:100%;font-family:monospace}.sheet-output td{border:1px solid #536681;padding:8px;overflow-wrap:anywhere}@media(max-width:720px){.workspace-grid{grid-template-columns:1fr}}@media(max-width:720px){main{grid-template-columns:1fr;padding:12px}header{padding:12px}header strong{font-size:14px}}"""
SCRIPT="""'use strict';
const el=id=>document.getElementById(id);
let token=null,busy=false;
function controls(){el('run').disabled=busy||!token;el('logout').disabled=busy||!token;el('login').disabled=busy||!!token;el('register').disabled=busy||!!token;el('tool').disabled=busy;el('payload').disabled=busy;workspaceControls();}
function lock(value){busy=value;controls();}
const tools=[
 ['LOGOS · énergie cinétique','/v3/athena/tutor/explain',{goal:'kinetic_energy',inputs:{mass:'2',velocity:'3'},mode:'worked_example'}],
 ['COSMOS · calcul intégral','/v3/cosmos/calculus',{coefficients:['0','0','1'],lower:'0',upper:'3',at:'2'}],
 ['COSMOS · dessin technique','/v3/cosmos/design/drawing',{length:'100',width:'50',height:'20'}],
 ['COSMOS · géométrie 3D','/v3/cosmos/design/mesh',{length:'100',width:'50',height:'20',frames:24}],
 ['COSMOS · chimie','/v3/cosmos/chemistry/composition',{components:[{id:'a',mass_g:'10',molar_mass_g_mol:'10'},{id:'b',mass_g:'20',molar_mass_g_mol:'20'}]}],
 ['GENESIS · relations mathématiques','/v3/genesis/relations',{sequence:['1','4','9','16'],check:['25','36']}],
 ['ATHENA · tableau de mesures','/v3/athena/tutor/table',{csv_text:'distance\\n1\\n3'}],
 ['OMEGA · plan de calcul','/v3/omega/execute',{steps:[{id:'sum',tool:'arithmetic',inputs:{operation:'add',a:'2',b:'3'}}]}],
 ['TITAN · calcul hors ligne','/v3/titan/offline/calculate',{tasks:[{tool:'linear-system',inputs:{matrix:[['2']],vector:['4']}}],mode:'eco'}],
 ['COSMOS · Taylor','/v3/cosmos/symbolic/taylor',{coefficients:['0','0','1'],center:'1',at:'3',order:1}],
 ['COSMOS · tube 3D','/v3/cosmos/design/tube',{length:'100',width:'80',height:'120',wall:'8',density:'7850',frames:24}],
 ['COSMOS · circuit RC','/v3/cosmos/circuits/rc',{resistance:'2',capacitance:'1/2',source_voltage:'10',initial_voltage:'0',duration:'1',steps:32}],
 ['GENESIS · contre-exemple','/v3/genesis/invention/counterexample',{sample_x:['0','1','2'],coefficients:['0','1'],test_x:'3'}]
];
for(let i=0;i<tools.length;i++){const opt=document.createElement('option');opt.value=String(i);opt.textContent=tools[i][0];el('tool').append(opt);}
function example(){el('payload').value=JSON.stringify(tools[Number(el('tool').value)][2],null,2);}
el('tool').addEventListener('change',example);example();
function status(s){el('status').textContent=s;}
function session(t){token=t;el('output').textContent='';resetWorkspace();example();controls();}
async function request(path,data,auth=false){
 const headers={'Content-Type':'application/json'};
 if(auth&&token)headers.Authorization='Bearer '+token;
 const response=await fetch(path,{method:'POST',headers,body:JSON.stringify(data),credentials:'omit',redirect:'error',cache:'no-store'});
 const body=await response.json();
 if(!response.ok){if(response.status===401&&auth)session(null);throw new Error('HTTP '+response.status+' : '+JSON.stringify(body.detail??'Erreur'));}
 return body;
}
async function login(register){
 if(busy||token)return;
 const data={username:el('username').value,password:el('password').value};
 el('password').value='';lock(true);
 try{if(register)await request('/auth/register',data);const body=await request('/auth/login',data);session(body.access_token);status('Session locale ouverte.');try{await refreshProjects();}catch(e){el('workspace-status').textContent='Liste indisponible : '+e.message;}}
 catch(e){session(null);status(e.message);}
 finally{lock(false);}
}
el('login').onclick=()=>login(false);el('register').onclick=()=>login(true);
el('logout').onclick=async()=>{if(busy||!token)return;lock(true);try{await request('/auth/logout',{},true);status('Session fermée.');}catch(e){status('Session locale fermée ; révocation serveur non confirmée : '+e.message);}finally{session(null);example();lock(false);}};
el('run').onclick=async()=>{if(busy||!token)return;lock(true);el('output').textContent='Calcul en cours…';try{const data=JSON.parse(el('payload').value);const body=await request(tools[Number(el('tool').value)][1],data,true);if(token)el('output').textContent=JSON.stringify(body,null,2);}catch(e){el('output').textContent=e.message;}finally{lock(false);}};

const root='/v3/omega/workspace';
let project=null;
function workspaceControls(){for(const id of ['project-list','project-new','project-load','project-save','project-delete','sheet-run','doc-title','doc-kind','doc-content'])el(id).disabled=busy||!token;el('project-delete').disabled=busy||!token||!project;}
function resetWorkspace(){project=null;el('doc-title').value='';el('doc-kind').value='note';el('doc-content').value='';el('project-list').replaceChildren();el('workspace-status').textContent='';el('sheet-output').replaceChildren();}
async function workspaceRequest(path,method='GET',data){
 const headers={Authorization:'Bearer '+token};const options={method,headers,credentials:'omit',redirect:'error',cache:'no-store'};
 if(data!==undefined){headers['Content-Type']='application/json';options.body=JSON.stringify(data);}
 const response=await fetch(root+path,options);const value=await response.json();
 if(!response.ok){if(response.status===401)session(null);throw Error('HTTP '+response.status+' : '+JSON.stringify(value.detail));}
 return value;
}
async function refreshProjects(){
 const list=await workspaceRequest('/projects');el('project-list').replaceChildren();
 for(const p of list.projects){const opt=document.createElement('option');opt.value=p.id;opt.textContent=p.title+' · v'+p.revision;el('project-list').append(opt);}
 if(project)el('project-list').value=project.id;
}
function displayProject(p){project=p;el('doc-title').value=p.title;el('doc-kind').value=p.kind;el('doc-content').value=p.content;el('sheet-output').replaceChildren();}
async function work(fn){if(busy||!token)return;lock(true);try{await fn();}catch(e){el('workspace-status').textContent=e.message;}finally{lock(false);}}
el('project-new').onclick=()=>work(async()=>{if(el('doc-content').value&&!window.confirm('Abandonner les modifications non enregistrées ?'))return;project=null;el('doc-title').value='';el('doc-content').value='';el('doc-kind').value='note';el('sheet-output').replaceChildren();el('workspace-status').textContent='Nouveau document.';await refreshProjects();});
el('project-load').onclick=()=>work(async()=>{if(!el('project-list').value){await refreshProjects();return;}if(el('doc-content').value&&!window.confirm('Remplacer le contenu de l’éditeur ?'))return;displayProject(await workspaceRequest('/projects/'+encodeURIComponent(el('project-list').value)));el('workspace-status').textContent='Document chargé.';});
el('project-save').onclick=()=>work(async()=>{const data={title:el('doc-title').value,kind:el('doc-kind').value,content:el('doc-content').value};const p=project?await workspaceRequest('/projects/'+encodeURIComponent(project.id),'PUT',{...data,expected_sha256:project.sha256}):await workspaceRequest('/projects','POST',data);displayProject(p);el('workspace-status').textContent='Enregistré · version '+p.revision;try{await refreshProjects();}catch(e){el('workspace-status').textContent='Enregistré · version '+p.revision+' ; actualisation de la liste indisponible.';}});
el('project-delete').onclick=()=>work(async()=>{if(!project||!window.confirm('Supprimer ce document ?'))return;await workspaceRequest('/projects/'+encodeURIComponent(project.id)+'/delete','POST',{expected_sha256:project.sha256});resetWorkspace();await refreshProjects();el('workspace-status').textContent='Document supprimé.';});
el('sheet-run').onclick=()=>work(async()=>{const grid=JSON.parse(el('doc-content').value);const r=await workspaceRequest('/spreadsheet','POST',{grid});const table=document.createElement('table');for(const row of r.values){const tr=document.createElement('tr');for(const v of row){const td=document.createElement('td');td.textContent=v;tr.append(td);}table.append(tr);}el('sheet-output').replaceChildren(table);el('workspace-status').textContent='Calcul exact terminé.';});
controls();

"""
HTML="""<!doctype html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>SUPER PROFESSEUR — Atelier</title><link rel="stylesheet" href="/atelier/style.css"><script src="/atelier/app.js" defer></script></head><body><header><strong>SUPER PROFESSEUR</strong><small>OMEGA · prototype local</small></header><main><aside><h2>Session privée</h2><label for="username">Identifiant</label><input id="username" autocomplete="username"><label for="password">Mot de passe</label><input id="password" type="password" autocomplete="current-password"><button id="login">Connexion</button><button id="register">Inscription</button><button id="logout" disabled>Déconnexion</button><p id="status" role="status" aria-live="polite">Connectez-vous pour utiliser les outils.</p><p>Le jeton reste en mémoire de cette page. Ne pas exposer le serveur sur Internet.</p></aside><section><h1>Atelier scientifique</h1><p>Choisir un outil, modifier les paramètres et vérifier les résultats. Les sorties scientifiques restent limitées aux modèles implémentés.</p><label for="tool">Outil</label><select id="tool"></select><label for="payload">Paramètres JSON</label><textarea id="payload" spellcheck="false"></textarea><button id="run" disabled>Exécuter</button><h2>Résultat vérifiable</h2><pre id="output" role="status" aria-live="polite"></pre><p>Les dessins SVG et maillages 3D sont retournés sous forme de données. L'éditeur graphique et le rendu 3D natif ne sont pas intégrés.</p></section><section class="workspace"><h1>Espace de travail</h1><p>Notes, code non exécuté, formules en texte et tableaux scientifiques.</p><div class="workspace-grid"><div><label for="project-list">Documents privés</label><select id="project-list" disabled></select><button id="project-new" disabled>Nouveau / Actualiser</button><button id="project-load" disabled>Charger</button><label for="doc-title">Titre</label><input id="doc-title" maxlength="100" disabled><label for="doc-kind">Éditeur</label><select id="doc-kind" disabled><option value="note">Note</option><option value="code">Code (texte)</option><option value="formula">Formule (texte)</option><option value="table">Tableur JSON</option></select><button id="project-save" disabled>Enregistrer</button><button id="project-delete" disabled>Supprimer</button></div><div><label for="doc-content">Contenu</label><textarea id="doc-content" maxlength="8000" spellcheck="false" disabled></textarea><button id="sheet-run" disabled>Calculer le tableau</button><p>Exemple : [["2","3","=A1+B1"]]. Références A1:H20 et fonctions SUM, MEAN, MIN, MAX.</p><div id="sheet-output" class="sheet-output"></div><p id="workspace-status" role="status" aria-live="polite"></p></div></div></section></main></body></html>"""

STYLE+=ultimate.STYLE
STYLE+='header .brand{display:flex;align-items:center;gap:12px;min-width:0}header .brand img{width:52px;height:52px;object-fit:contain;border-radius:9px;flex-shrink:0}'
HTML=HTML.replace('<header><strong>SUPER PROFESSEUR</strong>','<header><div class="brand"><img src="/atelier/brand/dark.webp" width="52" height="52" alt=""><strong>SUPER PROFESSEUR</strong></div>').replace('<title>SUPER PROFESSEUR — Atelier</title>','<title>SUPER PROFESSEUR — Atelier</title><link rel="icon" type="image/webp" href="/atelier/brand/light.webp">')
SCRIPT+=ultimate.SCRIPT
HTML=HTML.replace('<label for="payload">',ultimate.GUIDED+'<label for="payload">').replace('<p>Les dessins SVG et maillages 3D sont retournés sous forme de données. L\'éditeur graphique et le rendu 3D natif ne sont pas intégrés.</p>',ultimate.MESH).replace('<button id="sheet-run"',ultimate.EDITOR+'<button id="sheet-run"')

STYLE+=studio.STYLE
SCRIPT+=studio.SCRIPT
HTML=studio.decorate(HTML)
STYLE+=professional.STYLE
SCRIPT+=professional.SCRIPT
HTML=learning.decorate(professional.decorate(HTML))
STYLE+=learning.STYLE
SCRIPT+=learning.SCRIPT
STYLE+=lab.STYLE
SCRIPT+=lab.SCRIPT
HTML=project_ui.decorate(lab.decorate(HTML))
STYLE+=project_ui.STYLE
SCRIPT+=project_ui.SCRIPT
HTML=system_ui.decorate(HTML)
STYLE+=system_ui.STYLE
SCRIPT+=system_ui.SCRIPT
HTML=update_ui.decorate(HTML)
SCRIPT+=update_ui.SCRIPT
STYLE+='\n@media(prefers-reduced-motion:reduce){*{scroll-behavior:auto!important;animation:none!important;transition:none!important}} .studio-nav button:focus-visible{outline:2px solid var(--gold);outline-offset:2px} .lab-fields input{min-width:0} .professional-tiles button{overflow-wrap:anywhere}'

def page():
    return HTMLResponse(HTML,headers={"Content-Security-Policy":"default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'","Referrer-Policy":"no-referrer","Cache-Control":"no-store"})
