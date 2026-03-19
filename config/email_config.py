# config/email_config.py
import os

# Prefer environment variables (recommended)
EMAIL_ADDRESS = os.getenv("EMAIL_ADDRESS", "").strip()
EMAIL_PASSWORD = os.getenv("EMAIL_PASSWORD", "").strip()

SMTP_SERVER = os.getenv("SMTP_SERVER", "smtp.gmail.com").strip()

# Gmail commonly uses:
# 465 = SMTP SSL
# 587 = SMTP STARTTLS
SMTP_PORT_SSL = int(os.getenv("SMTP_PORT_SSL", "465"))
SMTP_PORT_TLS = int(os.getenv("SMTP_PORT_TLS", "587"))