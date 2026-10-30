from playwright.sync_api import sync_playwright
from bs4 import BeautifulSoup
from core.config import settings


def consultar_sunat_pg(ruc: str, orden: str) -> dict:
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False, slow_mo=800)
        page = browser.new_page()
        page.goto(settings.URL_SUNAT_FPG, timeout=settings.TIMEOUT)

        # llenar formulario
        page.fill('input[name="ruc"]', ruc)
        page.select_option('select[name="formulario"]', "0710")
        page.select_option('select[name="tipnro"]', "01")
        page.fill('input[name="nroorden"]', orden)
        page.click('input[name="B1"]')

        page.wait_for_timeout(3000)
        html = page.content()
        with open("debug_sunat.html", "w", encoding="utf-8") as f:
            f.write(html)
        browser.close()

    soup = BeautifulSoup(html, "html.parser")

    def obtener_texto(label):
        fila = soup.find("div", string=lambda x: x and label in x)
        if not fila:
            return None
        valor = fila.find_next("div").find_next("div").text
        return valor.strip()

    # datos principales
    data = {
        "ruc": obtener_texto("RUC"),
        "formulario": obtener_texto("Formulario"),
        "fecha_presentacion": obtener_texto("Fecha de presentación"),
        "periodo": obtener_texto("Periodo"),
        "orden": obtener_texto("Número de Orden"),
        "tributos": []
    }

    # tabla de montos
    tabla = soup.find("table", id="tblVeriPagoRptaUno")
    if tabla:
        filas = tabla.tbody.find_all("tr")
        for f in filas:
            celdas = f.find_all("td")
            data["tributos"].append({
                "casilla": celdas[0].text.strip(),
                "descripcion": celdas[1].text.strip(),
                "importe": celdas[2].text.strip()
            })

    return data