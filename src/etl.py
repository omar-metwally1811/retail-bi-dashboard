"""ETL: raw Excel -> cleaned transactions -> star-schema Parquet model.

Run: python -m src.etl
"""
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw" / "online_retail_II.xlsx"
CACHE = ROOT / "data" / "raw" / "transactions_raw.parquet"
MODEL = ROOT / "data" / "model"

# Stock codes that are fees or adjustments, not products.
NON_PRODUCT_CODES = {"POST", "DOT", "M", "C2", "D", "BANK CHARGES", "PADS", "CRUK", "S", "ADJUST", "ADJUST2",
                     "AMAZONFEE", "B", "TEST001", "TEST002", "SP1002", "gift_0001_10", "gift_0001_20",
                     "gift_0001_30", "gift_0001_40", "gift_0001_50", "m"}


def extract() -> pd.DataFrame:
    """Read both yearly sheets once and cache them as Parquet (Excel parsing is slow)."""
    if CACHE.exists():
        return pd.read_parquet(CACHE)
    sheets = pd.read_excel(RAW, sheet_name=None, dtype={"Invoice": str, "StockCode": str})
    df = pd.concat(sheets.values(), ignore_index=True)
    df["Description"] = df["Description"].astype("string")
    df.to_parquet(CACHE, index=False)
    return df


def clean(df: pd.DataFrame) -> pd.DataFrame:
    df = df.rename(columns={"Customer ID": "CustomerID"}).copy()
    df["Invoice"] = df["Invoice"].astype(str)
    df["StockCode"] = df["StockCode"].astype(str).str.strip()
    df["Description"] = df["Description"].astype(str).str.strip().str.upper()
    df["IsCancellation"] = df["Invoice"].str.startswith("C")
    df = df[~df["StockCode"].isin(NON_PRODUCT_CODES)]
    df = df[df["Invoice"].str.match(r"^C?\d+$")]       # drops 'A' bad-debt adjustments
    df = df[(df["Price"] > 0) & (df["Quantity"] != 0)]
    df = df.drop_duplicates()
    df["Revenue"] = df["Quantity"] * df["Price"]
    df["CustomerID"] = df["CustomerID"].astype("Int64")
    return df.reset_index(drop=True)


def build_model(df: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """Star schema: one fact table plus product, customer, country and date dimensions."""
    dim_product = (df.groupby("StockCode")["Description"].agg(lambda s: s.mode().iat[0])
                   .reset_index().rename(columns={"Description": "ProductName"}))
    dim_country = pd.DataFrame({"Country": sorted(df["Country"].unique())})
    dim_country["CountryKey"] = range(1, len(dim_country) + 1)
    dim_customer = (df.dropna(subset=["CustomerID"]).sort_values("InvoiceDate")
                    .groupby("CustomerID").agg(HomeCountry=("Country", "last"), FirstPurchase=("InvoiceDate", "min"))
                    .reset_index())
    dates = pd.date_range(df["InvoiceDate"].min().normalize(), df["InvoiceDate"].max().normalize())
    dim_date = pd.DataFrame({"Date": dates})
    dim_date["DateKey"] = dim_date["Date"].dt.strftime("%Y%m%d").astype(int)
    dim_date["Year"] = dim_date["Date"].dt.year
    dim_date["Quarter"] = dim_date["Date"].dt.quarter
    dim_date["Month"] = dim_date["Date"].dt.month
    dim_date["MonthName"] = dim_date["Date"].dt.strftime("%b")
    dim_date["Weekday"] = dim_date["Date"].dt.day_name()

    fact = df.merge(dim_country, on="Country")
    fact["DateKey"] = fact["InvoiceDate"].dt.strftime("%Y%m%d").astype(int)
    fact_sales = fact[["Invoice", "InvoiceDate", "DateKey", "StockCode", "CustomerID", "CountryKey",
                       "Quantity", "Price", "Revenue", "IsCancellation"]]
    return {"fact_sales": fact_sales, "dim_product": dim_product, "dim_customer": dim_customer,
            "dim_country": dim_country, "dim_date": dim_date}


def main():
    raw = extract()
    df = clean(raw)
    MODEL.mkdir(parents=True, exist_ok=True)
    for name, table in build_model(df).items():
        table.to_parquet(MODEL / f"{name}.parquet", index=False)
        print(f"{name:14s} {len(table):>9,} rows")
    print(f"raw rows {len(raw):,} -> clean rows {len(df):,}")


if __name__ == "__main__":
    main()
