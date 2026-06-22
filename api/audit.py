from django.contrib.auth.models import User
from django.utils import timezone
from .models import AuditLog


def log_access(
    user: User,
    action: str,
    resource: str,
    resource_id: int | None = None,
    detail: str = "",
) -> None:
    """
    I write an audit log entry every time a sensitive resource is accessed.

    This is the compliance requirement Neema asked for she wants to know
    who looked at what and when.
    
    """
    AuditLog.objects.create(
        user=user if user.is_authenticated else None,
        action=action,
        resource=resource,
        resource_id=resource_id,
        detail=detail,
        timestamp=timezone.now(),
        request_user=str(user) if user.is_authenticated else "anonymous",
    )