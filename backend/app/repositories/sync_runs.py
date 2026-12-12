from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import SyncRun


def start(db: Session, source: str, trigger: str, params: dict) -> SyncRun:
    run = SyncRun(source=source, trigger=trigger, status="running", params=params)
    db.add(run)
    db.commit()
    return run


def finish(
    db: Session, run: SyncRun, status: str, finished_at: datetime, error: str | None = None
) -> SyncRun:
    run.status, run.finished_at, run.error = status, finished_at, error
    db.commit()
    return run


def last(db: Session, source: str, *, status: tuple[str, ...] | None = None) -> SyncRun | None:
    q = select(SyncRun).where(SyncRun.source == source)
    if status:
        q = q.where(SyncRun.status.in_(status))
    return db.scalars(q.order_by(SyncRun.started_at.desc(), SyncRun.id.desc()).limit(1)).first()


def recent(db: Session, limit: int = 20) -> list[SyncRun]:
    return list(
        db.scalars(select(SyncRun).order_by(SyncRun.started_at.desc(), SyncRun.id.desc()).limit(limit))
    )
