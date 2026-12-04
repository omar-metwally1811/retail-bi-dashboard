# 🛒 Retail Sales BI Dashboard

**An interactive business-intelligence dashboard built on 1 million real e-commerce transactions.**

### 👉 [**Open the live dashboard**](https://omar-metwally1811.github.io/retail-bi-dashboard/)

![Dashboard overview](figures/dashboard_overview.jpg)

## What it does

A UK online gift retailer wants to understand its sales. This project takes two years of raw transaction exports (Dec 2009 – Dec 2011) and turns them into a dashboard that answers:

- How much do we sell, and how is it trending month by month?
- Which products and which countries drive revenue?
- Who are our best customers, and who is about to churn?
- Do new customers come back?
- When during the week do people buy?

Filter everything by **market** (UK, international or a single country) and **year**.

## Key insights

| | Finding |
|---|---|
| 💰 | **£18.9M net revenue** from 39,516 orders and 5,852 customers. Average order value £497 |
| 🎄 | Strong seasonality: **November is the peak month** both years (£1.39M in 2010, £1.43M in 2011), about 2× a normal month |
| 🇬🇧 | The UK generates **85%** of revenue. EIRE, the Netherlands and Germany lead the international markets |
| 👑 | **Champions are 25% of customers but 69% of revenue** (RFM segmentation) |
| ⚠️ | **20% of customers are "At risk"** and another 6% are high-value "Can't lose them" customers who haven't bought recently: the clearest target for a win-back campaign |
| 🔁 | About **20%** of each month's new customers buy again the next month, and about **18%** are still buying a year later |
| 📈 | Average order value rose from £478 (2010) to £520 (2011), but the **cancellation rate almost doubled** (2.6% → 4.8%) |
| 🕛 | Sales peak **Tuesday–Thursday around 10:00–13:00**. There are almost no Saturday orders, typical for a wholesale-heavy B2B customer base |

![Customer insights](figures/dashboard_customers.jpg)

## How it's built

```
Excel export (1,067,371 rows)
   │  src/etl.py: clean, remove fees / bad-debt rows / duplicates, flag cancellations
   ▼
Star schema in Parquet (data/model/)
   ├── fact_sales     1,021,255 rows
   ├── dim_product        4,909
   ├── dim_customer       5,875
   ├── dim_country           43
   └── dim_date             739
   │  src/metrics.py: KPIs, trends, RFM segmentation, cohort retention, weekday × hour
   ▼
docs/index.html: interactive Plotly dashboard, published with GitHub Pages
```

The model follows the same **star-schema** design used in Power BI and Tableau. One fact table and four dimensions, stored as **Parquet**, so the tables can be loaded directly into Power BI, Tableau, DuckDB or Spark.

### Data cleaning decisions
- **Cancellations** (invoice numbers starting with `C`) are kept as negative revenue, so the dashboard reports *net* revenue and a cancellation rate.
- **Non-product lines** (postage, bank charges, manual adjustments, Amazon fees, test codes) are removed.
- **Bad-debt adjustments** (invoices starting with `A`), zero-quantity and zero-price rows, and exact duplicates are dropped.
- Customer metrics (RFM, cohorts) use only rows with a customer ID. Revenue metrics use all rows.

### Metric definitions
| Metric | Definition |
|---|---|
| Net revenue | Σ quantity × price, including negative cancellation lines |
| Orders | distinct non-cancelled invoices |
| Avg order value | gross sales ÷ orders |
| Cancellation rate | cancelled revenue ÷ gross sales |
| RFM | customers scored 1–5 on **R**ecency and **F**requency quintiles, then mapped to 8 segments |
| Cohort retention | share of customers first seen in month *m* who buy again in month *m + N* |

## Run it

```bash
pip install -r requirements.txt
# download the dataset (≈45 MB) into data/raw/
curl -L -o data/raw/online_retail_ii.zip https://archive.ics.uci.edu/static/public/502/online+retail+ii.zip
unzip data/raw/online_retail_ii.zip -d data/raw/
python -m src.etl               # Excel -> star-schema Parquet
python -m src.build_dashboard   # writes docs/index.html
pytest                          # ETL, KPI and segmentation tests
```

Then open `docs/index.html` in a browser.

## Skills shown
ETL · data cleaning · dimensional modelling (star schema) · Parquet · KPI design · RFM segmentation · cohort analysis · interactive data visualization · BI dashboard design

---
*Data: [Online Retail II](https://archive.ics.uci.edu/dataset/502/online+retail+ii), UCI Machine Learning Repository (Chen, 2012), CC BY 4.0.*
