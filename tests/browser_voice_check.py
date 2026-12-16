"""Chromium integration with controlled Web Speech doubles; no audio/device test."""
import os
from pathlib import Path
from playwright.sync_api import sync_playwright
raw=(Path(__file__).resolve().parents[1]/'super_professeur/professeur_ui.html').read_text()
stub=r'''
window.voiceCalls=[];window.micCalls=[];window.lastUtterance=null;window.lastMic=null;
Object.defineProperty(window,'speechSynthesis',{configurable:true,value:{getVoices:()=>[{lang:'fr-FR',localService:false},{lang:'fr-FR',localService:true},{lang:'en-US',localService:true}],speak:u=>{window.lastUtterance=u;voiceCalls.push(['speak',u.text,u.voice.localService,u.lang,u.rate])},cancel:()=>voiceCalls.push(['cancel']),pause:()=>voiceCalls.push(['pause']),resume:()=>voiceCalls.push(['resume'])}});
window.SpeechSynthesisUtterance=class{constructor(text){this.text=text}};
window.SpeechRecognition=class{constructor(){window.lastMic=this}start(){micCalls.push(['start',this.lang,this.continuous])}stop(){micCalls.push(['stop'])}abort(){micCalls.push(['abort'])}};
'''
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=os.getenv('CHROMIUM_EXECUTABLE','/usr/bin/chromium'),args=['--no-sandbox'])
    page=browser.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)));page.set_content(raw);page.evaluate('()=>{'+stub+'}')
    def ask(q):page.locator('#prompt').fill(q);page.locator('#send').click()
    assert page.locator('.voice-controls').count()==0
    ask('Calcule 2+2');page.get_by_role('button',name='Écouter',exact=True).click();assert page.evaluate('voiceCalls.at(-1)[2]') is True
    page.get_by_role('button',name='Pause',exact=True).click();assert page.evaluate('voiceCalls.at(-1)[0]')=='pause'
    page.get_by_role('button',name='Reprendre la lecture',exact=True).click();assert page.evaluate('voiceCalls.at(-1)[0]')=='resume'
    page.get_by_role('button',name='Arrêter',exact=True).click();assert page.evaluate('voiceCalls.at(-1)[0]')=='cancel'
    page.evaluate('lastUtterance.onend()');assert page.get_by_role('button',name='Écouter',exact=True).is_visible()
    page.once('dialog',lambda d:d.dismiss());page.locator('#micBtn').click();assert page.evaluate('micCalls.length')==0
    page.once('dialog',lambda d:d.accept());page.locator('#micBtn').click();assert page.locator('#micBtn').get_attribute('aria-pressed')=='true'
    page.evaluate("lastMic.onresult({resultIndex:0,results:[Object.assign([{transcript:'Calcule 8 fois 4'}],{isFinal:true})]})")
    assert page.locator('#prompt').input_value()=='Calcule 8 fois 4' and page.locator('.message.user').count()==1
    page.locator('#micBtn').click();assert page.evaluate('micCalls.at(-1)[0]')=='stop';page.evaluate('lastMic.onend()');assert page.locator('#micBtn').get_attribute('aria-pressed')=='false'
    page.once('dialog',lambda d:d.accept());page.locator('#micBtn').click();page.locator('#new').click();assert page.evaluate('micCalls.at(-1)[0]')=='abort'
    page.evaluate("lastMic.onresult({resultIndex:0,results:[Object.assign([{transcript:'ancien résultat'}],{isFinal:true})]})");assert page.locator('#prompt').input_value()==''
    page.once('dialog',lambda d:d.accept());page.locator('#micBtn').click();page.evaluate("lastMic.onerror({error:'not-allowed'})");assert page.locator('#micBtn').get_attribute('aria-pressed')=='false'
    page.locator('[data-page=settings]').click();page.get_by_label('Langue vocale').select_option('en-US');page.get_by_label('Vitesse de lecture').fill('1.2');page.get_by_label('Vitesse de lecture').press('Tab');page.get_by_label('Lire automatiquement les nouvelles réponses').check()
    page.locator('#new').click();ask('Calcule 4*5');assert page.evaluate('voiceCalls.at(-1).slice(2)')==[True,'en-US',1.2]
    page.locator('#new').click();assert page.evaluate('voiceCalls.at(-1)[0]')=='cancel'
    page.evaluate("speechSynthesis.getVoices=()=>[{lang:'en-US',localService:false}]");ask('Calcule 7*6');assert 'Aucune voix locale' in page.locator('#error').inner_text()
    page.evaluate('voiceReset()');assert page.evaluate('voiceLanguage')=='fr-FR' and not page.evaluate('voiceAuto')
    assert page.evaluate("()=>voiceChunks('a'.repeat(399)+'😀'+'b'.repeat(500)).join('')==='a'.repeat(399)+'😀'+'b'.repeat(500)")
    assert not errors,errors;browser.close()
print('PASS: Web Speech doubles; local voice only, consent, final dictation without send, stop/pause/resume, stale callbacks, error, auto-read settings, session reset, chunking.')
