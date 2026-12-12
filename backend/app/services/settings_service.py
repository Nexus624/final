"""Load / save the assumptions and the active dataset."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import AppSetting, Dataset
from app.schemas.settings import Assumptions

_ASSUMPTIONS = "assumptions"
_ACTIVE = "active_dataset"


def load_assumptions(db: Session) -> Assumptions:
    row = db.get(AppSetting, _ASSUMPTIONS)
    return Assumptions.model_validate(row.value) if row else Assumptions()


def save_assumptions(db: Session, assumptions: Assumptions) -> Assumptions:
    row = db.get(AppSetting, _ASSUMPTIONS)
    data = assumptions.model_dump(mode="json")
    if row:
        row.value = data
    else:
        db.add(AppSetting(key=_ASSUMPTIONS, value=data))
    db.commit()
    return assumptions


def active_dataset(db: Session) -> Dataset | None:
    """The dataset analytics run on: the one the user chose, else the most recently imported."""
    row = db.get(AppSetting, _ACTIVE)
    if row and row.value.get("id") is not None:
        ds = db.get(Dataset, row.value["id"])
        if ds:
            return ds
    return db.scalars(select(Dataset).order_by(Dataset.created_at.desc(), Dataset.id.desc()).limit(1)).first()


def set_active_dataset(db: Session, dataset_id: int | None) -> None:
    row = db.get(AppSetting, _ACTIVE)
    if row:
        row.value = {"id": dataset_id}
    else:
        db.add(AppSetting(key=_ACTIVE, value={"id": dataset_id}))
    db.commit()
