from dotenv import load_dotenv
import os

load_dotenv()

class Settings:
    DB_NAME = os.getenv("DB_NAME")
    DB_ENGINE = os.getenv("DB_ENGINE")
    DB_USER = os.getenv("DB_USER")
    DB_PASSWORD = os.getenv("DB_PASSWORD")
    DB_HOST = os.getenv("DB_HOST")
    DB_PORT = os.getenv("DB_PORT")
    DB_DRIVER = os.getenv("DB_DRIVER")
    DB_EXTRA_PARAMS = os.getenv("DB_EXTRA_PARAMS", "")

    #Base de datos Negocio
    NEG_DB_NAME = os.getenv("NEG_DB_NAME")
    NEG_DB_USER = os.getenv("NEG_DB_USER")
    NEG_DB_PASSWORD = os.getenv("NEG_DB_PASSWORD")
    NEG_DB_HOST = os.getenv("NEG_DB_HOST")
    NEG_DB_PORT = os.getenv("NEG_DB_PORT")
    NEG_DB_DRIVER = os.getenv("NEG_DB_DRIVER")
    NEG_DB_EXTRA_PARAMS = os.getenv("NEG_DB_EXTRA_PARAMS", "")


    #Scrap pagina SUNAT
    URL_SUNAT_FPG = "https://ww1.sunat.gob.pe/cl-ti-itveripagformul/vpS01Alias" # Verificacion de Pagos por Formulario
    URL_SUNAT_CRI = "https://e-consultaruc.sunat.gob.pe/cl-ti-itmrconsruc/FrameCriterioBusquedaWeb.jsp" # Consulta RUC (Individual)
    URL_SUNAT_CRM = "https://e-consultaruc.sunat.gob.pe/cl-ti-itmrconsmulruc/jrmS00Alias" # Consulta RUC (Multiple)

    TIMEOUT = 60000

    #Api interna Score
    CORE_URL = os.getenv("CORE_URL")  #Obtener ID de la prediccion
    PRED_URL_TEMPLATE = os.getenv("PRED_URL_TEMPLATE") #Buscar la predicion por la ID generada

    #Snowflake (autenticacion con llave RSA)
    SF_ACCOUNT = os.getenv("SF_ACCOUNT")
    SF_USER = os.getenv("SF_USER")
    SF_PRIVATE_KEY_PATH = os.getenv("SF_PRIVATE_KEY_PATH") #Ruta del archivo .p8 / .pem
    SF_PRIVATE_KEY_PASSPHRASE = os.getenv("SF_PRIVATE_KEY_PASSPHRASE") #Solo si la llave tiene clave
    SF_WAREHOUSE = os.getenv("SF_WAREHOUSE")
    SF_DATABASE = os.getenv("SF_DATABASE")
    SF_SCHEMA = os.getenv("SF_SCHEMA")
    SF_ROLE = os.getenv("SF_ROLE")

    #Correo de alertas (Outlook / Office 365)
    MAIL_SERVER = (os.getenv("MAIL_SERVER") or "").strip() #Servidor de correo interno (relay)
    SMTP_HOST = (os.getenv("SMTP_HOST") or "").strip() or MAIL_SERVER or "smtp.office365.com"
    SMTP_PORT = (os.getenv("SMTP_PORT") or "").strip() or ("25" if MAIL_SERVER else "587")
    SMTP_USER = os.getenv("SMTP_USER")
    SMTP_PASSWORD = os.getenv("SMTP_PASSWORD")
    SMTP_REMITENTE = os.getenv("SMTP_REMITENTE")
    ALERTA_DESTINATARIOS = os.getenv("ALERTA_DESTINATARIOS") #Separados por coma


settings = Settings()

