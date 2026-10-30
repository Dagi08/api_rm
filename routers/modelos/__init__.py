from fastapi import APIRouter

from routers.modelos.bhv_pn_router import router as bhv_pn_router
from routers.modelos.scr_adm_pj_2024_router import router as scr_adm_pj_2024_router

router = APIRouter(prefix="/modelos")

router.include_router(bhv_pn_router)
router.include_router(scr_adm_pj_2024_router)
