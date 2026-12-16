"""Numerical reference checks and real browser integration, no remote compute."""
import json, math, os, tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright
raw=(Path(__file__).resolve().parents[1]/'super_professeur/professeur_ui.html').read_text()
with tempfile.TemporaryDirectory() as tmp,sync_playwright() as p:
    browser=p.chromium.launch(executable_path=os.getenv('CHROMIUM_EXECUTABLE','/usr/bin/chromium'),args=['--no-sandbox'])
    page=browser.new_page(viewport={'width':800,'height':1000},accept_downloads=True);errors=[];page.on('pageerror',lambda e:errors.append(str(e)));page.set_content(raw)
    assert page.locator('.tool').count()==0
    refs={'projectile':[400/9.81,100/9.81,20*math.sqrt(2)/9.81], 'pendulum':[2*math.pi/math.sqrt(9.81),math.sqrt(9.81)/(2*math.pi)],'rc':[.1,5*(1-math.exp(-1)),.00125],'dilution':[.2,.05],'beam':[1000*8/(48*200e9*1000e-8)*1000,500,500],'gas':[8.314462618*30,8.314462618*15]}
    for kind,ref in refs.items():
        r=page.evaluate('(k)=>scienceRun(k,Object.fromEntries(scienceModels[k].fields.map(f=>[f[0],f[2]])))',kind)
        assert len(r['points'])==101
        assert all(math.isclose(v[1],e,rel_tol=1e-10,abs_tol=1e-12) for v,e in zip(r['results'],ref,strict=True)),kind
        assert all(math.isfinite(v) for point in r['points'] for v in point)
    for q,kind in [('Simule un projectile','science'),('Simulation du pendule','science'),('Simule un circuit RC','science'),('Simulation de dilution','science'),('Simule une poutre','science'),('Simulation de gaz parfait','science'),('Explique un pendule','dialogue'),('Simule un projectile sans outil','dialogue')]:
        assert page.evaluate('(q)=>planInstrument(q).kind',q)==kind,q
    for kind,values in [('dilution',{'c':1,'v':50,'vf':10}),('beam',{'f':10000000,'l':100,'e':1,'i':1}),('pendulum',{'length':1,'angle':30}),('rc',{'r':0,'c':100,'u':5})]:
        assert not page.evaluate('([model,values])=>scienceValid({model,values})',[kind,values])
    page.locator('#prompt').fill('Simule un projectile');page.locator('#send').click();tool=page.locator('.tool').last
    tool.get_by_label('Vitesse initiale (m/s)').fill('30');assert 'Portée (m) : 91.7431193' in tool.locator('pre').inner_text()
    with page.expect_download() as d:tool.get_by_role('button',name='Exporter les données CSV').click()
    assert len(Path(d.value.path()).read_text().splitlines())==102
    tool.get_by_label('Modèle scientifique').select_option('dilution');tool.get_by_label('Volume final (mL)').fill('10');assert 'Le volume final' in tool.locator('pre').inner_text() and not tool.locator('canvas').is_visible()
    tool.get_by_label('Volume final (mL)').fill('500');assert 'Concentration finale (mol/L) : 0.1' in tool.locator('pre').inner_text()
    page.locator('[data-page=history]').click()
    with page.expect_download() as d:page.get_by_role('button',name='Sauvegarder le travail',exact=True).click()
    f=Path(tmp)/'work.json';d.value.save_as(f);assert json.loads(f.read_text())['records'][0]['state']['values']['vf']==500
    page.close();page=browser.new_page(viewport={'width':390,'height':844});page.on('pageerror',lambda e:errors.append(str(e)));page.set_content(raw)
    page.locator('#menuBtn').click();page.locator('[data-page=history]').click();page.once('dialog',lambda d:d.accept());page.locator('#page input[type=file]').set_input_files(f);page.get_by_role('button',name='Reprendre',exact=True).click();assert 'Concentration finale (mol/L) : 0.1' in page.locator('.tool pre').inner_text()
    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
    page.locator('#menuBtn').click();page.locator('[data-page=settings]').click();page.get_by_label('Taille du texte').select_option('xl');page.get_by_label('Contraste renforcé').check();assert page.evaluate('document.documentElement.dataset.readsize')=='xl';assert page.evaluate('document.documentElement.dataset.contrast')=='high'
    page.keyboard.press('Alt+n');assert page.locator('#welcome').is_visible();page.locator('#prompt').fill('Calcule 2+2');page.keyboard.press('Control+Enter');assert page.locator('.calc-output').inner_text()=='4'
    assert not errors,errors;browser.close()
print('PASS: 6 reference models, 606 finite points, 8 routing cases, 4 invalid domains, CSV, work restoration, mobile viewport, contrast, text sizing, keyboard; no JS errors.')
