"""Foundation API; local deployment only until external security review."""
from contextlib import asynccontextmanager
from dataclasses import asdict
import time
import asyncio
from fastapi import FastAPI, HTTPException, Depends, Request
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from .sapiens_v7_security import redacted_validation_error
from .sapiens_v7_admission import AdmissionGuard
from .sapiens_v7_titan_host import CachedProfile, build_titan_router
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field
from . import __version__
from .auth import Auth, AuthError, RateLimited
from .config import Settings
from .contracts import ENGINES, validate_registry
from .storage import Store
from .knowledge import Knowledge
from .practice import Practice
from .core_api import build_core_router
from .providers import configured_provider
from .science import Science
from .sapiens_context import Context
from .sapiens_context_results import ContextResults
from .sapiens_api import build_sapiens_router
from .science_api import build_science_router
from .sapiens_v7_api import build_v7_router
from .sapiens_v7_studio import build_studio_router
from .professeur_ui import build_professeur_router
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
    knowledge = Knowledge(store)
    practice = Practice(store)
    science = Science(store)
    context = Context(store)
    context_results = ContextResults(store)
    if settings.qualified_manifest:
        from .sapiens_qualification import configured_qualified_provider
        provider = configured_qualified_provider(settings.qualified_manifest, settings.qualified_manifest_sha256, warm_cache=settings.warm_cpu_cache)
    else:
        provider = configured_provider(settings.local_model,settings.local_model_fallback)

    @asynccontextmanager
    async def lifespan(app):
        validate_registry()
        store.initialize()
        knowledge.initialize()
        practice.initialize()
        science.initialize()
        context.initialize()
        context_results.initialize()
        try:
            yield
        finally:
            if settings.warm_cpu_cache:
                await asyncio.to_thread(provider.providers[0].runner.close)

    app = FastAPI(title="SUPER PROFESSEUR", version=__version__, lifespan=lifespan)
    app.state.store, app.state.auth = store, auth

    resources = CachedProfile()
    app.add_middleware(AdmissionGuard,max_bytes=settings.max_request_bytes,profiles=resources)
    app.add_exception_handler(RequestValidationError,redacted_validation_error)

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

    app.include_router(build_core_router(knowledge,practice,current_user,limit,provider))
    app.include_router(build_science_router(science,current_user,limit))
    app.include_router(build_sapiens_router(knowledge,context,current_user,limit,provider,context_results))
    app.include_router(build_v7_router(current_user,limit))
    app.include_router(build_studio_router())
    app.include_router(build_professeur_router(knowledge,current_user,limit,provider))
    app.include_router(build_titan_router(current_user,limit,resources))
    return app

app = create_app()
