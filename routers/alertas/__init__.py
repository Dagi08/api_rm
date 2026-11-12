from fastapi import APIRouter

from routers.alertas.validacion_router import router as validacion_router

router = APIRouter(prefix="/alertas")

router.include_router(validacion_router)
