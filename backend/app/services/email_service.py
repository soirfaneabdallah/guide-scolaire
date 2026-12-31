# backend/app/services/email_service.py

import logging
from html import escape
import smtplib
import ssl
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from typing import Optional

from ..core.config import settings

logger = logging.getLogger(__name__)


class EmailService:
    """
    Service d'envoi d'emails.

    En développement, les emails ne sont pas envoyés si SMTP n'est pas configuré.
    En prod : configure SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASSWORD.
    """

    def __init__(self):
        self.smtp_host = getattr(settings, "SMTP_HOST", None)
        self.smtp_port = getattr(settings, "SMTP_PORT", 587)
        self.smtp_user = getattr(settings, "SMTP_USER", None)
        self.smtp_password = getattr(settings, "SMTP_PASSWORD", None)
        self.from_email = getattr(
            settings, "SMTP_FROM", "noreply@elearningai.km"
        )
        self.enabled = all([
            self.smtp_host,
            self.smtp_user,
            self.smtp_password,
        ])

        if not self.enabled:
            logger.warning(
                "⚠️ [Email] SMTP non configuré — emails loggés uniquement"
            )

    def send_password_reset_email(
        self,
        to_email: str,
        user_name: str,
        reset_token: str,
    ) -> bool:
        """Envoie un email de réinitialisation de mot de passe."""
        reset_url = f"{settings.FRONTEND_URL}/reset-password?token={reset_token}"

        subject = "Réinitialisation de ton mot de passe E-learningAI"

        safe_user_name = escape(user_name)
        html_content = f"""
        <!DOCTYPE html>
        <html>
        <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
            <div style="max-width: 600px; margin: 0 auto; padding: 20px;">
                <h1 style="color: #4F46E5;">Bonjour {safe_user_name},</h1>

                <p>Tu as demandé à réinitialiser ton mot de passe sur <strong>E-learningAI</strong>.</p>

                <p>Clique sur le bouton ci-dessous pour créer un nouveau mot de passe :</p>

                <p style="text-align: center; margin: 32px 0;">
                    <a href="{reset_url}"
                       style="display: inline-block; padding: 14px 32px; background: #4F46E5; color: #fff; text-decoration: none; border-radius: 8px; font-weight: 600;">
                        Réinitialiser mon mot de passe
                    </a>
                </p>

                <p style="color: #666; font-size: 14px;">
                    ⏱ Ce lien expirera dans <strong>1 heure</strong>.
                </p>

                <p style="color: #666; font-size: 14px;">
                    Si tu n'as pas demandé cette réinitialisation, ignore cet email.
                    Ton mot de passe restera inchangé.
                </p>

                <hr style="border: none; border-top: 1px solid #eee; margin: 32px 0;">

                <p style="color: #999; font-size: 12px;">
                    © 2026 E-learningAI · Comores
                </p>
            </div>
        </body>
        </html>
        """

        # Never write reset links or tokens to application logs.
        if not self.enabled:
            logger.warning("Password reset email not sent: SMTP is not configured.")
            return False

        # En prod : envoyer
        try:
            msg = MIMEMultipart("alternative")
            msg["Subject"] = subject
            msg["From"] = self.from_email
            msg["To"] = to_email
            msg.attach(MIMEText(html_content, "html"))

            with smtplib.SMTP(self.smtp_host, self.smtp_port, timeout=15) as server:
                server.starttls(context=ssl.create_default_context())
                server.login(self.smtp_user, self.smtp_password)
                server.send_message(msg)

            logger.info("Password reset email sent.")
            return True
        except Exception as e:
            logger.error("Email delivery failed: %s", type(e).__name__)
            return False