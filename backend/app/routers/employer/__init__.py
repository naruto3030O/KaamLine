from fastapi import APIRouter

from app.routers.employer.auth import router as auth_router

router = APIRouter(prefix="/api/employer", tags=["employer"])
router.include_router(auth_router)
