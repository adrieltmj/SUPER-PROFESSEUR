"""Do not reflect raw user input (including credentials) in validation errors."""
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

async def invalid_request(request,exc:RequestValidationError):
    # Even loc and msg can contain attacker-controlled field names or custom values.
    # Return a generic detail; do not serialize exc.body, exc.errors() or request content.
    return JSONResponse({"detail":"Invalid request parameters"},status_code=422)
