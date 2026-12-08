from fastapi import APIRouter

from app.routers.admin.complaints import router as complaints_router
from app.routers.admin.insights import router as insights_router
from app.routers.admin.review import router as review_router

router = APIRouter(prefix="/api/admin", tags=["admin"])
router.include_router(review_router)
router.include_router(complaints_router)
router.include_router(insights_router)
