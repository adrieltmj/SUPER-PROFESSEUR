"""Responsive layout and explicit browser capability reporting."""
STYLE = '''
header{flex-wrap:wrap;gap:10px}header h1{overflow-wrap:anywhere}main{grid-template-columns:minmax(160px,220px) minmax(0,1fr)}article,section,fieldset,.fields>*{min-width:0}nav{align-content:start}nav button{overflow-wrap:anywhere}button{touch-action:manipulation}input,select,textarea{min-width:0}svg{max-width:100%}#compatibility{padding:8px 12px;border:1px solid #526479;border-radius:7px;color:#e6c27a}#compatibility[hidden]{display:none}
@media(max-width:850px){main{grid-template-columns:minmax(140px,180px) minmax(0,1fr)}.fields{grid-template-columns:minmax(0,1fr)}}
@media(max-width:650px){main{display:block}nav{display:grid;grid-template-columns:repeat(2,minmax(0,1fr))}nav button{width:100%;min-height:44px}header h1{font-size:18px}article{padding:10px}.actions>button{flex:1 1 auto}}
@media(max-width:360px){nav{grid-template-columns:minmax(0,1fr)}}
'''
SCRIPT = r'''function browserSupport(env){return {archive:env.cryptoHash===true&&env.encoder===true&&env.files===true,animation:env.animation===true}}
function updateCompatibility(){const support=browserSupport({cryptoHash:!!(globalThis.crypto&&globalThis.crypto.subtle),encoder:typeof TextEncoder==='function',files:typeof Blob==='function'&&typeof File==='function'&&typeof File.prototype.text==='function'&&typeof URL.createObjectURL==='function',animation:typeof requestAnimationFrame==='function'&&typeof cancelAnimationFrame==='function'});const messages=[];if(!support.archive)messages.push('Archives et empreintes locales indisponibles dans ce navigateur.');if(!support.animation)messages.push('Lecture automatique indisponible ; réglage manuel possible.');$('compatibility').textContent=messages.join(' ');$('compatibility').hidden=!messages.length;for(const id of ['savework','loadwork','hashobservations'])$(id).disabled=!support.archive;for(const id of ['dynplay','orbitplay'])$(id).disabled=!support.animation;}
'''

def enhance_crossplatform(html, style, script):
    def once(s, old, new):
        if s.count(old) != 1:
            raise RuntimeError('cross-platform anchor mismatch')
        return s.replace(old, new, 1)
    html = once(html, '<p id="message" role="status"></p>', '<p id="compatibility" role="status">Initialisation du studio. Si ce message persiste, utilise un navigateur récent avec JavaScript activé.</p><noscript>JavaScript est nécessaire pour utiliser le studio.</noscript><p id="message" role="status"></p>')
    # The modern Object.hasOwn helper is unnecessary for dictionary validation.
    script = script.replace('Object.hasOwn(', 'Object.prototype.hasOwnProperty.call(')
    script = once(script, 'forEach(b=>b.disabled=false)}}', 'forEach(b=>b.disabled=false);updateSelection();updateCompatibility()}}')
    script = once(script, 'resetForms();\nsession();', SCRIPT+'\nresetForms();\nsession();\nupdateCompatibility();')
    return html, style+STYLE, script
