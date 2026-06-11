"""Notification service — email alerts for agent handoff"""
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from app.core.config import get_settings

settings = get_settings()


async def send_handoff_notification(
    to_email: str,
    visitor_name: str,
    conversation_id: str,
    last_message: str,
    org_name: str,
):
    """Send email notification when a visitor needs human support."""
    subject = f"[{org_name}] Nouvelle demande de support - {visitor_name}"

    body = f"""
Bonjour,

Un visiteur a besoin d'un agent humain sur {org_name}.

👤 Visiteur : {visitor_name}
💬 Dernier message : {last_message[:200]}
🔗 Conversation : {conversation_id}

Connectez-vous au dashboard pour répondre :
{settings.APP_NAME}/admin

--
Chatbot Platform
"""

    # Use env vars for SMTP config
    smtp_host = getattr(settings, "SMTP_HOST", "localhost")
    smtp_port = getattr(settings, "SMTP_PORT", 587)
    smtp_user = getattr(settings, "SMTP_USER", "")
    smtp_password = getattr(settings, "SMTP_PASSWORD", "")
    smtp_from = getattr(settings, "SMTP_FROM", "noreply@chatbot.local")

    if smtp_host == "localhost":
        # SMTP not configured — skip
        return

    msg = MIMEMultipart()
    msg["Subject"] = subject
    msg["From"] = smtp_from
    msg["To"] = to_email
    msg.attach(MIMEText(body, "plain", "utf-8"))

    # Celery task would send this asynchronously
    try:
        with smtplib.SMTP(smtp_host, smtp_port, timeout=10) as server:
            server.starttls()
            if smtp_user:
                server.login(smtp_user, smtp_password)
            server.sendmail(smtp_from, [to_email], msg.as_string())
    except Exception:
        pass  # Silent fail — don't break the chat flow
