from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.config import settings
from app.routers.admin import router as admin_router
from app.routers.employer import router as employer_router
from app.routers.phone import router as phone_router

app = FastAPI(title="Kaam Line API")

# Allow configured CORS_ORIGINS plus localhost dev and *.vercel.app preview/prod URLs.
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in settings.CORS_ORIGINS.split(",") if o.strip()],
    allow_origin_regex=r"https://.*\.vercel\.app",
    allow_methods=["*"],
    allow_headers=["*"],
)


# Every error uses the contract shape {"error": {"code", "message"}} (docs/CONTRACT.md 2.4).
# StarletteHTTPException also covers FastAPI's HTTPException and unknown routes (404) or methods (405).
@app.exception_handler(StarletteHTTPException)
async def api_error_handler(_: Request, exc: StarletteHTTPException):
    if isinstance(exc.detail, dict) and "error" in exc.detail:
        return JSONResponse(exc.detail, status_code=exc.status_code, headers=getattr(exc, "headers", None))
    code = {404: "NOT_FOUND", 405: "METHOD_NOT_ALLOWED"}.get(exc.status_code, "HTTP_ERROR")
    return JSONResponse({"error": {"code": code, "message": str(exc.detail)}}, status_code=exc.status_code)


@app.exception_handler(RequestValidationError)
async def validation_error_handler(_: Request, exc: RequestValidationError):
    """Bad query values, missing or non-JSON bodies: same shape as our own VALIDATION errors."""
    first = exc.errors()[0] if exc.errors() else {}
    where = ".".join(str(p) for p in first.get("loc", ()) if p not in ("body", "query", "path"))
    message = f"{where}: {first.get('msg', 'Invalid request')}" if where else first.get("msg", "Invalid request")
    return JSONResponse({"error": {"code": "VALIDATION", "message": message}}, status_code=422)


@app.get("/health")
def health():
    return {"ok": True}


app.include_router(employer_router)
app.include_router(admin_router)
app.include_router(phone_router)
