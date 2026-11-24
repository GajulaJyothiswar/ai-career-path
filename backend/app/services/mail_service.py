"""Transactional email delivery with a development-only console fallback."""

from __future__ import annotations

from flask import current_app
from flask_mail import Message

from app.extensions import mail


def smtp_configured() -> bool:
    return bool(current_app.config.get("MAIL_SERVER") and current_app.config.get("MAIL_DEFAULT_SENDER"))


def send_transactional_email(subject: str, recipient: str, body: str) -> bool:
    """Send an email; return False when SMTP is not configured.

    No secret value is written to the application log here.
    """
    if not smtp_configured():
        return False
    message = Message(
        subject=subject,
        recipients=[recipient],
        body=body,
        sender=current_app.config["MAIL_DEFAULT_SENDER"],
    )
    try:
        mail.send(message)
        return True
    except Exception:
        current_app.logger.exception("Failed to send email to %s", recipient)
        return False


def deliver_verification_code(recipient: str, code: str) -> None:
    if send_transactional_email(
        "Verify your PathFinderAI email",
        recipient,
        f"Your email verification code is {code}. It expires in "
        f"{current_app.config['OTP_EXPIRY_MINUTES']} minutes.",
    ):
        return
    if current_app.config.get("DEV_OTP_TO_CONSOLE"):
        # Development convenience only. Never enabled in production by default.
        print(f"[DEV OTP] {recipient}: {code}", flush=True)


def deliver_password_reset_code(recipient: str, token: str) -> None:
    if send_transactional_email(
        "Reset your PathFinderAI password",
        recipient,
        f"Copy this one-time token and paste it into the password reset form in PathFinderAI: {token}\n"
        f"Do not put the token in a URL or share it. It expires in "
        f"{current_app.config['PASSWORD_RESET_EXPIRY_MINUTES']} minutes.",
    ):
        return
    if current_app.config.get("DEV_OTP_TO_CONSOLE"):
        print(f"[DEV RESET TOKEN] {recipient}: {token}", flush=True)
