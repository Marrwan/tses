from celery import shared_task
from audit.models import AuditLog
import logging

logger = logging.getLogger(__name__)

@shared_task
def write_audit_log(event, email, ip_address, metadata=None, user_agent=None):
    if metadata is None:
        metadata = {}
    
    AuditLog.objects.create(
        event=event,
        email=email,
        ip_address=ip_address,
        user_agent=user_agent,
        metadata=metadata
    )
    logger.info(f"Audit log created: {event} for {email}")
