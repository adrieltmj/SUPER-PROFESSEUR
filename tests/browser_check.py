from pathlib import Path
from playwright.sync_api import sync_playwright
import os,base64,hashlib,re,html as markup

root=Path(__file__).resolve().parents[1]
html=root/'super_professeur/professeur_ui.html'
output=Path(os.getenv('SP_UI_TEST_OUTPUT','/mnt/data'));output.mkdir(parents=True,exist_ok=True)
def protected_html():
    raw=html.read_text(encoding='utf-8')
    def hashed(tag):return base64.b64encode(hashlib.sha256(re.search(r'<'+tag+r'>(.*?)</'+tag+r'>',raw,re.S).group(1).encode()).digest()).decode()
    policy="default-src 'none'; script-src 'sha256-"+hashed('script')+"'; style-src 'sha256-"+hashed('style')+"'; connect-src 'self'; img-src 'self' blob: data:; base-uri 'none'; form-action 'none'"
    return raw.replace('<head>','<head><meta http-equiv="Content-Security-Policy" content="'+markup.escape(policy,quote=True)+'">',1)
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=os.getenv('CHROMIUM_EXECUTABLE','/usr/bin/chromium'),args=['--no-sandbox'])
    page=browser.new_page(viewport={'width':1648,'height':928},device_scale_factor=1)
    errors=[];page.on('pageerror',lambda err:errors.append(str(err)))
    page.set_content(protected_html());page.screenshot(path=str(output/'super-professeur-accueil.png'))
    assert page.locator('.tool').count()==0
    def ask(q):
        page.locator('#prompt').fill(q);page.locator('#send').click()
    ask('Calcule (12 + 8) * 3');assert page.locator('.calc-output').inner_text()=='60'
    page.locator('.tool input').fill('3/0');page.locator('.keys button',has_text='=').click();assert 'Division par zéro' in page.locator('.calc-output').inner_text()
    page.screenshot(path=str(output/'super-professeur-calculatrice.png'))
    page.locator('#new').click();ask('Calcule la dérivée de f(x) = x² sin(x)');assert page.locator('.calc-output').inner_text()=='f′(x) = 2 × x × sin(x) + x^2 × cos(x)';page.get_by_role('button',name='Graphique',exact=True).click();assert page.locator('.tool canvas').is_visible();page.screenshot(path=str(output/'super-professeur-symbolique.png'))
    page.locator('#new').click();ask('Explique la loi de Newton avec un tableau');assert '4 m/s²' in page.locator('.tool-body p').inner_text();page.locator('.tool input').first.fill('10');assert '2 m/s²' in page.locator('.tool-body p').inner_text()
    page.screenshot(path=str(output/'super-professeur-tableau.png'))
    page.locator('#new').click();ask('Montre-moi un modèle 3D du cœur humain');c=page.locator('.tool canvas');before=c.evaluate('(c)=>c.toDataURL()');page.get_by_role('button',name='Zoom +',exact=True).click();assert c.evaluate('(c)=>c.toDataURL()')!=before
    page.screenshot(path=str(output/'super-professeur-3d.png'))
    page.locator('#new').click();ask('Tableau de mesures');assert 'Moyenne : 15' in page.locator('.tool pre').inner_text();page.locator('.tool textarea').fill('5\n7\n9');page.get_by_role('button',name='Analyser',exact=True).last.click();assert 'Moyenne : 7' in page.locator('.tool pre').inner_text()
    page.locator('#new').click();ask('Ouvre un tableau blanc');c=page.locator('.tool canvas');before=c.evaluate('(c)=>c.toDataURL()');bounds=c.bounding_box();page.mouse.move(bounds['x']+30,bounds['y']+30);page.mouse.down();page.mouse.move(bounds['x']+90,bounds['y']+90,steps=6);page.mouse.up();assert c.evaluate('(c)=>c.toDataURL()')!=before
    page.locator('#new').click();ask('Montre un cube en 3D');c=page.locator('.tool canvas');before=c.evaluate('(c)=>c.toDataURL()');page.get_by_role('button',name='pyramide',exact=True).click();assert c.evaluate('(c)=>c.toDataURL()')!=before
    page.locator('#new').click();ask('Ouvre un éditeur de code');page.locator('.tool textarea').fill('print(42)');assert '9 caractères' in page.locator('.tool small').inner_text()
    page.locator('[data-page=history]').click();assert page.get_by_role('heading',name='Calcule (12 + 8) * 3').is_visible()
    page.get_by_role('button',name='Reprendre',exact=True).first.click();assert page.locator('.tool textarea').input_value()=='print(42)'
    page.get_by_role('button',name='Masquer',exact=True).click();assert not page.locator('.tool textarea').is_visible();page.get_by_role('button',name='Afficher',exact=True).click();assert page.locator('.tool textarea').input_value()=='print(42)'
    page.locator('[data-page=history]').click();page.get_by_text('Rechercher une discussion',exact=True).locator('input').fill('Calcule (12');assert page.get_by_role('button',name='Reprendre',exact=True).count()==1
    page.get_by_role('button',name='Reprendre',exact=True).click();assert 'Division par zéro' in page.locator('.calc-output').inner_text()
    page.locator('[data-page=history]').click();page.get_by_text('Rechercher une discussion',exact=True).locator('input').fill('Calcule (12');page.once('dialog',lambda d:d.accept('Calcul révisé'));page.get_by_role('button',name='Renommer',exact=True).click();assert page.get_by_role('heading',name='Calcul révisé').is_visible()
    with page.expect_download() as download:page.get_by_role('button',name='Exporter le dialogue',exact=True).click()
    import json
    exported=json.loads(Path(download.value.path()).read_text());assert exported['title']=='Calcul révisé' and len(exported['records'])==1
    page.once('dialog',lambda d:d.accept());page.get_by_role('button',name='Supprimer',exact=True).click();assert page.get_by_role('heading',name='Calcul révisé').count()==0
    page.locator('#new').click();page.set_viewport_size({'width':800,'height':1280});page.screenshot(path=str(output/'super-professeur-tablette.png'));assert page.locator('.tool').count()==0
    page.close();page=browser.new_page(viewport={'width':390,'height':844},device_scale_factor=1);page.on('pageerror',lambda err:errors.append(str(err)));page.set_content(protected_html());assert not page.locator('#sidebar').is_visible();assert page.evaluate('document.documentElement.scrollWidth===innerWidth');ask('Calcule 9*9');assert page.locator('.calc-output').inner_text()=='81';page.screenshot(path=str(output/'super-professeur-mobile.png'))
    # Verify front-end API routing with explicit simulated transport. No live model or credentials.
    page.evaluate("""() => { window.fetch=async (url, options) => { let result; if(url==='/health') result={status:'ok'}; else if(url==='/auth/logout') result={revoked:true}; else if(url==='/auth/login') result={access_token:'fixture-token'}; else if(url==='/v1/professeur/dialogue'){if(options.headers.Authorization!=='Bearer fixture-token') throw Error('missing authorization');result={text:'Instrument sélectionné par le moteur',origin:'Modèle simulé',tool:{kind:'calculator',expression:'7*6'}};} else throw Error('Unexpected path '+url); return {ok:true,status:200,json:async()=>result}; }; }""")
    page.locator('#status').click();page.locator('#account').click();page.locator('#username').fill('fixture');page.locator('#password').fill('fixture-password');page.locator('#login').click();page.locator('#auth').wait_for(state='hidden');page.locator('#prompt').fill('Comment trouver ce résultat ?');page.locator('#send').click();page.locator('.calc-output').last.wait_for();assert page.locator('.calc-output').last.inner_text()=='42'
    page.locator('#account').click();page.locator('#logout').click();page.locator('#auth').wait_for(state='hidden');page.locator('#menuBtn').click();page.locator('[data-page=history]').click();assert page.get_by_text('Aucune discussion correspondante.').is_visible()
    assert not errors,errors
    browser.close()
print('PASS: accueil sans outils, calculatrice, division par zéro, dérivée et graphe, Newton dynamique, cœur 3D, tableau de mesures, dessin, géométrie 3D, éditeur, historique avec état des outils conservé, recherche, renommage, export JSON, suppression, isolation après déconnexion, tablette, mobile, choix d’outil par API simulée, aucune erreur JavaScript. CSP par empreinte active.')
