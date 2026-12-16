"""Chromium checks for the new guided practice panel and archive replay."""
import json, os, tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright
raw=(Path(__file__).resolve().parents[1]/'super_professeur/professeur_ui.html').read_text()
with tempfile.TemporaryDirectory() as tmp, sync_playwright() as p:
    browser=p.chromium.launch(executable_path=os.getenv('CHROMIUM_EXECUTABLE','/usr/bin/chromium'),args=['--no-sandbox'])
    page=browser.new_page(accept_downloads=True);errors=[];page.on('pageerror',lambda e:errors.append(str(e)));page.set_content(raw)
    assert page.locator('.tool').count()==0
    for q in ['Démarre un parcours sur les pourcentages','Lance des exercices de mathématiques','Ouvre un cours sur le débit']:
        assert page.evaluate('(q)=>planInstrument(q).kind',q)=='classroom',q
    assert page.evaluate("()=>planInstrument('Explique les pourcentages').kind")=='dialogue'
    assert page.evaluate("()=>planInstrument('Démarre un parcours sur les pourcentages sans outil').kind")=='dialogue'
    assert page.evaluate("()=>classroomCorrect('3,03',303,100)&&classroomCorrect('303/100',303,100)&&!classroomCorrect('3',303,100)&&!classroomCorrect('1/0',303,100)")
    assert page.evaluate("()=>Object.keys(classroomFamilies).every(f=>Array.from({length:3},(_,i)=>classroomExercise(f,999,i)).every(x=>x[0].length>0))")
    page.locator('#prompt').fill('Démarre un parcours sur les pourcentages');page.locator('#send').click();panel=page.locator('.tool').last
    assert panel.get_by_text('Diagnostic',exact=False).is_visible()
    def answer(x):
        panel.locator('input').fill(x);panel.get_by_role('button',name='Vérifier',exact=True).click()
    answer('4');assert panel.get_by_text('Réessaie',exact=False).is_visible()
    panel.get_by_role('button',name='Indice',exact=True).click();assert panel.get_by_role('button',name='Indice',exact=True).is_disabled()
    answer('3,03');assert panel.get_by_text('Entraînement',exact=False).is_visible()
    panel.get_by_role('button',name='Solution',exact=True).click();assert panel.get_by_text('Transfert',exact=False).is_visible()
    answer('6.15');assert panel.get_by_text('Parcours terminé',exact=False).is_visible();assert panel.get_by_text('1/3',exact=False).is_visible()
    page.locator('[data-page=history]').click()
    with page.expect_download() as d:page.get_by_role('button',name='Sauvegarder le travail',exact=True).click()
    path=Path(tmp)/'work.json';d.value.save_as(path);data=json.loads(path.read_text());assert len(data['records'][0]['state']['events'])==5
    page.close();page=browser.new_page();page.on('pageerror',lambda e:errors.append(str(e)));page.set_content(raw)
    page.locator('[data-page=history]').click();page.once('dialog',lambda d:d.accept());page.locator('#page input[type=file]').set_input_files(path);page.get_by_role('button',name='Reprendre',exact=True).click();panel=page.locator('.tool').last
    assert panel.get_by_text('Parcours terminé',exact=False).is_visible();assert panel.get_by_text('1/3',exact=False).is_visible()
    panel.get_by_role('button',name='Nouvelle variante').click();assert panel.get_by_text('Variante 1',exact=False).is_visible()
    assert page.evaluate("()=>!validState('classroom',{family:'flow',seed:0,events:[{action:'hint'},{action:'hint'}]})")
    page.evaluate("""()=>{window.fetch=async(url,opts)=>{if(url==='/auth/login')return {ok:true,json:async()=>({access_token:'fixture-token'})};if(url==='/v1/professeur/v7/athena/guided')throw Error('wrong route');if(url==='/v1/sapiens/v7/athena/guided'){if(opts.headers.Authorization!=='Bearer fixture-token')throw Error('missing bearer');const data=JSON.parse(opts.body);if(data.family!=='flow'||data.seed!==0||data.events.length!==0)throw Error('unexpected request');return {ok:true,json:async()=>({outcomes:[],question:'Une conduite débite 101 litres par minute pendant 3 minutes. Quel volume en litres ?'})}}throw Error('unexpected path '+url)}}""")
    page.locator('#account').click();page.locator('#username').fill('fixture');page.locator('#password').fill('fixture-password');page.locator('#login').click();page.locator('#auth').wait_for(state='hidden')
    page.locator('#prompt').fill('Ouvre un cours sur le débit');page.locator('#send').click();panel=page.locator('.tool').last
    panel.get_by_role('button',name='Contrôler avec ATHENA serveur').click();panel.get_by_text('Historique recalculé par ATHENA serveur',exact=False).wait_for()
    assert not errors,errors;browser.close()
print('PASS: classroom routing, seven exercise families, exact rational grading, hint/retry/reveal/transfer, next variant, archive restoration and invalid history refusal, authenticated ATHENA request (simulated API).')
