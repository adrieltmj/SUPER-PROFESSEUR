"""Structured forms for the local V7 studio; no model or external services."""
import re

MATH = '''<section id="math" data-tool hidden><h2>Contrôle mathématique</h2><p>Décris le problème, puis associe chaque quantité à son numéro dans l’énoncé (N1, N2…). Les données sont déclarées par toi, pas certifiées.</p><label for="mathquestion">Énoncé</label><textarea id="mathquestion" maxlength="2000"></textarea><label for="expression">Expression à contrôler</label><input id="expression" maxlength="1024" placeholder="N1*N2"><label><input type="checkbox" id="percent"> Autoriser la constante 100 pour un pourcentage</label><h3>Quantités utiles</h3><div id="mathrows"></div><button id="addmath">Ajouter une quantité</button> <button id="check">Contrôler</button></section>'''
SCIENCE = '''<section id="science" data-tool hidden><h2>Laboratoire scientifique</h2><label for="hypothesis">Hypothèse</label><textarea id="hypothesis" maxlength="512"></textarea><label for="method">Méthode</label><textarea id="method" maxlength="512"></textarea><label for="groups">Groupes requis (2–32)</label><input id="groups" type="number" min="2" max="32" value="2"><h3>Conditions et prédictions</h3><div id="conditions"></div><button id="addcondition">Ajouter une condition</button> <button id="create">Engager le protocole</button><p id="protocolstate" aria-live="polite"></p><h3>Observations</h3><div id="observationrows"></div><button id="addobservation">Ajouter une mesure</button><label for="evidencehash">Empreinte SHA-256 des observations</label><input id="evidencehash" maxlength="64"><p><button id="hashobservations">Calculer une empreinte locale</button> <button id="audit">Auditer</button></p><small>Une empreinte locale vérifie le contenu, pas l’authenticité des mesures ni leur indépendance.</small></section>'''
FORM_STYLE = "fieldset{border:1px solid #526479;border-radius:8px;margin:8px 0;padding:12px;min-width:0}fieldset legend{color:#e6c27a}input[type=checkbox]{width:auto}h3{font-size:17px}#protocolstate{overflow-wrap:anywhere}"
FORM_SCRIPT = r'''let committed=null;
const unitOptions=['count','min','s','min/count','s/count','g','kg','ml','ml/min','credit','credit/count','percent','ratio'];
const specs={mathrows:[['ref','Référence'],['value','Valeur exacte'],['unit','Unité',unitOptions],['domain','Domaine',['any','positive','nonnegative']],['source','Source (identifiant)']],conditions:[['id','Identifiant'],['unit','Unité'],['lower','Borne basse'],['upper','Borne haute']],observationrows:[['id','Identifiant'],['group','Groupe'],['condition','Condition'],['unit','Unité'],['value','Mesure'],['uncertainty','Incertitude'],['source_sha256','SHA-256 de la source']]};
const caps={mathrows:32,conditions:8,observationrows:256};
function addRow(kind){const root=$(kind);if(root.children.length>=caps[kind])throw Error('Limite de lignes atteinte.');const row=document.createElement('fieldset');const legend=document.createElement('legend');legend.textContent='Donnée';row.append(legend);const fields=document.createElement('div');fields.className='fields';for(const [key,title,options] of specs[kind]){const label=document.createElement('label');label.textContent=title;const input=document.createElement(options?'select':'input');input.dataset.field=key;if(options){for(const v of options){const o=document.createElement('option');o.value=v;o.textContent=v;input.append(o)}}else{input.maxLength=key==='unit'?512:key==='source_sha256'?64:100;}label.append(input);fields.append(label)}row.append(fields);const remove=document.createElement('button');remove.type='button';remove.textContent='Retirer';remove.onclick=()=>{row.remove();invalidate(kind)};row.append(remove);row.oninput=()=>invalidate(kind);root.append(row);invalidate(kind);return row}
function invalidate(kind){if(kind==='conditions'){committed=null;$('protocolstate').textContent='Protocole à engager.'}if(kind!=='mathrows')$('evidencehash').value=''}
function values(kind){return [...$(kind).children].map(row=>Object.fromEntries([...row.querySelectorAll('[data-field]')].map(e=>[e.dataset.field,e.value.trim()])))}
function calculationPayload(question,raw,rows,allow_percent){const requirements=Object.create(null),quantity_fields=Object.create(null),evidence=[];if(!rows.length)throw Error('Ajoute au moins une quantité.');for(const r of rows){if(!/^N(?:[1-9]|[12][0-9]|3[0-2])$/.test(r.ref)||Object.hasOwn(quantity_fields,r.ref))throw Error('Référence N1 à N32 unique requise.');const field='q'+r.ref.slice(1);requirements[field]={unit:r.unit,domain:r.domain};quantity_fields[r.ref]=field;if(r.value){if(!r.source)throw Error('Indique une source pour chaque valeur.');evidence.push({field,value:r.value,unit:r.unit,source:r.source})}}return {question,raw,requirements,evidence,quantity_fields,allow_percent}}
function observationPayload(rows,p){if(!p)throw Error('Engage d’abord le protocole.');return rows.map(r=>({...r,protocol_sha256:p.protocol_sha256}))}
function canonical(v){if(Array.isArray(v))return '['+v.map(canonical).join(',')+']';if(v!==null&&typeof v==='object')return '{'+Object.keys(v).sort().map(k=>JSON.stringify(k)+':'+canonical(v[k])).join(',')+'}';return JSON.stringify(v)}
async function localHash(v){if(!globalThis.crypto?.subtle)throw Error('Empreinte locale indisponible : fournis une empreinte externe.');const bytes=await crypto.subtle.digest('SHA-256',new TextEncoder().encode(canonical(v)));return Array.from(new Uint8Array(bytes),x=>x.toString(16).padStart(2,'0')).join('')}
function resetForms(){committed=null;for(const id of ['mathquestion','expression','hypothesis','method','evidencehash'])$(id).value='';$('percent').checked=false;$('groups').value='2';for(const kind of Object.keys(specs))$(kind).replaceChildren();addRow('mathrows');addRow('conditions');addRow('conditions');$('protocolstate').textContent='Protocole à engager.';}
for(const [id,kind] of [['addmath','mathrows'],['addcondition','conditions'],['addobservation','observationrows']])$(id).onclick=()=>run(()=>addRow(kind));
for(const id of ['hypothesis','method','groups'])$(id).oninput=()=>invalidate('conditions');
$('check').onclick=()=>run(async()=>show(await request(base+'/calculation/check',calculationPayload($('mathquestion').value,$('expression').value,values('mathrows'),$('percent').checked))));
$('create').onclick=()=>run(async()=>{committed=null;$('protocolstate').textContent='Protocole à engager.';$('evidencehash').value='';const p=await request(base+'/prometheus/protocol',{hypothesis:$('hypothesis').value,method:$('method').value,conditions:values('conditions'),minimum_groups:Number($('groups').value)});committed=p;$('protocolstate').textContent='Engagé : '+p.protocol_sha256;show(p)});
$('hashobservations').onclick=()=>run(async()=>{$('evidencehash').value=await localHash(observationPayload(values('observationrows'),committed));message('Empreinte locale calculée ; provenance non vérifiée.')});
$('audit').onclick=()=>run(async()=>{const observations=observationPayload(values('observationrows'),committed);show(await request(base+'/prometheus/audit',{protocol:committed,observations,protocol_sha256:committed.protocol_sha256,evidence_sha256:$('evidencehash').value}))});
resetForms();'''


def enhance(html, style, script):
    """Replace only the two original tool panels and their handlers."""
    for ident, panel in (('math', MATH), ('science', SCIENCE)):
        html, count = re.subn(r'<section id="'+ident+r'" data-tool hidden>.*?</section>', lambda _: panel, html, count=1, flags=re.S)
        if count != 1:
            raise RuntimeError('studio panel missing')
    script, count = re.subn(r"\$\('check'\)\.onclick=.*?(?=\$\('status'\)\.onclick)", '', script, count=1, flags=re.S)
    if count != 1:
        raise RuntimeError('studio handlers missing')
    script = script.replace("['password','answer','calculation','protocol','observations','commitment','evidencehash']", "['password','answer']").replace("show('Déconnecté.');}", "resetForms();show('Déconnecté.');}")
    if not script.endswith('session();'):
        raise RuntimeError('studio startup missing')
    script = script[:-len('session();')] + FORM_SCRIPT + '\nsession();'
    return html, style + FORM_STYLE, script
