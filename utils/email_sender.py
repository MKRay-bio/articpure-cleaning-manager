# utils/email_sender.py
import os
import smtplib
from email.message import EmailMessage

from config.email_config import (
    EMAIL_ADDRESS,
    EMAIL_PASSWORD,
    SMTP_SERVER,
    SMTP_PORT_SSL,
    SMTP_PORT_TLS,
)


def _ensure_credentials():
    if not EMAIL_ADDRESS:
        raise RuntimeError("EMAIL_ADDRESS is not set. Configure it via environment variables.")
    if not EMAIL_PASSWORD:
        raise RuntimeError("EMAIL_PASSWORD is not set. Configure it via environment variables.")


def _send_email_message(msg: EmailMessage) -> None:
    """
    Send EmailMessage via SMTP.
    Tries SSL(465) first, then STARTTLS(587).
    """
    _ensure_credentials()

    last_err = None

    # 1) SSL
    try:
        with smtplib.SMTP_SSL(SMTP_SERVER, SMTP_PORT_SSL, timeout=25) as server:
            server.login(EMAIL_ADDRESS, EMAIL_PASSWORD)
            server.send_message(msg)
            return
    except Exception as e:
        last_err = e

    # 2) STARTTLS fallback
    try:
        with smtplib.SMTP(SMTP_SERVER, SMTP_PORT_TLS, timeout=25) as server:
            server.ehlo()
            server.starttls()
            server.ehlo()
            server.login(EMAIL_ADDRESS, EMAIL_PASSWORD)
            server.send_message(msg)
            return
    except Exception as e:
        raise RuntimeError(f"Email send failed. SSL error: {last_err} | TLS error: {e}")


def send_text_email(to_email: str, subject: str, body: str) -> None:
    if not to_email:
        raise ValueError("Recipient email is missing")

    msg = EmailMessage()
    msg["From"] = EMAIL_ADDRESS
    msg["To"] = to_email
    msg["Subject"] = subject
    msg.set_content(body)

    _send_email_message(msg)


def send_invoice_email(to_email: str, subject: str, body: str, pdf_path: str) -> None:
    if not os.path.exists(pdf_path):
        raise FileNotFoundError("Invoice PDF not found")
    if not to_email:
        raise ValueError("Recipient email is missing")

    msg = EmailMessage()
    msg["From"] = EMAIL_ADDRESS
    msg["To"] = to_email
    msg["Subject"] = subject
    msg.set_content(body)

    with open(pdf_path, "rb") as f:
        msg.add_attachment(
            f.read(),
            maintype="application",
            subtype="pdf",
            filename=os.path.basename(pdf_path),
        )

    _send_email_message(msg)