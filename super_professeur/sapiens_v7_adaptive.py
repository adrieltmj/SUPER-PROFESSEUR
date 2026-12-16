"""Local browser resource hints and bounded animation rendering policy."""
PANEL = '''<section id="titan" data-tool hidden><h2>TITAN · Ressources locales</h2><p>Profil automatique à partir des indications du navigateur. La mémoire disponible et le GPU ne sont pas mesurés.</p><label for="titanmode">Mode de rendu</label><select id="titanmode"><option value="auto">Automatique</option><option value="economy">Économie</option></select><p id="titanstatus" role="status"></p><small>Plafond indicatif de rafraîchissement des animations, pas une mesure de performance. Aucun transfert de ces indications ni activation de calcul distant.</small></section>'''
SCRIPT = r'''function chooseTitanProfile(cores,memory,reduced,economy){const cpu=Number.isInteger(cores)&&cores>=1&&cores<=1024?cores:null;const ram=typeof memory==='number'&&Number.isFinite(memory)&&memory>=0.25&&memory<=1024?memory:null;let fps=10;if(!reduced&&!economy&&cpu!==null&&ram!==null){if(cpu>=8&&ram>=8)fps=30;else if(cpu>=4&&ram>=4)fps=20}return {cpu,ram,fps}}
function applyTitan(){stopDynamics();const p=chooseTitanProfile(navigator.hardwareConcurrency,navigator.deviceMemory,typeof matchMedia==='function'&&matchMedia('(prefers-reduced-motion: reduce)').matches,$('titanmode').value==='economy');dynFrameInterval=1000/p.fps;$('titanstatus').textContent='Threads indiqués : '+(p.cpu??'inconnu')+' · Mémoire indicative : '+(p.ram===null?'inconnue':p.ram+' Gio')+' · Plafond : '+p.fps+' images/s · GPU non mesuré.'}
$('titanmode').onchange=applyTitan;applyTitan();'''


def enhance_adaptive(html, style, script):
    def once(s, old, new):
        if s.count(old) != 1:
            raise RuntimeError('adaptive anchor mismatch')
        return s.replace(old, new, 1)
    html = once(html, '</nav>', '<button data-panel="titan">TITAN · Ressources</button></nav>')
    html = once(html, '<section><h2>Résultat et limites', PANEL+'<section><h2>Résultat et limites')
    script = once(script, 'dynStart=null;\nfunction dynamicNumber', 'dynStart=null,dynFrameInterval=100;\nfunction dynamicNumber')
    script = once(script, 'const dt=dynLast===null?0:', 'if(dynLast!==null&&now-dynLast<dynFrameInterval){dynFrame=requestAnimationFrame(dynamicTick);return}const dt=dynLast===null?0:')
    script = once(script, 'session();\nupdateCompatibility();', 'session();\nupdateCompatibility();\n'+SCRIPT)
    return html, style, script
