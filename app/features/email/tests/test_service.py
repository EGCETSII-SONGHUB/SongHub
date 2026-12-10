from unittest.mock import Mock

import pytest
from flask import Flask

from app.features.email import mail
from app.features.email.services import EmailService

pytestmark = pytest.mark.unit


def test_send_email_uses_flask_mail(monkeypatch):
    app = Flask(__name__)
    app.config.update(
        FLASK_ENV="development",
        MAIL_SERVER="localhost",
        MAIL_DEFAULT_SENDER="noreply@example.com",
        TESTING=False,
    )
    mail.init_app(app)
    send = Mock()
    monkeypatch.setattr(mail, "send", send)

    with app.app_context():
        EmailService().send_email(
            recipient="user@example.com",
            subject="Welcome",
            body="Welcome to UVLHub.",
        )

    message = send.call_args.args[0]
    assert message.subject == "Welcome"
    assert message.recipients == ["user@example.com"]
    assert message.body == "Welcome to UVLHub."


def test_send_email_uses_brevo_in_production(monkeypatch):
    app = Flask(__name__)
    app.config.update(
        FLASK_ENV="production",
        MAIL_DEFAULT_SENDER="noreply@example.com",
        BREVO_API_KEY="brevo-test-key",
    )

    response = Mock()
    post = Mock(return_value=response)
    monkeypatch.setattr("app.features.email.services.requests.post", post)

    with app.app_context():
        EmailService().send_email(
            recipient="user@example.com",
            subject="Welcome",
            body="Welcome to UVLHub.",
            html="<p>Welcome to UVLHub.</p>",
        )

    response.raise_for_status.assert_called_once_with()
    assert post.call_args.args == ("https://api.brevo.com/v3/smtp/email",)
    assert post.call_args.kwargs["headers"]["api-key"] == "brevo-test-key"
    assert post.call_args.kwargs["json"] == {
        "sender": {"email": "noreply@example.com"},
        "to": [{"email": "user@example.com"}],
        "subject": "Welcome",
        "textContent": "Welcome to UVLHub.",
        "htmlContent": "<p>Welcome to UVLHub.</p>",
    }
