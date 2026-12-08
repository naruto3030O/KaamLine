from fastapi import APIRouter

from app.routers.employer.auth import router as auth_router
from app.routers.employer.applications import router as applications_router
from app.routers.employer.complaints import router as complaints_router
from app.routers.employer.jobs import router as jobs_router

router = APIRouter(prefix="/api/employer", tags=["employer"])
router.include_router(auth_router)
router.include_router(jobs_router)
router.include_router(applications_router)
router.include_router(complaints_router)
