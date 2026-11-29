"""Sending the few emails the family area needs (password reset links), over SMTP."""

import logging
import smtplib
import ssl
from email.message import EmailMessage

from starlette.concurrency import run_in_threadpool

from .config import Settings

log = logging.getLogger("auth.mail")


def mail_enabled(settings: Settings) -> bool:
    return bool(settings.smtp_host and settings.mail_from)


def _send(settings: Settings, to: str, subject: str, body: str) -> None:
    host, _, port = settings.smtp_host.partition(":")
    msg = EmailMessage()
    msg["From"], msg["To"], msg["Subject"] = settings.mail_from, to, subject
    msg.set_content(body)
    with smtplib.SMTP(host, int(port or 587), timeout=15) as smtp:
        smtp.starttls(context=ssl.create_default_context())
        if settings.smtp_username:
            smtp.login(settings.smtp_username, settings.smtp_password.strip())
        smtp.send_message(msg)


async def send_mail(settings: Settings, to: str, subject: str, body: str) -> bool:
    """Send one email; never raises. Returns whether it was handed to the mail server."""
    if not mail_enabled(settings):
        return False
    try:
        await run_in_threadpool(_send, settings, to, subject, body)
        return True
    except Exception as e:  # a mail outage must not break sign-in pages
        log.warning("Couldn't send email", extra={"fields": {"error": repr(e)}})
        return False
