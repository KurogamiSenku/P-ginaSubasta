import smtplib
import ssl
import threading
import unicodedata
from email.message import EmailMessage
from email.utils import formataddr, formatdate, make_msgid

from flask import current_app, render_template

from extensions import db
from models import AdminSettings

NOT_CONFIGURED = "El correo no está configurado. Completa la sección «Conexión de correo»."


def get_admin_settings():
    settings = db.session.get(AdminSettings, 1)
    if settings is None:
        settings = AdminSettings(
            id=1,
            display_name=current_app.config["SITE_NAME"],
            contact_email=current_app.config.get("MAIL_FROM"),
            smtp_use_tls=current_app.config.get("MAIL_USE_TLS", True),
        )
    return settings


def _clean(value):
    """Quita espacios y caracteres invisibles que se cuelan al copiar y pegar."""
    return "".join(
        char
        for char in value or ""
        if not char.isspace() and unicodedata.category(char) not in {"Cc", "Cf"}
    )


def gmail_password_problem(password):
    """Google siempre entrega contraseñas de aplicación de 16 letras."""
    password = _clean(password)
    if len(password) == 16 and password.isascii() and password.isalnum():
        return None
    return (
        f"La contraseña guardada tiene {len(password)} caracteres y las de aplicación de "
        "Google tienen 16 letras. Revisa que no sea la contraseña normal de la cuenta."
    )


def _connection():
    """Une los datos del panel con las variables de entorno y ajusta los de Gmail."""
    settings = get_admin_settings()
    config = current_app.config
    host = _clean(settings.smtp_host or config.get("MAIL_HOST")).lower()
    user = _clean(settings.smtp_user or config.get("MAIL_USERNAME"))
    password = settings.smtp_password or config.get("MAIL_PASSWORD") or ""
    sender = settings.contact_email or config.get("MAIL_FROM") or user
    is_gmail = host == "smtp.gmail.com"
    if is_gmail:
        # Google muestra la contraseña de aplicación en grupos separados por espacios.
        password = _clean(password)
        # Gmail envía desde la cuenta autenticada; el correo de contacto recibe las respuestas.
        sender = user or sender
    return {
        "host": host,
        "port": int(settings.smtp_port or config.get("MAIL_PORT") or 587),
        "user": user,
        "password": password,
        "sender": sender,
        "use_tls": is_gmail or bool(settings.smtp_use_tls),
        "is_gmail": is_gmail,
    }


def render_mail(heading, paragraphs, details=(), quote=None):
    context = {
        "heading": heading,
        "paragraphs": [text for text in paragraphs if text],
        "details": [(label, value) for label, value in details if value not in (None, "")],
        "quote": quote,
        "settings": get_admin_settings(),
    }
    return (
        render_template("email/message.txt", **context),
        render_template("email/message.html", **context),
    )


def send_mail(
    to_email,
    subject,
    heading,
    paragraphs,
    details=(),
    quote=None,
    reply_to=None,
    attachments=None,
):
    """Envía un correo con versión HTML, versión de texto y la firma del administrador."""
    connection = _connection()
    if not connection["host"] or not connection["sender"] or not to_email:
        return False, NOT_CONFIGURED

    settings = get_admin_settings()
    text, html = render_mail(heading, paragraphs, details, quote)
    phase = "preparar mensaje"
    try:
        message = EmailMessage()
        message["From"] = formataddr((settings.display_name, connection["sender"]))
        message["To"] = to_email
        message["Subject"] = " ".join(subject.split())
        message["Date"] = formatdate(localtime=False)
        message["Message-ID"] = make_msgid(domain=connection["sender"].rsplit("@", 1)[-1])
        answer_to = reply_to or settings.contact_email
        if answer_to and answer_to != connection["sender"]:
            message["Reply-To"] = answer_to
        message.set_content(text)
        message.add_alternative(html, subtype="html")
        for filename, content, mime_type in attachments or []:
            maintype, subtype = (mime_type or "application/octet-stream").split("/", 1)
            message.add_attachment(
                content,
                maintype=maintype,
                subtype=subtype,
                filename=filename,
            )

        context = ssl.create_default_context()
        phase = "abrir conexión SMTP/TLS"
        if connection["port"] == 465:
            server = smtplib.SMTP_SSL(connection["host"], 465, timeout=15, context=context)
        else:
            server = smtplib.SMTP(connection["host"], connection["port"], timeout=15)
        with server:
            if connection["port"] != 465 and connection["use_tls"]:
                phase = "negociar STARTTLS"
                server.starttls(context=context)
            if connection["user"]:
                phase = "autenticar con SMTP"
                server.login(connection["user"], connection["password"])
            phase = "entregar mensaje"
            server.send_message(message)
    except smtplib.SMTPAuthenticationError:
        current_app.logger.error("El servidor de correo rechazó el usuario o la contraseña.")
        if connection["is_gmail"]:
            return False, (
                "Gmail rechazó los datos. Usa una contraseña de aplicación de 16 letras, "
                "no la contraseña normal de la cuenta."
            )
        return False, "El servidor de correo rechazó el usuario o la contraseña."
    except smtplib.SMTPNotSupportedError as exc:
        current_app.logger.error("Falló correo durante '%s': %s", phase, exc)
        return False, (
            "El servidor no permite iniciar sesión con esta configuración. Para Gmail usa "
            "smtp.gmail.com, puerto 587 y la conexión segura (STARTTLS) activada."
        )
    except UnicodeEncodeError as exc:
        current_app.logger.error("Falló correo durante '%s': %s", phase, exc)
        return False, (
            "El usuario, la contraseña o la dirección tienen un carácter no permitido, como "
            "una tilde o una ñ. Escríbelos de nuevo."
        )
    except (smtplib.SMTPServerDisconnected, TimeoutError) as exc:
        current_app.logger.error("Falló correo durante '%s': %s", phase, exc)
        return False, (
            f"El servidor cerró la conexión o no respondió al {phase}. Prueba con el puerto 465 "
            "y revisa si un antivirus, una VPN o la red bloquean el correo."
        )
    except smtplib.SMTPRecipientsRefused:
        return False, "El servidor rechazó la dirección del destinatario."
    except (smtplib.SMTPException, OSError, ValueError) as exc:
        current_app.logger.error("Falló correo durante '%s': %s", phase, exc)
        return False, f"Falló el correo al {phase}. Revisa el registro de Flask."
    return True, None


def queue_mail(*args, **kwargs):
    """Envía en segundo plano para que la página no espere al servidor de correo."""
    app = current_app._get_current_object()

    def deliver():
        with app.app_context():
            sent, error = send_mail(*args, **kwargs)
            if not sent:
                app.logger.warning("Correo sin enviar: %s", error)

    if app.testing:
        deliver()
    else:
        threading.Thread(target=deliver, daemon=True).start()


def notify_administrator(subject, heading, details, message, reply_to, attachments=None):
    """Avisa al administrador. La solicitud ya está guardada, así que un fallo no la pierde."""
    queue_mail(
        get_admin_settings().contact_email,
        subject,
        heading,
        ["Responde este correo para escribirle directamente al cliente, o hazlo desde tu panel."],
        details=details,
        quote=message,
        reply_to=reply_to,
        attachments=attachments,
    )
