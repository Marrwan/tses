from celery import shared_task
import logging

logger = logging.getLogger(__name__)

@shared_task
def send_otp_email(email, otp):
    """
    Simulates sending an OTP email.
    """
    logger.info(f"--------------------------------------------------")
    logger.info(f"Sending OTP to {email}: {otp}")
    logger.info(f"--------------------------------------------------")
    return f"OTP sent to {email}"
