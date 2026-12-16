"""Local responsive V7 studio; no model calls or persistent browser credentials."""
import base64
import hashlib
from fastapi import APIRouter
from fastapi.responses import HTMLResponse
from .sapiens_v7_studio_forms import enhance
from .sapiens_v7_workspace import enhance_workspace
from .sapiens_v7_design import enhance_design
from .sapiens_v7_industrial import enhance_industrial
from .sapiens_v7_daedalus import enhance_daedalus
from .sapiens_v7_dynamics import enhance_dynamics
from .sapiens_v7_mnemosyne import enhance_archive
from .sapiens_v7_crossplatform import enhance_crossplatform
from .sapiens_v7_adaptive import enhance_adaptive

STYLE = """*{box-sizing:border-box}body{margin:0;background:#101722;color:#edf1f5;font:16px system-ui,sans-serif}header{display:flex;justify-content:space-between;align-items:center;padding:18px 24px;border-bottom:1px solid #344254}h1{font-size:20px;margin:0;color:#e6c27a}h2{font-size:21px;margin:0 0 12px}p{line-height:1.5}main{display:grid;grid-template-columns:220px minmax(0,1fr);min-height:80vh}nav{padding:20px;border-right:1px solid #344254}nav button{display:block;width:100%;text-align:left;margin-bottom:8px}article{max-width:1000px;width:100%;padding:24px}section{background:#192431;border:1px solid #344254;border-radius:12px;padding:20px;margin-bottom:16px}button,input,select,textarea{font:inherit;border:1px solid #526479;border-radius:7px;background:#111b28;color:inherit;padding:10px}button{cursor:pointer;min-height:44px}button:hover,button[aria-current=true]{border-color:#e6c27a;color:#e6c27a}button:disabled{opacity:.45;cursor:default}label{display:block;margin:10px 0 4px}textarea,input,select{width:100%;max-width:100%}textarea{min-height:145px;resize:vertical;font:14px monospace}pre{white-space:pre-wrap;overflow-wrap:anywhere;color:#e2e9f1;margin:0}small{color:#c2cbd5}#message{min-height:24px;color:#e6c27a;overflow-wrap:anywhere}.actions{display:flex;gap:8px;flex-wrap:wrap}.fields{display:grid;grid-template-columns:1fr 1fr;gap:12px}[hidden]{display:none!important}:focus-visible{outline:2px solid #e6c27a;outline-offset:2px}@media(max-width:650px){header{padding:14px}main{display:block}nav{display:flex;flex-wrap:wrap;gap:6px;border-right:0;border-bottom:1px solid #344254;padding:12px}nav button{width:auto;margin:0}article{padding:12px}section{padding:14px}.fields{grid-template-columns:1fr}}"""
SCRIPT = """'use strict';
const $=id=>document.getElementById(id), base='/v1/sapiens/v7';
let token='', events=[], busy=false;
const show=(v)=>{$('result').textContent=typeof v==='string'?v:JSON.stringify(v,null,2)};
const message=v=>{$('message').textContent=v};
function session(){ $('workspace').hidden=!token; $('login').hidden=!!token; $('logout').hidden=!token; $('session').textContent=token?'Session locale active':'Déconnecté'; }
function clearSession(){token='';events=[];session();for(const id of ['password','answer','calculation','protocol','observations','commitment','evidencehash'])$(id).value='';$('question').textContent='';$('feedback').textContent='';show('Déconnecté.');}
async function request(path,body,auth=true){const headers={'Content-Type':'application/json'};if(auth&&token)headers.Authorization='Bearer '+token;const r=await fetch(path,{method:body===undefined?'GET':'POST',headers,body:body===undefined?undefined:JSON.stringify(body),cache:'no-store',credentials:'omit'});if(!r.ok){if(r.status===401&&auth){clearSession();show('Session expirée.');}throw Error('Requête refusée ('+r.status+').');}return r.json()}
async function run(fn){if(busy)return;busy=true;document.querySelectorAll('button,input,select,textarea').forEach(b=>b.disabled=true);message('');try{await fn()}catch(e){message(e instanceof SyntaxError?'JSON invalide.':e.message||'Erreur locale.')}finally{busy=false;document.querySelectorAll('button,input,select,textarea').forEach(b=>b.disabled=false)}}
function credentials(){return {username:$('username').value,password:$('password').value}}
$('signin').onclick=()=>run(async()=>{try{const r=await request('/auth/login',credentials(),false);if(typeof r.access_token!=='string'||!r.access_token)throw Error('Session invalide.');token=r.access_token;events=[];session();show('Choisis un outil.')}finally{$('password').value=''}});
$('register').onclick=()=>run(async()=>{try{await request('/auth/register',credentials(),false);message('Compte créé. Connecte-toi.')}finally{$('password').value=''}});
$('logout').onclick=()=>run(async()=>{try{await request('/auth/logout',{})}finally{clearSession()}});
for(const b of document.querySelectorAll('[data-panel]'))b.onclick=()=>{for(const x of document.querySelectorAll('[data-panel]'))x.setAttribute('aria-current',String(x===b));for(const x of document.querySelectorAll('[data-tool]'))x.hidden=x.id!==b.dataset.panel;show('Aucun résultat pour cet outil.');};
async function lesson(next){const r=await request(base+'/athena/guided',{family:$('family').value,seed:Number($('seed').value),events:next});events=next;$('question').textContent=r.question||'Parcours terminé.';$('feedback').textContent=r.feedback||'';show(r)}
$('start').onclick=()=>run(()=>lesson([]));
for(const id of ['family','seed'])$(id).onchange=()=>{events=[];$('question').textContent='Démarre un nouveau parcours.';$('feedback').textContent='';show('Parcours réinitialisé.')};
for(const id of ['attempt','hint','reveal'])$(id).onclick=()=>run(async()=>{if(!$('question').textContent||$('question').textContent==='Démarre un nouveau parcours.')throw Error('Démarre un parcours.');const e={action:id};if(id==='attempt')e.answer=$('answer').value;await lesson([...events,e]);$('answer').value=''});
$('check').onclick=()=>run(async()=>show(await request(base+'/calculation/check',JSON.parse($('calculation').value))));
$('create').onclick=()=>run(async()=>{const r=await request(base+'/prometheus/protocol',JSON.parse($('protocol').value));$('commitment').value=JSON.stringify(r,null,2);show(r)});
$('audit').onclick=()=>run(async()=>{const p=JSON.parse($('commitment').value);show(await request(base+'/prometheus/audit',{protocol:p,observations:JSON.parse($('observations').value),protocol_sha256:p.protocol_sha256,evidence_sha256:$('evidencehash').value}))});
$('status').onclick=()=>run(async()=>show(await request(base+'/status')));
session();"""
HTML = """<!doctype html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>SUPER PROFESSEUR · Studio V7</title><style>"""+STYLE+"""</style></head><body><header><h1>SUPER PROFESSEUR · Studio V7</h1><div><small id="session"></small> <button id="logout" hidden>Déconnexion</button></div></header><main><nav aria-label="Outils"><button data-panel="athena" aria-current="true">ATHENA · Apprendre</button><button data-panel="math">SAPIENS · Calculer</button><button data-panel="science">PROMETHEUS · Étudier</button></nav><article><p>Apprendre, découvrir, transmettre. <small>Outils locaux expérimentaux · aucun entraînement.</small></p><p id="message" role="status"></p><section id="login"><h2>Connexion locale</h2><label for="username">Identifiant</label><input id="username" autocomplete="username" maxlength="32"><label for="password">Mot de passe</label><input id="password" type="password" autocomplete="current-password" maxlength="128"><p class="actions"><button id="signin">Se connecter</button><button id="register">Créer un compte</button></p></section><div id="workspace" hidden><section id="athena" data-tool><h2>Parcours pédagogique</h2><div class="fields"><div><label for="family">Famille</label><select id="family"><option value="flow">Débit</option><option value="inventory">Stocks</option><option value="net_revenue">Revenu net</option><option value="percentage">Pourcentages</option><option value="capacity">Capacité</option><option value="weighted_mean">Moyenne pondérée</option><option value="uncertainty">Incertitude</option></select></div><div><label for="seed">Variante (0–999)</label><input id="seed" type="number" min="0" max="999" value="0"></div></div><p><button id="start">Démarrer</button></p><p id="question"></p><label for="answer">Réponse exacte ou UNKNOWN</label><input id="answer" maxlength="64"><p class="actions"><button id="attempt">Vérifier</button><button id="hint">Indice</button><button id="reveal">Solution</button></p><p id="feedback" aria-live="polite"></p></section><section id="math" data-tool hidden><h2>Contrôle mathématique</h2><p>Soumets les données et la proposition au format JSON de l’API. Les données déclarées ne sont pas des preuves indépendantes.</p><label for="calculation">Question, proposition, exigences, données et correspondances (JSON)</label><textarea id="calculation" placeholder='{"question":"…","raw":"N1*N2","requirements":{},"evidence":[],"quantity_fields":{}}'></textarea><button id="check">Contrôler</button></section><section id="science" data-tool hidden><h2>Audit scientifique</h2><label for="protocol">Protocole (JSON)</label><textarea id="protocol" placeholder='{"hypothesis":"…","method":"…","conditions":[]}'></textarea><button id="create">Créer le protocole</button><label for="commitment">Protocole engagé (JSON)</label><textarea id="commitment"></textarea><label for="observations">Observations (JSON)</label><textarea id="observations"></textarea><label for="evidencehash">Empreinte SHA-256 des observations</label><input id="evidencehash" maxlength="64"><button id="audit">Auditer</button></section><section><h2>Résultat et limites</h2><button id="status">État du moteur</button><p><small>Les résultats assistés ne certifient ni une découverte ni la maîtrise d’une compétence.</small></p><pre id="result" aria-live="polite"></pre></section></div></article></main><script>"""+SCRIPT+"""</script></body></html>"""


_original_style, _original_script = STYLE, SCRIPT
HTML, STYLE, SCRIPT = enhance(HTML, STYLE, SCRIPT)
HTML, STYLE, SCRIPT = enhance_workspace(HTML, STYLE, SCRIPT)
HTML, STYLE, SCRIPT = enhance_design(HTML, STYLE, SCRIPT)
HTML, STYLE, SCRIPT = enhance_industrial(HTML, STYLE, SCRIPT)
HTML, STYLE, SCRIPT = enhance_daedalus(HTML, STYLE, SCRIPT)
HTML, STYLE, SCRIPT = enhance_dynamics(HTML, STYLE, SCRIPT)
HTML, STYLE, SCRIPT = enhance_archive(HTML, STYLE, SCRIPT)
HTML, STYLE, SCRIPT = enhance_crossplatform(HTML, STYLE, SCRIPT)
HTML, STYLE, SCRIPT = enhance_adaptive(HTML, STYLE, SCRIPT)
HTML = HTML.replace(_original_style, STYLE, 1).replace(_original_script, SCRIPT, 1)

def _hash(text):
    return base64.b64encode(hashlib.sha256(text.encode()).digest()).decode()


def build_studio_router():
    router = APIRouter(include_in_schema=False)

    @router.get('/studio', response_class=HTMLResponse)
    def studio():
        csp = f"default-src 'none'; script-src 'sha256-{_hash(SCRIPT)}'; style-src 'sha256-{_hash(STYLE)}'; connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
        return HTMLResponse(HTML, headers={'Content-Security-Policy':csp,'Cache-Control':'no-store','X-Content-Type-Options':'nosniff','X-Frame-Options':'DENY','Referrer-Policy':'no-referrer'})

    return router
