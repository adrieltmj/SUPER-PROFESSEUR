"""Exercise routing and proposal validation in Chromium, no real provider."""
from pathlib import Path
import os
from playwright.sync_api import sync_playwright

raw=(Path(__file__).resolve().parents[1]/'super_professeur/professeur_ui.html').read_text()
CASES=[('Qui était Isaac Newton ?', 'dialogue'),('Explique la loi de Newton','dialogue'),('Explique la loi de Newton avec un tableau','newton'),('Calcule 6*7','calculator'),('Calcule 6*7 sans calculatrice','dialogue'),('Qu’est-ce qu’une dérivée ?','dialogue'),('Calcule la dérivée de f(x) = x^3','symbolic'),('Quel est le rôle du cœur humain ?','dialogue'),('Montre un modèle 3D du cœur humain','heart'),('Montre un cube en 3D','geometry'),('Explique la géométrie 3D','dialogue'),('Ouvre un éditeur de code','editor'),('Qu’est-ce qu’un éditeur de code ?','dialogue'),('Ouvre un tableau blanc','whiteboard'),('Tableau de mesures','table'),('Moyenne de 2, 4, 6','table'),('Montre un cube en 3D sans outil','dialogue'),('Ouvre un tableau blanc et une calculatrice','dialogue'),('Calcule 2+2, texte uniquement','dialogue'),('Explique les statistiques','dialogue')]
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=os.getenv('CHROMIUM_EXECUTABLE','/usr/bin/chromium'),args=['--no-sandbox'])
    page=browser.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)));page.set_content(raw)
    for q,expected in CASES:
        assert page.evaluate('(q)=>planInstrument(q).kind',q)==expected,q
    assert page.evaluate("()=>planInstrument('Et pour x^4 ?', {kind:'symbolic'})")=={'kind':'symbolic','expression':'x^4'}
    assert page.evaluate("()=>planInstrument('Et pour x^4 ?', {kind:'dialogue'}).kind")=='dialogue'
    proposals=[('Calcule sans outil',{'kind':'calculator','expression':'2+2'}),('Test',{'kind':'execute','expression':''}),('Test',{'kind':'calculator','expression':'alert(1)'}),('Test',{'kind':'symbolic','expression':'x^^2'}),('Test',{'kind':'heart','expression':'x'}),('Test',{'kind':'symbolic','expression':''})]
    for q,t in proposals:assert page.evaluate('([q,t])=>acceptProposal(q,t)',[q,t]) is None
    assert page.evaluate("()=>acceptProposal('Test',{kind:'calculator',expression:'6*7'})")['kind']=='calculator'
    def ask(q):page.locator('#prompt').fill(q);page.locator('#send').click()
    ask('Moyenne de 2, 4, 6');assert 'Moyenne : 4' in page.locator('.tool pre').inner_text();assert page.locator('.tool textarea').input_value()=='2\n4\n6'
    page.locator('#new').click();ask('Calcule la dérivée de f(x) = x^3');ask('Et pour x^4 ?');assert page.locator('.calc-output').last.inner_text()=='f′(x) = 4 × x^3'
    page.locator('#new').click();ask('Qui était Isaac Newton ?');assert page.locator('.tool').count()==0
    assert not errors,errors;browser.close()
print('PASS: 20 intentions, 2 suivis contextuels, 7 décisions de proposition, 3 scénarios interactifs, aucune erreur JavaScript.')
