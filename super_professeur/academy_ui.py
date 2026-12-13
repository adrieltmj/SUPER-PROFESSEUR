"""Local Academy UI. No third-party assets, no client-side persistent credentials."""
from importlib.resources import files

from fastapi import APIRouter
from fastapi.responses import Response

router = APIRouter(include_in_schema=False)
CSP = ("default-src 'none'; script-src 'self'; style-src 'self'; "
       "connect-src 'self'; img-src 'self'; base-uri 'none'; "
       "frame-ancestors 'none'; form-action 'self'")
HEADERS = {"Content-Security-Policy": CSP, "Referrer-Policy": "no-referrer",
           "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
           "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"}


def _asset(name, media_type):
    content = files("super_professeur").joinpath("academy", name).read_bytes()
    return Response(content=content, media_type=media_type, headers=HEADERS)


@router.get("/")
@router.get("/academy")
def academy():
    return _asset("index.html", "text/html")


@router.get("/academy/assets/academy.css")
def styles():
    return _asset("academy.css", "text/css")


@router.get("/academy/assets/academy.js")
def scripts():
    return _asset("academy.js", "text/javascript")


@router.get("/academy/assets/academy-charts.js")
def charts():
    return _asset("academy-charts.js", "text/javascript")


@router.get("/academy/assets/academy-voice.js")
def voice():
    return _asset("academy-voice.js", "text/javascript")
