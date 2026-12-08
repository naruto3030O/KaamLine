from fastapi import APIRouter

from app.routers.admin.review import router as review_router

router = APIRouter(prefix="/api/admin", tags=["admin"])
router.include_router(review_router)
# More admin endpoints (employer verify/suspend, fraud reports, metrics, agent feed) arrive in milestone A7.
