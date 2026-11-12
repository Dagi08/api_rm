import smtplib
from email.message import EmailMessage
from core.config import settings


def enviar_correo(asunto: str, html: str, adjuntos: list[tuple[str, bytes, str]] | None = None):
    """
    Envia un correo por SMTP (Outlook / Office 365).
    adjuntos: lista de (nombre_archivo, contenido, mime) ej: ("data.csv", b"...", "text/csv")
    """

    destinatarios = [d.strip() for d in (settings.ALERTA_DESTINATARIOS or "").split(",") if d.strip()]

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

    with smtplib.SMTP(settings.SMTP_HOST, int(settings.SMTP_PORT)) as smtp:
        smtp.starttls()
        smtp.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
        smtp.send_message(msg)
