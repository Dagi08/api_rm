from fastapi import APIRouter

from routers.query.riesgo_router import router as riesgo_router
from routers.query.negocio_router import router as negocio_router

router = APIRouter(prefix="/query")

router.include_router(riesgo_router)
router.include_router(negocio_router)
