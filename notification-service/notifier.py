# notification-service/notifier.py
"""
Notification dispatchers.

In production:
  - Email  → AWS SES / SendGrid
  - SMS    → Twilio / AWS SNS

For now they log to stdout so the system works without third-party credentials.
Swap the implementations below with real SDK calls when deploying to prod.
"""

import os
from utils.logger import get_logger

logger = get_logger("notification-service:notifier")

EMAIL_ENABLED = os.getenv("EMAIL_ENABLED", "false").lower() == "true"
SMS_ENABLED   = os.getenv("SMS_ENABLED",   "false").lower() == "true"


async def send_email_notification(user_id: str, subject: str, body: str):
    if EMAIL_ENABLED:
        # ── Production: replace with SES / SendGrid call ──────────────────────
        # import boto3
        # ses = boto3.client("ses", region_name="ap-south-1")
        # ses.send_email(
        #     Source="noreply@airline.com",
        #     Destination={"ToAddresses": [user_email]},
        #     Message={"Subject": {"Data": subject}, "Body": {"Text": {"Data": body}}},
        # )
        pass
    else:
        # Development: log to stdout
        logger.info(
            f"[EMAIL MOCK] To=user:{user_id} | Subject={subject!r} | "
            f"Body={body[:80]!r}…"
        )


async def send_sms_notification(user_id: str, message: str):
    if SMS_ENABLED:
        # ── Production: replace with Twilio call ──────────────────────────────
        # from twilio.rest import Client
        # client = Client(TWILIO_SID, TWILIO_TOKEN)
        # client.messages.create(body=message, from_="+1XXXXXXXXXX", to=user_phone)
        pass
    else:
        logger.info(f"[SMS MOCK] To=user:{user_id} | Msg={message!r}")
