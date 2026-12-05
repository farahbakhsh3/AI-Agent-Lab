import json
from typing import Any

from sqlalchemy.orm import Session

from app.database.models import AuditEvent


class AuditService:
    """Append and query audit events. Event details must never contain secrets or file contents."""

    ALLOWED_DETAIL_KEYS = {
        "path", "sha256", "size", "count", "artifact_ids", "safety_snapshot_id"
    }

    @staticmethod
    def record(
        db: Session,
        *,
        event_type: str,
        entity_type: str,
        entity_id: int | str | None = None,
        details: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        if not event_type or len(event_type) > 80:
            raise ValueError("Invalid audit event type.")
        if not entity_type or len(entity_type) > 50:
            raise ValueError("Invalid audit entity type.")
        safe_details = details or {}
        if not isinstance(safe_details, dict) or set(safe_details) - AuditService.ALLOWED_DETAIL_KEYS:
            raise ValueError("Audit details contain unsupported fields.")
        encoded = json.dumps(safe_details, ensure_ascii=False, sort_keys=True)
        if len(encoded.encode("utf-8")) > 4000:
            raise ValueError("Audit details exceed the maximum size.")
        event = AuditEvent(
            event_type=event_type,
            entity_type=entity_type,
            entity_id=None if entity_id is None else str(entity_id),
            actor="local_user_unverified",
            details_json=encoded,
        )
        db.add(event)
        db.commit()
        db.refresh(event)
        return AuditService.serialize(event)

    @staticmethod
    def serialize(event: AuditEvent) -> dict[str, Any]:
        try:
            details = json.loads(event.details_json)
        except (TypeError, ValueError):
            details = {}
        return {
            "id": event.id,
            "event_type": event.event_type,
            "entity_type": event.entity_type,
            "entity_id": event.entity_id,
            "actor": event.actor,
            "details": details,
            "created_at": event.created_at,
        }

    @staticmethod
    def list_events(
        db: Session,
        *,
        limit: int = 100,
        offset: int = 0,
        event_type: str | None = None,
        entity_type: str | None = None,
    ) -> list[dict[str, Any]]:
        query = db.query(AuditEvent)
        if event_type:
            query = query.filter(AuditEvent.event_type == event_type)
        if entity_type:
            query = query.filter(AuditEvent.entity_type == entity_type)
        rows = query.order_by(AuditEvent.id.desc()).offset(offset).limit(limit).all()
        return [AuditService.serialize(row) for row in rows]
