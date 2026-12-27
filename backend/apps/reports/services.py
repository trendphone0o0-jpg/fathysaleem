from .models import AuditLog, Notification


def record_audit(*, user, action, entity_type, entity_id=None, old_values=None, new_values=None, request=None):
    """Create an immutable audit record for a business operation."""
    return AuditLog.objects.create(
        user=user,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        old_values=old_values or {},
        new_values=new_values or {},
        ip_address=request.META.get('REMOTE_ADDR') if request else None,
        device=request.META.get('HTTP_USER_AGENT', '')[:255] if request else '',
    )


def notify_user(*, user, notification_type, title, message, priority='medium', entity_type='', entity_id=None):
    return Notification.objects.create(
        user=user,
        notification_type=notification_type,
        title=title,
        message=message,
        priority=priority,
        entity_type=entity_type,
        entity_id=entity_id,
    )
