"""Additional local document tools and chart from exact spreadsheet output."""
STYLE=r"""
#sheet-chart{display:block;width:100%;height:auto;border:1px solid var(--line);border-radius:10px;background:var(--field)}
#project-filter{margin-bottom:8px}
#editor-tools{display:flex;gap:8px;flex-wrap:wrap}
"""
def decorate(html):
    html=html.replace('<label for="project-list">','<label for="project-filter">Filtrer les documents</label><input id="project-filter" maxlength="100" placeholder="Titre"><label for="project-list">')
    html=html.replace('<button id="sheet-run"','<div id="editor-tools"><button id="editor-insert" disabled>Insérer une formule exemple</button><button id="editor-copy" disabled>Copier le texte</button></div><button id="sheet-run"')
    return html.replace('<div id="sheet-output" class="sheet-output"></div>','<div id="sheet-output" class="sheet-output"></div><label for="sheet-column">Colonne du graphique</label><select id="sheet-column" disabled></select><button id="sheet-plot" disabled>Tracer la série</button><canvas id="sheet-chart" width="720" height="320" aria-label="Graphique approximatif par indice de ligne"></canvas><p id="sheet-chart-status" role="status"></p>')
SCRIPT=r"""
let sheetValues=null;
function clearSheetChart(){sheetValues=null;el('sheet-column').replaceChildren();const c=el('sheet-chart');c.getContext('2d').clearRect(0,0,c.width,c.height);el('sheet-chart-status').textContent='';}
function readSheetOutput(){
 clearSheetChart();
 const rows=[...el('sheet-output').querySelectorAll('tr')].map(tr=>[...tr.querySelectorAll('td')].map(td=>td.textContent));
 if(!rows.length||rows.length>20||!rows[0].length||rows[0].length>8)return;
 sheetValues=rows;
 for(let i=0;i<rows[0].length;i++){const option=document.createElement('option');option.value=String(i);option.textContent=String.fromCharCode(65+i);el('sheet-column').append(option);}
}
function filterProjects(){const q=el('project-filter').value.toLocaleLowerCase('fr');for(const o of el('project-list').options)o.hidden=!o.textContent.toLocaleLowerCase('fr').includes(q);}
el('project-filter').oninput=filterProjects;
new MutationObserver(filterProjects).observe(el('project-list'),{childList:true});
el('sheet-plot').onclick=()=>{
 if(!sheetValues||busy||!token)return;
 const col=Number(el('sheet-column').value),c=el('sheet-chart'),ctx=c.getContext('2d');ctx.clearRect(0,0,c.width,c.height);
 try{
 const y=sheetValues.map(row=>numeric(row[col])),lo=Math.min(...y),hi=Math.max(...y);
 if(y.length<2)throw Error('Deux lignes au minimum pour tracer.');
 ctx.strokeStyle='#8292a7';ctx.fillStyle='#8292a7';ctx.font='14px sans-serif';ctx.beginPath();ctx.moveTo(60,20);ctx.lineTo(60,274);ctx.lineTo(690,274);ctx.stroke();
 ctx.fillText(lo.toPrecision(5),4,274,52);ctx.fillText(hi.toPrecision(5),4,26,52);ctx.fillText('Indice de ligne',565,306);
 ctx.strokeStyle='#c59b46';ctx.lineWidth=2;ctx.beginPath();y.forEach((v,i)=>{const x=60+630*i/(y.length-1),z=hi===lo?147:270-240*(v-lo)/(hi-lo);if(i)ctx.lineTo(x,z);else ctx.moveTo(x,z);});ctx.stroke();
 el('sheet-chart-status').textContent='Colonne '+String.fromCharCode(65+col)+' · '+y.length+' valeurs. Courbe approximative ; calculs du tableau exacts.';
 }catch(e){el('sheet-chart-status').textContent=e.message;}
};
el('editor-insert').onclick=()=>{if(busy||!token)return;const e=el('doc-content');if(el('doc-kind').value==='table'){el('workspace-status').textContent='Utilise les formules de cellules dans la grille.';return;}e.setRangeText('E = m × v² / 2',e.selectionStart,e.selectionEnd,'end');e.dispatchEvent(new Event('input'));};
el('editor-copy').onclick=async()=>{if(busy||!token)return;try{await navigator.clipboard.writeText(el('doc-content').value);if(token)el('workspace-status').textContent='Texte copié.';}catch(e){if(token)el('workspace-status').textContent='Copie indisponible ; sélectionne le texte.';}};
const sheetAction=el('sheet-run').onclick;
el('sheet-run').onclick=async()=>{el('sheet-output').replaceChildren();clearSheetChart();await sheetAction();if(token)readSheetOutput();controls();};
const projectControls=controls;
controls=function(){projectControls();for(const id of ['project-filter','editor-insert','editor-copy'])el(id).disabled=busy||!token;el('sheet-column').disabled=el('sheet-plot').disabled=busy||!token||!sheetValues;};
const projectSession=session;
session=function(t){projectSession(t);el('project-filter').value='';clearSheetChart();controls();};
const projectDisplay=displayProject;
displayProject=function(p){projectDisplay(p);clearSheetChart();controls();};
el('doc-content').addEventListener('input',()=>{el('sheet-output').replaceChildren();clearSheetChart();controls();});
for(const id of ['grid-apply','project-new','project-delete'])el(id).addEventListener('click',()=>{el('sheet-output').replaceChildren();clearSheetChart();controls();});
controls();
"""
