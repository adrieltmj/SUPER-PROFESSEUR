"""Fixed laboratory forms and numerical canvas previews, no SVG injection."""
STYLE=r"""
.lab-fields{display:grid;grid-template-columns:repeat(auto-fit,minmax(155px,1fr));gap:12px}
.lab-fields label{margin:0}.lab-fields input{margin-top:6px}
.lab-canvas{width:100%;height:auto;background:var(--field);border:1px solid var(--line);border-radius:12px;display:block}
#lab-report,#design-report{white-space:pre-wrap;overflow-wrap:anywhere}
"""
LAB="""<section id="professional-lab"><p class="eyebrow">COSMOS · LABORATOIRE</p><h1>Expérimenter</h1><p>Modèles idéalisés, pas de validation expérimentale. Modifie les conditions et observe l'évolution calculée.</p><label for="lab-model">Simulation</label><select id="lab-model"><option value="thermal">Relaxation thermique</option><option value="rc">Circuit RC idéal</option><option value="oscillator">Oscillateur amorti</option></select><div id="lab-fields" class="lab-fields"></div><button id="lab-run" disabled>Simuler</button><canvas id="lab-chart" class="lab-canvas" width="720" height="360" aria-label="Courbe de simulation"></canvas><p id="lab-report" role="status"></p></section>"""
DESIGN="""<section id="professional-design"><p class="eyebrow">COSMOS · CONCEPTION</p><h1>Dessin et représentation 3D</h1><p>Pavé droit paramétrique, dimensions en mm. Les trois vues partagent une même échelle ; le maillage est calculé par le moteur COSMOS. Pas de certification industrielle.</p><div class="lab-fields"><label>Longueur (mm)<input id="design-length" maxlength="64" value="100"></label><label>Largeur (mm)<input id="design-width" maxlength="64" value="60"></label><label>Hauteur (mm)<input id="design-height" maxlength="64" value="40"></label></div><button id="design-run" disabled>Construire les vues et le maillage</button><canvas class="lab-canvas" id="design-drawing" width="720" height="320" aria-label="Vues de face, dessus et droite"></canvas><canvas class="lab-canvas" id="design-mesh" width="720" height="360" aria-label="Aperçu filaire 3D"></canvas><label for="design-angle">Rotation autour de Z</label><input id="design-angle" type="range" min="0" max="360" value="35" disabled><button id="design-play" disabled>Animer</button><p id="design-report" role="status"></p></section>"""
def decorate(html):
    html=html.replace('<button type="button" data-screen="instruments">Instruments</button>','<button type="button" data-screen="lab">Laboratoire</button><button type="button" data-screen="design">Conception 3D</button><button type="button" data-screen="instruments">Instruments</button>')
    html=html.replace('<button type="button" data-screen="instruments"><strong>','<button type="button" data-screen="lab"><strong>Laboratoire</strong><small>Simulations et courbes</small></button><button type="button" data-screen="design"><strong>Conception</strong><small>Vues techniques et maillage animé</small></button><button type="button" data-screen="instruments"><strong>')
    return html.replace('<section id="studio-instruments">',LAB+DESIGN+'<section id="studio-instruments">')
SCRIPT=r"""
const labModels={
 thermal:['/v3/cosmos/thermal/relaxation','temperature_K','Température (K)',{capacity:'100',conductance:'10',initial:'350',ambient:'293',duration:'30'}],
 rc:['/v3/cosmos/circuits/rc','capacitor_voltage_V','Tension (V)',{resistance:'2',capacitance:'1/2',source_voltage:'10',initial_voltage:'0',duration:'5'}],
 oscillator:['/v3/cosmos/mechanics/damped-oscillator','position','Position (m)',{mass:'1',spring:'4',damping:'0.3',position:'1',velocity:'0',duration:'10'}]};
let labInputs={},designData=null,designTimer=null;
const canvasContext=id=>el(id).getContext('2d');
function wipe(id){const c=el(id);canvasContext(id).clearRect(0,0,c.width,c.height);}
function renderLabFields(){
 const parent=el('lab-fields');parent.replaceChildren();labInputs={};
 for(const [name,value] of Object.entries(labModels[el('lab-model').value][3])){
  const l=document.createElement('label'),i=document.createElement('input');l.textContent=name;i.value=value;i.maxLength=64;labInputs[name]=i;l.append(i);parent.append(l);
  i.oninput=()=>{wipe('lab-chart');el('lab-report').textContent='Paramètres modifiés.';};
 }
 wipe('lab-chart');el('lab-report').textContent='';controls();
}
function plot(rows,key,label){
 if(!Array.isArray(rows)||rows.length<2||rows.length>513||rows.some(r=>!Number.isFinite(r.t)||!Number.isFinite(r[key])||Math.abs(r[key])>1e12))throw Error('Série numérique non valide.');
 const x=rows.map(r=>r.t),y=rows.map(r=>r[key]),min=Math.min(...y),max=Math.max(...y),lo=x[0],hi=x[x.length-1];
 if(hi<=lo||x.some((v,i)=>i>0&&v<=x[i-1]))throw Error('Temps non croissant.');
 const c=canvasContext('lab-chart');wipe('lab-chart');c.strokeStyle='#718198';c.fillStyle='#8d9db2';c.font='14px sans-serif';
 c.beginPath();c.moveTo(70,24);c.lineTo(70,310);c.lineTo(690,310);c.stroke();c.fillText(label,80,20);c.fillText('Temps (s)',610,344);c.fillText(min.toPrecision(5),8,310);c.fillText(max.toPrecision(5),8,40);
 c.strokeStyle='#c59b46';c.lineWidth=2;c.beginPath();rows.forEach((r,i)=>{const a=70+620*(r.t-lo)/(hi-lo),b=max===min?165:305-265*(r[key]-min)/(max-min);if(i)c.lineTo(a,b);else c.moveTo(a,b);});c.stroke();
 c.fillText(lo.toPrecision(4),70,329);c.fillText(hi.toPrecision(4),650,329);
}
function stopDesign(){if(designTimer!==null)cancelAnimationFrame(designTimer);designTimer=null;el('design-play').textContent='Animer';}
function clearDesign(){stopDesign();designData=null;wipe('design-drawing');wipe('design-mesh');el('design-report').textContent='';}
function drawDesign(){
 const c=canvasContext('design-mesh');wipe('design-mesh');if(!designData)return;
 const {vertices,faces}=designData,angle=Number(el('design-angle').value)*Math.PI/180;
 const center=[0,1,2].map(i=>(Math.min(...vertices.map(v=>v[i]))+Math.max(...vertices.map(v=>v[i])))/2);
 const radius=Math.max(...vertices.map(v=>Math.hypot(...v.map((x,i)=>x-center[i]))));if(radius<=0)return;
 const points=vertices.map(v=>{const [x,y,z]=v.map((n,i)=>n-center[i]);const a=x*Math.cos(angle)-y*Math.sin(angle),b=x*Math.sin(angle)+y*Math.cos(angle);return [360+150*a/radius,180+150*(.45*b-.89*z)/radius];});
 c.strokeStyle='#c59b46';c.lineWidth=1.7;for(const f of faces){c.beginPath();c.moveTo(...points[f[0]]);c.lineTo(...points[f[1]]);c.lineTo(...points[f[2]]);c.closePath();c.stroke();}
}
el('design-angle').oninput=drawDesign;
el('design-play').onclick=()=>{if(!designData||busy||!token)return;if(designTimer!==null){stopDesign();return;}el('design-play').textContent='Arrêter';let last=0;const tick=t=>{if(!designData||busy||!token||el('professional-design').hidden){stopDesign();return;}if(t-last>=50){el('design-angle').value=String((Number(el('design-angle').value)+2)%360);drawDesign();last=t;}designTimer=requestAnimationFrame(tick);};designTimer=requestAnimationFrame(tick);};
for(const id of ['design-length','design-width','design-height'])el(id).oninput=()=>{clearDesign();controls();};
el('design-run').onclick=()=>learningWork('design-report',async()=>{
 clearDesign();const data={length:el('design-length').value,width:el('design-width').value,height:el('design-height').value};
 const d=await request('/v3/cosmos/design/drawing',data,true),m=await request('/v3/cosmos/design/mesh',{...data,frames:24},true);
 if(!Array.isArray(d.views)||d.views.length!==3||!Array.isArray(m.vertices_mm)||m.vertices_mm.length!==8||!Array.isArray(m.triangles)||m.triangles.length!==12)throw Error('Géométrie non reconnue.');
 const views=d.views.map(v=>[numeric(v.width),numeric(v.height)]),vertices=m.vertices_mm.map(v=>{if(!Array.isArray(v)||v.length!==3)throw Error('Sommet invalide');return v.map(numeric);});
 if(views.some(v=>v.some(n=>n<=0))||m.triangles.some(f=>!Array.isArray(f)||f.length!==3||f.some(i=>!Number.isInteger(i)||i<0||i>=8)))throw Error('Maillage non valide.');
 const c=canvasContext('design-drawing'),s=165/Math.max(...views.flat());c.strokeStyle='#8193ac';c.fillStyle='#8193ac';c.font='16px sans-serif';
 views.forEach(([w,h],i)=>{let x=28+235*i;c.strokeRect(x,60,w*s,h*s);c.fillText(['Face','Dessus','Droite'][i],x,32);c.fillText(d.views[i].width+' × '+d.views[i].height+' mm',x,260,220);});
 designData={vertices,faces:m.triangles};drawDesign();el('design-report').textContent='Volume exact : '+m.signed_volume_mm3+' mm³ · '+vertices.length+' sommets, '+m.triangles.length+' triangles. Contrôle de topologie : '+(m.closed_oriented_mesh_verified?'réussi':'non établi')+'.';
});
el('lab-model').onchange=renderLabFields;
el('lab-run').onclick=()=>learningWork('lab-report',async()=>{
 wipe('lab-chart');const [path,key,label]=labModels[el('lab-model').value];const data=Object.fromEntries(Object.entries(labInputs).map(([k,v])=>[k,v.value]));const r=await request(path,{...data,steps:128},true);
 plot(r.samples,key,label);el('lab-report').textContent=label+' : départ '+r.samples[0][key].toPrecision(6)+' ; fin '+r.samples.at(-1)[key].toPrecision(6)+'. Modèle idéal ; aucune validation physique.';
});
const labControls=controls;
controls=function(){labControls();for(const id of ['lab-model','lab-run','design-length','design-width','design-height','design-run'])el(id).disabled=busy||!token;for(const i of Object.values(labInputs))i.disabled=busy||!token;el('design-angle').disabled=el('design-play').disabled=busy||!token||!designData;if(busy)stopDesign();};
const labSession=session;
session=function(t){labSession(t);clearDesign();for(const [id,v] of [['design-length','100'],['design-width','60'],['design-height','40']])el(id).value=v;el('lab-model').value='thermal';renderLabFields();};
document.addEventListener('omega-screen-change',event=>{if(event.detail!=='design')stopDesign();});
renderLabFields();controls();
"""
