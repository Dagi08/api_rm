from services.modelos.core_client import ejecutar_modelo

NAME_MODEL = "BHV_PN"


def predecir_bhv_pn(documento: str, tipo_documento: str):

    modelo = {
        "model_name": NAME_MODEL,
        "documento": documento,
        "tipo_documento": tipo_documento,
        "variables": {}
    }

    return ejecutar_modelo(f"PowerAutomate_{NAME_MODEL}_{documento}", modelo)
