from services.modelos.core_client import ejecutar_modelo

NAME_MODEL = "SCR_ADM_PJ_2024"


def predecir_scr_adm_pj_2024(avg_por_cuo_ini: float, ant_lab: float, tip_mnd: str, nom_zna: str, documento: str, tipo_documento: str, cod_mes: str):

    if documento.startswith("10"):
        return {
            "success": False,
            "message": "RUC 10 detectado. Para Personas Naturales con Negocio no se proporciona score."
        }

    if documento.startswith(("010", "020")):
        return {
            "success": False,
            "message": "Documento con formato no válido (empieza con 010 o 020). Envíe el RUC sin el cero inicial."
        }

    modelo = {
        "model_name": NAME_MODEL,
        "documento": documento,
        "tipo_documento": tipo_documento,
        # El backend solo lee las variables del modelo desde este diccionario
        "variables": {
            "Avg_Por_Cuo_Ini": avg_por_cuo_ini,
            "Ant_Lab": ant_lab,
            "Tip_Mnd": tip_mnd,
            "Nom_Zna": nom_zna,
            "Num_Sol": ""
        }
    }

    return ejecutar_modelo(f"PowerAutomate_{NAME_MODEL}_{documento}", modelo, cod_mes=cod_mes)
