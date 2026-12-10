import os

import requests
from flask import current_app
from flask_mail import Message

from app.features.email import mail


class EmailService:
    BREVO_API_URL = "https://api.brevo.com/v3/smtp/email"

    def send_email(self, recipient: str, subject: str, body: str, html: str | None = None) -> None:
        environment = current_app.config.get("FLASK_ENV") or os.getenv("FLASK_ENV", "development")

        if environment == "production":
            self._send_with_brevo(recipient, subject, body, html)
            return

        if not current_app.testing and not (
            current_app.config.get("MAIL_SERVER") and current_app.config.get("MAIL_DEFAULT_SENDER")
        ):
            raise RuntimeError("Email delivery requires MAIL_SERVER and MAIL_DEFAULT_SENDER configuration.")

        message = Message(
            subject=subject,
            recipients=[recipient],
            body=body,
            html=html,
        )
        mail.send(message)

    def _send_with_brevo(self, recipient: str, subject: str, body: str, html: str | None) -> None:
        api_key = current_app.config.get("BREVO_API_KEY")
        sender = current_app.config.get("MAIL_DEFAULT_SENDER")

        if not api_key:
            raise RuntimeError("Email delivery in production requires BREVO_API_KEY configuration.")
        if not sender:
            raise RuntimeError("Email delivery in production requires MAIL_DEFAULT_SENDER configuration.")

        payload = {
            "sender": {"email": sender},
            "to": [{"email": recipient}],
            "subject": subject,
            "textContent": body,
        }
        if html:
            payload["htmlContent"] = html

        response = requests.post(
            self.BREVO_API_URL,
            headers={
                "accept": "application/json",
                "api-key": api_key,
                "content-type": "application/json",
            },
            json=payload,
            timeout=10,
        )
        response.raise_for_status()
