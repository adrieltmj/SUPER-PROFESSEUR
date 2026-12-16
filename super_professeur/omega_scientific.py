"""Local scientific workspace with authenticated, explicit, single-use approval."""
import base64
import hashlib
import secrets
import time
from threading import Lock
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, ConfigDict, Field
from .sapiens_neural_bridge import prepare
from .titan_adaptive import ScienceSession, estimate

MAX_USERS = 100
TTL = 300


class Proposal(BaseModel):
    model_config = ConfigDict(extra='forbid')
    raw: str = Field(min_length=1, max_length=16384)


class Confirmation(BaseModel):
    model_config = ConfigDict(extra='forbid')
    approval: str = Field(min_length=32, max_length=64, pattern=r'^[A-Za-z0-9_-]+$')


def session_factory():
    from .sapiens_resources import detect
    r = detect()
    return ScienceSession(r.logical_cpus, r.available_ram)


SCRIPT = '''
const el = id => document.getElementById(id);
let token = null, approval = null;
const presets = {
  identity: {tool:'polynomial_identity',arguments:{left:[{powers:[2],coefficient:'1'}],right:[{powers:[2],coefficient:'1'}],variables:1,language:'fr'}},
  sequence: {tool:'sequence_discovery',arguments:{training:['0','1','4','9'],reserved:['16','25'],max_degree:8}},
  physics: {tool:'oscillator_cycle',arguments:{fitting:[1,2,3],reserved:[4,5],duration:6,steps:120,tolerance:'1/10000'}}
};
function reset(){approval=null;el('confirm').disabled=true;}
function show(data){el('result').textContent=JSON.stringify(data,null,2);}
async function request(path,body,authenticated=true){
  const headers={'Content-Type':'application/json'};
  if(authenticated){if(!token)throw Error('Connectez-vous.');headers.Authorization='Bearer '+token;}
  const response=await fetch(path,{method:'POST',headers,body:JSON.stringify(body),cache:'no-store'});
  if(!response.ok){if(response.status===401&&authenticated){token=null;reset();}throw Error('Requête refusée : '+response.status);}
  return response.json();
}
el('login').addEventListener('click',async()=>{
  reset();token=null;el('login').disabled=true;
  try{const data=await request('/auth/login',{username:el('username').value,password:el('password').value},false);token=data.access_token;show({message:'Session connectée'});}
  catch(e){show({error:e.message});}finally{el('password').value='';el('login').disabled=false;}
});
el('preset').addEventListener('change',()=>{reset();el('proposal').value=JSON.stringify(presets[el('preset').value],null,2);});
el('proposal').addEventListener('input',reset);
el('prepare').addEventListener('click',async()=>{
  reset();el('prepare').disabled=true;const raw=el('proposal').value;
  try{const data=await request('/v1/identitas/prepare',{raw});if(raw===el('proposal').value){approval=data.approval;el('confirm').disabled=false;show(data);}}
  catch(e){show({error:e.message});}finally{el('prepare').disabled=false;}
});
el('confirm').addEventListener('click',async()=>{
  const selected=approval;reset();if(!selected)return;
  try{show(await request('/v1/identitas/execute',{approval:selected}));}catch(e){show({error:e.message});}
});
el('proposal').value=JSON.stringify(presets.identity,null,2);
'''
PAGE = '''<!doctype html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>SUPER PROFESSEUR — Laboratoire</title><style>
*{box-sizing:border-box}body{margin:0;background:#f5f5f2;color:#222;font:16px system-ui,sans-serif}header{padding:20px 5%;background:#182c32;color:white}header p{margin:5px 0;color:#d4e1df}main{max-width:1280px;margin:auto;padding:24px;display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:20px}section{background:white;border:1px solid #d5dbd8;border-radius:12px;padding:20px;min-width:0}h1,h2{margin-top:0}label{display:block;margin:12px 0 6px}input,select,textarea,button{font:inherit;padding:10px;border:1px solid #9baaa5;border-radius:6px}input,select,textarea{width:100%}textarea{min-height:300px;resize:vertical;font:14px monospace}button{background:#265b57;color:white;cursor:pointer;margin:10px 6px 0 0}button:disabled{background:#697575;cursor:default}pre{white-space:pre-wrap;overflow-wrap:anywhere;font-size:13px;max-height:65vh;overflow:auto}.login{grid-column:1/-1;display:grid;grid-template-columns:1fr 1fr auto;gap:12px;align-items:end}.login h2{grid-column:1/-1;margin:0}.note{color:#53635e;font-size:14px}@media(max-width:720px){main{grid-template-columns:1fr;padding:12px}.login{grid-template-columns:1fr}}
</style></head><body><header><h1>SUPER PROFESSEUR</h1><p>OMEGA · Laboratoire scientifique</p></header><main><section class="login"><h2>Connexion locale</h2><div><label for="username">Utilisateur</label><input id="username" autocomplete="username"></div><div><label for="password">Mot de passe</label><input id="password" type="password" autocomplete="current-password"></div><button id="login">Connexion</button></section><section><h2>Protocole</h2><label for="preset">Expérience</label><select id="preset"><option value="identity">Identité polynomiale</option><option value="sequence">Découverte de suite</option><option value="physics">Oscillateur harmonique</option></select><label for="proposal">Paramètres JSON</label><textarea id="proposal" spellcheck="false"></textarea><button id="prepare">Vérifier la proposition</button><button id="confirm" disabled>Confirmer le calcul local</button><p class="note">Aucune inférence, formation ou exécution distante. Une simulation ne constitue pas une preuve physique.</p></section><section><h2>Résultats et preuves</h2><pre id="result" role="status" aria-live="polite">En attente d'une proposition.</pre></section></main><script>''' + SCRIPT + '''</script></body></html>'''
CSP = "default-src 'none'; script-src 'sha256-"+base64.b64encode(hashlib.sha256(SCRIPT.encode()).digest()).decode()+"'; style-src 'unsafe-inline'; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'"


def build_omega_router(current_user, limit, factory=session_factory):
    router = APIRouter(tags=['identitas-workspace'])
    sessions, pending = {}, {}
    lock, execution_lock = Lock(), Lock()

    @router.get('/identitas', response_class=HTMLResponse)
    def workspace():
        return HTMLResponse(PAGE, headers={'Content-Security-Policy':CSP,'Cache-Control':'no-store'})

    @router.post('/v1/identitas/prepare')
    def prepare_proposal(data: Proposal, request: Request, user=Depends(current_user)):
        limit(request, 'identitas-prepare')
        try:
            p = prepare(data.raw)
        except (ValueError, TypeError, RecursionError):
            raise HTTPException(422, 'Invalid scientific proposal')
        uid = user['id']
        with lock:
            if uid not in sessions:
                if len(sessions)>=MAX_USERS:
                    raise HTTPException(503, 'Workspace capacity reached')
                sessions[uid] = factory()
            session = sessions[uid]
            budget = session.snapshot()
            cost = estimate(p['proposal'])
            if budget['remaining_calls']<1 or cost>budget['remaining_units']:
                raise HTTPException(429, 'Scientific budget exhausted')
            ticket = secrets.token_urlsafe(32)
            pending[uid] = (ticket, time.monotonic()+TTL, data.raw, p['proposal_sha256'],
                            hashlib.sha256(request.headers.get('authorization', '').encode()).hexdigest())
        return dict(approval=ticket, expires_in=TTL, proposal=p['proposal'], proposal_sha256=p['proposal_sha256'], work_units=cost, budget=budget, execution_authorized=False)

    @router.post('/v1/identitas/execute')
    def execute_proposal(data: Confirmation, request: Request, user=Depends(current_user)):
        limit(request, 'identitas-execute')
        uid = user['id']
        with lock:
            p = pending.get(uid)
            binding = hashlib.sha256(request.headers.get('authorization', '').encode()).hexdigest()
            if p is None or not secrets.compare_digest(data.approval, p[0]) or time.monotonic()>=p[1] or not secrets.compare_digest(binding, p[4]):
                raise HTTPException(403, 'Invalid or expired confirmation')
            if not execution_lock.acquire(blocking=False):
                raise HTTPException(429, 'Scientific workspace busy')
            del pending[uid]
            session = sessions[uid]
        try:
            result = session.run(p[2], p[3])
            return dict(receipt=result, budget=session.snapshot())
        except PermissionError:
            raise HTTPException(429, 'Scientific budget or replay limit')
        except (ValueError, ArithmeticError):
            raise HTTPException(422, 'Scientific calculation unresolved')
        finally:
            execution_lock.release()

    return router
