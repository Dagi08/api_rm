from fastapi import FastAPI, Request

from routers.sp_router import router as sp_router
from routers.sunat_router import router as sunat_router
from routers.prediction_router import router as model_prediction_core
from routers.averageSales_router import router as verage_sales_router
from routers.agenteSw_router import router as snowflake_router
from routers.modelos import router as modelos_router
from routers.query import router as query_router
from routers.alertas import router as alertas_router

from logging.handlers import TimedRotatingFileHandler
import logging
import uvicorn
import uvicorn.config
import os
import time

app = FastAPI(title="Fasta API", version="1.0.0",servers=[{"description": "Servidor FastAPI"}])

logger = logging.getLogger("app_logger")

# ==================== MIDDLEWARE DE TIEMPOS (GRABA EN .LOG) ====================
@app.middleware("http")
async def registrar_tiempos_peticion(request: Request, call_next):
    tiempo_inicio = time.time()
    hora_inicio_legible = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(tiempo_inicio))
    
    logger.info(f"[INICIO] {hora_inicio_legible} | Ruta: {request.url.path} | Método: {request.method}")

    respuesta = await call_next(request)

    tiempo_fin = time.time()
    hora_fin_legible = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(tiempo_fin))
    
    duracion = tiempo_fin - tiempo_inicio

    logger.info(f"[FIN]    {hora_fin_legible} | Estado: {respuesta.status_code} | Duración: {duracion:.4f} segundos")
    
    return respuesta
# ===============================================================================



app.include_router(sp_router)
app.include_router(sunat_router)
app.include_router(model_prediction_core)
app.include_router(verage_sales_router)
app.include_router(snowflake_router)
app.include_router(modelos_router)
app.include_router(query_router)
app.include_router(alertas_router)

import os
import tempfile

print("TEMP:", os.environ.get("TEMP"))
print("Existe:", os.path.exists(os.environ.get("TEMP")))
print("Tempdir detectado:", tempfile.gettempdir())

if __name__ == "__main__":

    os.makedirs("logs", exist_ok=True)

    log_config = uvicorn.config.LOGGING_CONFIG

    # ========= FORMATOS =========
    log_format = (
        "%(asctime)s | %(levelname)s | %(name)s | "
        "%(filename)s:%(lineno)d | %(message)s"
    )

    access_format = (
        "%(asctime)s | %(levelname)s | "
        "CLIENT=%(client_addr)s | "
        "METHOD=%(request_line)s | "
        "STATUS=%(status_code)s"
    )

    # ========= ARCHIVO CON ROTACIÓN =========
    file_handler = TimedRotatingFileHandler(
        "logs/app.log",
        when="midnight",
        interval=1,
        backupCount=30,
        encoding="utf-8"
    )

    file_handler.setLevel(logging.INFO)
    file_handler.setFormatter(logging.Formatter(log_format))

    # ========= LOGGER ROOT =========
    root_logger = logging.getLogger()
    root_logger.setLevel(logging.INFO)
    root_logger.addHandler(file_handler)

    # ========= CONFIG UVICORN =========
    log_config["formatters"]["default"]["use_colors"] = True
    log_config["formatters"]["default"]["fmt"] = log_format
    log_config["formatters"]["access"]["fmt"] = access_format

    uvicorn.run(
        app,
        host="0.0.0.0",
        port=8006,
        log_config=log_config
    )
