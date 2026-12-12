"""Audit trail helper. Every state change writes one AuditLog row."""

from .models import AuditLog


def audit(actor, action: str, obj, before: dict | None = None, after: dict | None = None,
          source: str = AuditLog.Source.APP, ip: str | None = None) -> AuditLog:
    return AuditLog.objects.create(
        actor=actor if actor is not None and getattr(actor, "pk", None) else None,
        action=action,
        object_type=obj._meta.label_lower,
        object_id=str(obj.pk),
        before=before or {},
        after=after or {},
        source=source,
        ip=ip,
    )
