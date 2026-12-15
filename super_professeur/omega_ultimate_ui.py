"""Inert DOM-based instruments for the existing local workbench."""
STYLE=r"""
main{max-width:1600px;grid-template-columns:240px minmax(0,1fr)}aside{align-self:start}
.instrument-bar{display:flex;flex-wrap:wrap;align-items:center;gap:8px;margin:10px 0}
.instrument-bar button{margin:0;min-height:44px}.instrument-bar input{width:auto}
#guided-fields{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:10px}
#guided-fields label{margin:0}#guided-fields input{margin-top:5px}
#mesh-view{display:block;width:100%;height:auto;max-height:320px;background:#101721;border:1px solid #344255;border-radius:8px}
#sheet-grid{overflow:auto;max-height:360px}#sheet-grid table{border-collapse:collapse}
#sheet-grid th,#sheet-grid td{border:1px solid #344255;padding:4px}
#sheet-grid input{min-width:96px;padding:8px;border:0;border-radius:0}
#sheet-grid th{font:12px monospace;background:#253347}
#doc-content{tab-size:4;line-height:1.55;min-height:220px}
#editor-stats{font:12px monospace}#formula-preview{white-space:pre-wrap;overflow-wrap:anywhere}
@media(max-width:900px){main{grid-template-columns:minmax(0,1fr)}aside{display:block}}
"""
GUIDED=r"""<h2>Paramètres guidés</h2><div id="guided-fields"></div><p id="guided-status" role="status"></p>"""
MESH=r"""<h2>Visualisation géométrique</h2><canvas id="mesh-view" width="640" height="360" aria-label="Maillage en fil de fer"></canvas><div class="instrument-bar"><label for="mesh-angle">Rotation</label><input id="mesh-angle" type="range" min="0" max="360" value="35" disabled><button id="mesh-play" disabled>Lire la rotation</button></div><p id="mesh-status">Exécutez un outil de maillage.</p>"""
EDITOR=r"""<div class="instrument-bar"><button id="editor-indent" disabled>Indenter</button><button id="editor-preview" disabled>Aperçu texte / formule</button><small id="editor-stats">0 caractère</small></div><pre id="formula-preview" hidden></pre><h2>Tableur de saisie</h2><div class="instrument-bar"><button id="grid-open" disabled>Ouvrir la grille JSON</button><button id="grid-new" disabled>Nouvelle grille 3 × 4</button><button id="grid-apply" disabled>Appliquer à l'éditeur</button></div><div id="sheet-grid"></div><p id="grid-status" role="status"></p>"""
SCRIPT=r"""
let meshData=null,animationId=null,gridInputs=[];
const numeric=v=>{
 if(typeof v!=='string'||!/^[-+]?\d{1,100}(?:\/\d{1,100}|\.\d{1,100})?$/.test(v))throw Error('Coordonnée invalide');
 const parts=v.split('/'),n=Number(parts[0])/(parts.length===2?Number(parts[1]):1);
 if(!Number.isFinite(n)||Math.abs(n)>1e12)throw Error('Coordonnée hors limites');
 return n;
};
function stopMesh(){if(animationId!==null)cancelAnimationFrame(animationId);animationId=null;el('mesh-play').textContent='Lire la rotation';}
function clearMesh(){stopMesh();meshData=null;const c=el('mesh-view');c.getContext('2d').clearRect(0,0,c.width,c.height);el('mesh-status').textContent='Exécutez un outil de maillage.';}
function drawMesh(){
 const c=el('mesh-view'),ctx=c.getContext('2d');ctx.clearRect(0,0,c.width,c.height);
 if(!meshData)return;
 const {vertices,faces}=meshData,angle=Number(el('mesh-angle').value)*Math.PI/180;
 const center=[0,1,2].map(i=>(Math.max(...vertices.map(v=>v[i]))+Math.min(...vertices.map(v=>v[i])))/2);
 const radius=Math.max(...vertices.map(v=>Math.hypot(...v.map((x,i)=>x-center[i]))),1e-12),scale=140/radius;
 const pts=vertices.map(v=>{const [x,y,z]=v.map((x,i)=>x-center[i]);const u=x*Math.cos(angle)-y*Math.sin(angle),w=x*Math.sin(angle)+y*Math.cos(angle);return [320+u*scale,180+(.42*w-z*.91)*scale];});
 ctx.strokeStyle='#7dd3fc';ctx.lineWidth=1.2;
 for(const f of faces){ctx.beginPath();ctx.moveTo(...pts[f[0]]);ctx.lineTo(...pts[f[1]]);ctx.lineTo(...pts[f[2]]);ctx.closePath();ctx.stroke();}
}
function inspectOutput(){
 clearMesh();
 try{
 const r=JSON.parse(el('output').textContent);
 if(!Array.isArray(r.vertices_mm)||!Array.isArray(r.triangles))return;
 if(r.vertices_mm.length<3||r.vertices_mm.length>256||r.triangles.length>512)throw Error('Maillage hors limites');
 const vertices=r.vertices_mm.map(v=>{if(!Array.isArray(v)||v.length!==3)throw Error('Sommet invalide');return v.map(numeric);});
 const faces=r.triangles.map(f=>{if(!Array.isArray(f)||f.length!==3||f.some(i=>!Number.isInteger(i)||i<0||i>=vertices.length))throw Error('Triangle invalide');return f;});
 meshData={vertices,faces};drawMesh();el('mesh-status').textContent=vertices.length+' sommets · '+faces.length+' triangles · aperçu filaire';
 }catch(e){clearMesh();}
 controls();
}
el('mesh-angle').oninput=drawMesh;
el('mesh-play').onclick=()=>{
 if(!meshData||busy||!token)return;
 if(animationId!==null){stopMesh();return;}
 el('mesh-play').textContent='Arrêter';let last=0;
 const tick=t=>{if(!meshData||!token||busy){stopMesh();return;}if(t-last>=50){el('mesh-angle').value=String((Number(el('mesh-angle').value)+2)%360);drawMesh();last=t;}animationId=requestAnimationFrame(tick);};
 animationId=requestAnimationFrame(tick);
};
function renderGuided(){
 const root=el('guided-fields');root.replaceChildren();el('guided-status').textContent='';
 const preset=tools[Number(el('tool').value)][2];if(!preset)return;
 for(const [k,v] of Object.entries(preset)){
 if(typeof v!=='string'&&typeof v!=='number')continue;
 const label=document.createElement('label');label.textContent=k;const input=document.createElement('input');input.value=String(v);input.disabled=busy||!token;
 input.addEventListener('change',()=>{try{const data=JSON.parse(el('payload').value);if(!data||Array.isArray(data)||typeof data!=='object')throw Error('Objet JSON requis');if(typeof v==='number'&&!Number.isSafeInteger(Number(input.value)))throw Error('Entier requis');data[k]=typeof v==='number'?Number(input.value):input.value;el('payload').value=JSON.stringify(data,null,2);el('guided-status').textContent='Paramètres mis à jour.';el('output').textContent='';clearMesh();controls();}catch(e){el('guided-status').textContent=e.message;}});
 label.append(input);root.append(label);
 }
}
function stats(){const text=el('doc-content').value;el('editor-stats').textContent=text.split('\n').length+' ligne(s) · '+text.length+' caractère(s)';}
el('doc-content').addEventListener('input',stats);
el('editor-indent').onclick=()=>{const e=el('doc-content'),a=e.selectionStart,b=e.selectionEnd;e.setRangeText('    ',a,b,'end');stats();};
el('editor-preview').onclick=()=>{const p=el('formula-preview');p.hidden=!p.hidden;p.textContent=p.hidden?'':el('doc-content').value;};
function resetGrid(){gridInputs=[];el('sheet-grid').replaceChildren();el('grid-status').textContent='';}
function makeGrid(grid){
 if(!Array.isArray(grid)||grid.length<1||grid.length>20||!Array.isArray(grid[0])||grid[0].length<1||grid[0].length>8||grid.some(r=>!Array.isArray(r)||r.length!==grid[0].length||r.some(v=>typeof v!=='string'||v.length<1||v.length>64)))throw Error('Grille rectangulaire de 1–20 lignes et 1–8 colonnes requise.');
 resetGrid();const table=document.createElement('table'),head=document.createElement('tr');head.append(document.createElement('th'));
 for(let j=0;j<grid[0].length;j++){const th=document.createElement('th');th.textContent=String.fromCharCode(65+j);head.append(th);}table.append(head);
 for(let i=0;i<grid.length;i++){const tr=document.createElement('tr'),th=document.createElement('th');th.textContent=String(i+1);tr.append(th);const row=[];
 for(let j=0;j<grid[i].length;j++){const td=document.createElement('td'),input=document.createElement('input');input.value=grid[i][j];input.maxLength=64;input.setAttribute('aria-label',String.fromCharCode(65+j)+(i+1));td.append(input);tr.append(td);row.push(input);}gridInputs.push(row);table.append(tr);}
 el('sheet-grid').append(table);el('grid-status').textContent='Grille ouverte. Appliquer avant calcul ou sauvegarde.';controls();
}
function gridAction(fn){if(busy||!token)return;try{fn();}catch(e){el('grid-status').textContent=e.message;}}
el('grid-open').onclick=()=>gridAction(()=>makeGrid(JSON.parse(el('doc-content').value)));
el('grid-new').onclick=()=>gridAction(()=>{if(gridInputs.length&&!window.confirm('Remplacer la grille de saisie ?'))return;makeGrid(Array.from({length:3},()=>Array(4).fill('0')));});
el('grid-apply').onclick=()=>gridAction(()=>{if(!gridInputs.length)throw Error('Ouvrir une grille');const grid=gridInputs.map(r=>r.map(v=>v.value));if(grid.some(r=>r.some(v=>!v.length||v.length>64)))throw Error('Cellule vide ou trop longue');el('doc-kind').value='table';el('doc-content').value=JSON.stringify(grid);stats();el('grid-status').textContent='Grille appliquée. Calculer le tableau ou enregistrer.';});
const oldControls=controls,oldReset=resetWorkspace,oldDisplay=displayProject,oldSession=session,oldExample=example;
controls=function(){oldControls();for(const id of ['editor-indent','editor-preview','grid-open','grid-new','grid-apply'])el(id).disabled=busy||!token;el('grid-apply').disabled=busy||!token||!gridInputs.length;el('mesh-angle').disabled=el('mesh-play').disabled=busy||!token||!meshData;for(const i of el('guided-fields').querySelectorAll('input'))i.disabled=busy||!token;for(const r of gridInputs)for(const i of r)i.disabled=busy||!token;if(busy)stopMesh();};
resetWorkspace=function(){oldReset();resetGrid();stats();el('formula-preview').hidden=true;el('formula-preview').textContent='';};
displayProject=function(p){oldDisplay(p);resetGrid();stats();el('formula-preview').hidden=true;el('formula-preview').textContent='';};
session=function(t){clearMesh();oldSession(t);renderGuided();controls();};
example=function(){oldExample();renderGuided();};
el('tool').addEventListener('change',()=>{clearMesh();renderGuided();controls();});
el('project-new').addEventListener('click',()=>{resetGrid();el('formula-preview').textContent='';el('formula-preview').hidden=true;stats();});
const oldRun=el('run').onclick;
el('run').onclick=async()=>{clearMesh();await oldRun();if(token)inspectOutput();};
renderGuided();stats();controls();
"""
