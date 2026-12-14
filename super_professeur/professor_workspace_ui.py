"""Separate local tools page; scripts and styles served by the existing API."""
HTML="""<!doctype html>
<html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>SUPER PROFESSEUR · Outils</title><link rel="stylesheet" href="/workspace.css"></head>
<body><main><header><a href="/">← Atelier pédagogique</a><p class="eyebrow">PROFESSOR WORKSPACE</p><h1>Les outils du professeur</h1>
<p>Calcul exact, unités de mesure et rédaction de code. Aucun moteur neuronal ni exécution de code requis.</p></header>
<nav aria-label="Outils"><a href="#calcul">Calculatrice</a><a href="#mesures">Mesures</a><a href="#code">Éditeur</a><a href="#board">Tableau blanc</a></nav>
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
<div class="editor-tools"><button id="indent-code" type="button">Indenter +4</button><button id="dedent-code" type="button">Désindenter</button><button id="toggle-preview" type="button" aria-expanded="false" aria-controls="code-preview">Aperçu Python</button></div><label for="editor">Texte / code</label><div class="editor-wrap"><pre id="line-numbers" aria-hidden="true"></pre><textarea id="editor" spellcheck="false" rows="12" maxlength="65536">def energie(m, v):
    return m * v**2 / 2

print(energie(5, 4))
</textarea></div><pre id="code-preview" hidden aria-label="Aperçu lexical Python"></pre><small>L’aperçu colore quelques mots-clés Python ; il ne valide ni la syntaxe ni l’exécution.</small><p id="editor-count" role="status"></p><button id="save-code" type="button">Télécharger le fichier</button>
<label for="open-code">Ouvrir un fichier texte (64 Kio maximum)</label><input type="file" id="open-code"><output id="editor-status" aria-live="polite"></output><small>Le contenu reste en mémoire jusqu’à fermeture de la page. Télécharge le fichier pour le conserver.</small></section>
<section id="board"><h2>Tableau blanc tactile</h2><p>Dessine avec le doigt, la souris ou le stylet. Les traits sont conservés uniquement dans cette page.</p>
<div class="board-tools"><label for="brush-color">Couleur</label><input id="brush-color" type="color" value="#172554">
<label for="brush-width">Épaisseur</label><select id="brush-width"><option value="2">Fine</option><option value="5" selected>Moyenne</option><option value="12">Large</option></select>
<label for="brush-mode">Outil</label><select id="brush-mode"><option value="pen">Crayon</option><option value="eraser">Gomme</option><option value="line">Droite</option><option value="rectangle">Rectangle</option><option value="ellipse">Ellipse</option></select></div>
<canvas id="drawing-board" width="1200" height="700" aria-label="Zone de dessin libre"></canvas>
<div class="board-actions"><button id="board-undo" type="button" disabled>Annuler le dernier trait</button><button id="board-redo" type="button" disabled>Rétablir</button><button id="board-clear" type="button">Effacer</button><button id="board-save" type="button">Exporter PNG</button></div>
<output id="board-status" aria-live="polite"></output><small>La taille du canevas est fixe (1200 × 700 px), adaptée visuellement à l’écran. Les figures ne sont pas des constructions géométriques certifiées.</small></section>
</div></main><script src="/workspace.js" defer></script></body></html>"""
CSS="""
:root{font:16px system-ui,sans-serif;color-scheme:light dark;line-height:1.5}*{box-sizing:border-box}body{background:Canvas;color:CanvasText;margin:0}main{max-width:1280px;margin:auto;padding:clamp(14px,3vw,36px)}header{border-bottom:1px solid GrayText;padding-bottom:18px}h1{font-size:clamp(1.8rem,4vw,2.8rem);margin:.2em 0}h2{font-size:1.25rem;margin:0}.eyebrow{font-size:.75rem;letter-spacing:.12em;color:GrayText}a{color:LinkText}nav{display:flex;flex-wrap:wrap;gap:16px;padding:16px 0}.workspace{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px}section{border:1px solid GrayText;border-radius:12px;padding:16px;min-width:0}#code{grid-column:1/-1}label{display:block;font-weight:600;margin:10px 0 4px}input,select,textarea,button{font:inherit;color:inherit;background:Canvas;border:1px solid GrayText;border-radius:8px;padding:10px;max-width:100%;min-height:44px}input,textarea,select{width:100%;min-width:0}button{margin-top:10px;cursor:pointer;background:#17654c;color:white}button:disabled{opacity:.5}textarea{font:15px/1.6 monospace;resize:vertical;tab-size:4;white-space:pre;overflow:auto}output{display:block;white-space:pre-wrap;overflow-wrap:anywhere;margin:12px 0}small{display:block;color:GrayText}.pair{display:grid;grid-template-columns:1fr 1fr;gap:8px}.table-wrap{overflow:auto}table{border-collapse:collapse;width:100%}td,th{padding:7px;border-bottom:1px solid GrayText;text-align:left}summary{cursor:pointer}*:focus-visible{outline:3px solid #3289cc;outline-offset:2px}@media(max-width:700px){.workspace{grid-template-columns:minmax(0,1fr)}}
#board{grid-column:1/-1}.editor-tools,.board-actions{display:flex;gap:8px;flex-wrap:wrap}.editor-wrap{display:grid;grid-template-columns:3.6rem minmax(0,1fr);border:1px solid GrayText;border-radius:8px;overflow:hidden}.editor-wrap textarea{margin:0;border:0;border-radius:0;min-height:14rem;line-height:24px;padding:10px;resize:vertical}.editor-wrap pre{font:15px/24px monospace;padding:10px 8px;margin:0;overflow:hidden;text-align:right;color:GrayText;border-right:1px solid GrayText;min-height:0;height:0;min-height:100%;user-select:none;white-space:pre}#code-preview{font:15px/1.6 monospace;overflow:auto;max-height:24rem;border:1px solid GrayText;padding:12px;border-radius:8px;white-space:pre}.py-keyword{color:light-dark(#7c3aed,#c4b5fd);font-weight:600}[hidden]{display:none!important}.board-tools{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:6px;align-items:center}.board-tools label{margin:0}.board-tools input,.board-tools select{grid-row:2}.board-tools input[type=color]{padding:4px}#drawing-board{display:block;width:100%;height:auto;aspect-ratio:12/7;background:#fff;border:1px solid GrayText;border-radius:8px;margin-top:12px;touch-action:none}.board-actions button{flex:1 1 9rem}@media(max-width:440px){.board-tools{display:block}.board-tools label{margin-top:8px}.editor-wrap{grid-template-columns:2.7rem minmax(0,1fr)}}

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
 $('editor').value=s;$('filename').value=file.name.slice(0,100);$('editor').dispatchEvent(new Event('input',{bubbles:true}));$('editor-status').textContent='Fichier ouvert.';}catch{$('editor-status').textContent='Fichier texte UTF-8 requis.';}finally{e.target.value='';}
});

/* Local editor tools: plain text only, no HTML injection or evaluation. */
const editor=$('editor'),gutter=$('line-numbers'),preview=$('code-preview');
const keywords=new Set('False None True and as assert async await break class continue def del elif else except finally for from global if import in is lambda nonlocal not or pass raise return try while with yield'.split(' '));
function updateEditor(){
 const lines=editor.value.split('\\n');
 gutter.textContent=lines.map((_,i)=>i+1).join('\\n');
 gutter.scrollTop=editor.scrollTop;
 if(!preview.hidden){
  const fragment=document.createDocumentFragment();
  for(const part of editor.value.split(/(\\b[A-Za-z_][A-Za-z_0-9]*\\b)/)){
   if(keywords.has(part)){const span=document.createElement('span');span.className='py-keyword';span.textContent=part;fragment.append(span);}
   else fragment.append(document.createTextNode(part));
  }
  preview.replaceChildren(fragment);
 }
}
function indent(remove){
 const value=editor.value,start=editor.selectionStart,end=editor.selectionEnd;
 const first=value.lastIndexOf('\\n',start-1)+1;
 const selected=value.slice(first,end);
 const changed=selected.split('\\n').map(line=>remove?line.replace(/^( {1,4}|\\t)/,''):'    '+line).join('\\n');
 if(value.length-selected.length+changed.length>65536){$('editor-status').textContent='Limite de taille atteinte.';return;}
 editor.setRangeText(changed,first,end,'select');
 editor.dispatchEvent(new Event('input',{bubbles:true}));editor.focus();
}
$('indent-code').addEventListener('click',()=>indent(false));
$('dedent-code').addEventListener('click',()=>indent(true));
$('toggle-preview').addEventListener('click',()=>{preview.hidden=!preview.hidden;$('toggle-preview').setAttribute('aria-expanded',String(!preview.hidden));updateEditor();});
editor.addEventListener('input',updateEditor);
editor.addEventListener('scroll',()=>{gutter.scrollTop=editor.scrollTop;});
$('open-code').addEventListener('change',()=>{ /* import finishes asynchronously; original importer dispatches input below */ });
updateEditor();

/* Fixed-resolution local drawing. Bounded history and points, no uploads. */
const canvas=$('drawing-board'),ctx=canvas.getContext('2d');
const strokes=[],redo=[];let active=null,pointer=null;
const MAX_STROKES=160,MAX_POINTS=1000;
function point(e){const r=canvas.getBoundingClientRect();return [Math.max(0,Math.min(canvas.width,(e.clientX-r.left)*canvas.width/r.width)),Math.max(0,Math.min(canvas.height,(e.clientY-r.top)*canvas.height/r.height))];}
function paint(s){
 const points=s.points,a=points[0],b=points[points.length-1];
 ctx.strokeStyle=s.mode==='eraser'?'#ffffff':s.color;ctx.fillStyle=ctx.strokeStyle;
 ctx.lineWidth=s.width;ctx.lineJoin='round';ctx.lineCap='round';ctx.beginPath();
 if(s.mode==='rectangle'){ctx.rect(Math.min(a[0],b[0]),Math.min(a[1],b[1]),Math.abs(b[0]-a[0]),Math.abs(b[1]-a[1]));}
 else if(s.mode==='ellipse'){ctx.ellipse((a[0]+b[0])/2,(a[1]+b[1])/2,Math.max(.1,Math.abs(b[0]-a[0])/2),Math.max(.1,Math.abs(b[1]-a[1])/2),0,0,2*Math.PI);}
 else if(s.mode==='line'){ctx.moveTo(...a);ctx.lineTo(...b);}
 else if(points.length===1){ctx.arc(a[0],a[1],s.width/2,0,2*Math.PI);ctx.fill();return;}
 else{ctx.moveTo(...a);for(const p of points.slice(1))ctx.lineTo(...p);}
 ctx.stroke();
}
function redraw(){ctx.fillStyle='#ffffff';ctx.fillRect(0,0,canvas.width,canvas.height);for(const s of strokes)paint(s);if(active)paint(active);}
function status(message){$('board-status').textContent=message||strokes.length+' trait(s)';$('board-undo').disabled=!!active||!strokes.length;$('board-redo').disabled=!!active||!redo.length;}
function abort(){active=null;pointer=null;redraw();status();}
canvas.addEventListener('pointerdown',e=>{
 if(pointer!==null||e.button!==0)return;
 if(strokes.length>=MAX_STROKES){status('Limite de 160 traits. Exporte ou efface le tableau.');return;}
 e.preventDefault();pointer=e.pointerId;canvas.setPointerCapture(pointer);
 active={mode:$('brush-mode').value,color:$('brush-color').value,width:Number($('brush-width').value),points:[point(e)]};redraw();status();
});
canvas.addEventListener('pointermove',e=>{if(!active||pointer!==e.pointerId)return;
 const p=point(e);if(['line','rectangle','ellipse'].includes(active.mode)){active.points[1]=p;}
 else if(active.points.length<MAX_POINTS){active.points.push(p);}else{return;}redraw();});
canvas.addEventListener('pointerup',e=>{if(!active||pointer!==e.pointerId)return;
 if(active.points.length<MAX_POINTS)active.points.push(point(e));
 strokes.push(active);redo.length=0;active=null;pointer=null;redraw();status();});
canvas.addEventListener('pointercancel',e=>{if(pointer===e.pointerId)abort();});
canvas.addEventListener('lostpointercapture',e=>{if(pointer===e.pointerId)abort();});
$('board-undo').addEventListener('click',()=>{if(!active&&strokes.length){redo.push(strokes.pop());redraw();status();}});
$('board-redo').addEventListener('click',()=>{if(!active&&redo.length&&strokes.length<MAX_STROKES){strokes.push(redo.pop());redraw();status();}});
$('board-clear').addEventListener('click',()=>{if(active)return;if(strokes.length&&!window.confirm('Effacer définitivement les traits du tableau ?'))return;strokes.length=redo.length=0;redraw();status();});
$('board-save').addEventListener('click',()=>{if(active)return;canvas.toBlob(blob=>{if(!blob){status('Export impossible.');return;}const url=URL.createObjectURL(blob),a=document.createElement('a');a.href=url;a.download='tableau-professeur.png';document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);status('Téléchargement PNG demandé.');},'image/png');});
redraw();status();
"""
