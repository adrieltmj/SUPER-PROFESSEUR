"""Chromium: image decoding, measurement, export, invalid input and archives."""
import json, os, tempfile
from pathlib import Path
from PIL import Image
from playwright.sync_api import sync_playwright
raw=(Path(__file__).resolve().parents[1]/'super_professeur/professeur_ui.html').read_text()
with tempfile.TemporaryDirectory() as tmp, sync_playwright() as p:
    root=Path(tmp); png=root/'test.png'; im=Image.new('RGB',(20,20));im.paste((255,255,255),(10,0,20,20));im.save(png)
    jpeg=root/'test.jpg';im.save(jpeg)
    browser=p.chromium.launch(executable_path=os.getenv('CHROMIUM_EXECUTABLE','/usr/bin/chromium'),args=['--no-sandbox'])
    page=browser.new_page(viewport={'width':1000,'height':900},accept_downloads=True); errors=[];page.on('pageerror',lambda e:errors.append(str(e)));page.set_content(raw)
    assert page.locator('.tool').count()==0
    for q,k in [('Analyse une image','vision'),('Importe une photo','vision'),('Explique la photographie','dialogue'),('Analyse une image sans outil','dialogue')]:assert page.evaluate('(q)=>planInstrument(q).kind',q)==k
    page.locator('#prompt').fill('Analyse une image');page.locator('#send').click();panel=page.locator('.tool').last;picker=panel.get_by_label('Importer une image');canvas=panel.get_by_label('Image à examiner')
    picker.set_input_files(jpeg);panel.get_by_text('Image importée localement.',exact=False).wait_for();assert '20 × 20' in panel.locator('pre').inner_text()
    picker.set_input_files(png);page.wait_for_function("()=>document.querySelector('.vision-metrics').textContent.includes('test.png')");assert '127.50' in panel.locator('pre').inner_text()
    panel.get_by_role('button',name='Zoom +',exact=True).click();panel.get_by_role('button',name='Zoom +',exact=True).click();assert canvas.get_attribute('width')=='40'
    canvas.click(position={'x':5,'y':5});canvas.click(position={'x':11,'y':13});assert panel.get_by_text('Distance : 5.00 px (copie)',exact=True).is_visible()
    panel.get_by_label('Longueur d’un pixel de la copie (facultatif)').fill('2');assert '10.0000 mm' in panel.get_by_text('Distance :',exact=False).inner_text()
    panel.get_by_role('button',name='Niveaux de gris',exact=True).click();view=canvas.evaluate('(c)=>c.toDataURL()')
    bad=root/'bad.png';bad.write_bytes(b'not an image');picker.set_input_files(bad);panel.get_by_text('Image PNG ou JPEG non reconnue.').wait_for();assert canvas.evaluate('(c)=>c.toDataURL()')==view
    huge=root/'huge.png';payload=bytearray(png.read_bytes());payload[16:20]=(5000).to_bytes(4,'big');huge.write_bytes(payload);picker.set_input_files(huge);panel.get_by_text('Dimensions maximales : 4096 × 4096 px.').wait_for()
    with page.expect_download() as d:panel.get_by_role('button',name='Exporter la vue PNG').click()
    assert Image.open(d.value.path()).size==(40,40)
    page.locator('[data-page=history]').click()
    with page.expect_download() as d:page.get_by_role('button',name='Sauvegarder le travail',exact=True).click()
    archive=root/'work.json';d.value.save_as(archive);data=json.loads(archive.read_text());assert data['records'][0]['state']['points']==[[2,2],[5,6]]
    page.close();page=browser.new_page();page.on('pageerror',lambda e:errors.append(str(e)));page.set_content(raw);page.locator('[data-page=history]').click();page.once('dialog',lambda d:d.accept());page.locator('#page input[type=file]').set_input_files(archive);page.get_by_role('button',name='Reprendre',exact=True).click();panel=page.locator('.tool').last;assert panel.get_by_label('Image à examiner').evaluate('(c)=>c.toDataURL()')==view
    assert '10.0000 mm' in panel.get_by_text('Distance :',exact=False).inner_text()
    panel.get_by_role('button',name='Retirer l’image').click();assert panel.get_by_text('Aucune image.',exact=True).is_visible()
    assert not errors,errors;browser.close()
print('PASS: PNG/JPEG, luminance, zoom, calibration, export PNG, invalid/oversized input, exact archive restoration, clear, no JS errors.')
