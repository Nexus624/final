from typing import Annotated, Literal

from fastapi import APIRouter, File, Form, Response, UploadFile
from pydantic import BaseModel, Field

from app.core.errors import ValidationFailedError
from app.db.session import DbSession
from app.services import datasets, settings_service
from app.services.ingestion import MAX_FILE_BYTES, ImportOptions, cleaned_to_csv, ingest

router = APIRouter(prefix="/datasets", tags=["Data management"])

TEMPLATE = "commodity,market,date,modal_price,min_price,max_price,arrival_quantity\n"


async def _read(file: UploadFile) -> bytes:
    if file.filename and not file.filename.lower().endswith((".csv", ".txt")):
        raise ValidationFailedError("Only .csv files can be uploaded.", code="not_csv")
    content = await file.read(MAX_FILE_BYTES + 1)
    if len(content) > MAX_FILE_BYTES:
        raise ValidationFailedError("The file is larger than 15 MB.", code="file_too_large")
    return content


def _options(price_unit: str, arrival_unit: str, missing_price: str, missing_arrival: str, duplicates: str):
    try:
        return ImportOptions(
            price_unit=price_unit,
            arrival_unit=arrival_unit,  # type: ignore[arg-type]
            missing_price=missing_price,
            missing_arrival=missing_arrival,  # type: ignore[arg-type]
            duplicates=duplicates,
        )  # type: ignore[arg-type]
    except TypeError as exc:  # pragma: no cover
        raise ValidationFailedError(str(exc), code="invalid_options") from exc


PriceUnitF = Annotated[Literal["auto", "quintal", "kg", "tonne"], Form()]
MissPriceF = Annotated[Literal["reject", "interpolate"], Form()]
MissArrF = Annotated[Literal["keep_empty", "interpolate", "reject"], Form()]
DupF = Annotated[Literal["reject", "keep_first"], Form()]


def _serialize(ds, active_id=None, with_report=False):
    out = {
        **datasets.dataset_info(ds),
        "original_filename": ds.original_filename,
        "row_count": ds.row_count,
        "rejected_count": ds.rejected_count,
        "commodities": ds.commodities,
        "markets": ds.markets,
        "is_active": ds.id == active_id,
    }
    if with_report:
        out["report"] = ds.report
    return out


@router.get("", summary="Dataset history")
def list_all(db: DbSession):
    active = settings_service.active_dataset(db)
    aid = active.id if active else None
    return {"active_id": aid, "datasets": [_serialize(d, aid) for d in datasets.list_datasets(db)]}


@router.get("/template.csv", summary="Empty CSV template with the required columns")
def template():
    return Response(
        TEMPLATE,
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="agri-intelligence-template.csv"'},
    )


@router.post("/preview", summary="Validate a CSV and preview the cleaned rows (nothing is saved)")
async def preview(
    file: Annotated[UploadFile, File()],
    price_unit: PriceUnitF = "auto",
    arrival_unit: PriceUnitF = "auto",
    missing_price: MissPriceF = "reject",
    missing_arrival: MissArrF = "keep_empty",
    duplicates: DupF = "reject",
):
    res = ingest(
        await _read(file), _options(price_unit, arrival_unit, missing_price, missing_arrival, duplicates)
    )
    rows = res.cleaned.head(25).copy()
    if not rows.empty:
        rows["date"] = rows["date"].map(lambda d: d.isoformat())
    return {
        "report": res.report,
        "preview": rows.drop(columns=["line"], errors="ignore")
        .astype(object)
        .where(rows.notna(), None)
        .to_dict(orient="records"),
    }


@router.post("", status_code=201, summary="Import a CSV as a dataset")
async def import_csv(
    db: DbSession,
    file: Annotated[UploadFile, File()],
    name: Annotated[str, Form(min_length=1, max_length=200)],
    source_type: Annotated[Literal["observed", "synthetic"], Form()],
    source_note: Annotated[str, Form(min_length=3, max_length=1000)],
    price_unit: PriceUnitF = "auto",
    arrival_unit: PriceUnitF = "auto",
    missing_price: MissPriceF = "reject",
    missing_arrival: MissArrF = "keep_empty",
    duplicates: DupF = "reject",
):
    res = ingest(
        await _read(file), _options(price_unit, arrival_unit, missing_price, missing_arrival, duplicates)
    )
    if res.cleaned.empty:
        raise ValidationFailedError("No valid rows to import.", code="no_valid_rows", details=res.report)
    ds = datasets.store_dataset(
        db,
        res.cleaned,
        res.report,
        name=name,
        source_type=source_type,
        source_note=source_note,
        filename=file.filename,
    )
    return _serialize(ds, ds.id, with_report=True)


class SyntheticRequest(BaseModel):
    days: int = Field(540, ge=120, le=1095)


@router.post("/synthetic", status_code=201, summary="Generate a clearly-labelled SYNTHETIC demo dataset")
def synthetic(db: DbSession, body: SyntheticRequest | None = None):
    ds = datasets.create_synthetic_dataset(db, (body or SyntheticRequest()).days)
    return _serialize(ds, ds.id, with_report=True)


@router.get("/{dataset_id}")
def get_one(dataset_id: int, db: DbSession):
    active = settings_service.active_dataset(db)
    return _serialize(datasets.get_dataset(db, dataset_id), active.id if active else None, with_report=True)


@router.post("/{dataset_id}/activate", summary="Use this dataset for all analytics")
def activate(dataset_id: int, db: DbSession):
    ds = datasets.get_dataset(db, dataset_id)
    settings_service.set_active_dataset(db, ds.id)
    return _serialize(ds, ds.id)


@router.delete("/{dataset_id}", status_code=204)
def remove(dataset_id: int, db: DbSession):
    datasets.delete_dataset(db, dataset_id)
    return Response(status_code=204)


@router.get("/{dataset_id}/cleaned.csv", summary="Download the cleaned, normalised data")
def download(dataset_id: int, db: DbSession):
    ds = datasets.get_dataset(db, dataset_id)
    df = datasets.observations_frame(db, ds.id).copy()
    df["date"] = df["date"].dt.date
    label = "SYNTHETIC-DEMO-" if ds.source_type == "synthetic" else ""
    return Response(
        cleaned_to_csv(df),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{label}dataset-{ds.id}-cleaned.csv"'},
    )
