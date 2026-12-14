"""Actual Chromium interaction tests, optional in the ordinary CPU test suite.

Run the dedicated browser workflow; no model weights, GPU, or paid inference.
The experimental provider here is a test double, not LOGOS V3 itself.
"""
import socket
import threading
import time

import pytest
import uvicorn

pw=pytest.importorskip("playwright.sync_api")
from super_professeur.contracts import ModelResponse
from super_professeur.logos_omega_teaching_api import create_app
from super_professeur.logos_v3_provider import PROVIDER

class MockV3:
    def __init__(self):
        self.calls=0
    async def generate(self,request):
        self.calls+=1
        return ModelResponse("<img src=x onerror=alert(1)> Test draft",PROVIDER)

@pytest.fixture
def serve():
    servers=[]
    def start(provider=None):
        sock=socket.socket(socket.AF_INET,socket.SOCK_STREAM)
        sock.bind(("127.0.0.1",0))
        sock.listen(128)
        port=sock.getsockname()[1]
        server=uvicorn.Server(uvicorn.Config(create_app(experimental_provider=provider),
                              host="127.0.0.1",port=port,log_level="error",access_log=False))
        thread=threading.Thread(target=server.run,kwargs={"sockets":[sock]},daemon=True)
        servers.append((server,thread,sock))
        thread.start()
        deadline=time.monotonic()+15
        while not server.started and thread.is_alive() and time.monotonic()<deadline:
            time.sleep(.05)
        assert server.started
        return f"http://127.0.0.1:{port}/"
    yield start
    for server,thread,sock in reversed(servers):
        server.should_exit=True
        thread.join(10)
        sock.close()
        assert not thread.is_alive()

@pytest.fixture
def page():
    with pw.sync_playwright() as p:
        browser=p.chromium.launch(headless=True)
        context=browser.new_context(viewport={"width":800,"height":1280},has_touch=True,is_mobile=True)
        page=context.new_page()
        page.set_default_timeout(12000)
        errors=[]
        page.on("pageerror",lambda exc: errors.append(str(exc)))
        yield page
        context.close()
        browser.close()
        assert not errors,errors

def test_tablet_symbolic_learning_workflow(page,serve):
    page.goto(serve())
    pw.expect(page.locator("#model-status")).to_contain_text("non connecté")
    pw.expect(page.locator("#experimental")).to_be_hidden()
    page.locator("#ask").click()
    pw.expect(page.locator("#question-result")).to_contain_text("Calcul symbolique vérifié")
    pw.expect(page.locator("#question-result pre").first).to_have_text("3")
    page.locator("#question").fill("What is photosynthesis?")
    page.locator("#ask").click()
    pw.expect(page.locator("#question-result")).to_contain_text("Aucune réponse inventée")
    page.locator("#lang").select_option("en")
    pw.expect(page.locator("html")).to_have_attribute("lang","en")
    page.locator("#topic").select_option("3")
    page.locator("#level").select_option("2")
    page.locator("#start").click()
    lesson=page.locator("#lessons article").first
    pw.expect(lesson).to_be_visible()
    lesson.locator("summary").click()
    pw.expect(lesson.locator("details")).to_have_attribute("open","")
    lesson.locator("input").fill("not a number")
    lesson.get_by_role("button",name="Check",exact=True).click()
    pw.expect(lesson.locator("output")).to_contain_text("Try again")
    pw.expect(lesson.locator(".adaptive-feedback")).to_contain_text("Write an exact value")
    pw.expect(lesson.locator("output pre")).to_have_count(0)
    lesson.get_by_role("button",name="Show solution",exact=True).click()
    pw.expect(lesson.locator("output pre")).to_be_visible()
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")

def test_experimental_draft_requires_explicit_consent_and_text_rendering(page,serve):
    provider=MockV3()
    page.goto(serve(provider))
    panel=page.locator("#experimental")
    pw.expect(panel).to_be_visible()
    pw.expect(page.locator("#model-status")).to_contain_text("non certifié")
    button=page.locator("#draft-ask")
    pw.expect(button).to_be_disabled()
    page.locator("#draft-question").fill("Explique les fractions.")
    page.locator("#ask").click()
    pw.expect(page.locator("#question-result pre").first).to_have_text("3")
    assert provider.calls==0
    page.locator("#draft-consent").check()
    pw.expect(button).to_be_enabled()
    button.click()
    pw.expect(page.locator("#draft-result")).to_contain_text("Réponse expérimentale non vérifiée")
    pw.expect(page.locator("#draft-result pre")).to_have_text("<img src=x onerror=alert(1)> Test draft")
    pw.expect(page.locator("#draft-result img")).to_have_count(0)
    assert provider.calls==1
    page.locator("#lang").select_option("en")
    pw.expect(page.locator("#draft-consent")).not_to_be_checked()
    pw.expect(button).to_be_disabled()
    pw.expect(page.locator("#draft-result")).to_be_empty()


def test_revoked_consent_discards_inflight_draft_even_after_reconsent(page,serve):
    import asyncio
    class DelayedV3(MockV3):
        def __init__(self):
            super().__init__()
            self.started=threading.Event()
            self.release=threading.Event()
        async def generate(self,request):
            self.calls+=1
            if self.calls==1:
                self.started.set()
                if not await asyncio.to_thread(self.release.wait,10):
                    raise RuntimeError("Test synchronization timeout")
            return ModelResponse("Draft "+str(self.calls),PROVIDER)
    provider=DelayedV3()
    page.goto(serve(provider))
    consent=page.locator("#draft-consent")
    button=page.locator("#draft-ask")
    result=page.locator("#draft-result")
    pw.expect(page.locator("#experimental")).to_be_visible()
    page.locator("#draft-question").fill("Explique les fractions.")
    consent.check()
    button.click()
    try:
        assert provider.started.wait(5)
        consent.uncheck()
        pw.expect(result).to_be_empty()
        consent.check()
        pw.expect(button).to_be_disabled()
    finally:
        provider.release.set()
    pw.expect(button).to_be_enabled()
    pw.expect(result).to_be_empty()
    button.click()
    pw.expect(result.locator("pre")).to_have_text("Draft 2")
    consent.uncheck()
    pw.expect(result).to_be_empty()
    pw.expect(button).to_be_disabled()
    assert provider.calls==2


def test_pedagogical_trace_visible_in_both_languages(page,serve):
    page.goto(serve())
    page.locator("#ask").click()
    trace=page.locator(".pedagogical-trace")
    pw.expect(trace).to_contain_text("Méthode expliquée")
    pw.expect(trace).to_contain_text("11 − 2 = 9")
    pw.expect(trace).to_contain_text("9 ÷ 3 = 3")
    page.locator("#lang").select_option("en")
    page.locator("#question").fill("What number x satisfies 7x - 11 = -32?")
    page.locator("#ask").click()
    pw.expect(trace).to_contain_text("Explained method")
    pw.expect(trace).to_contain_text("Divide both sides")
    pw.expect(page.locator("#question-result pre").first).to_have_text("-3")
    page.locator("#question").fill("What is photosynthesis?")
    page.locator("#ask").click()
    pw.expect(trace).to_have_count(0)


def test_progression_from_three_distinct_unassisted_answers(page,serve):
    from super_professeur.logos_omega_teaching_api import _bank
    from super_professeur.logos_omega_system import explain
    page.goto(serve())
    page.locator("#lang").select_option("en")
    page.locator("#topic").select_option("1")
    page.locator("#level").select_option("2")
    page.locator("#count").select_option("3")
    page.locator("#start").click()
    cards=page.locator("#lessons article")
    pw.expect(cards).to_have_count(3)
    rows=explain("arithmetic mean",language="en",level=2,examples=3)["lessons"]
    for i,row in enumerate(rows):
        card=cards.nth(i)
        card.locator("input").fill(_bank()[row["id"]]["expected"])
        card.get_by_role("button",name="Check",exact=True).click()
        pw.expect(card.locator("output")).to_contain_text("Correct.")
    result=page.locator("#progression")
    pw.expect(result).to_contain_text("Recommended level: 3")
    plan=result.locator(".review-plan")
    pw.expect(plan).to_contain_text("Spaced review plan")
    pw.expect(plan.locator("li")).to_have_count(3)
    pw.expect(plan.locator("li").first).to_contain_text("3 exercises at level 2")
    pw.expect(plan).to_contain_text("no automatic reminders or retention measurement")
    result.get_by_role("button",name="Use recommended level").click()
    pw.expect(page.locator("#level")).to_have_value("3")
    page.locator("#lang").select_option("fr")
    pw.expect(result).to_be_empty()


def test_new_practice_batches_and_language_switch_do_not_repeat(page,serve):
    from super_professeur.logos_omega_teaching_api import _bank
    from super_professeur.logos_omega_system import explain
    page.goto(serve())
    page.locator("#lang").select_option("en")
    page.locator("#topic").select_option("1")
    page.locator("#level").select_option("2")
    page.locator("#count").select_option("3")
    page.locator("#start").click()
    cards=page.locator("#lessons article")
    pw.expect(cards).to_have_count(3)
    initial=explain("arithmetic mean",language="en",level=2,examples=3)["lessons"]
    first=cards.locator(":scope > p").all_text_contents()
    seen={_bank()[r["id"]]["canonical_problem_id"] for r in initial}
    page.locator("#start").click()
    expected=explain("arithmetic mean",language="en",level=2,examples=3,exclude_problem_ids=seen)["lessons"]
    pw.expect(cards.first.locator(":scope > p")).to_have_text("1. "+expected[0]["question"])
    assert not set(first)&set(cards.locator(":scope > p").all_text_contents())
    seen.update(_bank()[r["id"]]["canonical_problem_id"] for r in expected)
    page.locator("#lang").select_option("fr")
    page.locator("#start").click()
    expected_fr=explain("moyenne arithmétique",language="fr",level=2,examples=3,exclude_problem_ids=seen)["lessons"]
    pw.expect(cards.first.locator(":scope > p")).to_have_text("1. "+expected_fr[0]["question"])


def test_consolidation_summary_and_fresh_same_level_practice(page,serve):
    from fractions import Fraction
    from super_professeur.logos_omega_teaching_api import _bank
    from super_professeur.logos_omega_system import explain
    page.goto(serve())
    page.locator("#lang").select_option("en")
    page.locator("#topic").select_option("1")
    page.locator("#level").select_option("2")
    page.locator("#count").select_option("1")
    page.locator("#start").click()
    cards=page.locator("#lessons article")
    row=explain("arithmetic mean",language="en",level=2,examples=1)["lessons"][0]
    first="1. "+row["question"]
    pw.expect(cards.first.locator(":scope > p")).to_have_text(first)
    wrong=str(sum(map(Fraction,_bank()[row["id"]]["parameters"])))
    cards.first.locator("input").fill(wrong)
    cards.first.get_by_role("button",name="Check",exact=True).click()
    recap=page.locator("#progression")
    pw.expect(recap).to_contain_text("Practice summary")
    pw.expect(recap).to_contain_text("Possible review focus")
    pw.expect(recap.locator(".review-plan li")).to_have_count(3)
    pw.expect(recap).to_contain_text("Check whether you divided the sum")
    pw.expect(recap).to_contain_text("Not enough unassisted")
    recap.get_by_role("button",name="New practice at the same level").click()
    pw.expect(cards.first.locator(":scope > p")).not_to_have_text(first)
    pw.expect(page.locator("#level")).to_have_value("2")
    pw.expect(recap).to_be_empty()


def test_autonomy_comparison_uses_fresh_batches(page,serve):
    from super_professeur.logos_omega_teaching_api import _bank
    from super_professeur.logos_omega_system import explain
    page.goto(serve())
    page.locator("#lang").select_option("en")
    page.locator("#topic").select_option("1")
    page.locator("#level").select_option("2")
    page.locator("#count").select_option("3")
    page.locator("#start").click()
    cards=page.locator("#lessons article")
    first=explain("arithmetic mean",language="en",level=2,examples=3)["lessons"]
    seen={_bank()[r["id"]]["canonical_problem_id"] for r in first}
    second=explain("arithmetic mean",language="en",level=2,examples=3,exclude_problem_ids=seen)["lessons"]
    for rows in (first,second):
        pw.expect(cards.first.locator(":scope > p")).to_have_text("1. "+rows[0]["question"])
        for i,row in enumerate(rows):
            card=cards.nth(i)
            card.locator("input").fill(_bank()[row["id"]]["expected"])
            card.get_by_role("button",name="Check",exact=True).click()
            pw.expect(card.locator("output")).to_contain_text("Correct.")
        pw.expect(page.locator("#progression .practice-summary")).to_be_visible()
        if rows is first:
            page.get_by_role("button",name="New practice at the same level").click()
    pw.expect(page.locator(".autonomy-comparison")).to_contain_text("3/3 → 3/3")
    pw.expect(page.locator(".autonomy-comparison")).to_contain_text("not proof of lasting mastery")


def test_professor_workspace_tools(page,serve):
    page.goto(serve())
    page.locator('a[href="/workspace"]').click()
    pw.expect(page.locator("h1")).to_have_text("Les outils du professeur")
    page.locator("#calc-form button").click()
    pw.expect(page.locator("#calc-result")).to_contain_text("11/12")
    page.locator("#operation").select_option("div")
    page.locator("#right").fill("0")
    page.locator("#calc-form button").click()
    pw.expect(page.locator("#calc-result")).to_contain_text("Calcul impossible")
    pw.expect(page.locator("#convert-button")).to_be_enabled()
    page.locator("#source").select_option("km")
    page.locator("#target").select_option("m")
    page.locator("#convert-button").click()
    pw.expect(page.locator("#convert-result")).to_contain_text("1000 m")
    page.locator("#editor").fill("print(42)")
    pw.expect(page.locator("#editor-count")).to_contain_text("9 caractères")
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    page.locator('a[href="/"]').click()
    pw.expect(page.locator("#question-form")).to_be_visible()


def test_workspace_editor_indentation_preview_and_import(page,serve):
    page.goto(serve()+"workspace")
    editor=page.locator("#editor")
    editor.fill("def f():\nreturn 1")
    pw.expect(page.locator("#line-numbers")).to_have_text("1\n2")
    editor.evaluate("(el) => el.setSelectionRange(9,el.value.length)")
    page.locator("#indent-code").click()
    pw.expect(editor).to_have_value("def f():\n    return 1")
    page.locator("#dedent-code").click()
    pw.expect(editor).to_have_value("def f():\nreturn 1")
    page.locator("#toggle-preview").click()
    pw.expect(page.locator("#code-preview .py-keyword")).to_have_count(2)
    editor.fill("<img src=x onerror=alert(1)>")
    pw.expect(page.locator("#code-preview")).to_have_text("<img src=x onerror=alert(1)>")
    pw.expect(page.locator("#code-preview img")).to_have_count(0)
    page.locator("#open-code").set_input_files({"name":"lesson.py","mimeType":"text/plain","buffer":b"def f():\n    return 2"})
    pw.expect(editor).to_have_value("def f():\n    return 2")
    pw.expect(page.locator("#line-numbers")).to_have_text("1\n2")
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")


def test_workspace_whiteboard_draw_undo_redo_clear_export(page,serve):
    page.goto(serve()+"workspace")
    board=page.locator("#drawing-board")
    board.scroll_into_view_if_needed()
    blank=board.evaluate("(el)=>el.toDataURL()")
    box=board.bounding_box()
    page.mouse.move(box["x"]+30,box["y"]+30)
    page.mouse.down()
    page.mouse.move(box["x"]+120,box["y"]+100,steps=8)
    page.mouse.up()
    pw.expect(page.locator("#board-status")).to_have_text("1 trait(s)")
    drawn=board.evaluate("(el)=>el.toDataURL()")
    assert drawn!=blank
    page.locator("#board-undo").click()
    assert board.evaluate("(el)=>el.toDataURL()")==blank
    page.locator("#board-redo").click()
    assert board.evaluate("(el)=>el.toDataURL()")==drawn
    with page.expect_download() as download:
        page.locator("#board-save").click()
    assert download.value.suggested_filename=="tableau-professeur.png"
    page.once("dialog",lambda d:d.accept())
    page.locator("#board-clear").click()
    assert board.evaluate("(el)=>el.toDataURL()")==blank
    pw.expect(page.locator("#board-undo")).to_be_disabled()


def test_workspace_plot_and_geometry(page,serve):
    page.goto(serve()+"workspace")
    page.locator("#plot-form button").click()
    pw.expect(page.locator("#plot-status")).to_contain_text("401 échantillons")
    pw.expect(page.locator("#plot-export")).to_be_enabled()
    with page.expect_download() as download:
        page.locator("#plot-export").click()
    assert download.value.suggested_filename=="fonction.png"
    page.locator("#plot-xmax").fill("-6")
    page.locator("#plot-form button").click()
    pw.expect(page.locator("#plot-status")).to_contain_text("Tracé impossible")
    pw.expect(page.locator("#plot-export")).to_be_disabled()
    page.locator("#triangle-form button").click()
    pw.expect(page.locator("#geo-status")).to_contain_text("Aire exacte : 6")
    pw.expect(page.locator("#geo-status")).to_contain_text("Périmètre ≈ 12")
    pw.expect(page.locator("#geo-status")).to_contain_text("90°")
    page.locator("#circle-form button").click()
    pw.expect(page.locator("#geo-status")).to_contain_text("Aire exacte : 4 × π")
    with page.expect_download() as download:
        page.locator("#geo-export").click()
    assert download.value.suggested_filename=="geometrie.png"
    page.locator("#geo-radius").fill("0")
    page.locator("#circle-form button").click()
    pw.expect(page.locator("#geo-status")).to_contain_text("Cercle invalide")
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")


def test_workspace_scientific_lab_and_technical_drawing(page,serve):
    page.goto(serve()+"workspace")
    page.locator("#motion-form button").click()
    pw.expect(page.locator("#motion-status")).to_contain_text("Déplacement : 24 m")
    pw.expect(page.locator("#motion-status")).to_contain_text("Travail résultant : 144 J")
    pw.expect(page.locator("#motion-export")).to_be_enabled()
    page.locator("#resistor-form button").click()
    pw.expect(page.locator("#resistor-status")).to_contain_text("2 A")
    pw.expect(page.locator("#resistor-status")).to_contain_text("240 J")
    page.locator("#block-form button").click()
    pw.expect(page.locator("#block-status")).to_contain_text("3 vues cotées")
    pw.expect(page.locator("#block-status")).to_contain_text("120000 mm³")
    with page.expect_download() as download:
        page.locator("#block-export").click()
    assert download.value.suggested_filename=="plan-bloc.png"
    page.locator("#block-height").fill("0")
    page.locator("#block-form button").click()
    pw.expect(page.locator("#block-status")).to_contain_text("Dimensions invalides")
    pw.expect(page.locator("#block-export")).to_be_disabled()
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")


def test_workspace_3d_animation_and_mesh_export(page,serve):
    page.goto(serve()+"workspace")
    page.locator("#solid-form button").click()
    pw.expect(page.locator("#scene-status")).to_contain_text("8 sommets")
    pw.expect(page.locator("#scene-status")).to_contain_text("120000 mm³")
    canvas=page.locator("#scene-canvas")
    iso=canvas.evaluate("(c)=>c.toDataURL()")
    page.locator("#scene-front").click()
    assert canvas.evaluate("(c)=>c.toDataURL()")!=iso
    page.locator("#scene-iso").click()
    assert canvas.evaluate("(c)=>c.toDataURL()")==iso
    page.locator("#scene-play").click()
    pw.expect(page.locator("#scene-play")).to_have_attribute("aria-pressed","true")
    # Poll the actual range control via Playwright, without eval under CSP.
    deadline=time.monotonic()+5
    while float(page.locator("#scene-yaw").input_value())<=46 and time.monotonic()<deadline:
        time.sleep(.05)
    assert float(page.locator("#scene-yaw").input_value())>46
    page.locator("#scene-play").click()
    pw.expect(page.locator("#scene-play")).to_have_attribute("aria-pressed","false")
    page.locator("#scene-wire").click()
    pw.expect(page.locator("#scene-wire")).to_have_attribute("aria-pressed","true")
    with page.expect_download() as download:
        page.locator("#scene-obj").click()
    assert download.value.suggested_filename=="solide-3d.obj"
    obj=download.value.path().read_text()
    assert sum(line.startswith("v ") for line in obj.splitlines())==8
    assert sum(line.startswith("f ") for line in obj.splitlines())==6
    page.locator("#solid-shape").select_option("sphere")
    pw.expect(page.locator("#solid-field2")).to_be_hidden()
    page.locator("#solid-d1").fill("6")
    page.locator("#solid-form button").click()
    pw.expect(page.locator("#scene-status")).to_contain_text("266 sommets")
    pw.expect(page.locator("#scene-status")).to_contain_text("36 × π")
    page.locator("#solid-d1").fill("0")
    page.locator("#solid-form button").click()
    pw.expect(page.locator("#scene-status")).to_contain_text("Solide invalide")
    pw.expect(page.locator("#scene-play")).to_be_disabled()
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")


def test_workspace_projectile(page,serve):
    page.goto(serve()+"workspace")
    page.locator("#trajectory-gravity").fill("10")
    page.locator("#trajectory-form button").click()
    pw.expect(page.locator("#trajectory-status")).to_contain_text("Portée ≈ 40 m")
    pw.expect(page.locator("#trajectory-status")).to_contain_text("Hauteur maximale ≈ 10 m")
    page.locator("#trajectory-angle").fill("90")
    page.locator("#trajectory-form button").click()
    pw.expect(page.locator("#trajectory-status")).to_contain_text("Trajectoire invalide")
    pw.expect(page.locator("#trajectory-export")).to_be_disabled()


def test_workspace_multi_part_assembly_timeline_and_export(page,serve):
    import json
    page.goto(serve()+"workspace")
    page.locator("#assembly-demo").click()
    pw.expect(page.locator("#assembly-status")).to_contain_text("3 pièce(s)")
    canvas=page.locator("#assembly-canvas")
    start=canvas.evaluate("(c)=>c.toDataURL()")
    page.locator("#assembly-time").fill("100")
    pw.expect(page.locator("#assembly-time-label")).to_have_text("100 %")
    assert canvas.evaluate("(c)=>c.toDataURL()")!=start
    with page.expect_download() as download:
        page.locator("#assembly-obj").click()
    obj=download.value.path().read_text()
    assert sum(line.startswith("o ") for line in obj.splitlines())==3
    assert sum(line.startswith("v ") for line in obj.splitlines())==80
    with page.expect_download() as download:
        page.locator("#assembly-json").click()
    saved=json.loads(download.value.path().read_text())
    assert len(saved["parts"])==3 and saved["manufacturing_approved"] is False
    page.locator("#assembly-reset").click()
    assert canvas.evaluate("(c)=>c.toDataURL()")==start
    page.locator("#assembly-duration").select_option("2")
    page.locator("#assembly-play").click()
    deadline=time.monotonic()+5
    while float(page.locator("#assembly-time").input_value())<=5 and time.monotonic()<deadline:
        time.sleep(.05)
    assert float(page.locator("#assembly-time").input_value())>5
    page.locator("#assembly-play").click()
    pw.expect(page.locator("#assembly-play")).to_have_attribute("aria-pressed","false")
    page.locator("#assembly-select").select_option("1")
    page.locator("#assembly-dimensions").fill("0;30")
    page.locator("#assembly-apply").click()
    pw.expect(page.locator("#assembly-status")).to_contain_text("Ancienne scène conservée")
    page.locator("#assembly-dimensions").fill("20;30")
    page.locator("#assembly-apply").click()
    pw.expect(page.locator("#assembly-status")).to_contain_text("3 pièce(s)")
    page.locator("#assembly-remove").click()
    pw.expect(page.locator("#assembly-status")).to_contain_text("2 pièce(s)")
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")


def test_workspace_tube_svg_and_optics(page,serve):
    import xml.etree.ElementTree as ET
    page.goto(serve()+"workspace")
    page.locator("#tube-form button").click()
    pw.expect(page.locator("#tube-status")).to_contain_text("Paroi exacte : 10 mm")
    pw.expect(page.locator("#tube-svg circle")).to_have_count(2)
    with page.expect_download() as download:
        page.locator("#tube-export").click()
    assert download.value.suggested_filename=="coupe-tube.svg"
    root=ET.parse(download.value.path()).getroot()
    ns={"s":"http://www.w3.org/2000/svg"}
    assert len(root.findall("s:circle",ns))==2
    assert root.find("s:defs/s:pattern",ns) is not None
    page.locator("#tube-inner").fill("60")
    page.locator("#tube-form button").click()
    pw.expect(page.locator("#tube-status")).to_contain_text("Tube invalide")
    pw.expect(page.locator("#tube-export")).to_be_disabled()
    page.locator("#optics-form button").click()
    pw.expect(page.locator("#optics-status")).to_contain_text("Réflexion : 30°")
    pw.expect(page.locator("#optics-status")).to_contain_text("Réfraction ≈")
    before=page.locator("#optics-canvas").evaluate("(c)=>c.toDataURL()")
    page.locator("#optics-n1").fill("1.5")
    page.locator("#optics-n2").fill("1")
    page.locator("#optics-incidence").fill("60")
    page.locator("#optics-form button").click()
    pw.expect(page.locator("#optics-status")).to_contain_text("Réflexion totale interne")
    assert page.locator("#optics-canvas").evaluate("(c)=>c.toDataURL()")!=before
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")


def test_workspace_chemistry_reference_balance_and_molecules(page,serve):
    page.goto(serve()+"workspace")
    pw.expect(page.locator("#periodic-grid button")).to_have_count(118)
    page.get_by_role("button",name="Og · numéro 118",exact=True).click()
    pw.expect(page.locator("#element-status")).to_contain_text("Z = 118")
    pw.expect(page.locator("#element-status")).to_contain_text("Masse non renseignée")
    page.locator("#molar-form button").click()
    pw.expect(page.locator("#molar-status")).to_contain_text("18.015 g/mol")
    page.locator("#balance-form button").click()
    pw.expect(page.locator("#balance-status")).to_contain_text("2 H2 + O2 → 2 H2O")
    page.locator("#molecule-name").select_option("CH4")
    page.locator("#molecule-form button").click()
    pw.expect(page.locator("#molecule-status")).to_contain_text("5 atomes")
    canvas=page.locator("#molecule-canvas")
    initial=canvas.evaluate("(c)=>c.toDataURL()")
    page.locator("#molecule-angle").fill("85")
    assert canvas.evaluate("(c)=>c.toDataURL()")!=initial
    page.locator("#molecule-play").click()
    deadline=time.monotonic()+5
    while float(page.locator("#molecule-angle").input_value())<=86 and time.monotonic()<deadline:
        time.sleep(.05)
    assert float(page.locator("#molecule-angle").input_value())>86
    page.locator("#molecule-play").click()
    pw.expect(page.locator("#molecule-play")).to_have_attribute("aria-pressed","false")
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")


def test_workspace_biology_cell_genetics_and_animation(page,serve):
    page.goto(serve()+"workspace")
    page.locator("#cell-kind").select_option("plant")
    page.locator("#cell-form button").click()
    pw.expect(page.locator("#cell-organelle option")).to_have_count(9)
    page.locator("#cell-organelle").select_option("chloroplast")
    pw.expect(page.locator("#cell-status")).to_contain_text("photosynthèse")
    cell=page.locator("#cell-canvas")
    original=cell.evaluate("(c)=>c.toDataURL()")
    page.locator("#cell-zoom").fill("1.5")
    assert cell.evaluate("(c)=>c.toDataURL()")!=original
    page.locator("#cross-form button").click()
    pw.expect(page.locator("#cross-grid span")).to_have_count(9)
    pw.expect(page.locator("#cross-status")).to_contain_text("Phénotype dominant : 3/4")
    pw.expect(page.locator("#mitosis-status")).to_contain_text("Prophase")
    page.locator("#mitosis-step").fill("2")
    pw.expect(page.locator("#mitosis-status")).to_contain_text("Métaphase")
    page.locator("#mitosis-play").click()
    pw.expect(page.locator("#mitosis-status")).to_contain_text("Anaphase")
    page.locator("#mitosis-play").click()
    pw.expect(page.locator("#mitosis-play")).to_have_attribute("aria-pressed","false")
    pw.expect(page.locator("#dna-status")).to_contain_text("Paires A–T et G–C")
    dna=page.locator("#dna-canvas")
    initial=dna.evaluate("(c)=>c.toDataURL()")
    page.locator("#dna-angle").fill("85")
    assert dna.evaluate("(c)=>c.toDataURL()")!=initial
    with page.expect_download() as download:
        page.locator("#dna-png").click()
    assert download.value.suggested_filename=="adn.png"
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")


def test_workspace_scientific_data_studio(page,serve):
    page.goto(serve()+"workspace")
    page.locator("#data-form button").last.click()
    pw.expect(page.locator("#data-status")).to_contain_text("R² = 1")
    pw.expect(page.locator("#data-status")).to_contain_text("5 observations")
    canvas=page.locator("#data-canvas")
    initial=canvas.evaluate("(c)=>c.toDataURL()")
    page.locator("#data-chart").select_option("histogram")
    assert canvas.evaluate("(c)=>c.toDataURL()")!=initial
    with page.expect_download() as download:
        page.locator("#data-csv").click()
    assert download.value.suggested_filename=="donnees-numeriques.csv"
    assert download.value.path().read_text().splitlines()[0]=="X,Y"
    page.locator("#data-rows input").nth(1).fill("=X*2")
    pw.expect(page.locator("#data-csv")).to_be_disabled()
    page.locator("#data-form button").last.click()
    pw.expect(page.locator("#data-status")).to_contain_text("5 observations")
    page.once("dialog",lambda d:d.accept())
    page.locator("#data-import").set_input_files({"name":"test.csv","mimeType":"text/csv","buffer":b"X,Y\n1,2\n3,6\n"})
    pw.expect(page.locator("#data-rows tr")).to_have_count(2)
    page.locator("#data-form button").last.click()
    pw.expect(page.locator("#data-status")).to_contain_text("2 observations")
    page.locator("#binomial-form button").click()
    pw.expect(page.locator("#binomial-status")).to_contain_text("Espérance : 5")
    pw.expect(page.locator("#binomial-status")).to_contain_text("Somme exacte des probabilités : 1")
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")


def test_workspace_scientific_report(page,serve):
    page.goto(serve()+"workspace")
    page.locator("#report-title").fill("Essai de recherche")
    page.locator("#report-abstract").fill("<img src=x onerror=alert(1)>")
    page.locator("#report-equation-add").click()
    page.locator("#report-equations textarea").fill(r"E=mc^2")
    page.locator("#report-ref-add").click()
    page.locator('#report-references input[data-ref-key=authors]').fill("Auteur fictif")
    page.locator('#report-references input[data-ref-key=title]').fill("Article exemple")
    page.locator('#report-references input[data-ref-key=year]').fill("2020")
    page.locator('#report-references input[data-ref-key=doi]').fill("10.1234/example")
    page.locator("#report-form button").last.click()
    pw.expect(page.locator("#report-preview h1")).to_have_text("Essai de recherche")
    pw.expect(page.locator("#report-preview")).to_contain_text("<img src=x onerror=alert(1)>")
    pw.expect(page.locator("#report-preview img")).to_have_count(0)
    pw.expect(page.locator("#report-preview pre")).to_have_text("E=mc^2")
    with page.expect_download() as download:
        page.locator("#report-json").click()
    path=download.value.path()
    data=path.read_bytes()
    page.locator("#report-title").fill("Modifié")
    pw.expect(page.locator("#report-html")).to_be_disabled()
    page.once("dialog",lambda d:d.accept())
    page.locator("#report-import").set_input_files({"name":"report.json","mimeType":"application/json","buffer":data})
    pw.expect(page.locator("#report-title")).to_have_value("Essai de recherche")
    with page.expect_download() as html:
        page.locator("#report-html").click()
    assert "&lt;img" in html.value.path().read_text()
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")


def test_workspace_research_ledger(page,serve):
    page.goto(serve()+"workspace")
    page.locator("#research-hypothesis").fill("Hypothèse fictive")
    page.locator("#research-prediction").fill("Résultat observable")
    page.locator("#research-sources-add").click()
    for key,value in [("id","S1"),("citation","<img src=x onerror=alert(1)>"),("locator","page 1")]:
        page.locator(f'#research-sources [data-research-key="{key}"]').fill(value)
    for stance,observation in [("supports","Hausse"),("contradicts","Baisse")]:
        page.locator("#research-evidence-add").click()
        box=page.locator("#research-evidence fieldset").last
        box.locator('[data-research-key="source_id"]').fill("S1")
        box.locator('[data-research-key="stance"]').select_option(stance)
        box.locator('[data-research-key="observation"]').fill(observation)
        box.locator('[data-research-key="limitation"]').fill("Incertitude")
    page.locator("#research-form button").last.click()
    pw.expect(page.locator("#research-status")).to_contain_text("Observations contradictoires")
    pw.expect(page.locator("#research-status")).to_contain_text("SHA-256")
    with page.expect_download() as download:
        page.locator("#research-export").click()
    data=download.value.path().read_bytes()
    import json
    r=json.loads(data)
    assert r["counts"]["contradicts"]==1 and not r["training_authorized"]
    page.locator("#research-hypothesis").fill("Modifiée")
    pw.expect(page.locator("#research-export")).to_be_disabled()
    page.once("dialog",lambda d:d.accept())
    page.locator("#research-import").set_input_files({"name":"research.json","mimeType":"application/json","buffer":data})
    pw.expect(page.locator("#research-hypothesis")).to_have_value("Hypothèse fictive")
    pw.expect(page.locator("#research-status")).to_contain_text("Observations contradictoires")
    assert page.locator("#research-studio img").count()==0
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")


def test_workspace_prometheus_bibliography(page,serve,monkeypatch):
    from super_professeur import professor_workspace_bibliography as b
    from super_professeur.science import Publication
    monkeypatch.setenv("SP_WORKSPACE_RESEARCH_NETWORK","1")
    calls=[]
    def fake(query,rows):
        calls.append((query,rows))
        return [Publication("10.1234/test","<img src=x onerror=alert(1)>",2020,"journal-article")]
    monkeypatch.setattr(b.crossref,"acquire",fake)
    page.goto(serve()+"workspace")
    pw.expect(page.locator("#bib-search")).to_be_enabled()
    page.locator("#bib-query").fill("classical mechanics")
    page.locator("#bib-consent").check()
    page.locator("#bib-search").click()
    pw.expect(page.locator("#bib-results article")).to_have_count(1)
    pw.expect(page.locator("#bib-results img")).to_have_count(0)
    pw.expect(page.locator("#bib-consent")).not_to_be_checked()
    page.locator("#bib-results button").click()
    pw.expect(page.locator('#research-sources [data-research-key=id]')).to_have_value("S1")
    pw.expect(page.locator('#research-sources [data-research-key=locator]')).to_have_value("https://doi.org/10.1234/test")
    with page.expect_download() as download:
        page.locator("#bib-export").click()
    assert download.value.suggested_filename=="publications-crossref.json"
    assert calls==[("classical mechanics",10)]
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")


def test_workspace_energy_profiles_and_exclusive_animation(page,serve):
    page.emulate_media(reduced_motion="reduce")
    page.goto(serve()+"workspace")
    status=page.locator("#energy-status")
    mode=page.locator("#energy-mode")
    pw.expect(mode).to_have_value("auto")
    pw.expect(status).to_contain_text("15 images/s")
    mode.select_option("balanced")
    pw.expect(status).to_contain_text("30 images/s")
    mode.select_option("performance")
    pw.expect(status).to_contain_text("60 images/s")
    page.locator("#solid-form button").click()
    pw.expect(page.locator("#scene-play")).to_be_enabled()
    page.locator("#scene-play").click()
    pw.expect(page.locator("#scene-play")).to_have_attribute("aria-pressed","true")
    mode.select_option("eco")
    pw.expect(page.locator("#scene-play")).to_have_attribute("aria-pressed","false")
    page.locator("#molecule-name").select_option("CH4")
    page.locator("#molecule-form button").click()
    pw.expect(page.locator("#molecule-play")).to_be_enabled()
    page.locator("#scene-play").click()
    pw.expect(page.locator("#scene-play")).to_have_attribute("aria-pressed","true")
    page.locator("#molecule-play").click()
    pw.expect(page.locator("#scene-play")).to_have_attribute("aria-pressed","false")
    pw.expect(page.locator("#molecule-play")).to_have_attribute("aria-pressed","true")
    mode.select_option("auto")
    pw.expect(page.locator("#molecule-play")).to_have_attribute("aria-pressed","false")
    page.emulate_media(reduced_motion="no-preference")
    pw.expect(status).to_contain_text("30 images/s")


def test_infinity_dashboard_and_backup_roundtrip(page,serve):
    page.goto(serve()+"workspace")
    pw.expect(page.locator("#resource-status")).to_contain_text("CPU utilisables")
    pw.expect(page.locator("#offline-status")).to_contain_text("Le serveur local reste nécessaire")
    page.locator("#report-title").fill("Rapport sauvegardé")
    page.locator("#research-hypothesis").fill("Hypothèse sauvegardée")
    page.locator("#research-prediction").fill("Prédiction testable")
    page.locator("#backup-research").check()
    with page.expect_download() as download:
        page.locator("#backup-export").click()
    assert download.value.suggested_filename=="workspace-backup.json"
    raw=download.value.path().read_bytes()
    page.locator("#report-title").fill("Rapport modifié")
    page.locator("#research-hypothesis").fill("Hypothèse modifiée")
    page.once("dialog",lambda d:d.dismiss())
    page.locator("#backup-import").set_input_files({"name":"backup.json","mimeType":"application/json","buffer":raw})
    pw.expect(page.locator("#backup-status")).to_contain_text("Restauration annulée")
    pw.expect(page.locator("#report-title")).to_have_value("Rapport modifié")
    page.once("dialog",lambda d:d.accept())
    page.locator("#backup-import").set_input_files({"name":"backup.json","mimeType":"application/json","buffer":raw})
    pw.expect(page.locator("#backup-status")).to_contain_text("Brouillons restaurés")
    pw.expect(page.locator("#report-title")).to_have_value("Rapport sauvegardé")
    pw.expect(page.locator("#research-hypothesis")).to_have_value("Hypothèse sauvegardée")
    page.locator("#report-title").fill("À conserver")
    page.locator("#backup-import").set_input_files({"name":"bad.json","mimeType":"application/json","buffer":b'{"bad":true}'})
    pw.expect(page.locator("#backup-status")).to_contain_text("Sauvegarde refusée")
    pw.expect(page.locator("#report-title")).to_have_value("À conserver")


def test_infinity_local_compute_panel(page,serve):
    page.goto(serve()+"workspace")
    page.locator("#compute-kind").select_option("sum_squares")
    page.locator("#compute-values").fill("1,2,3")
    page.locator("#compute-submit").click()
    pw.expect(page.locator("#compute-task option")).to_have_count(2)
    deadline=time.monotonic()+5
    while time.monotonic()<deadline:
        page.locator("#compute-refresh").click()
        pw.expect(page.locator("#compute-refresh")).to_be_enabled()
        if "Terminé" in page.locator("#compute-status").inner_text():
            break
        time.sleep(.05)
    pw.expect(page.locator("#compute-status")).to_contain_text("Terminé")
    pw.expect(page.locator("#compute-status")).to_contain_text('"result": 14')
    page.locator("#compute-values").fill("not an integer")
    page.locator("#compute-submit").click()
    pw.expect(page.locator("#compute-status")).to_contain_text("Entiers invalides")
    pw.expect(page.locator("#compute-task option")).to_have_count(2)
