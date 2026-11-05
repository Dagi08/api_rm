from services.modelos.core_client import ejecutar_modelo

NAME_MODEL = "SCR_ADM_PJ_2024"


def predecir_scr_adm_pj_2024(avg_por_cuo_ini: float, ant_lab: int, tip_mnd: str, nom_zna: str, documento: str, tipo_documento: str, cod_mes: str):

    if documento.startswith("10"):
        return {
            "success": False,
            "message": "RUC 10 detectado. Para Personas Naturales con Negocio no se proporciona score."
        }

    modelo = {
        "model_name": NAME_MODEL,
        "avg_por_cuo_ini": avg_por_cuo_ini,
        "ant_lab": ant_lab,
        "tip_mnd": tip_mnd,
        "nom_zna": nom_zna,
        "cod_mes": cod_mes,
        "num_sol": "",
        "documento": documento,
        "tipo_documento": tipo_documento,
        "variables": {}
    }

    return ejecutar_modelo(f"PowerAutomate_{NAME_MODEL}_{documento}", modelo)
