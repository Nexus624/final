from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import CropMasterRow


def all_crops(db: Session, *, active_only: bool = True) -> list[CropMasterRow]:
    q = select(CropMasterRow)
    if active_only:
        q = q.where(CropMasterRow.active.is_(True))
    return list(db.scalars(q.order_by(CropMasterRow.category, CropMasterRow.id)))


def existing_ids(db: Session) -> set[str]:
    return set(db.scalars(select(CropMasterRow.id)))


def add_all(db: Session, rows: list[CropMasterRow]) -> None:
    db.add_all(rows)
    db.commit()
