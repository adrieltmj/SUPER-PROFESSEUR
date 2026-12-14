"""Separate local tools page; scripts and styles served by the existing API."""
HTML="""<!doctype html>
<html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>SUPER PROFESSEUR · Outils</title><link rel="stylesheet" href="/workspace.css"></head>
<body><main><header><a href="/">← Atelier pédagogique</a><p class="eyebrow">PROFESSOR WORKSPACE</p><h1>Les outils du professeur</h1>
<p>Calcul exact, unités de mesure et rédaction de code. Aucun moteur neuronal ni exécution de code requis.</p></header>
<nav aria-label="Outils"><a href="#calcul">Calculatrice</a><a href="#mesures">Mesures</a><a href="#code">Éditeur</a></nav>
<div class="workspace">
<section id="calcul"><h2>Calculatrice exacte</h2><p>Entiers, décimaux ou fractions. Puissance entière de −12 à 12.</p>
<form id="calc-form"><label for="left">Premier nombre</label><input id="left" value="3/4" maxlength="80" required>
<label for="operation">Opération</label><select id="operation"><option value="add">Addition +</option><option value="sub">Soustraction −</option><option value="mul">Multiplication ×</option><option value="div">Division ÷</option><option value="pow">Puissance ^</option></select>
<label for="right">Deuxième nombre</label><input id="right" value="1/6" maxlength="80" required><button>Calculer</button></form><output id="calc-result" aria-live="polite"></output></section>
<section id="mesures"><h2>Tableau de mesures</h2><p>Conversion exacte dans une même famille. Les températures sont absolues, pas des écarts.</p>
<form id="convert-form"><label for="family">Famille</label><select id="family" required></select><label for="measure-value">Valeur</label><input id="measure-value" value="1" maxlength="80" required>
<div class="pair"><div><label for="source">De</label><select id="source" required></select></div><div><label for="target">Vers</label><select id="target" required></select></div></div><button id="convert-button" disabled>Convertir</button></form>
<output id="convert-result" aria-live="polite"></output><details><summary>Référence : facteurs et décalages</summary><p>Valeur de référence = valeur × facteur + décalage.</p><div class="table-wrap"><table><thead><tr><th>Unité</th><th>Facteur</th><th>Décalage</th></tr></thead><tbody id="unit-table"></tbody></table></div></details></section>
<section id="code"><h2>Éditeur de code et de texte</h2><p>Écriture locale uniquement. Le code n’est jamais exécuté ni envoyé au serveur.</p>
<label for="filename">Nom du fichier</label><input id="filename" value="main.py" maxlength="100">
<label for="editor">Texte / code</label><textarea id="editor" spellcheck="false" rows="12" maxlength="65536">def energie(m, v):
    return m * v**2 / 2

print(energie(5, 4))
</textarea><p id="editor-count" role="status"></p><button id="save-code" type="button">Télécharger le fichier</button>
<label for="open-code">Ouvrir un fichier texte (64 Kio maximum)</label><input type="file" id="open-code"><output id="editor-status" aria-live="polite"></output><small>Le contenu reste en mémoire jusqu’à fermeture de la page. Télécharge le fichier pour le conserver.</small></section>
</div></main><script src="/workspace.js" defer></script></body></html>"""
CSS="""
:root{font:16px system-ui,sans-serif;color-scheme:light dark;line-height:1.5}*{box-sizing:border-box}body{background:Canvas;color:CanvasText;margin:0}main{max-width:1280px;margin:auto;padding:clamp(14px,3vw,36px)}header{border-bottom:1px solid GrayText;padding-bottom:18px}h1{font-size:clamp(1.8rem,4vw,2.8rem);margin:.2em 0}h2{font-size:1.25rem;margin:0}.eyebrow{font-size:.75rem;letter-spacing:.12em;color:GrayText}a{color:LinkText}nav{display:flex;flex-wrap:wrap;gap:16px;padding:16px 0}.workspace{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px}section{border:1px solid GrayText;border-radius:12px;padding:16px;min-width:0}#code{grid-column:1/-1}label{display:block;font-weight:600;margin:10px 0 4px}input,select,textarea,button{font:inherit;color:inherit;background:Canvas;border:1px solid GrayText;border-radius:8px;padding:10px;max-width:100%;min-height:44px}input,textarea,select{width:100%;min-width:0}button{margin-top:10px;cursor:pointer;background:#17654c;color:white}button:disabled{opacity:.5}textarea{font:15px/1.6 monospace;resize:vertical;tab-size:4;white-space:pre;overflow:auto}output{display:block;white-space:pre-wrap;overflow-wrap:anywhere;margin:12px 0}small{display:block;color:GrayText}.pair{display:grid;grid-template-columns:1fr 1fr;gap:8px}.table-wrap{overflow:auto}table{border-collapse:collapse;width:100%}td,th{padding:7px;border-bottom:1px solid GrayText;text-align:left}summary{cursor:pointer}*:focus-visible{outline:3px solid #3289cc;outline-offset:2px}@media(max-width:700px){.workspace{grid-template-columns:minmax(0,1fr)}}
"""
JS="""
'use strict';
const $=id=>document.getElementById(id);
async function request(path,body){
 const r=await fetch(path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body),cache:'no-store'});
 if(!r.ok)throw new Error('Valeur ou opération invalide.');return r.json();
}
function option(v){const n=document.createElement('option');n.value=v;n.textContent=v;return n;}
let groups=[];
function fillUnits(){
 const g=groups[Number($('family').value)];if(!g)return;
 for(const id of ['source','target'])$(id).replaceChildren(...g.units.map(u=>option(u.unit)));
 $('target').selectedIndex=Math.max(0,g.units.length-1);
 const rows=g.units.map(u=>{const tr=document.createElement('tr');for(const v of [u.unit,u.scale,u.offset]){const td=document.createElement('td');td.textContent=v;tr.append(td);}return tr;});
 $('unit-table').replaceChildren(...rows);$('convert-result').textContent='';
}
$('family').addEventListener('change',fillUnits);
(async()=>{try{const r=await fetch('/workspace/units',{cache:'no-store'});if(!r.ok)throw Error();groups=await r.json();
 $('family').replaceChildren(...groups.map((g,i)=>{const n=option(g.family);n.value=String(i);return n;}));fillUnits();$('convert-button').disabled=false;
}catch{$('convert-result').textContent='Référence de mesure indisponible.';}})();
$('calc-form').addEventListener('submit',async e=>{e.preventDefault();const out=$('calc-result');try{const r=await request('/workspace/calculate',{left:$('left').value,operation:$('operation').value,right:$('right').value});out.textContent='Résultat exact : '+r.value;}catch{out.textContent='Calcul impossible : vérifier les nombres et l’opération.';}});
$('convert-form').addEventListener('submit',async e=>{e.preventDefault();const out=$('convert-result');try{const r=await request('/workspace/convert',{value:$('measure-value').value,source:$('source').value,target:$('target').value});out.textContent=r.value+' '+r.unit+' (exact)';}catch{out.textContent='Conversion impossible : vérifier la valeur et les unités.';}});
function count(){const v=$('editor').value;$('editor-count').textContent=v.split('\\n').length+' lignes · '+v.length+' caractères';}
$('editor').addEventListener('input',count);count();
$('save-code').addEventListener('click',()=>{
 const name=$('filename').value.trim();if(!/^[a-zA-Z0-9_][a-zA-Z0-9_.-]{0,99}$/.test(name)||name.includes('..')){$('editor-status').textContent='Nom de fichier invalide.';return;}
 const url=URL.createObjectURL(new Blob([$('editor').value],{type:'text/plain;charset=utf-8'}));const a=document.createElement('a');a.href=url;a.download=name;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);$('editor-status').textContent='Téléchargement demandé.';
});
$('open-code').addEventListener('change',async e=>{const file=e.target.files[0];if(!file)return;
 if(file.size>65536){$('editor-status').textContent='Fichier trop volumineux.';e.target.value='';return;}
 try{const s=new TextDecoder('utf-8',{fatal:true}).decode(await file.arrayBuffer());if(s.includes(String.fromCharCode(0)))throw Error();
 $('editor').value=s;$('filename').value=file.name.slice(0,100);count();$('editor-status').textContent='Fichier ouvert.';}catch{$('editor-status').textContent='Fichier texte UTF-8 requis.';}finally{e.target.value='';}
});
"""
