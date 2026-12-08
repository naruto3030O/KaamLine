from fastapi import FastAPI, Request
from fastapi.exceptions import HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.routers.admin import router as admin_router
from app.routers.employer import router as employer_router
from app.routers.phone import router as phone_router

app = FastAPI(title="Kaam Line API")

# Only our two frontends (employer-web on 5173, phone-sim on 5174 by default).
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:5174"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(HTTPException)
async def api_error_handler(_: Request, exc: HTTPException):
    if isinstance(exc.detail, dict) and "error" in exc.detail:
        return JSONResponse(exc.detail, status_code=exc.status_code)
    return JSONResponse({"error": {"code": "HTTP_ERROR", "message": str(exc.detail)}}, status_code=exc.status_code)


@app.get("/health")
def health():
    return {"ok": True}


app.include_router(employer_router)
app.include_router(admin_router)
app.include_router(phone_router)
