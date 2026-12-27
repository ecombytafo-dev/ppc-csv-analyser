import csv
import tempfile
from pathlib import Path

from ppc_csv_analyser import analyse_csv, analyse_rows, format_report, load_csv

SAMPLE = Path(__file__).with_name("sample_data.csv")


def _write_csv(text):
    handle = tempfile.NamedTemporaryFile(
        "w", suffix=".csv", delete=False, newline="")
    handle.write(text)
    handle.close()
    return handle.name


def test_sample_file_totals():
    result = analyse_csv(SAMPLE)
    assert result["row_count"] == 10
    totals = result["totals"]
    assert totals["impressions"] == 84200
    assert totals["clicks"] == 2125
    assert totals["spend"] == 1569.30
    assert totals["orders"] == 168
    assert totals["revenue"] == 5008.32
    assert totals["ctr_percent"] == 2.52
    assert totals["cpc"] == 0.74
    assert totals["conversion_rate_percent"] == 7.91
    assert totals["acos_percent"] == 31.33
    assert totals["roas"] == 3.19


def test_sample_top_keyword_and_wasted_spend():
    result = analyse_csv(SAMPLE)
    assert result["top_keywords"][0]["keyword"] == "insulated water bottle 32oz"
    assert result["wasted_spend"] == 233.20
    assert result["wasted_spend_percent"] == 14.86
    assert [c["keyword"] for c in result["pause_candidates"]] == [
        "big water jug 1 gallon",
        "water bottle kids",
        "water bottle replacement lid",
    ]


def test_flexible_column_names_and_money_formats():
    path = _write_csv(
        "Campaign,Views,Clicks,Amount Spent,Purchases,Purchase Value\n"
        'Spring Sale,"10,000",320,$256.00,41,"$1,229.59"\n')
    result = analyse_csv(path)
    assert result["totals"]["acos_percent"] == 20.82
    assert result["top_keywords"][0]["keyword"] == "Spring Sale"


def test_missing_required_column_raises():
    path = _write_csv("Keyword,Clicks,Spend\nbottle,10,5.00\n")
    try:
        load_csv(path)
        assert False, "expected ValueError"
    except ValueError as error:
        assert "impressions" in str(error)


def test_zero_values_do_not_crash():
    result = analyse_rows([{
        "keyword": "new keyword", "impressions": 0, "clicks": 0,
        "spend": 0, "orders": 0, "revenue": 0}])
    totals = result["totals"]
    assert totals["ctr_percent"] == 0.0
    assert totals["acos_percent"] == 0.0
    assert result["wasted_spend"] == 0.0
    assert result["pause_candidates"] == []


def test_wasted_spend_ignores_rows_without_clicks():
    result = analyse_rows([
        {"keyword": "no clicks", "impressions": 500, "clicks": 0,
         "spend": 0, "orders": 0, "revenue": 0},
        {"keyword": "clicks no orders", "impressions": 500, "clicks": 20,
         "spend": 15.0, "orders": 0, "revenue": 0},
    ])
    assert result["wasted_spend"] == 15.0
    assert [c["keyword"] for c in result["pause_candidates"]] == [
        "clicks no orders"]


def test_min_clicks_threshold_for_pause_candidates():
    rows = [{"keyword": "few clicks", "impressions": 100, "clicks": 3,
             "spend": 9.0, "orders": 0, "revenue": 0}]
    assert analyse_rows(rows)["pause_candidates"] == []
    assert len(analyse_rows(rows, min_clicks=3)["pause_candidates"]) == 1
    # Wasted spend counts regardless of the pause threshold.
    assert analyse_rows(rows)["wasted_spend"] == 9.0


def test_negative_value_raises_with_row_number():
    path = _write_csv(
        "Keyword,Impressions,Clicks,Spend,Orders,Revenue\n"
        "bottle,100,10,-5.00,1,29.99\n")
    try:
        load_csv(path)
        assert False, "expected ValueError"
    except ValueError as error:
        assert "Row 2" in str(error)


def test_non_numeric_cell_raises():
    path = _write_csv(
        "Keyword,Impressions,Clicks,Spend,Orders,Revenue\n"
        "bottle,many,10,5.00,1,29.99\n")
    try:
        load_csv(path)
        assert False, "expected ValueError"
    except ValueError:
        pass


def test_empty_rows_raises():
    try:
        analyse_rows([])
        assert False, "expected ValueError"
    except ValueError:
        pass


def test_blank_lines_in_csv_are_skipped():
    path = _write_csv(
        "Keyword,Impressions,Clicks,Spend,Orders,Revenue\n"
        "bottle,1000,40,32.00,5,149.95\n\n")
    assert analyse_csv(path)["row_count"] == 1


def test_format_report_contains_key_sections():
    report = format_report(analyse_csv(SAMPLE))
    assert "Wasted spend" in report
    assert "Pause candidates" in report
    assert "31.33%" in report
