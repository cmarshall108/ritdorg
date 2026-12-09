"""Send announcements through the local SMTP server.

SMTP is optional. When SMTP_HOST and SMTP_FROM are unset, sends are skipped
so drafts and tests still publish. Each subscriber gets their own message
so the list is not exposed in To or Cc.
"""
from __future__ import annotations

import html
import logging
import os
import smtplib
import ssl
from email.message import EmailMessage
from hmac import compare_digest, new as hmac_new
from hashlib import sha256
from typing import Optional
from urllib.parse import quote

from . import auth

logger = logging.getLogger(__name__)

_DEFAULT_BASE = "https://www.ritd.org"


def smtp_configured() -> bool:
    return bool(os.environ.get("SMTP_HOST") and os.environ.get("SMTP_FROM"))


def public_base_url() -> str:
    return (os.environ.get("PUBLIC_BASE_URL") or _DEFAULT_BASE).rstrip("/")


def _secret() -> bytes:
    return (os.environ.get("SECRET_KEY") or "dev-secret-change-me").encode()


def unsubscribe_token(email: str) -> str:
    return hmac_new(_secret(), email.strip().lower().encode(), sha256).hexdigest()


def unsubscribe_url(email: str) -> str:
    token = unsubscribe_token(email)
    return (
        f"{public_base_url()}/email/unsubscribe"
        f"?email={quote(email)}&token={token}"
    )


def token_matches(email: str, token: str) -> bool:
    if not email or not token:
        return False
    expected = unsubscribe_token(email)
    return compare_digest(expected, token)


def _footer(email: str) -> tuple[str, str]:
    url = unsubscribe_url(email)
    text = f"\n\n—\nUnsubscribe: {url}\n"
    safe = html.escape(url, quote=True)
    markup = (
        '<p style="margin-top:28px;font-size:13px;color:#64748b;">'
        f'You are receiving this because you shared your email with RITDorg. '
        f'<a href="{safe}">Unsubscribe</a>.</p>'
    )
    return text, markup


def send_message(*, to: str, subject: str, text: str, html_body: str,
                 reply_to: Optional[str] = None) -> None:
    """Send one message. Raises if SMTP is not configured or delivery fails."""
    host = os.environ.get("SMTP_HOST", "")
    if not host or not os.environ.get("SMTP_FROM"):
        raise RuntimeError("SMTP is not configured")
    port = int(os.environ.get("SMTP_PORT") or "587")
    sender = os.environ["SMTP_FROM"]
    message = EmailMessage()
    message["From"] = f"RITDorg <{sender}>"
    message["To"] = to
    message["Subject"] = subject
    if reply_to:
        message["Reply-To"] = reply_to
    message.set_content(text)
    message.add_alternative(html_body, subtype="html")

    use_tls = os.environ.get("SMTP_STARTTLS", "yes").lower() not in {"0", "no", "false"}
    verify = os.environ.get("SMTP_SSL_VERIFY", "yes").lower() not in {"0", "no", "false"}
    with smtplib.SMTP(host, port, timeout=20) as smtp:
        smtp.ehlo()
        if use_tls:
            context = ssl.create_default_context() if verify else ssl._create_unverified_context()
            smtp.starttls(context=context)
            smtp.ehlo()
        user = os.environ.get("SMTP_USER")
        password = os.environ.get("SMTP_PASSWORD")
        if user and password:
            smtp.login(user, password)
        smtp.send_message(message)


def notify_subscribers(*, subject: str, text: str, html_body: str) -> dict:
    """Email every subscriber. Returns counts; never raises."""
    if not smtp_configured():
        logger.info("Skipping subscriber email %r; SMTP is not configured", subject)
        return {"sent": 0, "failed": 0, "skipped": True}
    sent = failed = 0
    for email in auth.list_subscriber_emails():
        extra_text, extra_html = _footer(email)
        try:
            send_message(
                to=email,
                subject=subject,
                text=text + extra_text,
                html_body=html_body + extra_html,
            )
            sent += 1
        except Exception:
            failed += 1
            logger.exception("Could not email %s about %r", email, subject)
    return {"sent": sent, "failed": failed, "skipped": False}


def send_to_office(*, subject: str, text: str, html_body: str,
                   reply_to: Optional[str] = None) -> dict:
    """Send one message to the ministry inbox. Never raises."""
    office = os.environ.get("CONTACT_EMAIL") or "hebrew@ritd.org"
    if not smtp_configured():
        logger.info("Skipping office email %r; SMTP is not configured", subject)
        return {"sent": 0, "failed": 0, "skipped": True}
    try:
        send_message(
            to=office, subject=subject, text=text, html_body=html_body, reply_to=reply_to,
        )
        return {"sent": 1, "failed": 0, "skipped": False}
    except Exception:
        logger.exception("Could not email the office about %r", subject)
        return {"sent": 0, "failed": 1, "skipped": False}
