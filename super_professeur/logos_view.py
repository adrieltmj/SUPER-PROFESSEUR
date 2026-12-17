"""Render the work queue and a verified local experiment, with no external assets."""
import json
from .logos_inquiry import replay
from .logos_progress import progress


def render(roadmap, dossier=None, expected=None):
    queue = progress(roadmap)
    if dossier is not None:
        replay(dossier, expected)
    safe = json.dumps({"queue": queue, "study": dossier}, ensure_ascii=False).replace("<", "\\u003c")
    return PAGE.replace("{{CONTENT}}",safe)


PAGE = r"""<!doctype html>
<html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'">
<title>SUPER PROFESSEUR · Laboratoire</title>
<style>
*{box-sizing:border-box}body{margin:0;color:#102b3b;background:#f6f7f5;font:16px/1.55 system-ui,sans-serif}
header{background:#102b3b;color:white;border-bottom:3px solid #c49a51}
header div,main{margin:auto;max-width:1100px;padding:22px 5%}header div,.row,nav{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap}
header strong,small{font-size:12px;letter-spacing:.12em;font-weight:700}header span{color:#efcd97;font-size:14px}
h1,h2{font-family:Georgia,serif;font-weight:500;line-height:1.2}h1{font-size:clamp(2rem,4vw,3rem);margin:18px 0}h2{font-size:1.6rem}p{max-width:75ch}
button,input,select{background:white;color:inherit;font:inherit;border:1px solid #bfcfce;padding:9px 14px;border-radius:8px;max-width:100%}
button,summary,select{cursor:pointer}button[aria-pressed=true]{background:#105c58;color:white;border-color:#105c58}
nav{justify-content:flex-start;margin-bottom:28px}input{flex:1;min-width:130px}
article,details{border:1px solid #d4dedd;background:white;border-radius:10px;margin:12px 0;padding:16px}
summary{font-weight:600}article{border-left:4px solid #147369}b{color:#14665e}small{color:#446771}
li{padding:7px 0}ol{padding-left:1.4rem}ul{list-style:none;padding:0}li+li{border-top:1px solid #e0e7e6}
table{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}th,td{text-align:right;border-bottom:1px solid #e0e7e6;padding:7px}
tr.bad{color:#982b1c;background:#fff4ed}.scroll{overflow:auto}svg{width:100%;display:block;max-height:320px}
output{display:block;font-weight:600;margin-top:12px}footer{font-size:14px;color:#566a74;margin:35px 0}
</style></head>
<body><header><div><strong>SUPER PROFESSEUR</strong><span>LOGOS 14B · Objectif de recherche</span></div></header>
<main><nav><button id="work" aria-pressed="true">Chantiers</button><button id="lab" aria-pressed="false" hidden>Expérience</button></nav>
<section id="plan"><small>PLAN DE QUALIFICATION</small><h1 id="heading"></h1>
<p>Les compteurs suivent les tâches du plan. Les niveaux scientifiques exigent un examen indépendant.</p>
<div class="row"><input id="query" type="search" placeholder="Chercher un chantier ou un moteur" aria-label="Rechercher">
<select id="level" aria-label="Niveau"><option value="">Tous niveaux</option><option value="4">Niveau 4</option><option value="5">Niveau 5</option><option value="6">Niveau 6</option></select>
<label><input style="min-width:auto" id="only" type="checkbox" checked> Restants</label></div>
<output id="count"></output><div id="results"></div></section>
<section id="experiment" hidden><small>ESSAI NUMÉRIQUE · DONNÉES FOURNIES</small><h1 id="question"></h1>
<article id="summary"></article><p>Prévisions en bleu, mesures en vert. Les écarts au-delà de la tolérance apparaissent en rouge.</p>
<div id="plot"></div><details><summary>Tableau des mesures</summary><div class="scroll"><table>
<thead><tr><th>x</th><th>Prévision</th><th>Mesure</th><th>Écart signé</th></tr></thead><tbody id="points"></tbody></table></div></details>
<h2>À reproduire soi-même</h2><ol id="lessons"></ol></section>
<footer>Lecture locale · Aucun envoi de données · Aucun entraînement</footer></main>
<script>
const {queue,study}={{CONTENT}};
const by=id=>document.getElementById(id);
const el=(name,text)=>{let n=document.createElement(name);n.textContent=text;return n};
const norm=t=>t.normalize("NFD").replace(/[\u0300-\u036f]/g,"").toLowerCase();
by('heading').textContent=queue.remaining+" chantiers restants sur "+queue.items.length;
function update(){
 const term=norm(by("query").value),level=by("level").value;
 const items=queue.items.filter(r=>(!level||r.level==level)&&(!by("only").checked||!r.checked)&&norm(r.id+" "+r.title+" "+r.task).includes(term));
 by("count").textContent=items.length+" résultat(s)";by("results").replaceChildren();
 for(let phase of new Set(items.map(r=>r.phase))){
  let rows=items.filter(r=>r.phase===phase),first=rows[0],d=el("details",""),list=el("ul","");
  d.open=phase===queue.next_phase||!!term||items.length<=5;
  d.append(el("summary","Phase "+phase+" · "+first.title+" ("+rows.length+")"));
  for(let row of rows){let item=el("li","");item.append(el("b",row.id+" · "),document.createTextNode(row.task),el("br",""),el("small",row.checked?"ENREGISTRÉ":row.state==="blocked"?"PHASE PRÉCÉDENTE REQUISE":"À VALIDER"));list.append(item)}
  d.append(list);by("results").append(d)
 }
}
for(let id of ["query","level","only"])by(id).oninput=update;update();
function switchView(active){by("plan").hidden=active;by("experiment").hidden=!active;by("work").setAttribute("aria-pressed",String(!active));by("lab").setAttribute("aria-pressed",String(active))}
by("work").onclick=()=>switchView(false);by("lab").onclick=()=>switchView(true);
if(study){
 by("lab").hidden=false;let p=study.frozen.protocol;
 by("question").textContent=p.question;
 let f=v=>Number(v.toPrecision(6)).toLocaleString("fr-FR",{maximumSignificantDigits:6});
 by("summary").textContent=(study.status==="refuted"?"Modèle réfuté":"Résultats compatibles sur cet échantillon")+" · "+study.counterexamples.length+" contre-exemple(s) · Erreur absolue moyenne "+f(study.verification.mae)+" · Tolérance "+f(p.tolerance)+". Une reproduction indépendante reste nécessaire.";
 const data=study.observations.map(([x,y],i)=>[x,p.predictions[i],y]).sort((a,b)=>a[0]-b[0]);
 let ns="http://www.w3.org/2000/svg";
 function draw(tag,attrs){let n=document.createElementNS(ns,tag);for(let [k,v] of Object.entries(attrs))n.setAttribute(k,v);return n}
 let svg=draw("svg",{viewBox:"0 0 720 300",role:"img","aria-label":"Mesures et prévisions en fonction de x"});
 let ys=data.flatMap(r=>r.slice(1)),min=Math.min(...ys),max=Math.max(...ys),lo=data[0][0],hi=data.at(-1)[0];
 let X=x=>95+560*(x-lo)/(hi-lo),Y=y=>248-215*((y-min)/(max-min||1));
 for(let j=0;j<=4;j++){let y=min+(max-min)*j/4;if(j&&min===max)break;
 svg.append(draw("line",{x1:95,x2:655,y1:Y(y),y2:Y(y),stroke:"#c9d8dc"}));let t=draw("text",{x:88,y:Y(y)+5,"text-anchor":"end"});t.textContent=f(y);svg.append(t)}
 for(let x of [lo,(lo+hi)/2,hi]){let t=draw("text",{x:X(x),y:278,"text-anchor":"middle"});t.textContent=f(x);svg.append(t)}
 svg.append(draw("polyline",{points:data.map(([x,p])=>X(x)+","+Y(p)).join(" "),stroke:"#345d9d",fill:"none","stroke-width":3}));
 for(let [x,v,y] of data){let tr=el("tr",""),bad=Math.abs(v-y)>p.tolerance;
 if(bad)tr.className="bad";for(let z of [x,v,y,v-y])tr.append(el("td",f(z)));by("points").append(tr);
 svg.append(draw("circle",{cx:X(x),cy:Y(y),r:5,fill:bad?"#b13820":"#147369"}))}
 by("plot").append(svg);for(let l of study.lessons)by("lessons").append(el("li",l))
}
</script></body></html>"""
