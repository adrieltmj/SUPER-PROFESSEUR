"""Local browser workbench: fixed routes, memory-only token, no third-party resources."""
from fastapi.responses import HTMLResponse

STYLE="""*{box-sizing:border-box}body{margin:0;font:16px system-ui,sans-serif;background:#101721;color:#e6edf5}header{padding:18px 24px;border-bottom:1px solid #344255;display:flex;justify-content:space-between;align-items:center;gap:12px}header strong{letter-spacing:.08em}main{max-width:1200px;margin:auto;padding:20px;display:grid;grid-template-columns:260px minmax(0,1fr);gap:20px}section,aside{background:#172333;border:1px solid #344255;border-radius:12px;padding:18px}h1{font-size:24px;margin-top:0}h2{font-size:16px}label{display:block;margin:12px 0 5px}input,textarea,select,button{font:inherit;color:inherit;border:1px solid #536681;border-radius:6px;padding:10px;background:#101721;max-width:100%}input,textarea,select{width:100%}textarea{min-height:180px;resize:vertical;font-family:monospace}button{cursor:pointer;background:#254c65;margin:6px 4px 6px 0}button:disabled{opacity:.45;cursor:default}pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#101721;padding:12px;border-radius:6px;max-height:520px;overflow:auto}small,p{color:#b7c7d8;line-height:1.5}button:focus-visible,input:focus-visible,textarea:focus-visible,select:focus-visible{outline:2px solid #7dd3fc;outline-offset:2px}@media(max-width:720px){main{grid-template-columns:1fr;padding:12px}header{padding:12px}header strong{font-size:14px}}"""
SCRIPT="""'use strict';
const el=id=>document.getElementById(id);
let token=null,busy=false;
function controls(){el('run').disabled=busy||!token;el('logout').disabled=busy||!token;el('login').disabled=busy||!!token;el('register').disabled=busy||!!token;el('tool').disabled=busy;el('payload').disabled=busy;}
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
 ['TITAN · calcul hors ligne','/v3/titan/offline/calculate',{tasks:[{tool:'linear-system',inputs:{matrix:[['2']],vector:['4']}}],mode:'eco'}]
];
for(let i=0;i<tools.length;i++){const opt=document.createElement('option');opt.value=String(i);opt.textContent=tools[i][0];el('tool').append(opt);}
function example(){el('payload').value=JSON.stringify(tools[Number(el('tool').value)][2],null,2);}
el('tool').addEventListener('change',example);example();
function status(s){el('status').textContent=s;}
function session(t){token=t;el('output').textContent='';controls();}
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
 try{if(register)await request('/auth/register',data);const body=await request('/auth/login',data);session(body.access_token);status('Session locale ouverte.');}
 catch(e){session(null);status(e.message);}
 finally{lock(false);}
}
el('login').onclick=()=>login(false);el('register').onclick=()=>login(true);
el('logout').onclick=async()=>{if(busy||!token)return;lock(true);try{await request('/auth/logout',{},true);status('Session fermée.');}catch(e){status('Session locale fermée ; révocation serveur non confirmée : '+e.message);}finally{session(null);example();lock(false);}};
el('run').onclick=async()=>{if(busy||!token)return;lock(true);el('output').textContent='Calcul en cours…';try{const data=JSON.parse(el('payload').value);const body=await request(tools[Number(el('tool').value)][1],data,true);if(token)el('output').textContent=JSON.stringify(body,null,2);}catch(e){el('output').textContent=e.message;}finally{lock(false);}};
"""
HTML="""<!doctype html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>SUPER PROFESSEUR — Atelier</title><link rel="stylesheet" href="/atelier/style.css"><script src="/atelier/app.js" defer></script></head><body><header><strong>SUPER PROFESSEUR</strong><small>OMEGA · prototype local</small></header><main><aside><h2>Session privée</h2><label for="username">Identifiant</label><input id="username" autocomplete="username"><label for="password">Mot de passe</label><input id="password" type="password" autocomplete="current-password"><button id="login">Connexion</button><button id="register">Inscription</button><button id="logout" disabled>Déconnexion</button><p id="status" role="status" aria-live="polite">Connectez-vous pour utiliser les outils.</p><p>Le jeton reste en mémoire de cette page. Ne pas exposer le serveur sur Internet.</p></aside><section><h1>Atelier scientifique</h1><p>Choisir un outil, modifier les paramètres et vérifier les résultats. Les sorties scientifiques restent limitées aux modèles implémentés.</p><label for="tool">Outil</label><select id="tool"></select><label for="payload">Paramètres JSON</label><textarea id="payload" spellcheck="false"></textarea><button id="run" disabled>Exécuter</button><h2>Résultat vérifiable</h2><pre id="output" role="status" aria-live="polite"></pre><p>Les dessins SVG et maillages 3D sont retournés sous forme de données. L'éditeur graphique et le rendu 3D natif ne sont pas intégrés.</p></section></main></body></html>"""

def page():
    return HTMLResponse(HTML,headers={"Content-Security-Policy":"default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'","Referrer-Policy":"no-referrer","Cache-Control":"no-store"})
