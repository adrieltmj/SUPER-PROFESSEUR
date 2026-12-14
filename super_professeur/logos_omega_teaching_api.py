"""G6 local bilingual teaching API, independent of neural/GPU availability.

Explicit practice and review operations. No externally accessible deployment,
no persistent user data, training or automatic neural fallback.
"""
import os
from functools import lru_cache
from dataclasses import asdict
from . import professor_infinity_resources as infinity_resources
from . import professor_infinity_orchestrator as computing
from . import professor_infinity_offline as offline_workspace
from typing import Annotated, Literal
from fastapi import FastAPI, HTTPException, Request as HTTPRequest
from fastapi.responses import HTMLResponse, Response
from .logos_omega_teaching_ui import HEADERS
from .professor_infinity_assets import static_response
from . import professor_workspace_math as workspace_math
from . import professor_workspace_geometry as workspace_geometry
from . import professor_scientific_lab as scientific_lab
from . import professor_workspace_3d as workspace_3d
from . import professor_workspace_assembly as workspace_assembly
from . import professor_workspace_precision as workspace_precision
from . import professor_workspace_chemistry as chemistry
from . import professor_workspace_biology as biology
from . import professor_workspace_data as workspace_data
from . import professor_workspace_documents as workspace_documents
from . import professor_workspace_research as workspace_research
from . import professor_workspace_bibliography as workspace_bibliography
from .crossref import AcquisitionError
from pydantic import BaseModel, ConfigDict, Field, field_validator
from .logos_omega_hybrid import respond
from .logos_question_generalization import answer_question
from .logos_omega_reasoning import verify
from .logos_pedagogical_trace import pedagogical_trace
from .logos_learner_feedback import feedback as learner_feedback
from .logos_practice_progression import recommend, compare_autonomy
from .contracts import ModelRequest, ModelResponse
from .providers import ProviderError
from .logos_v3_provider import PROVIDER
from .logos_omega_system import explain,review_lesson
from .logos_omega_composition import calculate
from .logos_omega_data import dataset
from .logos_omega_foundation import parse

class Request(BaseModel):
    model_config=ConfigDict(extra="forbid",strict=True)

class WorkspaceCalculation(Request):
    left:str=Field(min_length=1,max_length=80)
    operation:Literal["add","sub","mul","div","pow"]
    right:str=Field(min_length=1,max_length=80)

class WorkspaceConversion(Request):
    value:str=Field(min_length=1,max_length=80)
    source:str=Field(min_length=1,max_length=12)
    target:str=Field(min_length=1,max_length=12)

Coordinate = Annotated[str, Field(min_length=1,max_length=80)]

class WorkspacePlot(Request):
    family:Literal["linear","quadratic","cubic","sin","cos","abs","reciprocal"]
    a:Coordinate
    b:Coordinate
    c:Coordinate
    xmin:Coordinate
    xmax:Coordinate

class WorkspaceTriangle(Request):
    ax:Coordinate
    ay:Coordinate
    bx:Coordinate
    by:Coordinate
    cx:Coordinate
    cy:Coordinate

class WorkspaceCircle(Request):
    x:Coordinate
    y:Coordinate
    radius:Coordinate

class LabMotion(Request):
    mass:Coordinate
    velocity:Coordinate
    acceleration:Coordinate
    duration:Coordinate

class LabResistor(Request):
    voltage:Coordinate
    resistance:Coordinate
    duration:Coordinate

class TechnicalBlock(Request):
    length:Coordinate
    width:Coordinate
    height:Coordinate

class WorkspaceSolid(Request):
    shape:Literal["box","cylinder","sphere"]
    dimensions:list[Coordinate]=Field(min_length=1,max_length=3)

class AssemblyPart(Request):
    shape:Literal["box","cylinder","sphere"]
    dimensions:list[Coordinate]=Field(min_length=1,max_length=3)
    position:list[Coordinate]=Field(min_length=3,max_length=3)
    displacement:list[Coordinate]=Field(min_length=3,max_length=3)
    rotation:Coordinate

class WorkspaceAssembly(Request):
    parts:list[AssemblyPart]=Field(min_length=1,max_length=8)

class TechnicalTube(Request):
    outer:Coordinate
    inner:Coordinate
    length:Coordinate

class LabOptics(Request):
    n1:Coordinate
    n2:Coordinate
    incidence:Coordinate

class LabProjectile(Request):
    speed:Coordinate
    angle:Coordinate
    gravity:Coordinate

class ChemicalFormula(Request):
    formula:Coordinate

class ChemicalSolution(ChemicalFormula):
    mass:Coordinate
    volume:Coordinate

class ChemicalBalance(Request):
    reactants:list[Coordinate]=Field(min_length=1,max_length=7)
    products:list[Coordinate]=Field(min_length=1,max_length=7)

class ChemicalMolecule(Request):
    name:Literal["H2O","CO2","CH4","NH3","O2"]

class BiologyCross(Request):
    parent1:Literal["AA","Aa","aa"]
    parent2:Literal["AA","Aa","aa"]

class BiologyCell(Request):
    kind:Literal["animal","plant"]

class ScientificData(Request):
    rows:list[Annotated[list[Coordinate],Field(min_length=2,max_length=2)]]=Field(min_length=1,max_length=200)

class ScientificCSV(Request):
    text:str=Field(min_length=1,max_length=65536)

class ScientificBinomial(Request):
    trials:int=Field(ge=1,le=100)
    probability:Coordinate

class ReportSections(Request):
    abstract:str=Field(max_length=8000)
    method:str=Field(max_length=8000)
    results:str=Field(max_length=8000)
    discussion:str=Field(max_length=8000)
    conclusion:str=Field(max_length=8000)

class ReportReference(Request):
    authors:str=Field(max_length=400)
    title:str=Field(max_length=400)
    year:str=Field(max_length=200)
    doi:str=Field(max_length=200)

class ScientificReport(Request):
    title:str=Field(min_length=1,max_length=200)
    author:str=Field(max_length=200)
    sections:ReportSections
    equations:list[Annotated[str,Field(min_length=1,max_length=1000)]]=Field(max_length=12)
    references:list[ReportReference]=Field(max_length=30)

class ResearchSource(Request):
    id:str=Field(min_length=1,max_length=32)
    citation:str=Field(min_length=1,max_length=600)
    locator:str=Field(min_length=1,max_length=600)

class ResearchEvidence(Request):
    source_id:str=Field(min_length=1,max_length=32)
    stance:Literal["supports","contradicts","inconclusive"]
    observation:str=Field(min_length=1,max_length=2000)
    limitation:str=Field(min_length=1,max_length=1000)

class ResearchExperiment(Request):
    method:str=Field(min_length=1,max_length=2000)
    expected:str=Field(min_length=1,max_length=2000)
    result:str=Field(max_length=2000)
    limitations:str=Field(min_length=1,max_length=2000)
    replication:Literal["planned","reported","independent_reported"]

class ResearchDraft(Request):
    hypothesis:str=Field(min_length=1,max_length=1000)
    prediction:str=Field(min_length=1,max_length=2000)
    sources:list[ResearchSource]=Field(max_length=30)
    evidence:list[ResearchEvidence]=Field(max_length=60)
    experiments:list[ResearchExperiment]=Field(max_length=20)

class BibliographicQuery(Request):
    query:str=Field(min_length=1,max_length=300)
    rows:int=Field(ge=1,le=20)
    consent:bool

class Question(Request):
    question:str=Field(min_length=1,max_length=1024)
    language:Literal["fr","en"]="fr"

    @field_validator("question")
    @classmethod
    def nonblank_question(cls,value):
        value=value.strip()
        if not value:raise ValueError("Question must not be blank")
        return value

class Lesson(Request):
    query:str=Field(min_length=1,max_length=256)
    language:Literal["fr","en"]="fr"
    level:int=Field(default=1,ge=1,le=3)
    examples:int=Field(default=1,ge=1,le=3)
    exclude_ids:list[Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")]]=Field(default_factory=list,max_length=1200)

class Submission(Request):
    lesson_id:str=Field(pattern=r"^[a-f0-9]{64}$")
    answer:str=Field(min_length=1,max_length=4096)
    reveal_solution:bool=False

class FirstAttempt(Request):
    lesson_id:str=Field(pattern=r"^[a-f0-9]{64}$")
    answer:str=Field(min_length=1,max_length=4096)
    assisted:bool

class Progression(Request):
    attempts:list[FirstAttempt]=Field(min_length=1,max_length=3)

class AutonomyComparison(Request):
    before:list[FirstAttempt]=Field(min_length=1,max_length=3)
    after:list[FirstAttempt]=Field(min_length=1,max_length=3)

class Quantity(Request):
    value:str|int
    unit:str=Field(min_length=1,max_length=8)

class Step(Request):
    id:str=Field(pattern=r"^[a-z][a-z0-9_]{0,31}$")
    op:Literal["add","sub","mean","mul","div","square"]
    args:list[str]=Field(min_length=1,max_length=16)

class Composition(Request):
    inputs:dict[str,Quantity]=Field(min_length=1,max_length=16)
    steps:list[Step]=Field(min_length=1,max_length=16)
    output:str=Field(pattern=r"^[a-z][a-z0-9_]{0,31}$")

@lru_cache(maxsize=1)
def _bank():
    return {r["id"]:r for r in dataset()}

class ComputeTask(Request):
    kind:Literal["sum","sum_squares","benchmark","footprint"]
    values:list[int]|None=Field(default=None,max_length=256)
    iterations:int|None=Field(default=None,ge=1,le=30)

class OfflineExport(Request):
    data:dict

class OfflineRestore(Request):
    snapshot:str=Field(min_length=1,max_length=offline_workspace.MAX_BYTES)

def create_app(*,experimental_provider=None,offline=None):
    if offline is None:
        offline=os.environ.get("SP_OFFLINE")=="1"
    if type(offline) is not bool:
        raise ValueError("Invalid offline mode")
    bibliography=workspace_bibliography.Bibliography()
    orchestrator=computing.Orchestrator()
    app=FastAPI(title="LOGOS OMEGA local teaching",version="1.0.0",
                docs_url=None,redoc_url=None,openapi_url=None)

    @app.get("/",response_class=HTMLResponse)
    def atelier(request:HTTPRequest):
        return static_response('atelier.html',request.headers.get('accept-encoding'),HEADERS)

    @app.get("/atelier.css")
    def atelier_css(request:HTTPRequest):
        return static_response('atelier.css',request.headers.get('accept-encoding'),HEADERS)

    @app.get("/atelier.js")
    def atelier_js(request:HTTPRequest):
        return static_response('atelier.js',request.headers.get('accept-encoding'),HEADERS)

    @app.get("/workspace",response_class=HTMLResponse)
    def workspace(request:HTTPRequest):
        return static_response('workspace.html',request.headers.get('accept-encoding'),HEADERS)

    @app.get("/workspace.css")
    def workspace_css(request:HTTPRequest):
        return static_response('workspace.css',request.headers.get('accept-encoding'),HEADERS)

    @app.get("/workspace.js")
    def workspace_js(request:HTTPRequest):
        return static_response('workspace.js',request.headers.get('accept-encoding'),HEADERS)

    @app.get("/workspace/units")
    def workspace_units():
        return workspace_math.reference()

    @app.post("/workspace/calculate")
    def workspace_calculate(req:WorkspaceCalculation):
        try:
            return workspace_math.calculate(req.left,req.operation,req.right)
        except (ValueError,ZeroDivisionError,OverflowError):
            raise HTTPException(status_code=422,detail="Invalid calculation")

    @app.post("/workspace/convert")
    def workspace_convert(req:WorkspaceConversion):
        try:
            return workspace_math.convert(req.value,req.source,req.target)
        except (ValueError,ZeroDivisionError,OverflowError):
            raise HTTPException(status_code=422,detail="Invalid conversion")

    @app.post("/workspace/plot")
    def workspace_plot(req:WorkspacePlot):
        try:
            return workspace_geometry.plot(**req.model_dump())
        except (ValueError,ZeroDivisionError,OverflowError):
            raise HTTPException(status_code=422,detail="Invalid plot")

    @app.post("/workspace/triangle")
    def workspace_triangle(req:WorkspaceTriangle):
        try:
            return workspace_geometry.triangle(**req.model_dump())
        except (ValueError,ZeroDivisionError,OverflowError):
            raise HTTPException(status_code=422,detail="Invalid triangle")

    @app.post("/workspace/circle")
    def workspace_circle(req:WorkspaceCircle):
        try:
            return workspace_geometry.circle(**req.model_dump())
        except (ValueError,ZeroDivisionError,OverflowError):
            raise HTTPException(status_code=422,detail="Invalid circle")

    @app.post("/workspace/lab/motion")
    def lab_motion(req:LabMotion):
        try:
            return scientific_lab.motion(**req.model_dump())
        except (ValueError,ZeroDivisionError,OverflowError):
            raise HTTPException(status_code=422,detail="Invalid motion")

    @app.post("/workspace/lab/resistor")
    def lab_resistor(req:LabResistor):
        try:
            return scientific_lab.resistor(**req.model_dump())
        except (ValueError,ZeroDivisionError,OverflowError):
            raise HTTPException(status_code=422,detail="Invalid resistor")

    @app.post("/workspace/drawing/block")
    def technical_block(req:TechnicalBlock):
        try:
            return scientific_lab.block(**req.model_dump())
        except (ValueError,ZeroDivisionError,OverflowError):
            raise HTTPException(status_code=422,detail="Invalid dimensions")

    @app.post("/workspace/3d/solid")
    def workspace_solid(req:WorkspaceSolid):
        try:
            return workspace_3d.solid(req.shape,req.dimensions)
        except (ValueError,ZeroDivisionError,OverflowError):
            raise HTTPException(status_code=422,detail="Invalid solid")

    @app.post("/workspace/lab/projectile")
    def lab_projectile(req:LabProjectile):
        try:
            return workspace_3d.projectile(**req.model_dump())
        except (ValueError,ZeroDivisionError,OverflowError):
            raise HTTPException(status_code=422,detail="Invalid trajectory")

    @app.post("/workspace/3d/assembly")
    def workspace_assembly_scene(req:WorkspaceAssembly):
        try:
            return workspace_assembly.assembly([p.model_dump() for p in req.parts])
        except (ValueError,ZeroDivisionError,OverflowError):
            raise HTTPException(status_code=422,detail="Invalid assembly")

    @app.post("/workspace/drawing/tube")
    def technical_tube(req:TechnicalTube):
        try:
            return workspace_precision.tube(**req.model_dump())
        except (ValueError,ZeroDivisionError,OverflowError):
            raise HTTPException(status_code=422,detail="Invalid tubular section")

    @app.post("/workspace/lab/optics")
    def lab_optics(req:LabOptics):
        try:
            return workspace_precision.optics(**req.model_dump())
        except (ValueError,ZeroDivisionError,OverflowError):
            raise HTTPException(status_code=422,detail="Invalid optics parameters")

    @app.get("/workspace/chemistry/elements")
    def chemistry_elements():
        return chemistry.reference()

    @app.post("/workspace/chemistry/molar")
    def chemistry_molar(req:ChemicalFormula):
        try:
            return chemistry.molar(req.formula)
        except (ValueError,ZeroDivisionError,OverflowError):
            raise HTTPException(status_code=422,detail="Unsupported chemical formula or reference mass")

    @app.post("/workspace/chemistry/solution")
    def chemistry_solution(req:ChemicalSolution):
        try:
            return chemistry.solution(req.formula,req.mass,req.volume)
        except (ValueError,ZeroDivisionError,OverflowError):
            raise HTTPException(status_code=422,detail="Invalid solution quantities")

    @app.post("/workspace/chemistry/balance")
    def chemistry_balance(req:ChemicalBalance):
        try:
            return chemistry.balance(req.reactants,req.products)
        except (ValueError,ZeroDivisionError,OverflowError):
            raise HTTPException(status_code=422,detail="No supported unique positive balance")

    @app.post("/workspace/chemistry/molecule")
    def chemistry_molecule(req:ChemicalMolecule):
        return chemistry.molecule(req.name)

    @app.get("/workspace/biology/reference")
    def biology_reference():
        return biology.reference()

    @app.post("/workspace/biology/cell")
    def biology_cell(req:BiologyCell):
        return biology.cell(req.kind)

    @app.post("/workspace/biology/cross")
    def biology_cross(req:BiologyCross):
        return biology.cross(req.parent1,req.parent2)

    @app.post("/workspace/data/analyze")
    def workspace_data_analyze(req:ScientificData):
        try:
            return workspace_data.analyze(req.rows)
        except (ValueError,ZeroDivisionError,OverflowError):
            raise HTTPException(status_code=422,detail="Invalid scientific data")

    @app.post("/workspace/data/csv")
    def workspace_data_csv(req:ScientificCSV):
        try:
            return workspace_data.import_csv(req.text)
        except (ValueError,ZeroDivisionError,OverflowError):
            raise HTTPException(status_code=422,detail="Invalid scientific CSV")

    @app.post("/workspace/data/binomial")
    def workspace_data_binomial(req:ScientificBinomial):
        try:
            return workspace_data.binomial(req.trials,req.probability)
        except (ValueError,ZeroDivisionError,OverflowError):
            raise HTTPException(status_code=422,detail="Invalid binomial parameters")

    @app.post("/workspace/documents/report")
    def workspace_document_report(req:ScientificReport):
        try:
            return workspace_documents.compile_report(req.model_dump())
        except (ValueError,UnicodeError):
            raise HTTPException(status_code=422,detail="Invalid scientific report")

    @app.post("/workspace/research/review")
    def workspace_research_review(req:ResearchDraft):
        try:
            return workspace_research.review(req.model_dump())
        except (ValueError,UnicodeError):
            raise HTTPException(status_code=422,detail="Invalid research ledger")

    @app.get("/workspace/research/bibliography/status")
    def bibliography_status():
        return {"enabled":not offline and bibliography.enabled(),"provider":"crossref","metadata_only":True}

    @app.post("/workspace/research/bibliography")
    def bibliography_search(req:BibliographicQuery):
        if offline:
            raise HTTPException(status_code=403,detail="Offline mode")
        try:
            return bibliography.search(req.query,req.rows,req.consent)
        except workspace_bibliography.NetworkDisabled:
            raise HTTPException(status_code=403,detail="Research network disabled or not authorized")
        except workspace_bibliography.SearchBusy:
            raise HTTPException(status_code=429,detail="Search already running or cooldown")
        except AcquisitionError:
            raise HTTPException(status_code=502,detail="Bibliographic provider unavailable")
        except (ValueError,UnicodeError):
            raise HTTPException(status_code=422,detail="Invalid bibliographic query")

    @app.post("/workspace/compute/tasks",status_code=202)
    def compute_submit(req:ComputeTask):
        try:
            return orchestrator.submit(req.kind,values=req.values,iterations=req.iterations)
        except computing.Busy:
            raise HTTPException(status_code=429,detail="Local task queue full")
        except (ValueError,RuntimeError):
            raise HTTPException(status_code=422,detail="Invalid local task")

    @app.get("/workspace/compute/tasks/{task_id}")
    def compute_status(task_id:str):
        try:
            return orchestrator.get(task_id)
        except KeyError:
            raise HTTPException(status_code=404,detail="Unknown local task")

    @app.delete("/workspace/compute/tasks/{task_id}")
    def compute_cancel(task_id:str):
        try:
            return orchestrator.cancel(task_id)
        except KeyError:
            raise HTTPException(status_code=404,detail="Unknown local task")
        except computing.Busy:
            raise HTTPException(status_code=409,detail="Only queued tasks can be cancelled")

    @app.get("/workspace/resources")
    def workspace_resources(mode:Literal["eco","balanced","performance"]="balanced"):
        try:
            hardware=infinity_resources.probe()
            return {"hardware":asdict(hardware),"policy":infinity_resources.plan(hardware,mode)}
        except (OSError,ValueError,AttributeError,OverflowError):
            raise HTTPException(status_code=503,detail="Local hardware probe unavailable")

    @app.get("/workspace/offline/status")
    def offline_status():
        return {"offline_mode":offline,"bibliography_enabled":not offline and bibliography.enabled(),
                "experimental_enabled":not offline and experimental_provider is not None,
                "snapshot_version":offline_workspace.VERSION,"snapshot_sections":["document","research"],
                "server_required":True,"automatic_sync":False}

    @app.post("/workspace/offline/export")
    def offline_export(req:OfflineExport):
        try:
            return Response(offline_workspace.export_snapshot(req.data),media_type="application/json",
                            headers={"Content-Disposition":"attachment; filename=workspace-backup.json","Cache-Control":"no-store"})
        except (ValueError,TypeError,UnicodeError,RecursionError):
            raise HTTPException(status_code=422,detail="Invalid workspace snapshot")

    @app.post("/workspace/offline/restore")
    def offline_restore(req:OfflineRestore):
        try:
            return offline_workspace.restore_snapshot(req.snapshot)
        except (ValueError,TypeError,UnicodeError,RecursionError):
            raise HTTPException(status_code=422,detail="Invalid workspace snapshot")

    @app.get("/health")
    def health():
        return {"status":"ready","scope":"six scoped skills",
                "neural_available":not offline and experimental_provider is not None,"neural_certified":False,"external_validation":False,
                "training_enabled":False}

    @app.post("/question")
    async def question(req:Question):
        # Preserve established calculations, unit conversions, knowledge and
        # invalid/ambiguous handling. Extend only an explicit old abstention.
        previous = await respond(req.question, language=req.language)
        if previous["status"] != "abstained":
            if previous["status"] == "verified_calculation":
                trace = pedagogical_trace(previous["domain"], previous["normalized_operands"],
                                          previous["proof"], req.language)
                if trace is not None:
                    previous = {**previous, "pedagogical_trace": trace}
            return previous
        extended = answer_question(req.question)
        if extended["status"] != "answered":
            return previous
        domain, operands, proof = extended["domain"], extended["operands"], extended["proof"]
        if not verify(domain, operands, proof) or proof["answer"] != extended["answer"]:
            return previous
        return {"status": "verified_calculation", "answer": proof["answer"],
                "domain": domain, "proof": proof, "normalized_operands": operands,
                "mode": "tool_assisted", "neural_used": False,
                "verification_scope": "canonical arithmetic only",
                "external_validation": False, "question_protocol": extended["protocol"],
                "question_route": extended["route"],
                "pedagogical_trace": pedagogical_trace(domain, operands, proof, req.language)}

    @app.post("/experimental/draft")
    async def experimental_draft(req:Question):
        if offline or experimental_provider is None:
            raise HTTPException(status_code=503,detail="Experimental V3 not loaded")
        prefix= "Réponds en français.\n\n" if req.language=="fr" else "Answer in English.\n\n"
        instruction=prefix+req.question
        if len(instruction)>1024:
            raise HTTPException(status_code=422,detail="Question exceeds experimental instruction limit")
        try:
            r=await experimental_provider.generate(ModelRequest(instruction,384))
        except ProviderError:
            raise HTTPException(status_code=503,detail="Experimental inference unavailable")
        if not isinstance(r,ModelResponse) or r.provider!=PROVIDER or not r.text.strip() or len(r.text)>4096:
            raise HTTPException(status_code=503,detail="Invalid experimental response")
        return {"status":"unverified_neural_draft","draft":r.text,"provider":PROVIDER,
                "verified":False,"external_validation":False,"eligible_for_teaching_as_fact":False,
                "training_performed":False,"automatic_promotion":False}

    @app.post("/lesson")
    def lesson(req:Lesson):
        excluded = set()
        if req.exclude_ids:
            bank = _bank()
            if len(set(req.exclude_ids)) != len(req.exclude_ids) or any(i not in bank for i in req.exclude_ids):
                raise HTTPException(status_code=422, detail="Invalid practice history")
            excluded = {bank[i]["canonical_problem_id"] for i in req.exclude_ids}
        return explain(req.query,language=req.language,level=req.level,examples=req.examples,
                       exclude_problem_ids=excluded)

    @app.post("/review")
    def review(req:Submission):
        row=_bank().get(req.lesson_id)
        if row is None:
            raise HTTPException(status_code=404,detail="Unknown practice lesson")
        actual=parse(req.answer,row["topic"])
        correct=actual is not None and actual==parse(row["expected"],row["topic"])
        fr=row["language"]=="fr"
        result={"correct":correct,"format_valid":actual is not None,"language":row["language"],
                "feedback":(("Correct." if fr else "Correct.") if correct else
                 ("Vérifie la valeur et l'unité, puis réessaie." if fr else "Check the value and unit, then try again.")),
                "solution_revealed":req.reveal_solution,"external_validation":False}
        result["adaptive_feedback"] = learner_feedback(row, req.answer)
        if req.reveal_solution:
            result.update(review_lesson(req.lesson_id,req.answer))
        return result

    @app.post("/practice/recommendation")
    def progression(req:Progression):
        try:
            return recommend([a.model_dump() for a in req.attempts], _bank())
        except (ValueError, TypeError, KeyError, ZeroDivisionError):
            raise HTTPException(status_code=422, detail="Invalid practice evidence")

    @app.post("/practice/compare")
    def compare(req:AutonomyComparison):
        try:
            return compare_autonomy([a.model_dump() for a in req.before],
                                    [a.model_dump() for a in req.after], _bank())
        except (ValueError, TypeError, KeyError, ZeroDivisionError):
            raise HTTPException(status_code=422, detail="Invalid comparison evidence")

    @app.post("/composition")
    def composition(req:Composition):
        try:
            return calculate({k:v.model_dump() for k,v in req.inputs.items()},
                             [s.model_dump() for s in req.steps],req.output)
        except (ValueError,TypeError,ZeroDivisionError,OverflowError):
            raise HTTPException(status_code=422,detail="Invalid calculation or dimensions")

    return app

app=create_app()
