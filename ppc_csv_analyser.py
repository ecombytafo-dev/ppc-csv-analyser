"""PPC CSV analyser for marketplace sellers.

Reads an Amazon/Walmart-style PPC or search-term report CSV, totals the
numbers, calculates CTR/CPC/CVR/ACOS/ROAS, ranks keywords by revenue, and
flags wasted spend: money spent on keywords that got clicks but no orders.

Column names are matched flexibly, so exports that say ``Cost`` instead of
``Spend`` or ``Sales`` instead of ``Revenue`` work without editing the file.

Example:
    >>> rows = [{"keyword": "water bottle", "impressions": 1000,
    ...          "clicks": 40, "spend": 32.0, "orders": 5, "revenue": 149.95}]
    >>> analyse_rows(rows)["totals"]["acos_percent"]
    21.34
"""

from __future__ import annotations

import argparse
import csv
import math
import re
import sys
from pathlib import Path
from typing import Iterable, Mapping, Union

Number = Union[int, float]

# Flexible header aliases -> canonical field. Headers are normalised to
# lowercase alphanumerics before matching ("Search Term" -> "searchterm").
COLUMN_ALIASES: dict[str, tuple[str, ...]] = {
    "keyword": ("keyword", "searchterm", "customersearchterm", "targeting",
                "campaign", "campaignname", "adgroup", "term", "query"),
    "impressions": ("impressions", "impr", "views"),
    "clicks": ("clicks",),
    "spend": ("spend", "cost", "adspend", "totalcost", "amountspent"),
    "orders": ("orders", "purchases", "conversions", "unitsordered",
               "totalorders"),
    "revenue": ("revenue", "sales", "totalsales", "adsales", "salesrevenue",
                "purchasevalue"),
}
REQUIRED_FIELDS = ("impressions", "clicks", "spend", "orders", "revenue")
COUNT_FIELDS = ("impressions", "clicks", "orders")
MONEY_FIELDS = ("spend", "revenue")


def _normalise_header(header: str) -> str:
    return re.sub(r"[^a-z0-9]", "", header.lower())


def _map_columns(fieldnames: Iterable[str]) -> dict[str, str]:
    """Map canonical fields to the CSV's actual headers."""
    normalised = {_normalise_header(name): name for name in fieldnames if name}
    mapping: dict[str, str] = {}
    for field, aliases in COLUMN_ALIASES.items():
        for alias in aliases:
            if _normalise_header(alias) in normalised:
                mapping[field] = normalised[_normalise_header(alias)]
                break
    missing = [f for f in REQUIRED_FIELDS if f not in mapping]
    if missing:
        raise ValueError(
            "CSV is missing required column(s): " + ", ".join(missing)
            + ". Accepted names include: "
            + "; ".join(f"{f} ({'/'.join(COLUMN_ALIASES[f])})" for f in missing)
        )
    return mapping


def _parse_number(value: object, field: str, row_number: int) -> float:
    """Parse a CSV cell like ``$1,234.50`` or ``12%`` into a float."""
    if value is None or (isinstance(value, str) and not value.strip()):
        return 0.0
    if isinstance(value, bool):
        raise ValueError(f"Row {row_number}: {field} must be a number")
    if isinstance(value, (int, float)):
        number = float(value)
    else:
        cleaned = str(value).strip().replace("$", "").replace(",", "")
        cleaned = cleaned.rstrip("%").strip()
        try:
            number = float(cleaned)
        except ValueError:
            raise ValueError(
                f"Row {row_number}: {field} value {value!r} is not a number"
            ) from None
    if not math.isfinite(number):
        raise ValueError(f"Row {row_number}: {field} must be a finite number")
    if number < 0:
        raise ValueError(f"Row {row_number}: {field} must be at least 0")
    return number


def _clean_row(raw: Mapping[str, object], mapping: Mapping[str, str],
               row_number: int) -> dict:
    keyword = ""
    if "keyword" in mapping:
        keyword = str(raw.get(mapping["keyword"]) or "").strip()
    row: dict = {"keyword": keyword or "(unnamed)"}
    for field in COUNT_FIELDS:
        value = _parse_number(raw.get(mapping[field]), field, row_number)
        if value != int(value):
            raise ValueError(
                f"Row {row_number}: {field} must be a whole number")
        row[field] = int(value)
    for field in MONEY_FIELDS:
        row[field] = _parse_number(raw.get(mapping[field]), field, row_number)
    return row


def load_csv(path: str | Path) -> list[dict]:
    """Load and clean rows from a PPC report CSV file.

    Raises:
        ValueError: If required columns are missing or a cell is invalid.
        FileNotFoundError: If ``path`` does not exist.
    """
    with open(path, newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames:
            raise ValueError("CSV file is empty or has no header row")
        mapping = _map_columns(reader.fieldnames)
        return [
            _clean_row(raw, mapping, number)
            for number, raw in enumerate(reader, start=2)
            if any(str(v).strip() for v in raw.values() if v is not None)
        ]


def _metrics(impressions: int, clicks: int, spend: float, orders: int,
             revenue: float) -> dict[str, float]:
    return {
        "ctr_percent": round(clicks / impressions * 100, 2) if impressions else 0.0,
        "cpc": round(spend / clicks, 2) if clicks else 0.0,
        "conversion_rate_percent": round(orders / clicks * 100, 2) if clicks else 0.0,
        "acos_percent": round(spend / revenue * 100, 2) if revenue else 0.0,
        "roas": round(revenue / spend, 2) if spend else 0.0,
    }


def analyse_rows(rows: Iterable[Mapping[str, object]], top: int = 5,
                 min_clicks: int = 5) -> dict:
    """Analyse cleaned PPC rows (see :func:`load_csv` for the row shape).

    Returns totals with metrics, top keywords by revenue, wasted spend
    (spend on rows with clicks but zero orders) and pause candidates
    (zero-order rows with at least ``min_clicks`` clicks, worst first).
    """
    if top < 1:
        raise ValueError("top must be at least 1")
    if min_clicks < 0:
        raise ValueError("min_clicks must be at least 0")
    cleaned = []
    for number, raw in enumerate(rows, start=1):
        mapping = {field: field for field in
                   ("keyword",) + REQUIRED_FIELDS if field in raw}
        missing = [f for f in REQUIRED_FIELDS if f not in mapping]
        if missing:
            raise ValueError(
                f"Row {number} is missing field(s): {', '.join(missing)}")
        cleaned.append(_clean_row(raw, mapping, number))
    if not cleaned:
        raise ValueError("No data rows to analyse")

    totals = {field: sum(row[field] for row in cleaned)
              for field in REQUIRED_FIELDS}
    totals["spend"] = round(totals["spend"], 2)
    totals["revenue"] = round(totals["revenue"], 2)
    totals.update(_metrics(totals["impressions"], totals["clicks"],
                           totals["spend"], totals["orders"],
                           totals["revenue"]))

    enriched = []
    for row in cleaned:
        entry = dict(row)
        entry.update(_metrics(row["impressions"], row["clicks"], row["spend"],
                              row["orders"], row["revenue"]))
        enriched.append(entry)

    wasted_rows = [r for r in enriched if r["clicks"] > 0 and r["orders"] == 0]
    wasted_spend = round(sum(r["spend"] for r in wasted_rows), 2)
    pause_candidates = sorted(
        (r for r in wasted_rows if r["clicks"] >= min_clicks),
        key=lambda r: r["spend"], reverse=True)

    return {
        "row_count": len(cleaned),
        "totals": totals,
        "top_keywords": sorted(enriched, key=lambda r: r["revenue"],
                               reverse=True)[:top],
        "wasted_spend": wasted_spend,
        "wasted_spend_percent": round(
            wasted_spend / totals["spend"] * 100, 2) if totals["spend"] else 0.0,
        "pause_candidates": pause_candidates,
    }


def analyse_csv(path: str | Path, top: int = 5, min_clicks: int = 5) -> dict:
    """Load ``path`` and return :func:`analyse_rows` for it."""
    return analyse_rows(load_csv(path), top=top, min_clicks=min_clicks)


def format_report(result: Mapping[str, object]) -> str:
    """Render an analysis result as a plain-text report."""
    totals = result["totals"]  # type: ignore[assignment]
    lines = [
        "PPC CSV Analyser",
        "--------------------------------",
        f"Rows analysed:    {result['row_count']}",
        f"Impressions:      {totals['impressions']:,}",
        f"Clicks:           {totals['clicks']:,}",
        f"Spend:            ${totals['spend']:,.2f}",
        f"Orders:           {totals['orders']:,}",
        f"Revenue:          ${totals['revenue']:,.2f}",
        f"CTR:              {totals['ctr_percent']:.2f}%",
        f"CPC:              ${totals['cpc']:.2f}",
        f"Conversion rate:  {totals['conversion_rate_percent']:.2f}%",
        f"ACOS:             {totals['acos_percent']:.2f}%",
        f"ROAS:             {totals['roas']:.2f}x",
        "",
        "Top keywords by revenue:",
    ]
    for entry in result["top_keywords"]:  # type: ignore[union-attr]
        lines.append(
            f"  {entry['keyword']}: ${entry['revenue']:,.2f} revenue, "
            f"{entry['orders']} orders, {entry['acos_percent']:.2f}% ACOS")
    lines += [
        "",
        f"Wasted spend (clicks, zero orders): ${result['wasted_spend']:,.2f} "
        f"({result['wasted_spend_percent']:.2f}% of spend)",
        "Pause candidates (zero orders, most wasted first):",
    ]
    if result["pause_candidates"]:
        for entry in result["pause_candidates"]:  # type: ignore[union-attr]
            lines.append(
                f"  {entry['keyword']}: ${entry['spend']:,.2f} spent, "
                f"{entry['clicks']} clicks, 0 orders")
    else:
        lines.append("  none")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Analyse a PPC/search-term CSV report.")
    parser.add_argument("csv_file", nargs="?", default="sample_data.csv",
                        help="Path to the CSV report (default: sample_data.csv)")
    parser.add_argument("--top", type=int, default=5,
                        help="How many top keywords to show (default: 5)")
    parser.add_argument("--min-clicks", type=int, default=5,
                        help="Minimum clicks before a zero-order keyword is "
                             "a pause candidate (default: 5)")
    args = parser.parse_args(argv)
    try:
        result = analyse_csv(args.csv_file, top=args.top,
                             min_clicks=args.min_clicks)
    except (ValueError, FileNotFoundError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    print(format_report(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
