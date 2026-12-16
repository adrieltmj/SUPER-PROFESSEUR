"""Local bounded object editing and nominal dimensions; no manufacturing approval."""
PANEL = '''<fieldset><legend>Modification d’un objet</legend><label for="objectselect">Objet du plan</label><select id="objectselect"></select><p><small>Remplacer utilise la primitive et les coordonnées ci-dessus. Rotation de 90° autour du premier point du segment ou du coin supérieur gauche du rectangle ; cercle inchangé.</small></p><div class="fields"><label>Translation X (mm)<input id="shiftx" inputmode="decimal" value="0"></label><label>Translation Y (mm)<input id="shifty" inputmode="decimal" value="0"></label></div><p class="actions"><button id="replaceobject">Remplacer</button><button id="moveobject">Déplacer</button><button id="rotateobject">Rotation 90°</button><button id="deleteobject">Supprimer</button></p><label><input type="checkbox" id="showdimension" checked> Afficher la cote de l’objet sélectionné</label></fieldset>'''
SCRIPT = r'''function signedShift(raw){if(typeof raw!=='string'||!/^[-+]?\d{1,3}(?:[.,]\d{1,2})?$/.test(raw.trim()))throw Error('Translation décimale requise.');const n=Number(raw.replace(',','.'));if(Math.abs(n)>200)throw Error('Translation trop grande.');return n}
function transformObject(s,operation,dx=0,dy=0){const t={...s};if(operation==='move'){if(!Number.isFinite(dx)||!Number.isFinite(dy)||Math.abs(dx)>200||Math.abs(dy)>200)throw Error('Translation invalide.');t.x+=dx;t.y+=dy;if(t.kind==='line'){t.u+=dx;t.v+=dy}}else if(operation==='rotate'){if(t.kind==='line'){t.u=s.x-(s.v-s.y);t.v=s.y+(s.u-s.x)}else if(t.kind==='rect'){t.w=s.h;t.h=s.w}}else throw Error('Transformation inconnue.');const bounds=t.kind==='line'?[Math.min(t.x,t.u),Math.min(t.y,t.v),Math.max(t.x,t.u),Math.max(t.y,t.v)]:t.kind==='rect'?[t.x,t.y,t.x+t.w,t.y+t.h]:t.kind==='circle'?[t.x-t.r,t.y-t.r,t.x+t.r,t.y+t.r]:[];if(bounds.length!==4||bounds.some(n=>!Number.isFinite(n))||bounds[0]<-1e-9||bounds[1]<-1e-9||bounds[2]>200+1e-9||bounds[3]>140+1e-9)throw Error('Transformation hors du plan.');return t}
function selectedObject(){const v=$('objectselect').value;if(!/^\d+$/.test(v)||Number(v)>=shapes.length)throw Error('Sélectionne un objet.');return Number(v)}
function updateSelection(){const select=$('objectselect'),previous=select.value;select.replaceChildren();for(let i=0;i<shapes.length;i++){const o=document.createElement('option');o.value=String(i);o.textContent=(i+1)+' · '+dimension(shapes[i]);select.append(o)}if(previous!==''&&Number(previous)<shapes.length)select.value=previous;for(const id of ['replaceobject','moveobject','rotateobject','deleteobject'])$(id).disabled=!shapes.length}
function annotateSelection(){const svg=$('designcanvas');for(const el of svg.querySelectorAll('[data-dimension]'))el.remove();if(!shapes.length||!$('showdimension').checked)return;const s=shapes[selectedObject()];const x=Math.max(3,Math.min(123,s.x)),y=Math.max(8,Math.min(136,s.y+10));const g=svgPart(svg,'g',{'data-dimension':'true','pointer-events':'none'});svgPart(g,'rect',{x:x-1,y:y-4.5,width:74,height:7,rx:1,fill:'#101722',stroke:'#e6c27a','stroke-width':.35});svgPart(g,'text',{x,y,fill:'#e6c27a','font-size':3.4}).textContent=dimension(s)}
function resetIndustrial(){$('shiftx').value='0';$('shifty').value='0';$('showdimension').checked=true;updateSelection();annotateSelection()}
$('objectselect').onchange=annotateSelection;$('showdimension').onchange=annotateSelection;
$('replaceobject').onclick=()=>run(()=>{const i=selectedObject();const next=geometry($('shape').value,['dx1','dy1','dx2','dy2'].map(id=>$(id).value));shapes[i]=next;drawDesign()});
$('moveobject').onclick=()=>run(()=>{const i=selectedObject();shapes[i]=transformObject(shapes[i],'move',signedShift($('shiftx').value),signedShift($('shifty').value));drawDesign()});
$('rotateobject').onclick=()=>run(()=>{const i=selectedObject();shapes[i]=transformObject(shapes[i],'rotate');drawDesign()});
$('deleteobject').onclick=()=>run(()=>{shapes.splice(selectedObject(),1);drawDesign()});resetIndustrial();'''


def enhance_industrial(html, style, script):
    def once(s, old, new):
        if s.count(old) != 1:
            raise RuntimeError('industrial anchor mismatch')
        return s.replace(old, new, 1)
    html = once(html, '<svg id="designcanvas"', PANEL+'<svg id="designcanvas"')
    html = once(html, 'id="undoshape">Annuler', 'id="undoshape">Retirer le dernier')
    script = once(script, 'list.append(item)})}', 'list.append(item)});updateSelection();annotateSelection()}')
    script = once(script, 'resetDesign();show', 'resetDesign();resetIndustrial();show')
    script = once(script, 'resetDesign();\nresetForms();', SCRIPT+'\nresetDesign();\nresetForms();')
    # The existing run() re-enables controls; selection validation still guards empty plans.
    return html, style, script
