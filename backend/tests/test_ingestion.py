import pytest

from app.core.errors import ValidationFailedError
from app.services.ingestion import ImportOptions, ingest, map_columns, unit_from_header

HEADER = "Commodity,Market,Date,Modal Price,Arrival Quantity\n"


def csv(*rows: str, header: str = HEADER) -> bytes:
    return (header + "\n".join(rows) + "\n").encode()


def codes(result):
    return {(i.line, i.code) for i in result.issues}


def test_agmarknet_style_headers_and_units_are_mapped_and_converted():
    content = csv(
        "Tomato,Hubli (Amaragol),01/03/2025,1200,5",
        "Tomato,Hubli (Amaragol),02/03/2025,1300,6",
        header="Commodity,Market Name,Price Date,Modal Price (Rs./Quintal),Arrivals (Tonnes)\n",
    )
    res = ingest(content)
    assert res.report["accepted_rows"] == 2
    assert res.report["units"]["arrival"] == {"unit": "tonne", "source": "header"}
    assert list(res.cleaned["arrival_qtl"]) == [50.0, 60.0]  # 1 tonne = 10 quintals
    assert res.cleaned.iloc[0]["market"] == "hubballi"
    assert res.cleaned.iloc[0]["date"].isoformat() == "2025-03-01"  # dd/mm/yyyy


def test_price_per_kg_option_is_converted_to_per_quintal_and_reported():
    res = ingest(csv("Onion,Belgaum,2025-03-01,22.5,100"), ImportOptions(price_unit="kg"))
    assert res.cleaned.iloc[0]["modal_price"] == 2250.0
    assert res.report["conversions"] == [
        {"field": "price", "from_unit": "kg", "to_unit": "quintal", "factor": 100.0, "rows": 1}
    ]


def test_invalid_rows_are_rejected_with_line_numbers_not_modified():
    res = ingest(
        csv(
            "Tomato,Hubballi,2025-03-01,1200,50",  # line 2 ok
            "Potato,Hubballi,2025-03-01,900,40",  # line 3 unsupported crop
            "Tomato,Mysuru,2025-03-01,900,40",  # line 4 unsupported market
            "Tomato,Hubballi,31/02/2025,900,40",  # line 5 invalid date
            "Tomato,Hubballi,2025-03-03,abc,40",  # line 6 not a number
            "Tomato,Hubballi,2025-03-04,-5,40",  # line 7 non-positive
            "Tomato,Hubballi,2025-03-05,1000,-1",  # line 8 negative arrival
            "Tomato,Hubballi,2999-01-01,1000,10",  # line 9 future
        )
    )
    assert res.report["accepted_rows"] == 1
    assert res.report["rejected_rows"] == 7
    c = codes(res)
    assert {
        (3, "unsupported_commodity"),
        (4, "unsupported_market"),
        (5, "invalid_date"),
        (6, "not_a_number"),
        (7, "non_positive"),
        (8, "negative_value"),
        (9, "future_date"),
    } <= c


def test_missing_price_rejected_by_default_and_interpolated_only_when_chosen():
    rows = (
        "Tomato,Hubballi,2025-03-01,1000,50",
        "Tomato,Hubballi,2025-03-02,,50",
        "Tomato,Hubballi,2025-03-03,1200,50",
    )
    strict = ingest(csv(*rows))
    assert strict.report["accepted_rows"] == 2 and (3, "missing_value") in codes(strict)
    filled = ingest(csv(*rows), ImportOptions(missing_price="interpolate"))
    assert filled.report["imputed_prices"] == 1
    row = filled.cleaned[filled.cleaned["price_imputed"]].iloc[0]
    assert row["modal_price"] == pytest.approx(1100.0)


def test_interpolation_refuses_long_gaps():
    res = ingest(
        csv(
            "Tomato,Hubballi,2025-03-01,1000,50",
            "Tomato,Hubballi,2025-03-02,,50",
            "Tomato,Hubballi,2025-03-30,1200,50",
        ),
        ImportOptions(missing_price="interpolate"),
    )
    assert (3, "cannot_interpolate") in codes(res)
    assert res.report["imputed_prices"] == 0


def test_missing_arrival_kept_empty_and_counted():
    res = ingest(csv("Onion,Bangalore,2025-03-01,2000,", "Onion,Bangalore,2025-03-02,2100,300"))
    assert res.report["accepted_rows"] == 2
    assert res.report["missing_arrivals"] == 1


def test_duplicates_exact_removed_conflicting_rejected():
    res = ingest(
        csv(
            "Tomato,Hubballi,2025-03-01,1000,50",
            "Tomato,Hubballi,2025-03-01,1000,50",  # exact duplicate -> removed (warning)
            "Tomato,Hubballi,2025-03-02,1000,50",
            "Tomato,Hubballi,2025-03-02,1500,50",  # conflicting -> both rejected
        )
    )
    assert res.report["exact_duplicates_removed"] == 1
    assert res.report["conflicting_duplicates"] == 2
    assert res.report["accepted_rows"] == 1
    keep = ingest(
        csv("Tomato,Hubballi,2025-03-02,1000,50", "Tomato,Hubballi,2025-03-02,1500,50"),
        ImportOptions(duplicates="keep_first"),
    )
    assert keep.report["accepted_rows"] == 1 and keep.cleaned.iloc[0]["modal_price"] == 1000


def test_min_above_max_rejected_and_outlier_only_warned():
    res = ingest(
        csv(
            "Tomato,Hubballi,2025-03-01,1000,900,1100,50",
            "Tomato,Hubballi,2025-03-02,1000,1200,900,50",
            *[f"Tomato,Hubballi,2025-03-{d:02d},1000,900,1100,50" for d in range(3, 12)],
            "Tomato,Hubballi,2025-03-12,9000,8000,9500,50",
            header="commodity,market,date,modal_price,min_price,max_price,arrival\n",
        )
    )
    assert (3, "min_above_max") in codes(res)
    warn = [i for i in res.issues if i.code == "possible_outlier"]
    assert warn and warn[0].severity == "warning"
    assert 9000.0 in set(res.cleaned["modal_price"])  # never silently changed


def test_missing_columns_and_empty_file_errors():
    with pytest.raises(ValidationFailedError) as e:
        ingest(b"commodity,market,date\nTomato,Hubballi,2025-01-01\n")
    assert e.value.code == "missing_columns"
    assert set(e.value.details["missing"]) == {"modal_price", "arrival"}
    with pytest.raises(ValidationFailedError) as e2:
        ingest(b"")
    assert e2.value.code == "empty_file"


def test_header_helpers():
    mapping, unused = map_columns(
        ["Sl no.", "Commodity", "Market Name", "Price Date", "Modal Price", "Arrivals"]
    )
    assert mapping["market"] == "Market Name" and "Sl no." in unused
    assert unit_from_header("Modal Price (Rs./Kg)", "price") == "kg"
    assert unit_from_header("Arrivals (Tonnes)", "qty") == "tonne"
