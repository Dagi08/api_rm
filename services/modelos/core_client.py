import requests
from core.config import settings

#TIMEOUT = 60


def ejecutar_modelo(base_name: str, modelo: dict, cod_mes: str = None) -> dict:
    """
    Flujo comun para todos los modelos:
    1. CORE_URL genera el base_prediccion_id con los parametros del modelo
    2. PRED_URL_TEMPLATE devuelve el puntaje y score de esa prediccion

    cod_mes va en la raiz del body; si se omite, el backend usa el mes actual.
    """

    body = {
        "base_name": base_name,
        "models": [modelo]
    }

    if cod_mes:
        body["cod_mes"] = cod_mes

    # -------- PRIMERA API (GENERA ID) --------
    r1 = requests.post(settings.CORE_URL, json=body)#, timeout=TIMEOUT)

    if r1.status_code != 200:
        raise Exception(f"Error en CORE API: {r1.text}")

    try:
        id_pred = r1.json()["data"]["base_prediccion_id"][0]
    except Exception:
        raise Exception("No se pudo obtener base_prediccion_id de la respuesta")

    # -------- SEGUNDA API (OBTIENE SCORE) --------
    url_pred = settings.PRED_URL_TEMPLATE.format(id=id_pred)

    r2 = requests.get(url_pred)#, timeout=TIMEOUT)

    if r2.status_code != 200:
        raise Exception(f"Error en Predicción API: {r2.text}")

    results = r2.json().get("data", {}).get("results", [])

    if not results:
        raise Exception("No hay resultados en la respuesta de predicción")

    resultado = results[0]

    return {
        "id_prediccion": id_pred,
        "puntaje": resultado.get("puntaje"),
        "score": resultado.get("score")
    }
