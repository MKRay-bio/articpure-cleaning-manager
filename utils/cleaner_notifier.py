# utils/cleaner_notifier.py
from typing import List, Optional
from utils.email_sender import send_text_email


def notify_cleaner_email(cleaner_email: str, subject: str, message: str) -> List[str]:
    """
    EMAIL-only cleaner notification.
    Returns a list of warning strings (empty list means success).
    """
    errors: List[str] = []

    cleaner_email = (cleaner_email or "").strip()
    if not cleaner_email:
        return ["Cleaner email is missing."]

    try:
        send_text_email(to_email=cleaner_email, subject=subject, body=message)
    except Exception as e:
        errors.append(str(e))

    return errors
