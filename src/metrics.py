"""Business metrics computed from the star-schema model."""
from pathlib import Path

import numpy as np
import pandas as pd

MODEL = Path(__file__).resolve().parent.parent / "data" / "model"
TOP_COUNTRIES = ["Germany", "France", "EIRE", "Netherlands", "Spain", "Belgium", "Switzerland", "Australia"]
SCOPES = ["All countries", "United Kingdom", "International"] + TOP_COUNTRIES
YEARS = ["All", "2010", "2011"]


def load():
    fact = pd.read_parquet(MODEL / "fact_sales.parquet")
    country = pd.read_parquet(MODEL / "dim_country.parquet")
    product = pd.read_parquet(MODEL / "dim_product.parquet")
    fact = fact.merge(country, on="CountryKey").merge(product, on="StockCode")
    fact["Month"] = fact["InvoiceDate"].dt.to_period("M").astype(str)
    fact["Year"] = fact["InvoiceDate"].dt.year.astype(str)
    return fact


def scope_filter(df, scope):
    if scope == "All countries":
        return df
    if scope == "International":
        return df[df["Country"] != "United Kingdom"]
    return df[df["Country"] == scope]


def year_filter(df, year):
    return df if year == "All" else df[df["Year"] == year]


def kpis(df):
    sales, cancels = df[~df.IsCancellation], df[df.IsCancellation]
    orders = sales["Invoice"].nunique()
    net = sales["Revenue"].sum() + cancels["Revenue"].sum()   # cancellation revenue is negative
    return {
        "net_revenue": round(float(net), 2),
        "orders": int(orders),
        "customers": int(sales["CustomerID"].nunique()),
        "avg_order_value": round(float(sales["Revenue"].sum() / max(orders, 1)), 2),
        "cancellation_rate": round(float(-cancels["Revenue"].sum() / max(sales["Revenue"].sum(), 1)), 4),
    }


def monthly(df):
    g = df.groupby("Month")
    out = pd.DataFrame({
        "revenue": g["Revenue"].sum().round(2),
        "orders": df[~df.IsCancellation].groupby("Month")["Invoice"].nunique(),
        "customers": df[~df.IsCancellation].groupby("Month")["CustomerID"].nunique(),
    }).fillna(0)
    return {"month": out.index.tolist(), **{c: out[c].tolist() for c in out}}


def top_products(df, n=10):
    s = df[~df.IsCancellation].groupby("ProductName")["Revenue"].sum().nlargest(n).round(2)
    return {"product": s.index.tolist()[::-1], "revenue": s.tolist()[::-1]}


def country_revenue(df):
    s = df.groupby("Country")["Revenue"].sum().round(2).sort_values(ascending=False)
    return {"country": s.index.tolist(), "revenue": s.tolist()}


def weekday_hour(df):
    d = df[~df.IsCancellation]
    days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    t = (d.assign(day=d.InvoiceDate.dt.day_name(), hour=d.InvoiceDate.dt.hour)
         .pivot_table(index="day", columns="hour", values="Revenue", aggfunc="sum")
         .reindex(days).fillna(0).round(0))
    t = t.loc[:, (t.columns >= 6) & (t.columns <= 20)]
    return {"days": t.index.tolist(), "hours": [int(h) for h in t.columns], "z": t.values.tolist()}


def rfm(df):
    """Recency / Frequency / Monetary scoring with quintiles, mapped to named segments."""
    d = df[~df.IsCancellation].dropna(subset=["CustomerID"])
    if d.empty:
        return {"segment": [], "customers": [], "revenue": []}
    snapshot = d["InvoiceDate"].max() + pd.Timedelta(days=1)
    t = d.groupby("CustomerID").agg(recency=("InvoiceDate", lambda s: (snapshot - s.max()).days),
                                    frequency=("Invoice", "nunique"), monetary=("Revenue", "sum"))
    t["R"] = pd.qcut(t.recency.rank(method="first"), 5, labels=[5, 4, 3, 2, 1]).astype(int)
    t["F"] = pd.qcut(t.frequency.rank(method="first"), 5, labels=[1, 2, 3, 4, 5]).astype(int)
    t["segment"] = t.apply(lambda r: segment_name(r.R, r.F), axis=1)
    g = t.groupby("segment").agg(customers=("R", "size"), revenue=("monetary", "sum")).round(2)
    g = g.reindex([s for s in SEGMENT_ORDER if s in g.index])
    return {"segment": g.index.tolist(), "customers": g.customers.tolist(), "revenue": g.revenue.tolist()}


SEGMENT_ORDER = ["Champions", "Loyal", "Potential loyalists", "New customers", "Need attention",
                 "At risk", "Can't lose them", "Hibernating"]


def segment_name(r, f):
    if r >= 4 and f >= 4:
        return "Champions"
    if r >= 3 and f >= 4:
        return "Loyal"
    if r >= 4 and f >= 2:
        return "Potential loyalists"
    if r >= 4:
        return "New customers"
    if r == 3:
        return "Need attention"
    if r <= 2 and f >= 4:
        return "Can't lose them"
    if r <= 2 and f >= 2:
        return "At risk"
    return "Hibernating"


def cohorts(df, months=12):
    """Share of each monthly acquisition cohort that buys again N months later."""
    d = df[~df.IsCancellation].dropna(subset=["CustomerID"]).copy()
    d["order_month"] = d.InvoiceDate.dt.to_period("M")
    d["cohort"] = d.groupby("CustomerID")["order_month"].transform("min")
    d["age"] = (d.order_month - d.cohort).apply(lambda x: x.n)
    t = d.groupby(["cohort", "age"])["CustomerID"].nunique().unstack(fill_value=0)
    ret = t.div(t[0], axis=0).iloc[:, : months + 1]
    ret = ret[ret.index <= ret.index.max() - months]  # only cohorts with a full year of history
    return {"cohort": [str(c) for c in ret.index], "age": [int(a) for a in ret.columns],
            "z": (ret.values * 100).round(1).tolist()}


def build_all():
    fact = load()
    data = {"scopes": SCOPES, "years": YEARS, "views": {}, "cohorts": cohorts(fact)}
    for scope in SCOPES:
        s = scope_filter(fact, scope)
        for year in YEARS:
            d = year_filter(s, year)
            data["views"][f"{scope}|{year}"] = {
                "kpis": kpis(d), "monthly": monthly(d), "top_products": top_products(d),
                "countries": country_revenue(d), "weekday_hour": weekday_hour(d), "rfm": rfm(d),
            }
    data["period"] = [str(fact.InvoiceDate.min().date()), str(fact.InvoiceDate.max().date())]
    return data
