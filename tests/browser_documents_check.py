"""Real browser checks of offline document import, editing, export and work archives."""
import json, os, tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright
raw=(Path(__file__).resolve().parents[1]/'super_professeur/professeur_ui.html').read_text()
with tempfile.TemporaryDirectory() as tmp, sync_playwright() as p:
    browser=p.chromium.launch(executable_path=os.getenv('CHROMIUM_EXECUTABLE','/usr/bin/chromium'),args=['--no-sandbox'])
    page=browser.new_page(viewport={'width':800,'height':1000},accept_downloads=True);errors=[];page.on('pageerror',lambda e:errors.append(str(e)));page.set_content(raw)
    assert page.locator('.tool').count()==0
    for q,k in [('Ouvre un document','document'),('Rédige un rapport scientifique','document'),('Importe un fichier CSV','document'),('Explique les documents','dialogue'),('Ouvre un document sans outil','dialogue')]:
        assert page.evaluate('(q)=>planInstrument(q).kind',q)==k,q
    page.locator('#prompt').fill('Ouvre un document');page.locator('#send').click();panel=page.locator('.tool').last
    assert panel.get_by_text('Atelier documentaire',exact=False).is_visible()
    content=panel.get_by_label('Contenu du document');fmt=panel.get_by_label('Format du document');preview=panel.get_by_label('Aperçu du document');picker=panel.get_by_label('Importer un document')
    file=Path(tmp)/'cours.md';file.write_text('# Physique\nNewton étudie le mouvement.\n<script>window.bad=1</script>\nNewton')
    picker.set_input_files(file);panel.get_by_text('Document importé localement.').wait_for();assert fmt.input_value()=='md'
    assert preview.get_by_role('heading',name='Physique').is_visible() and preview.locator('script').count()==0
    assert page.evaluate('()=>window.bad===undefined')
    panel.get_by_label('Rechercher dans le document').fill('Newton');assert panel.get_by_text('2 occurrence(s)',exact=True).is_visible()
    content.fill('# Physique\nNewton\nÉdition locale.');panel.get_by_role('button',name='Préparer une analyse').click();assert 'Édition locale.' in page.locator('#prompt').input_value() and page.locator('.tool').count()==1
    page.locator('#prompt').fill('')
    with page.expect_download() as d:panel.get_by_role('button',name='Exporter le document',exact=True).click()
    assert d.value.suggested_filename=='cours.md' and Path(d.value.path()).read_text()==content.input_value()
    csv=Path(tmp)/'mesures.csv';csv.write_text('nom;mesure\n"A;B";12\n"C""D";15')
    picker.set_input_files(csv);page.wait_for_function("()=>document.querySelector('.tool select').value==='csv'")
    assert preview.locator('td').all_text_contents()==['nom','mesure','A;B','12','C"D','15']
    content.fill('a,b\n"invalide');assert preview.get_by_text('Guillemet CSV non fermé.').is_visible()
    content.fill('x,y\n1,2');fmt.select_option('json');content.fill('{"a":1}');assert '"a": 1' in preview.locator('pre').inner_text()
    bad=Path(tmp)/'bad.txt';bad.write_bytes(b'\xff');picker.set_input_files(bad);page.wait_for_timeout(150);assert content.input_value()=='{"a":1}'
    page.locator('[data-page=history]').click()
    with page.expect_download() as d:page.get_by_role('button',name='Sauvegarder le travail',exact=True).click()
    archive=Path(tmp)/'work.json';d.value.save_as(archive);data=json.loads(archive.read_text());assert data['records'][0]['state']['text']=='{"a":1}'
    page.close();page=browser.new_page();page.on('pageerror',lambda e:errors.append(str(e)));page.set_content(raw);page.locator('[data-page=history]').click();page.once('dialog',lambda d:d.accept());page.locator('#page input[type=file]').set_input_files(archive);page.get_by_role('button',name='Reprendre',exact=True).click();panel=page.locator('.tool').last
    assert panel.get_by_label('Contenu du document').input_value()=='{"a":1}' and panel.get_by_label('Format du document').input_value()=='json'
    assert not errors,errors;browser.close()
print('PASS: routage contextuel, import UTF-8, Markdown inerte, recherche, export fidèle, CSV cité, JSON, préparation sans envoi, refus UTF-8 invalide et restauration.')
