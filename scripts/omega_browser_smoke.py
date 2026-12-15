"""Real browser smoke against a temporary local server; no external accounts."""
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from playwright.sync_api import sync_playwright,expect

def main():
    with tempfile.TemporaryDirectory(prefix="omega-browser-") as tmp:
        with socket.socket() as s:
            s.bind(("127.0.0.1",0));port=s.getsockname()[1]
        root=f"http://127.0.0.1:{port}"
        env=os.environ|{"SP_DATABASE":str(Path(tmp)/"browser.sqlite")}
        with subprocess.Popen([sys.executable,"-m","uvicorn","super_professeur.main:app","--host","127.0.0.1","--port",str(port)],env=env) as server:
            try:
                for _ in range(100):
                    try:
                        with urllib.request.urlopen(root+"/ready",timeout=1) as response:
                            if response.status==200:break
                    except OSError:time.sleep(0.1)
                else:raise RuntimeError("Server readiness timeout")
                with sync_playwright() as p:
                    browser=p.chromium.launch()
                    page=browser.new_page(viewport={"width":800,"height":1280})
                    errors=[]
                    page.on("pageerror",lambda e:errors.append(str(e)))
                    page.goto(root+"/atelier")
                    expect(page.locator("#run")).to_be_disabled()
                    assert not errors,errors
                    expect(page.locator("#tool-shortcuts button")).to_have_count(13)
                    page.locator("#studio-theme").click()
                    expect(page.locator("html")).to_have_attribute("data-theme","light")
                    expect(page.locator("#studio-logo")).to_have_attribute("src","/atelier/brand/light.webp")
                    page.locator("#studio-theme").click()
                    expect(page.locator("html")).to_have_attribute("data-theme","dark")
                    expect(page.locator("#professional-home")).to_be_visible()
                    page.locator(".studio-nav [data-screen=instruments]").click()
                    page.locator("#tool-shortcuts button").nth(2).click()
                    expect(page.locator("#tool")).to_have_value("2")
                    for name,section in [("home","professional-home"),("professor","professional-professor"),("learning","professional-learning"),("library","professional-library"),("lab","professional-lab"),("design","professional-design"),("documents","studio-documents"),("history","professional-history"),("system","professional-system"),("update","professional-update"),("instruments","studio-instruments")]:
                        page.locator(f".studio-nav [data-screen={name}]").click()
                        expect(page.locator("#"+section)).to_be_visible()
                        expect(page.locator(f".studio-nav [data-screen={name}]")).to_have_attribute("aria-current","page")
                        assert not errors,errors
                    for width in (390,800,1280):
                        page.set_viewport_size({"width":width,"height":900})
                        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth+1"),width
                    page.set_viewport_size({"width":800,"height":1280})
                    page.locator("#username").fill("browserstudent")
                    page.locator("#password").fill("browser-test-password")
                    page.locator("#register").click()
                    expect(page.locator("#run")).to_be_enabled()
                    expect(page.locator("#login")).to_be_disabled()
                    page.locator(".studio-nav [data-screen=learning]").click()
                    page.locator("#learning-plan").click()
                    expect(page.locator("#learning-activities button").first).to_be_enabled()
                    page.locator("#learning-activities button").first.click()
                    expect(page.locator("#learning-answer")).to_be_enabled()
                    page.locator("#learning-hint").click()
                    expect(page.locator("#learning-feedback")).to_contain_text("Indice")
                    page.locator("#learning-answer").fill("0")
                    page.locator("#learning-check").click()
                    expect(page.locator("#learning-feedback")).to_contain_text("Réponse attendue")
                    page.locator(".studio-nav [data-screen=history]").click()
                    page.locator("#history-refresh").click()
                    expect(page.locator("#history-list .history-entry")).to_have_count(1)
                    expect(page.locator("#history-list")).to_contain_text("Assisté")
                    page.locator(".studio-nav [data-screen=system]").click()
                    page.locator("#system-refresh").click()
                    expect(page.locator("#system-metrics")).to_contain_text("RAM disponible")
                    expect(page.locator("#system-metrics")).to_contain_text("Fournisseur")
                    if page.locator("#budget-run").is_enabled():
                        page.locator("#budget-run").click()
                        expect(page.locator("#budget-result")).to_contain_text("Estimation")
                    page.locator(".studio-nav [data-screen=update]").click()
                    page.locator("#update-refresh").click()
                    expect(page.locator("#update-installed")).to_contain_text("Version du moteur :")
                    for width in (390,800,1280):
                        page.set_viewport_size({"width":width,"height":900})
                        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth+1"),width
                    page.set_viewport_size({"width":800,"height":1280})
                    page.locator(".studio-nav [data-screen=library]").click()
                    page.locator("#library-query").fill("énergie")
                    page.locator("#library-search").click()
                    expect(page.locator("#library-results article").first).to_be_visible()
                    page.locator("#library-results button").first.click()
                    expect(page.locator("#library-status")).to_contain_text("prérequis")
                    page.locator(".studio-nav [data-screen=instruments]").click()
                    page.locator("#instrument-search").fill("Taylor")
                    expect(page.locator("#tool-shortcuts button:visible")).to_have_count(1)
                    page.locator("#instrument-search").fill("")
                    page.locator(".studio-nav [data-screen=lab]").click()
                    page.locator("#lab-run").click()
                    expect(page.locator("#lab-report")).to_contain_text("Température")
                    page.locator(".studio-nav [data-screen=design]").click()
                    page.locator("#design-run").click()
                    expect(page.locator("#design-report")).to_contain_text("240000")
                    expect(page.locator("#design-angle")).to_be_enabled()
                    page.locator("#design-angle").fill("80")
                    page.locator("#design-play").click()
                    expect(page.locator("#design-play")).to_have_text("Arrêter")
                    page.locator(".studio-nav [data-screen=instruments]").click()
                    expect(page.locator("#design-play")).to_have_text("Animer")
                    angle=page.locator("#design-angle").input_value()
                    page.wait_for_timeout(150)
                    assert page.locator("#design-angle").input_value()==angle
                    page.locator(".studio-nav [data-screen=professor]").click()
                    page.locator("#professor-question").fill("Calcule 2+3*4")
                    page.locator("#professor-send").click()
                    expect(page.locator("#professor-thread .teacher")).to_contain_text("14")
                    page.locator("#professor-question").fill("Raconte une histoire imaginaire")
                    page.locator("#professor-send").click()
                    expect(page.locator("#professor-thread .teacher").last).to_contain_text("Je ne peux pas résoudre")
                    page.locator(".studio-nav [data-screen=instruments]").click()
                    for index,expected in [(0,("answer","9")),(1,("definite_integral","9")),(2,("unit","mm")),(3,("signed_volume_mm3","100000")),(4,("total_mass_g","30")),(5,("scope","finite_sequence_pattern_search")),(6,("kind","table_lesson")),(7,("status","completed")),(8,("status","completed")),(9,("exact_value","9")),(10,("geometry","open_rectangular_tube")),(11,("time_constant_s","1")),(12,("finite_data_uniqueness_refuted",True))]:
                        page.locator("#tool").select_option(str(index))
                        page.locator("#run").click()
                        expect(page.locator("#run")).to_be_enabled(timeout=15000)
                        value=json.loads(page.locator("#output").inner_text())
                        assert value[expected[0]]==expected[1],(index,value)
                    page.locator("#tool").select_option("10")
                    page.locator("#run").click()
                    expect(page.locator("#mesh-angle")).to_be_enabled(timeout=15000)
                    page.locator("#mesh-angle").fill("80")
                    page.locator(".studio-nav [data-screen=documents]").click()
                    page.locator("#doc-title").fill("Mesures")
                    page.locator("#doc-kind").select_option("table")
                    page.locator("#doc-content").fill('[["2","3","=A1+B1"]]')
                    page.locator("#grid-open").click()
                    page.get_by_label("A1",exact=True).fill("4")
                    page.locator("#grid-apply").click()
                    page.locator("#sheet-run").click()
                    expect(page.locator("#sheet-output td").last).to_have_text("7")
                    page.locator("#doc-content").fill('[["2","3","=A1+B1"],["4","5","=A2+B2"]]')
                    page.locator("#sheet-run").click()
                    expect(page.locator("#sheet-plot")).to_be_enabled()
                    page.locator("#sheet-plot").click()
                    expect(page.locator("#sheet-chart-status")).to_contain_text("2 valeurs")
                    page.locator("#project-save").click()
                    expect(page.locator("#workspace-status")).to_have_text("Enregistré · version 1")
                    page.locator("#doc-content").fill('[["6","3","=A1+B1"]]')
                    page.locator("#project-save").click()
                    expect(page.locator("#workspace-status")).to_have_text("Enregistré · version 2")
                    page.locator("#logout").click()
                    expect(page.locator("#login")).to_be_enabled()
                    expect(page.locator("#run")).to_be_disabled()
                    expect(page.locator("#output")).to_be_empty()
                    expect(page.locator("#professor-thread")).to_be_empty()
                    expect(page.locator("#library-results")).to_be_empty()
                    expect(page.locator("#learning-activities")).to_be_empty()
                    expect(page.locator("#sheet-chart-status")).to_be_empty()
                    expect(page.locator("#history-list")).to_be_empty()
                    expect(page.locator("#system-metrics")).to_be_empty()
                    expect(page.locator('#doc-content')).to_have_value('')
                    assert not errors,errors
                    browser.close()
                print("Thirteen tools, mesh rotation, editable grid and session lifecycle passed.")
            finally:
                server.terminate()
                try:server.wait(timeout=5)
                except subprocess.TimeoutExpired:server.kill();server.wait()
if __name__=="__main__":main()
