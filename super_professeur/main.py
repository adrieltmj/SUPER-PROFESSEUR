"""Foundation API; local deployment only until external security review."""
from contextlib import asynccontextmanager
from importlib.resources import files as package_files
from dataclasses import asdict
import time
from fastapi import FastAPI, HTTPException, Depends, Request, Query
from fastapi.responses import JSONResponse, Response
from fastapi.exceptions import RequestValidationError
from .aegis_validation import invalid_request
from .omega_workbench import page,STYLE,SCRIPT
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field
from . import __version__
from .auth import Auth, AuthError, RateLimited
from .aegis_body import BodyGuard
from .aegis_vault import Vault,key_from_hex
from .aegis_maximum_api import build_maximum_router
from .config import Settings
from .contracts import ENGINES, validate_registry
from .storage import Store
from .knowledge import Knowledge
from .alexandria_api import build_alexandria_router
from .practice import Practice
from .core_api import build_core_router
from .providers import configured_provider
from .science import Science
from .prometheus import LiteratureIndex, PROVIDERS
from .prometheus_documents import Documents
from .prometheus_federation import search as federated_search
from .prometheus_native import NativeIndex, PROVIDERS as NATIVE_PROVIDERS
from .prometheus_api import build_documents_router
from .prometheus_memory import Memory
from .prometheus_freshness import Freshness
from .prometheus_evolution_api import build_evolution_router
from .veritas_review import Review
from .veritas_api import build_review_router
from .genesis_api import build_genesis_router
from .cosmos_api import build_cosmos_router
from .titan_resources import startup
from .titan_runtime_api import build_runtime_router
from .athena_adaptive import Athena
from .athena_master import Master
from .athena_inquiry import Inquiry
from .athena_supreme import Supreme
from .athena_supreme_api import build_supreme_router
from .athena_inquiry_api import build_inquiry_router
from .athena_master_api import build_master_router
from .athena_api import build_athena_router
from .athena_tutor_api import build_tutor_router
from .athena_human_api import build_human_router
from .athena_socratic import Socratic
from .athena_socratic_api import build_socratic_router
from .omega_api import build_omega_router
from .omega_workspace import Workspace
from .omega_workspace_api import build_workspace_router
from .logos_api import build_logos_router
from .sapiens_verified_memory import VerifiedMemory
from .sapiens_refinement_api import build_refinement_router
from .sapiens_context import Context
from .sapiens_context_results import ContextResults
from .sapiens_api import build_sapiens_router
from .science_api import build_science_router
from .pedagogy import LESSONS, evaluate

class Attempt(BaseModel):
    response: str = Field(min_length=1, max_length=200)

class Credentials(BaseModel):
    username: str = Field(min_length=3, max_length=32, pattern=r"^[a-z0-9][a-z0-9_.-]+$")
    password: str = Field(min_length=12, max_length=128)

bearer = HTTPBearer(auto_error=False)

def get_lesson(lesson_id):
    lesson = LESSONS.get(lesson_id)
    if lesson is None:
        raise HTTPException(404, "Leçon introuvable")
    return lesson

def create_app(settings=None):
    settings = settings or Settings.from_env()
    store = Store(settings.database)
    auth = Auth(store, settings.session_seconds)
    vault = Vault(store,key_from_hex(settings.vault_key_hex))
    knowledge = Knowledge(store)
    practice = Practice(store)
    workspace = Workspace(store)
    athena = Athena(store)
    master = Master(store,athena)
    inquiry = Inquiry(store)
    supreme = Supreme(store)
    socratic = Socratic(store)
    science = Science(store)
    literature = LiteratureIndex(store)
    documents = Documents(store)
    research_memory = Memory(store,documents)
    freshness = Freshness(store)
    review = Review(store)
    native_index = NativeIndex(store)
    verified_memory = VerifiedMemory(store)
    context = Context(store)
    context_results = ContextResults(store)
    provider = configured_provider(settings.local_model,settings.local_model_fallback)

    @asynccontextmanager
    async def lifespan(app):
        validate_registry()
        app.state.titan_startup = startup()
        store.initialize()
        vault.initialize()
        workspace.initialize()
        knowledge.initialize()
        practice.initialize()
        athena.initialize()
        master.initialize()
        inquiry.initialize()
        supreme.initialize()
        socratic.initialize()
        science.initialize()
        literature.initialize()
        documents.initialize()
        research_memory.initialize()
        freshness.initialize()
        review.initialize()
        native_index.initialize()
        context.initialize()
        verified_memory.initialize()
        context_results.initialize()
        yield

    app = FastAPI(title="SUPER PROFESSEUR", version=__version__, lifespan=lifespan)
    app.state.store, app.state.auth = store, auth

    app.add_middleware(BodyGuard,maximum=settings.max_request_bytes)
    app.add_exception_handler(RequestValidationError,invalid_request)

    @app.middleware("http")
    async def security(request, call_next):
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        return response

    @app.exception_handler(RateLimited)
    async def limited(request, exc):
        return JSONResponse({"detail":"Too many attempts"}, status_code=429, headers={"Retry-After":"300"})

    def token(credentials: HTTPAuthorizationCredentials | None = Depends(bearer)):
        if credentials is None:
            raise HTTPException(401, "Authentication required", headers={"WWW-Authenticate":"Bearer"})
        return credentials.credentials

    def current_user(value: str = Depends(token)):
        try:
            return auth.resolve(value)
        except AuthError:
            raise HTTPException(401, "Invalid session", headers={"WWW-Authenticate":"Bearer"})

    def limit(request, action):
        # Deliberately do not trust client-provided forwarded headers.
        peer = request.client.host if request.client else "unknown"
        auth.limit(action + ":" + peer)

    @app.get("/v3/omega/system/status")
    def omega_system_status(user=Depends(current_user)):
        return {"version":__version__,"local_provider_configured":provider is not None,
                "provider_health_verified":False,"general_model_qualified":False,
                "automatic_download":False,"remote_compute_started":False}

    @app.get("/atelier",include_in_schema=False)
    def atelier():
        return page()

    @app.get("/atelier/brand/{variant}.webp",include_in_schema=False)
    def atelier_brand(variant:str):
        if variant not in ("light","dark"):
            raise HTTPException(404,"Logo unavailable")
        return Response(package_files("super_professeur").joinpath("branding",variant+".webp").read_bytes(),media_type="image/webp")

    @app.get("/atelier/style.css",include_in_schema=False)
    def atelier_style():
        return Response(STYLE,media_type="text/css")

    @app.get("/atelier/app.js",include_in_schema=False)
    def atelier_script():
        return Response(SCRIPT,media_type="application/javascript")

    @app.get("/health")
    def health():
        return {"status":"ok","version":__version__,"mode":"scientific-pedagogy-prototype"}

    @app.get("/ready")
    def ready():
        if not store.ready():
            raise HTTPException(503, "Storage not ready")
        return {"status":"ready"}

    @app.get("/engines")
    def engines():
        return [asdict(e) for e in ENGINES]

    @app.post("/auth/register", status_code=201)
    def register(data: Credentials, request: Request):
        limit(request, "register")
        try:
            auth.register(data.username, data.password)
        except AuthError:
            raise HTTPException(409, "Unable to register")
        return {"created":True}

    @app.post("/auth/login")
    def login(data: Credentials, request: Request):
        limit(request, "login")
        try:
            value = auth.login(data.username, data.password)
        except AuthError:
            raise HTTPException(401, "Invalid credentials")
        return {"access_token":value,"token_type":"bearer","expires_in":settings.session_seconds}

    @app.post("/auth/logout")
    def logout(value: str = Depends(token), user=Depends(current_user)):
        auth.revoke(value)
        return {"revoked":True}

    @app.get("/me")
    def me(user=Depends(current_user)):
        return {"username":user["username"]}

    @app.get("/me/progress")
    def progress(user=Depends(current_user)):
        return {"lessons":store.progress(user["id"]), "mastery":"not_yet_verified"}

    @app.get("/lessons")
    def lessons():
        return [{"id":k,"title":v.title} for k,v in LESSONS.items()]

    @app.get("/lessons/{lesson_id}")
    def detail(lesson_id: str):
        lesson = get_lesson(lesson_id)
        return {"title":lesson.title,"explanation":lesson.explanation,"question":lesson.question,"hints_available":len(lesson.hints)}

    @app.get("/lessons/{lesson_id}/hints/{index}")
    def hint(lesson_id: str, index: int):
        lesson = get_lesson(lesson_id)
        if not 1 <= index <= len(lesson.hints):
            raise HTTPException(404, "Indice introuvable")
        return {"hint":lesson.hints[index-1]}

    def feedback(lesson, response):
        correct = evaluate(lesson,response)
        return {"correct":correct,"feedback":lesson.solution if correct else "Essaie de nouveau. Utilise un indice si nécessaire.","mastery":"not_yet_verified"}

    @app.post("/lessons/{lesson_id}/attempts")
    def demo_attempt(lesson_id: str, attempt: Attempt):
        return feedback(get_lesson(lesson_id),attempt.response)

    @app.post("/me/lessons/{lesson_id}/attempts")
    def recorded_attempt(lesson_id: str, attempt: Attempt, user=Depends(current_user)):
        result = feedback(get_lesson(lesson_id),attempt.response)
        store.add_attempt(user["id"],lesson_id,result["correct"],int(time.time()))
        return result

    @app.get("/v2/literature/search")
    def literature_search(request: Request, q: str=Query(min_length=1,max_length=300), count: int=Query(10,alias="limit",ge=1,le=20), provider: str | None=Query(None,max_length=20), user=Depends(current_user)):
        limit(request,"literature-search")
        if provider is not None and provider not in PROVIDERS:
            raise HTTPException(422,"Unknown literature provider")
        return {"results":literature.search(q,count,provider),"scope":"local_bibliographic_metadata","full_text_analyzed":False,"scientific_claim_verified":False}

    @app.get("/v3/literature/native/search")
    def native_search(request:Request,q:str=Query(min_length=1,max_length=300),count:int=Query(10,alias="limit",ge=1,le=20),provider:str | None=Query(None,max_length=20),user=Depends(current_user)):
        limit(request,"literature-native-search")
        if provider is not None and provider not in NATIVE_PROVIDERS:
            raise HTTPException(422,"Unknown native provider")
        return {"results":native_index.search(q,count,provider),"scope":"native_metadata_only","scientific_claim_verified":False}

    @app.get("/v3/literature/federated/search")
    def federation(request:Request,q:str=Query(min_length=1,max_length=300),count:int=Query(10,alias="limit",ge=1,le=20),user=Depends(current_user)):
        limit(request,"literature-federated")
        return federated_search(literature,native_index,q,count)

    app.include_router(build_maximum_router(vault,auth,current_user,token,limit))
    app.include_router(build_alexandria_router(current_user,limit))
    app.include_router(build_logos_router(provider,current_user,limit))
    app.include_router(build_workspace_router(workspace,current_user,limit))
    app.include_router(build_omega_router(documents,review,athena,current_user,limit))
    app.include_router(build_socratic_router(socratic,current_user,limit))
    app.include_router(build_inquiry_router(inquiry,current_user,limit))
    app.include_router(build_supreme_router(supreme,current_user,limit))
    app.include_router(build_master_router(master,current_user,limit))
    app.include_router(build_human_router(athena,socratic,current_user,limit))
    app.include_router(build_tutor_router(athena,documents,provider,current_user,limit))
    app.include_router(build_athena_router(athena,current_user,limit))
    app.include_router(build_runtime_router(current_user,limit))
    app.include_router(build_cosmos_router(current_user,limit))
    app.include_router(build_genesis_router(current_user,limit))
    app.include_router(build_review_router(review,current_user,limit))
    app.include_router(build_evolution_router(documents,research_memory,review,current_user,limit,freshness=freshness))
    app.include_router(build_documents_router(documents,current_user,limit))
    app.include_router(build_core_router(knowledge,practice,current_user,limit,provider))
    app.include_router(build_science_router(science,current_user,limit))
    app.include_router(build_refinement_router(verified_memory,current_user,limit))
    app.include_router(build_sapiens_router(knowledge,context,current_user,limit,provider,context_results))
    return app

app = create_app()
