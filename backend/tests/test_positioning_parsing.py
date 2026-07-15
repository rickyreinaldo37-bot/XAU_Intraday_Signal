from __future__ import annotations

from app.providers.positioning import parse_cot_rows, parse_gld_csv


def test_parse_cot_rows_net_and_weekly_change():
    rows = [
        {
            "report_date_as_yyyy_mm_dd": "2026-07-07T00:00:00.000",
            "m_money_positions_long_all": "178400",
            "m_money_positions_short_all": "42100",
            "open_interest_all": "452000",
        },
        {
            "report_date_as_yyyy_mm_dd": "2026-06-30T00:00:00.000",
            "m_money_positions_long_all": "170000",
            "m_money_positions_short_all": "42350",
            "open_interest_all": "448000",
        },
    ]
    report = parse_cot_rows(rows)
    assert report is not None
    assert report.report_date == "2026-07-07"
    assert report.managed_money_net == 178400 - 42100
    assert report.net_change_1w == (178400 - 42100) - (170000 - 42350)
    assert report.open_interest == 452000


def test_parse_cot_rows_single_report_no_change():
    rows = [
        {
            "report_date_as_yyyy_mm_dd": "2026-07-07",
            "m_money_positions_long_all": "1000.0",
            "m_money_positions_short_all": "250.0",
        }
    ]
    report = parse_cot_rows(rows)
    assert report is not None
    assert report.managed_money_net == 750
    assert report.net_change_1w is None
    assert report.open_interest is None


def test_parse_cot_rows_garbage():
    assert parse_cot_rows([]) is None
    assert parse_cot_rows([{"foo": "bar"}]) is None


GLD_CSV = """Some preamble line without commas
Date,GLD Close,LBMA Gold Price PM USD,Total Net Asset Value Tonnes in the Trust as at 4.15 p.m. NYT,Total Net Asset Value in the Trust
07-Jul-2026,245.10,2632.50,"896.10","94,500,000,000"
08-Jul-2026,246.80,2648.00,"898.35","94,800,000,000"
09-Jul-2026,247.90,2661.25,"899.90","95,000,000,000"
10-Jul-2026,248.20,2664.00,"901.15","95,100,000,000"
11-Jul-2026,249.00,2670.75,"901.90","95,200,000,000"
14-Jul-2026,250.40,2685.50,"902.40","95,400,000,000"
"""


def test_parse_gld_csv_latest_and_changes():
    holdings = parse_gld_csv(GLD_CSV)
    assert holdings is not None
    assert holdings.as_of == "14-Jul-2026"
    assert holdings.tonnes == 902.40
    assert holdings.change_1d_tonnes == 0.5
    assert holdings.change_1w_tonnes == round(902.40 - 896.10, 2)
    assert holdings.fund == "GLD"


def test_parse_gld_csv_without_tonnes_column():
    assert parse_gld_csv("Date,Close\n01-Jan-2026,100\n") is None
    assert parse_gld_csv("") is None
