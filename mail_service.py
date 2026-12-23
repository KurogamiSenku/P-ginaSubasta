import smtplib
from email.message import EmailMessage

from flask import current_app

from extensions import db
from models import AdminSettings


def get_admin_settings():
    settings = db.session.get(AdminSettings, 1)
    if settings is None:
        settings = AdminSettings(
            id=1,
            display_name=current_app.config["SITE_NAME"],
            contact_email=current_app.config.get("MAIL_FROM"),
        )
    return settings


def send_mail(to_email, subject, body, reply_to=None):
    settings = get_admin_settings()
    host = settings.smtp_host or current_app.config.get("MAIL_HOST")
    port = settings.smtp_port or current_app.config.get("MAIL_PORT")
    user = settings.smtp_user or current_app.config.get("MAIL_USERNAME")
    password = settings.smtp_password or current_app.config.get("MAIL_PASSWORD")
    sender = settings.contact_email or current_app.config.get("MAIL_FROM") or user
    if not host or not port or not sender or not to_email:
        return False, "El correo no está configurado. El administrador puede hacerlo desde el panel."

    try:
        message = EmailMessage()
        message["From"] = f"{settings.display_name} <{sender}>"
        message["To"] = to_email
        message["Subject"] = " ".join(subject.split())
        if reply_to:
            message["Reply-To"] = reply_to
        message.set_content(body)
        with smtplib.SMTP(host, int(port), timeout=15) as server:
            if settings.smtp_use_tls:
                server.starttls()
            if user:
                server.login(user, password or "")
            server.send_message(message)
    except (smtplib.SMTPException, OSError, ValueError) as exc:
        current_app.logger.error("SMTP send failed: %s", exc)
        return False, "No se pudo enviar el correo en este momento."
    return True, None


def signed_message_body(introduction, extra_details=None):
    settings = get_admin_settings()
    details = []
    if settings.phone:
        details.append(f"Telefono: {settings.phone}")
    if settings.whatsapp:
        details.append(f"WhatsApp: {settings.whatsapp}")
    if settings.contact_email:
        details.append(f"Correo: {settings.contact_email}")
    if settings.address:
        details.append(f"Direccion: {settings.address}")

    lines = [introduction]
    if extra_details:
        lines.extend(["", extra_details])
    if details:
        lines.extend(["", "Datos de contacto:", *details])
    if settings.signature:
        lines.extend(["", "—", settings.signature])
    else:
        lines.extend(["", "—", settings.display_name])
    return "\n".join(lines)
