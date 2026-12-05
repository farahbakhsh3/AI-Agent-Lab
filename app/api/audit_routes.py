from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.audit_service import AuditService
from app.database.db import get_db

router = APIRouter()


@router.get("/audit-events")
def list_audit_events(
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0, le=1000000),
    event_type: str | None = Query(default=None, min_length=1, max_length=80),
    entity_type: str | None = Query(default=None, min_length=1, max_length=50),
    db: Session = Depends(get_db),
) -> list[dict]:
    return AuditService.list_events(
        db, limit=limit, offset=offset, event_type=event_type, entity_type=entity_type
    )
