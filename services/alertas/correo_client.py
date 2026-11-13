import smtplib
from email.message import EmailMessage
from core.config import settings


def enviar_correo(asunto: str, html: str, adjuntos: list[tuple[str, bytes, str]] | None = None,
                  destinatarios: str | None = None):
    """
    Envia un correo por SMTP (Gmail).
    adjuntos: lista de (nombre_archivo, contenido, mime) ej: ("data.csv", b"...", "text/csv")
    destinatarios: correos separados por coma. Si no se envia, usa ALERTA_DESTINATARIOS
    """

    destinatarios = [d.strip() for d in (destinatarios or settings.ALERTA_DESTINATARIOS or "").split(",") if d.strip()]

    if not destinatarios:
        raise Exception("No hay destinatarios configurados en ALERTA_DESTINATARIOS")

    msg = EmailMessage()
    msg["Subject"] = asunto
    msg["From"] = settings.SMTP_REMITENTE or settings.SMTP_USER
    msg["To"] = ", ".join(destinatarios)
    msg.set_content("Este correo requiere un cliente compatible con HTML.")
    msg.add_alternative(html, subtype="html")

    for nombre, contenido, mime in adjuntos or []:
        maintype, subtype = mime.split("/")
        msg.add_attachment(contenido, maintype=maintype, subtype=subtype, filename=nombre)

    if not settings.SMTP_PORT.isdigit():
        raise Exception(f"SMTP_PORT debe ser un número (ej: 587). Valor actual: '{settings.SMTP_PORT}'")

    try:
        with smtplib.SMTP(settings.SMTP_HOST, int(settings.SMTP_PORT), timeout=60) as smtp:
            smtp.ehlo()

            # TLS solo si el servidor lo ofrece (un relay interno puede no tenerlo)
            if smtp.has_extn("starttls"):
                smtp.starttls()
                smtp.ehlo()

            # Login solo si el servidor lo pide y hay credenciales
            if smtp.has_extn("auth") and settings.SMTP_USER and settings.SMTP_PASSWORD:
                smtp.login(settings.SMTP_USER.strip(), settings.SMTP_PASSWORD)

            smtp.send_message(msg)

    except (TimeoutError, ConnectionError, OSError) as e:
        if isinstance(e, smtplib.SMTPException):
            raise
        raise Exception(f"No se pudo conectar al servidor de correo {settings.SMTP_HOST}:{settings.SMTP_PORT} ({e})")
