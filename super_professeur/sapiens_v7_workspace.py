"""Local scientific chart and scratch editor. No execution or persistence."""
PANEL = '''<section id="editor" data-tool hidden><h2>Éditeur de code</h2><p>Brouillon local, sans exécution ni enregistrement automatique.</p><label for="scratch">Code ou notes techniques</label><textarea id="scratch" maxlength="50000" spellcheck="false" rows="16"></textarea><p id="scratchstats" aria-live="polite"></p><button id="clearscratch">Effacer le brouillon</button></section>'''
CHART = '''<div id="sciencechart" hidden><h3>Intervalles expérimentaux</h3><label for="chartcondition">Condition à afficher</label><select id="chartcondition"></select><p><small>Or : prédiction. Trait bleu, orange ou gris : intervalle mesuré compatible, contre-exemple potentiel ou indéterminé. Les valeurs exactes figurent sous chaque tracé.</small></p><div id="chartrows"></div></div>'''
STYLE = ' #scratch{min-height:280px;font:15px/1.5 monospace;tab-size:4} .intervalplot{width:100%;height:48px;display:block} .intervalrow{border-bottom:1px solid #344254;padding:10px 0;overflow-wrap:anywhere}'
SCRIPT = r'''let chartData=null;
function fraction(s){if(typeof s!=='string'||s.length>200||!/^[-+]?\d+(?:\/\d+|\.\d+)?$/.test(s))throw Error('Intervalle invalide.');if(s.includes('/')){const [n,d]=s.split('/').map(BigInt);if(d===0n)throw Error('Division par zéro.');return [n,d]}if(s.includes('.')){const [a,b]=s.split('.');return [BigInt(a+b),10n**BigInt(b.length)]}return [BigInt(s),1n]}
function cmp(a,b){const d=a[0]*b[1]-b[0]*a[1];return d<0n?-1:d>0n?1:0}
function sub(a,b){return [a[0]*b[1]-b[0]*a[1],a[1]*b[1]]}
function intervalLayout(condition, trace){const prediction=[fraction(condition.lower),fraction(condition.upper)];const rows=trace.filter(r=>r.condition===condition.id).map(r=>({...r,bounds:r.interval.map(fraction)}));const all=[...prediction,...rows.flatMap(r=>r.bounds)];const lo=all.reduce((a,b)=>cmp(a,b)<=0?a:b),hi=all.reduce((a,b)=>cmp(a,b)>=0?a:b);const span=sub(hi,lo);const project=x=>{if(span[0]===0n)return 500;const v=sub(x,lo);return 20+Number(960n*v[0]*span[1]/(v[1]*span[0]))};return {prediction:prediction.map(project),rows:rows.map(r=>({...r,bounds:r.bounds.map(project)}))}}
function clearChart(){chartData=null;$('sciencechart').hidden=true;$('chartcondition').replaceChildren();$('chartrows').replaceChildren()}
function svgPart(parent,name,attrs){const e=document.createElementNS('http://www.w3.org/2000/svg',name);for(const [k,v] of Object.entries(attrs))e.setAttribute(k,String(v));parent.append(e);return e}
function drawChart(){const root=$('chartrows');root.replaceChildren();if(!chartData)return;const c=chartData.protocol.conditions.find(x=>x.id===$('chartcondition').value);if(!c)return;const layout=intervalLayout(c,chartData.trace);const prediction=document.createElement('p');prediction.textContent='Prédiction : ['+c.lower+' ; '+c.upper+'] '+c.unit;root.append(prediction);if(!layout.rows.length){const empty=document.createElement('p');empty.textContent='Aucune observation pour cette condition.';root.append(empty)}for(const r of layout.rows){const row=document.createElement('div');row.className='intervalrow';const caption=document.createElement('p');caption.textContent=r.group+' · '+r.id+' : ['+r.interval.join(' ; ')+'] '+c.unit+' — '+({compatible:'compatible',counterexample_candidate:'contre-exemple potentiel',inconclusive:'indéterminé'}[r.status]||'non classé');row.append(caption);const svg=svgPart(row,'svg',{viewBox:'0 0 1000 48',class:'intervalplot','aria-hidden':'true'});const [a,b]=layout.prediction,[x,y]=r.bounds;svgPart(svg,'rect',{x:a,y:4,width:Math.max(2,b-a),height:40,fill:'#e6c27a',opacity:.35});svgPart(svg,'line',{x1:x,x2:y,y1:24,y2:24,stroke:({compatible:'#71c3ec',counterexample_candidate:'#ffac70'}[r.status]||'#c2cbd5'),'stroke-width':5});for(const p of [x,y])svgPart(svg,'line',{x1:p,x2:p,y1:15,y2:33,stroke:'#edf1f5','stroke-width':3});root.append(row)}}
function renderAudit(p,r){clearChart();if(!Array.isArray(r.trace)||r.protocol_sha256!==p.protocol_sha256)return;chartData={protocol:p,trace:r.trace};for(const c of p.conditions){const o=document.createElement('option');o.value=c.id;o.textContent=c.id+' ('+c.unit+')';$('chartcondition').append(o)}$('sciencechart').hidden=false;drawChart()}
$('chartcondition').onchange=drawChart;$('evidencehash').oninput=clearChart;
function scratchStats(){const s=$('scratch').value;$('scratchstats').textContent=(s?s.split('\n').length:0)+' ligne(s) · '+s.length+' caractère(s)'}
function resetScratch(){$('scratch').value='';scratchStats()}
$('scratch').oninput=scratchStats;$('clearscratch').onclick=resetScratch;resetScratch();'''


def enhance_workspace(html, style, script):
    def replace_once(s, old, new):
        if s.count(old) != 1:
            raise RuntimeError('workspace anchor mismatch')
        return s.replace(old, new, 1)
    html = replace_once(html, '</nav>', '<button data-panel="editor">OMEGA · Écrire</button></nav>')
    html = replace_once(html, '</small></section><section><h2>Résultat et limites', '</small>'+CHART+'</section>'+PANEL+'<section><h2>Résultat et limites')
    script = replace_once(script, "resetForms();show('Déconnecté.');", "resetForms();resetScratch();show('Déconnecté.');")
    script = replace_once(script, "if(kind!=='mathrows')$('evidencehash').value=''", "if(kind!=='mathrows'){$('evidencehash').value='';clearChart()}")
    script = replace_once(script, "$('create').onclick=()=>run(async()=>{committed=null;", "$('create').onclick=()=>run(async()=>{clearChart();committed=null;")
    script = replace_once(script, "show(await request(base+'/prometheus/audit',{protocol:committed,observations,protocol_sha256:committed.protocol_sha256,evidence_sha256:$('evidencehash').value}))", "clearChart();const result=await request(base+'/prometheus/audit',{protocol:committed,observations,protocol_sha256:committed.protocol_sha256,evidence_sha256:$('evidencehash').value});show(result);renderAudit(committed,result)")
    script = replace_once(script, 'resetForms();\nsession();', SCRIPT+'\nresetForms();\nsession();')
    return html, style+STYLE, script
