MESES = {
    "ENE": "01", "ENERO": "01",
    "FEB": "02", "FEBRERO": "02",
    "MAR": "03", "MARZO": "03",
    "ABR": "04", "ABRIL": "04",
    "MAY": "05", "MAYO": "05",
    "JUN": "06", "JUNIO": "06",
    "JUL": "07", "JULIO": "07",
    "AGO": "08", "AGOSTO": "08",
    "SEP": "09", "SEPT": "09", "SEPTIEMBRE": "09",
    "OCT": "10", "OCTUBRE": "10",
    "NOV": "11", "NOVIEMBRE": "11",
    "DIC": "12", "DICIEMBRE": "12"
}

def generar_periodos(inicio: str, fin: str):

    anio = int(inicio[:4])
    mes = int(inicio[4:])

    fin_anio = int(fin[:4])
    fin_mes = int(fin[4:])

    periodos = []

    while (anio < fin_anio) or (anio == fin_anio and mes <= fin_mes):

        periodos.append(f"{anio}{mes:02d}")

        mes += 1
        if mes > 12:
            mes = 1
            anio += 1

    return periodos

def rellenar_periodos_faltantes(periodos: dict[str, float]):

    claves = sorted(periodos.keys())

    inicio = claves[0]
    fin = claves[-1]

    todos = generar_periodos(inicio, fin)

    periodos_completos = {}

    for p in todos:
        periodos_completos[p] = periodos.get(p, 0)

    return periodos_completos



def normalizar_periodo(periodo: str) -> str:

    periodo = periodo.upper().replace(" ", "")

    # YYYYMM
    if periodo.isdigit() and len(periodo) == 6:
        return periodo

    # ENE2025
    mes = periodo[:3]
    anio = periodo[-4:]

    if mes in MESES:
        return f"{anio}{MESES[mes]}"

    # ENERO2025
    for nombre_mes, num_mes in MESES.items():
        if periodo.startswith(nombre_mes):
            anio = periodo[-4:]
            return f"{anio}{num_mes}"

    raise Exception(f"Formato de periodo no válido: {periodo}")


def calcular_promedios(periodos: dict[str, float]):

    periodos_normalizados = {
        normalizar_periodo(k): float(v)
        for k, v in periodos.items()
    }

    # RELLENAR MESES FALTANTES
    periodos_normalizados = rellenar_periodos_faltantes(periodos_normalizados)

    periodos_ordenados = sorted(periodos_normalizados.items())

    if len(periodos_normalizados) < 3:
        raise Exception("Se requieren al menos 3 periodos")

    # ordenar periodos
    periodos_ordenados = sorted(periodos_normalizados.items())

    claves = [k for k, _ in periodos_ordenados]
    valores = [v for _, v in periodos_ordenados]

    total_periodos = len(claves)

    respuesta = {}

    # -------- PROMEDIO 3 --------
    if total_periodos >= 3:
        ult3_vals = valores[-3:]
        ult3_keys = claves[-3:]

        respuesta["promedio_3_meses"] = round(sum(ult3_vals) / 3, 2)
        respuesta["rango_3_meses"] = {
            "desde": ult3_keys[0],
            "hasta": ult3_keys[-1]
        }

    # -------- PROMEDIO 6 --------
    if total_periodos >= 6:
        ult6_vals = valores[-6:]
        ult6_keys = claves[-6:]

        respuesta["promedio_6_meses"] = round(sum(ult6_vals) / 6, 2)
        respuesta["rango_6_meses"] = {
            "desde": ult6_keys[0],
            "hasta": ult6_keys[-1]
        }
    else:
        respuesta["promedio_6_meses"] = 0
        respuesta["mensaje_6_meses"] = "No se pudo calcular por falta de periodos"

    # -------- PROMEDIO 12 --------
    if total_periodos >= 12:
        ult12_vals = valores[-12:]
        ult12_keys = claves[-12:]

        respuesta["promedio_12_meses"] = round(sum(ult12_vals) / 12, 2)
        respuesta["rango_12_meses"] = {
            "desde": ult12_keys[0],
            "hasta": ult12_keys[-1]
        }
    else:
        respuesta["promedio_12_meses"] = 0
        respuesta["mensaje_12_meses"] = "No se pudo calcular por falta de periodos"

    return respuesta