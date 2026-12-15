"""Shared desktop/browser visual shell. No new network endpoints or credentials."""
STYLE=r"""
:root{color-scheme:dark;--bg:#101722;--panel:#182333;--ink:#f0f3f8;--muted:#aab9cc;--line:#344257;--field:#111b29;--gold:#e4b967;--accent:#453a26;--good:#86d7b0}
html[data-theme=light]{color-scheme:light;--bg:#f4f5f8;--panel:#fff;--ink:#18263e;--muted:#59697b;--line:#dce2e9;--field:#f7f9fc;--gold:#9b691b;--accent:#f1e5c9;--good:#16704b}
html{scroll-padding-top:100px}body{background:var(--bg);color:var(--ink);font:15px/1.55 system-ui,sans-serif}
header{position:sticky;top:0;z-index:2;background:var(--panel);border-color:var(--line);padding:12px clamp(12px,3vw,32px);flex-wrap:wrap}
header strong{letter-spacing:.035em;font-size:16px}header .brand img{width:48px;height:48px}
.brand-copy{display:grid;gap:2px}.brand-copy small{font-size:12px}
.header-actions{display:flex;align-items:center;gap:12px}.local-label{color:var(--good);font-size:12px}
main{max-width:1680px;grid-template-columns:240px minmax(0,1fr);padding:24px;gap:24px;align-items:start}
main>aside{grid-row:1/3;position:sticky;top:104px;max-height:calc(100dvh - 124px);overflow:auto}
main>section{grid-column:2;min-width:0}.workspace{grid-column:2}
section,aside{background:var(--panel);border-color:var(--line);border-radius:16px;padding:clamp(16px,2.5vw,26px)}
h1{font-size:clamp(23px,3vw,30px);line-height:1.2;letter-spacing:-.025em;margin:6px 0 12px}
h2{font-weight:650;margin:24px 0 10px}aside h2{margin:18px 0 8px}p,small,label{color:var(--muted)}
.eyebrow{font-size:11px;font-weight:700;letter-spacing:.12em;color:var(--gold);margin:0}
nav.studio-nav{display:grid;gap:5px;margin:12px 0 20px}
.studio-nav a,.tool-shortcut{display:block;text-decoration:none;color:var(--ink);text-align:left;border:1px solid transparent;border-radius:9px;padding:10px 12px}
.studio-nav a:hover,.studio-nav a:focus-visible{background:var(--accent);color:var(--gold)}
#tool-shortcuts{display:grid;gap:5px;margin-bottom:14px}
.tool-shortcut{font-size:13px;line-height:1.4;min-height:44px;margin:0;background:transparent}
.tool-shortcut[aria-pressed=true]{background:var(--accent);border-color:var(--gold);color:var(--gold)}
input,textarea,select,button,pre{background:var(--field);color:var(--ink);border-color:var(--line);border-radius:10px}
input,select{min-height:44px}button{min-height:44px;font-weight:600}button:hover:not(:disabled){border-color:var(--gold)}button:disabled{opacity:.5}
#run,#project-save,#sheet-run,#login{background:#e4b967;color:#241c10;border-color:#e4b967}
button:focus-visible,a:focus-visible,input:focus-visible,textarea:focus-visible,select:focus-visible,summary:focus-visible{outline:2px solid var(--gold);outline-offset:3px}
#output{min-height:100px;max-height:420px;border:1px solid var(--line);font-size:13px}#payload{min-height:200px}
#mesh-view{background:#101722;border-color:var(--line)}#sheet-grid th{background:var(--accent);color:var(--ink)}
#sheet-grid td,#sheet-grid th,.sheet-output td{border-color:var(--line)}
.workspace-grid{grid-template-columns:minmax(170px,1fr) minmax(0,2fr);gap:22px}
.workspace-grid>div{min-width:0}
@media(max-width:900px){main{grid-template-columns:minmax(0,1fr);padding:16px;gap:16px}main>aside,main>section,.workspace{grid-column:1;grid-row:auto}main>aside{position:static;max-height:none}#tool-shortcuts{grid-template-columns:repeat(2,minmax(0,1fr))}nav.studio-nav{display:flex;flex-wrap:wrap}header{position:static}html{scroll-padding-top:12px}}
@media(max-width:600px){.workspace-grid{grid-template-columns:1fr}#tool-shortcuts{grid-template-columns:1fr}header strong{font-size:14px}.local-label{display:none}main{padding:12px}}
"""
SCRIPT=r"""
const studioTheme=el('studio-theme'),studioLogo=el('studio-logo');
function setStudioTheme(theme){
 document.documentElement.dataset.theme=theme;
 studioLogo.src='/atelier/brand/'+(theme==='light'?'light':'dark')+'.webp';
 studioTheme.textContent=theme==='light'?'Thème sombre':'Thème clair';
 studioTheme.setAttribute('aria-pressed',String(theme==='light'));
}
studioTheme.onclick=()=>setStudioTheme(document.documentElement.dataset.theme==='light'?'dark':'light');
setStudioTheme('dark');
const toolButtons=[];
for(let i=0;i<tools.length;i++){
 const b=document.createElement('button');b.type='button';b.className='tool-shortcut';b.textContent=tools[i][0];b.setAttribute('aria-controls','studio-instruments');
 b.onclick=()=>{if(busy)return;el('tool').value=String(i);el('tool').dispatchEvent(new Event('change'));el('studio-instruments').scrollIntoView({block:'start'});};
 el('tool-shortcuts').append(b);toolButtons.push(b);
}
function syncStudio(){for(let i=0;i<toolButtons.length;i++){toolButtons[i].disabled=busy;toolButtons[i].setAttribute('aria-pressed',String(String(i)===el('tool').value));}}
const studioControls=controls;
controls=function(){studioControls();syncStudio();};
el('tool').addEventListener('change',()=>{el('output').textContent='';syncStudio();});
el('payload').addEventListener('input',()=>{el('output').textContent='';clearMesh();controls();});
controls();
"""
def decorate(html):
    html=html.replace('<img src="/atelier/brand/dark.webp"','<img id="studio-logo" src="/atelier/brand/dark.webp"')
    html=html.replace('<strong>SUPER PROFESSEUR</strong></div><small>OMEGA · prototype local</small>','<div class="brand-copy"><strong>SUPER PROFESSEUR</strong><small>OMEGA · Atelier scientifique</small></div></div><div class="header-actions"><span class="local-label">Moteur local</span><button id="studio-theme" type="button">Thème clair</button></div>')
    html=html.replace('<aside><h2>Session privée</h2>','<aside><p class="eyebrow">ESPACE DE TRAVAIL</p><nav class="studio-nav" aria-label="Navigation"><a href="#studio-instruments">Instruments</a><a href="#studio-documents">Documents et tableur</a></nav><h2>Instruments disponibles</h2><div id="tool-shortcuts"></div><h2>Session privée</h2>')
    html=html.replace('<section><h1>Atelier scientifique</h1>','<section id="studio-instruments"><p class="eyebrow">01 · EXPLORER</p><h1>Atelier scientifique</h1>')
    html=html.replace('<section class="workspace"><h1>Espace de travail</h1>','<section id="studio-documents" class="workspace"><p class="eyebrow">02 · CONSTRUIRE</p><h1>Espace de travail</h1>')
    return html
