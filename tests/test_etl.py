import pandas as pd

from src.etl import build_model, clean
from src.metrics import kpis, segment_name


def raw_sample():
    return pd.DataFrame({
        "Invoice": ["1001", "1001", "C1002", "1003", "A1004", "1005"],
        "StockCode": ["85123A", "POST", "85123A", "22423", "B", "22423"],
        "Description": ["heart holder ", "postage", "heart holder", "cake stand", "bad debt", 42],
        "Quantity": [6, 1, -2, 1, 1, 0],
        "InvoiceDate": pd.to_datetime(["2010-12-01 08:26", "2010-12-01 08:26", "2010-12-02 09:00",
                                       "2010-12-03 10:00", "2010-12-04 11:00", "2010-12-05 12:00"]),
        "Price": [2.55, 18.0, 2.55, 12.75, 11062.06, 12.75],
        "Customer ID": [17850.0, 17850.0, 17850.0, None, None, 13047.0],
        "Country": ["United Kingdom"] * 5 + ["France"],
    })


def test_clean_removes_fees_bad_debt_and_zero_quantity():
    df = clean(raw_sample())
    assert set(df.Invoice) == {"1001", "C1002", "1003"}
    assert df.loc[df.Invoice == "C1002", "IsCancellation"].item()
    assert df.loc[df.Invoice == "1001", "Revenue"].item() == 6 * 2.55
    assert (df.Description == df.Description.str.upper()).all()


def test_star_schema_keys_are_consistent():
    model = build_model(clean(raw_sample()))
    fact = model["fact_sales"]
    assert set(fact.CountryKey) <= set(model["dim_country"].CountryKey)
    assert set(fact.DateKey) <= set(model["dim_date"].DateKey)
    assert set(fact.StockCode) <= set(model["dim_product"].StockCode)


def test_kpis_net_out_cancellations():
    df = clean(raw_sample())
    k = kpis(df)
    assert k["orders"] == 2
    assert abs(k["net_revenue"] - (6 * 2.55 + 12.75 - 2 * 2.55)) < 1e-9
    assert abs(k["cancellation_rate"] - (2 * 2.55) / (6 * 2.55 + 12.75)) < 1e-4


def test_rfm_segment_rules():
    assert segment_name(5, 5) == "Champions"
    assert segment_name(1, 5) == "Can't lose them"
    assert segment_name(5, 1) == "New customers"
    assert segment_name(1, 1) == "Hibernating"
