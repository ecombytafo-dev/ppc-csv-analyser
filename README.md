# PPC CSV Analyser

![Python](https://img.shields.io/badge/Python-3-blue)
![Dependencies](https://img.shields.io/badge/dependencies-none-green)
![Tests](https://img.shields.io/badge/tests-pytest-orange)

**Find the ad spend that is quietly going nowhere.** A small, dependency-free Python tool that reads a PPC / search-term report CSV and tells you your totals, CTR, CPC, conversion rate, ACOS, ROAS, your top keywords by revenue — and exactly how much money went to keywords that got clicks but zero orders.

## The problem

Amazon and Walmart search-term reports export as big CSVs. Sellers scroll hundreds of rows and still miss the pattern: a handful of keywords earn most of the revenue, while a long tail burns budget with clicks that never convert. This analyser surfaces both ends in one run, so you know what to scale and what to pause.

## Features

- **Flexible column names** — `Spend`/`Cost`/`Amount Spent`, `Revenue`/`Sales`/`Purchase Value`, `Search Term`/`Keyword`/`Campaign` and more all work without editing your export
- **Money formats handled** — `$1,229.59`, `12%` and plain numbers parse cleanly
- **Totals + core metrics** — impressions, clicks, spend, orders, revenue, CTR, CPC, conversion rate, ACOS, ROAS
- **Top keywords by revenue** with per-keyword ACOS
- **Wasted spend** — total and % of budget spent on rows with clicks but zero orders
- **Pause candidates** — zero-order keywords past a click threshold, worst first
- Clear errors for missing columns, negative or non-numeric cells (with the row number)

## Example

Run it on the included `sample_data.csv` (a realistic 10-keyword water-bottle campaign):

```bash
python ppc_csv_analyser.py
```

```text
PPC CSV Analyser
--------------------------------
Rows analysed:    10
Impressions:      84,200
Clicks:           2,125
Spend:            $1,569.30
Orders:           168
Revenue:          $5,008.32
CTR:              2.52%
CPC:              $0.74
Conversion rate:  7.91%
ACOS:             31.33%
ROAS:             3.19x

Top keywords by revenue:
  insulated water bottle 32oz: $2,129.29 revenue, 71 orders, 20.74% ACOS
  stainless steel water bottle: $1,139.62 revenue, 38 orders, 25.34% ACOS
  leak proof water bottle: $719.76 revenue, 24 orders, 27.01% ACOS
  water bottle for gym: $509.83 revenue, 17 orders, 29.52% ACOS
  sports bottle with straw: $269.91 revenue, 9 orders, 31.64% ACOS

Wasted spend (clicks, zero orders): $233.20 (14.86% of spend)
Pause candidates (zero orders, most wasted first):
  big water jug 1 gallon: $121.60 spent, 152 clicks, 0 orders
  water bottle kids: $64.80 spent, 108 clicks, 0 orders
  water bottle replacement lid: $46.80 spent, 117 clicks, 0 orders
```

Reading it: overall ACOS is **31.33%**, but **14.86% of the budget ($233.20)** went to three keywords with zero orders. Pausing those three alone funds more spend on the 20.74% ACOS winner.

## CSV format

One header row plus one row per keyword/campaign. Required data: impressions, clicks, spend, orders, revenue. A keyword/search-term/campaign column is used for labels. Example:

```csv
Search Term,Impressions,Clicks,Cost,Orders,Sales
insulated water bottle 32oz,18400,552,441.60,71,2129.29
```

## How to run

```bash
python ppc_csv_analyser.py your_report.csv
python ppc_csv_analyser.py your_report.csv --top 10 --min-clicks 10
```

Or use it in code:

```python
from ppc_csv_analyser import analyse_csv, format_report

print(format_report(analyse_csv("your_report.csv")))
```

## How to test

```bash
pip install pytest
python -m pytest -q
```

Tests cover the sample file's exact totals, flexible headers, money formats, missing columns, zero values, wasted-spend rules and the pause threshold.

## Who it helps

Amazon, Walmart and TikTok Shop sellers and PPC managers who export search-term reports and want the scale/pause decision in seconds instead of spreadsheet scrolling.

## Roadmap

- [ ] Per-campaign rollup when a campaign column is present
- [ ] Week-over-week comparison of two report files
- [ ] Export pause candidates as a negative-keyword list

## Author

Built by **Tafazul Khan**, Founder of **Ecom by Tafo** — marketplace specialist helping sellers on Walmart, Amazon, eBay, Shopify and TikTok Shop.

- LinkedIn: https://www.linkedin.com/in/tafazul
- X: https://x.com/EcomByTafo
- GitHub: https://github.com/ecombytafo-dev

If this tool saved you ad spend, a ⭐ on the repo helps other sellers find it.
