from fastapi import APIRouter

from routers.alertas.validacion_router import router as validacion_router
from routers.alertas.validacion_rango_router import router as validacion_rango_router

router = APIRouter(prefix="/alertas")

router.include_router(validacion_router)
router.include_router(validacion_rango_router)
