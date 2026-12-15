"""Read-only resource diagnostics and private practice history; no automatic training."""
STYLE=r"""
.system-metrics{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:12px}
.system-metrics .learning-item{margin:0}
#system-details{max-height:360px}
.history-entry{padding:12px 0;border-bottom:1px solid var(--line)}
.history-entry small{display:block}
@media(min-width:901px){.studio-nav button{min-height:40px;padding:8px 12px}main>aside{top:104px}}
"""
HISTORY="""<section id="professional-history"><p class="eyebrow">ATHENA · MÉMOIRE PÉDAGOGIQUE</p><h1>Mes apprentissages</h1><p>Profil récent et trente dernières tentatives notées de ton compte. Les indices et réussites sont distingués. Ce n'est pas une certification de maîtrise.</p><button id="history-refresh" disabled>Actualiser mon suivi</button><button id="history-clear" disabled>Effacer l'historique ATHENA</button><div id="history-profile" class="system-metrics"></div><div id="history-list"></div><p id="history-status" role="status"></p></section>"""
SYSTEM="""<section id="professional-system"><p class="eyebrow">TITAN · SAPIENS</p><h1>Ressources et intelligence</h1><p>Diagnostic du moteur local. Une recommandation ne constitue ni un quota matériel ni une preuve de compatibilité du modèle.</p><label for="system-mode">Profil de calcul à évaluer</label><select id="system-mode"><option value="eco">Économie</option><option value="balanced" selected>Équilibré</option><option value="performance">Performance</option></select><button id="system-refresh" disabled>Analyser les ressources</button><div id="system-metrics" class="system-metrics"></div><details><summary>Diagnostic détaillé</summary><pre id="system-details"></pre></details><h2>Estimation de mémoire neuronale</h2><p>Hypothèse de décodeur, pas un modèle installé. Estimation d'inférence uniquement.</p><div class="lab-fields"><label>Paramètres (millions)<input id="budget-params" type="number" min="1" max="200000" value="1000"></label><label>Bits par poids<select id="budget-bits"><option>4</option><option selected>8</option><option>16</option></select></label><label>Couches<input id="budget-layers" type="number" value="24"></label><label>Têtes KV<input id="budget-heads" type="number" value="4"></label><label>Dimension de tête<input id="budget-dim" type="number" value="128"></label><label>Contexte (tokens)<input id="budget-context" type="number" value="2048"></label></div><button id="budget-run" disabled>Estimer la mémoire</button><p id="budget-result" role="status"></p><p id="system-status" role="status"></p></section>"""
def decorate(html):
    html=html.replace('<button type="button" data-screen="documents">Projets et tableur</button>','<button type="button" data-screen="documents">Projets et tableur</button><button type="button" data-screen="history">Historique</button><button type="button" data-screen="system">Ressources et IA</button>')
    html=html.replace('<p id="professional-scope">','<div class="professional-tiles"><button type="button" data-screen="history"><strong>Mon parcours</strong><small>Historique pédagogique</small></button><button type="button" data-screen="system"><strong>Ressources et IA</strong><small>Diagnostic local et budget mémoire</small></button></div><p id="professional-scope">')
    return html.replace('<section id="studio-instruments">',HISTORY+SYSTEM+'<section id="studio-instruments">')
SCRIPT=r"""
let systemRam=null;
const mib=n=>Number.isFinite(n)?(n/1048576).toFixed(1)+' Mio':'Indisponible';
function resetSystem(){
 systemRam=null;for(const id of ['history-profile','history-list','system-metrics'])el(id).replaceChildren();
 for(const id of ['history-status','system-status','system-details','budget-result'])el(id).textContent='';
}
const systemSession=session;
session=function(t){systemSession(t);resetSystem();controls();};
const systemControls=controls;
controls=function(){systemControls();for(const id of ['history-refresh','history-clear','system-refresh','system-mode','budget-params','budget-bits','budget-layers','budget-heads','budget-dim','budget-context'])el(id).disabled=busy||!token;el('budget-run').disabled=busy||!token||systemRam===null;};
async function readHistory(){
 const p=await localRead('/v3/athena/profile'),h=await localRead('/v3/athena/history');
 el('history-profile').replaceChildren();el('history-list').replaceChildren();
 for(const s of p.skills)learningItem(el('history-profile'),s.title,s.unassisted_correct+' réussite(s) sans indice / '+s.attempts_recent+' tentative(s) récentes\n'+(s.review_due?'Révision conseillée':'Révision non échue'));
 for(const r of h.attempts){const item=document.createElement('div');item.className='history-entry';const title=document.createElement('strong');title.textContent=(p.skills.find(s=>s.skill===r.skill)?.title||r.skill)+' · '+(r.correct?'Correct':'À revoir');const sub=document.createElement('small');sub.textContent=new Date(r.answered*1000).toLocaleString('fr-FR')+' · Niveau '+r.level+(r.assisted?' · Assisté':' · Sans indice enregistré');item.append(title,sub);el('history-list').append(item);}
 el('history-status').textContent=h.attempts.length+' tentative(s) affichée(s).';
}
el('history-refresh').onclick=()=>learningWork('history-status',readHistory);
el('history-clear').onclick=()=>learningWork('history-status',async()=>{
 if(!window.confirm('Effacer les exercices et le profil ATHENA de ce compte ?'))return;
 const r=await fetch('/v3/athena/history',{method:'DELETE',headers:{Authorization:'Bearer '+token},credentials:'omit',redirect:'error',cache:'no-store'});
 if(!r.ok){if(r.status===401)session(null);throw Error('HTTP '+r.status);}
 activeExercise=null;learningReset();await readHistory();el('history-status').textContent='Historique ATHENA effacé.';
});
el('system-mode').onchange=()=>{systemRam=null;el('system-metrics').replaceChildren();el('system-details').textContent='';el('budget-result').textContent='';controls();};
el('system-refresh').onclick=()=>learningWork('system-status',async()=>{
 systemRam=null;el('system-metrics').replaceChildren();el('system-details').textContent='';el('budget-result').textContent='';
 const r=await localRead('/v3/titan/extreme/runtime?mode='+encodeURIComponent(el('system-mode').value)),s=await localRead('/v3/omega/system/status');
 const h=r.hardware,p=r.adaptive;
 if(Number.isSafeInteger(h.available_ram_bytes)&&h.available_ram_bytes>=0)systemRam=h.available_ram_bytes;
 for(const [title,body] of [['Système',String(h.platform)+' · '+String(h.architecture)],['RAM disponible',mib(systemRam)],['Travailleurs recommandés',String(p.cpu_workers)],['Modèle local',s.local_provider_configured?'Fournisseur configuré ; disponibilité non vérifiée':'Fournisseur non configuré'],['Accélérateurs','GPU / NPU non qualifiés'],['Version moteur',s.version]])learningItem(el('system-metrics'),title,body);
 el('system-details').textContent=JSON.stringify({runtime:r,model:s},null,2);
 el('system-status').textContent='Diagnostic ponctuel ; aucun modèle téléchargé ni calcul distant démarré.';
});
el('budget-run').onclick=()=>learningWork('system-status',async()=>{
 if(systemRam===null)return;
 const val=id=>Number(el(id).value);
 const r=await request('/v3/titan/extreme/model-budget',{parameters:val('budget-params')*1000000,weight_bits:val('budget-bits'),layers:val('budget-layers'),kv_heads:val('budget-heads'),head_dim:val('budget-dim'),context_tokens:val('budget-context'),batch_size:1,kv_bits:16,available_bytes:systemRam,overhead_mib:512},true);
 el('budget-result').textContent='Estimation : '+mib(r.estimated_total_bytes)+' ; budget prudent : '+mib(r.recommended_budget_bytes)+'. '+(r.within_estimated_budget?'Dans le budget estimé.':'Hors budget estimé.')+' Compatibilité réelle non vérifiée.';
});
for(const id of ['budget-params','budget-bits','budget-layers','budget-heads','budget-dim','budget-context'])el(id).addEventListener('input',()=>el('budget-result').textContent='');
resetSystem();controls();
"""
