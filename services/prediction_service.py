import requests
from core.config import settings

ZONAS = {
    "Centro_Lima": [
        "Ayacucho", "Callao", "Cusco", "Huancavelica",
        "Huanuco", "Junin", "Lima", "Pasco"
    ],
    "Selva_Norte": [
        "Amazonas", "Ancash", "Cajamarca", "La Libertad",
        "Lambayeque", "Loreto", "Madre de Dios",
        "Piura", "San Martin", "Tumbes", "Ucayali"
    ],
    "Sur": [
        "Apurimac", "Arequipa", "Ica", "Moquegua",
        "Puno", "Tacna"
    ]
}

def obtener_zona(departamento: str) -> str:

    departamento = departamento.strip().title()

    for zona, departamentos in ZONAS.items():
        if departamento in departamentos:
            return zona

    raise Exception(f"No se encontró zona para el departamento: {departamento}")

def obtener_prediccion(cuota_inicial: float, antiguedad_laboral: int, tipo_moneda: str, nombre_zona: str, numero_documento: str, tipo_documento: str):

    if numero_documento.startswith("10"):
        return {
            "success": False,
            "message": "RUC 10 detectado. Para Personas Naturales con Negocio no se proporciona score."
        }
    
    name_model = "SCR_ADM_PJ_2024"
    name_prediction = f"Copilot_{numero_documento}"

    body = {
        "base_name": name_prediction,
        "models": [
            {
                "model_name": name_model,
                "documento": numero_documento,
                "tipo_documento": tipo_documento,
                # El backend solo lee las variables del modelo desde este diccionario
                "variables": {
                    "Avg_Por_Cuo_Ini": cuota_inicial,
                    "Ant_Lab": antiguedad_laboral,
                    "Tip_Mnd": tipo_moneda,
                    "Nom_Zna": obtener_zona(nombre_zona),
                    "Num_Sol": ""
                }
            }
        ]
    }

# -------- PRIMERA API (GENERA ID) --------
    r1 = requests.post(settings.CORE_URL, json=body)

    if r1.status_code != 200:
        raise Exception(f"Error en CORE API: {r1.text}")

    data1 = r1.json()

    try:
        id_pred = data1["data"]["base_prediccion_id"][0]
    except Exception:
        raise Exception("No se pudo obtener base_prediccion_id de la respuesta")

    # -------- SEGUNDA API --------
    url_pred = settings.PRED_URL_TEMPLATE.format(id=id_pred)

    r2 = requests.get(url_pred)

    if r2.status_code != 200:
        raise Exception(f"Error en Predicción API: {r2.text}")

    data2 = r2.json()
    results = data2.get("data", {}).get("results", [])

    try:
        if not results:
            raise Exception("No hay resultados en la respuesta")

        resultado = results[0]

        return {
            "puntaje": resultado.get("puntaje"),
            "score": resultado.get("score")
        }

    except Exception:
        raise Exception("Error procesando la respuesta de predicción")