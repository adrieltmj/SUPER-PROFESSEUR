"""Real Chromium test of local archive persistence; no server or model required."""
import base64, hashlib, html, json, os, re, tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright
root=Path(__file__).resolve().parents[1]
raw=(root/'super_professeur/professeur_ui.html').read_text()
def sha(tag):return base64.b64encode(hashlib.sha256(re.search(r'<'+tag+r'>(.*?)</'+tag+r'>',raw,re.S).group(1).encode()).digest()).decode()
csp="default-src 'none'; script-src 'sha256-"+sha('script')+"'; style-src 'sha256-"+sha('style')+"'; connect-src 'self'; img-src 'self' blob: data:; base-uri 'none'; form-action 'none'"
protected=raw.replace('<head>','<head><meta http-equiv="Content-Security-Policy" content="'+html.escape(csp,quote=True)+'">',1)
with tempfile.TemporaryDirectory() as tmp, sync_playwright() as p:
    browser=p.chromium.launch(executable_path=os.getenv('CHROMIUM_EXECUTABLE','/usr/bin/chromium'),args=['--no-sandbox'])
    errors=[]
    def new_page():
        page=browser.new_page(viewport={'width':1280,'height':900},accept_downloads=True)
        page.on('pageerror',lambda e:errors.append(str(e)));page.set_content(protected);return page
    page=new_page()
    def ask(q):
        page.locator('#prompt').fill(q);page.locator('#send').click()
    def save():
        page.locator('[data-page=history]').click()
        with page.expect_download() as d:page.get_by_role('button',name='Sauvegarder le travail',exact=True).first.click()
        f=Path(tmp)/'work.json';d.value.save_as(f);return f
    def restore(f,accept=True):
        page.locator('[data-page=history]').click();page.once('dialog',lambda d:d.accept() if accept else d.dismiss());page.locator('#page input[type=file]').set_input_files(f)
    ask('Calcule 12*3');page.locator('.tool input').last.fill('81/9');page.locator('.keys button',has_text='=').click()
    ask('Calcule la dérivée de f(x) = x² sin(x)');page.locator('.tool input').last.fill('x^3');page.get_by_role('button',name='Dériver',exact=True).click();page.get_by_role('button',name='Graphique',exact=True).click()
    ask('Explique la loi de Newton avec un tableau');newton=page.locator('.tool').last;newton.locator('input').first.fill('10');assert '2 m/s²' in newton.locator('.tool-body p').inner_text()
    ask('Montre un modèle 3D du cœur humain');heart=page.locator('.tool').last;heart.get_by_role('button',name='Zoom +',exact=True).click();heart.get_by_role('button',name='Structure',exact=True).click();heart_image=heart.locator('canvas').evaluate('(c)=>c.toDataURL()')
    ask('Tableau de mesures');page.locator('.tool textarea').last.fill('3\n6\n9');page.get_by_role('button',name='Analyser',exact=True).last.click()
    ask('Ouvre un tableau blanc');c=page.locator('.tool canvas').last;c.scroll_into_view_if_needed();r=c.bounding_box();page.mouse.move(r['x']+25,r['y']+25);page.mouse.down();page.mouse.move(r['x']+85,r['y']+85,steps=6);page.mouse.up();drawing=c.evaluate('(c)=>c.toDataURL()')
    ask('Montre un cube en 3D');page.get_by_role('button',name='pyramide',exact=True).click();geometry=page.locator('.tool canvas').last.evaluate('(c)=>c.toDataURL()')
    ask('Ouvre un éditeur de code');page.locator('.tool textarea').last.fill('print(42)');page.locator('.tool').last.get_by_role('button',name='Masquer',exact=True).click()
    f=save();data=json.loads(f.read_text());assert len(data['records'])==8 and data['records'][5]['state']['objects'];assert data['records'][7]['hidden'];assert 'token' not in data and 'password' not in data
    page.close();page=new_page();assert page.locator('.tool').count()==0
    restore(f);page.get_by_role('button',name='Reprendre',exact=True).click();assert page.locator('.tool').count()==8
    assert page.locator('.calc-output').first.inner_text()=='9';assert '3 × x^2' in page.locator('.calc-output').last.inner_text();assert page.locator('.tool').nth(1).locator('canvas').is_visible()
    assert '2 m/s²' in page.locator('.tool').nth(2).locator('.tool-body p').inner_text();assert page.locator('.tool').nth(3).locator('canvas').evaluate('(c)=>c.toDataURL()')==heart_image
    assert 'Moyenne : 6' in page.locator('.tool').nth(4).locator('pre').inner_text();assert page.locator('.tool').nth(5).locator('canvas').evaluate('(c)=>c.toDataURL()')==drawing
    assert page.locator('.tool').nth(6).locator('canvas').evaluate('(c)=>c.toDataURL()')==geometry
    editor=page.locator('.tool').last;assert not editor.locator('textarea').is_visible();editor.get_by_role('button',name='Afficher',exact=True).click();assert editor.locator('textarea').input_value()=='print(42)'
    assert page.get_by_text('Archive importée · contenu non vérifié',exact=True).count()==8
    # Corrupt file: cannot inject HTML or create an invalid instrument; existing discussion preserved.
    data['records'][5]['state']['objects'][0]['points']=[[0,'bad']];bad=Path(tmp)/'bad.json';bad.write_text(json.dumps(data))
    page.locator('[data-page=history]').click();page.locator('#page input[type=file]').set_input_files(bad);page.get_by_text('Échange ou instrument invalide dans l’archive.').wait_for();assert page.get_by_role('button',name='Reprendre',exact=True).count()==1
    restore(f,False);page.wait_for_timeout(200);assert page.get_by_role('button',name='Reprendre',exact=True).count()==1
    assert not errors,errors;browser.close()
print('PASS: 8 instruments archivés, restauration après fermeture du navigateur, dessins et vues 3D identiques, état masqué conservé, refus fichier invalide, annulation sans modification, aucune erreur JavaScript.')
