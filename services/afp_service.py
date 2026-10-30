# services/afp_service.py
from __future__ import annotations
import unicodedata
from dataclasses import dataclass

URL_AFP = "https://servicios.sbs.gob.pe/ReporteSituacionPrevisional/Afil_Consulta.aspx"

TIPOS_DOCUMENTO = {
    "dni": "00",
    "ce": "01",
    "carne_militar": "02",
    "carne_trabajo": "03",
    "pasaporte": "04",
}

SELECTORES_RESULTADO = {
    "fecha_consulta": "#ctl00_ContentPlaceHolder1_lblFechaReg",
    "fecha_afiliacion": "#ctl00_ContentPlaceHolder1_lblFec_ing",
    "afp": "#ctl00_ContentPlaceHolder1_lblAfp_act",
    "codigo_spp": "#ctl00_ContentPlaceHolder1_lblCod_afi",
    "situacion": "#ctl00_ContentPlaceHolder1_lblSituacion",
    "ultimo_aporte": "#ctl00_ContentPlaceHolder1_lblFec_dev",
    "detalle_situacion": "#ctl00_ContentPlaceHolder1_TxtBoxSit_Det",
    "detalle_aportes": "#ctl00_ContentPlaceHolder1_TxtBoxApor_Obl",
}

@dataclass(frozen=True)
class DatosAfiliado:
    numero_documento: str
    apellido_paterno: str
    apellido_materno: str
    primer_nombre: str
    tipo_documento: str
    segundo_nombre: str = ""


class AfpService:
    def __init__(self):
        pass

    def _sin_tildes(self, texto: str) -> str:
        return "".join(
            caracter
            for caracter in unicodedata.normalize("NFD", texto.strip())
            if unicodedata.category(caracter) != "Mn"
        ).upper()

    def _validar(self, datos: DatosAfiliado) -> None:
        tipo_doc_limpio = datos.tipo_documento.lower().strip()
        if tipo_doc_limpio not in TIPOS_DOCUMENTO:
            raise ValueError(
                f"Tipo de documento inválido ({datos.tipo_documento}). Use: {', '.join(TIPOS_DOCUMENTO.keys())}"
            )
        if not datos.numero_documento.strip().isdigit():
            raise ValueError("El número de documento debe contener únicamente dígitos")

        obligatorios = {
            "apellido paterno": datos.apellido_paterno,
            "apellido materno": datos.apellido_materno,
            "primer nombre": datos.primer_nombre,
        }
        faltantes = [nombre for nombre, valor in obligatorios.items() if not valor or not valor.strip()]
        if faltantes:
            raise ValueError(f"Faltan datos obligatorios: {', '.join(faltantes)}")

    def _extraer_resultado(self, page) -> dict[str, str]:
        resultado: dict[str, str] = {}
        for nombre, selector in SELECTORES_RESULTADO.items():
            elemento = page.locator(selector)
            resultado[nombre] = elemento.inner_text().strip() if elemento.count() else ""
        return resultado

    def consultar_afp(self, tipo_doc: str, num_documento: str, apellido_paterno: str, apellido_materno: str, primer_nombre: str, segundo_nombre: str | None = None, timeout_segundos: int = 180,) -> dict[str, str]:

        segundo_nom_limpio = segundo_nombre if segundo_nombre else ""
        
        datos = DatosAfiliado(
            tipo_documento=tipo_doc,
            numero_documento=num_documento,
            apellido_paterno=apellido_paterno,
            apellido_materno=apellido_materno,
            primer_nombre=primer_nombre,
            segundo_nombre=segundo_nom_limpio
        )

        try:
            from playwright.sync_api import Error as PlaywrightError
            from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
            from playwright.sync_api import sync_playwright
        except ImportError as error:
            raise RuntimeError(
                "Falta Playwright. Ejecute: pip install playwright; playwright install chromium"
            ) from error

        self._validar(datos)
        timeout = timeout_segundos * 1000

        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=False)
            context = browser.new_context(locale="es-PE")
            page = context.new_page()
            page.set_default_timeout(timeout)

            try:
                page.goto(URL_AFP, wait_until="domcontentloaded")
                
                tipo_doc_key = datos.tipo_documento.lower().strip()
                page.locator("#ctl00_ContentPlaceHolder1_cboTipoDoc").select_option(
                    TIPOS_DOCUMENTO[tipo_doc_key]
                )

                campos = {
                    "#ctl00_ContentPlaceHolder1_txtNumeroDoc": datos.numero_documento.strip(),
                    "#ctl00_ContentPlaceHolder1_txtAp_pat": self._sin_tildes(datos.apellido_paterno),
                    "#ctl00_ContentPlaceHolder1_txtAp_mat": self._sin_tildes(datos.apellido_materno),
                    "#ctl00_ContentPlaceHolder1_txtPri_nom": self._sin_tildes(datos.primer_nombre),
                    "#ctl00_ContentPlaceHolder1_txtSeg_nom": self._sin_tildes(datos.segundo_nombre),
                }
                for selector, valor in campos.items():
                    page.locator(selector).fill(valor)

                resultado: dict[str, str] = {}
                
                try:
                    page.wait_for_function(
                        "typeof window.grecaptcha !== 'undefined' && "
                        "typeof window.grecaptcha.execute === 'function'",
                        timeout=timeout,
                    )
                    boton_buscar = page.locator("#ctl00_ContentPlaceHolder1_btnBuscar")
                    boton_buscar.wait_for(state="visible", timeout=timeout)

                    with page.expect_navigation(wait_until="domcontentloaded", timeout=timeout):
                        boton_buscar.click(no_wait_after=True)

                    panel = page.locator("#ctl00_ContentPlaceHolder1_pnlConfirmar")
                    if panel.count() == 0 or not panel.is_visible():
                        mensaje = page.locator("#ctl00_ContentPlaceHolder1_lblErrorTxt")
                        detalle = (
                            mensaje.inner_text().strip()
                            if mensaje.count()
                            else "La SBS no devolvió el reporte."
                        )
                        raise RuntimeError(detalle)
                        
                except PlaywrightTimeoutError as error:
                    raise RuntimeError(
                        "La SBS no completó la consulta dentro del tiempo límite. "
                        "Si apareció un reCAPTCHA, resuélvalo sin cerrar la ventana."
                    ) from error
                except PlaywrightError as error:
                    if page.is_closed() or "closed" in str(error).lower():
                        raise RuntimeError(
                            "La ventana de consulta se cerró antes de recibir la respuesta."
                        ) from error
                    raise
                    
                resultado = self._extraer_resultado(page)
                return resultado
                
            finally:
                if browser.is_connected():
                    context.close()
                    browser.close()
