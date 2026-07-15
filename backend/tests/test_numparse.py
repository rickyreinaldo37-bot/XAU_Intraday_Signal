import pytest

from app.scoring.numparse import parse_numeric


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("3.2%", 3.2),
        ("-0.5%", -0.5),
        ("250K", 250_000.0),
        ("1.2M", 1_200_000.0),
        ("2B", 2_000_000_000.0),
        ("1,234.5", 1234.5),
        ("$105.3", 105.3),
        ("4.25", 4.25),
        ("0", 0.0),
        ("3,2", 3.2),  # European decimal comma
    ],
)
def test_parse_numeric_values(raw, expected):
    assert parse_numeric(raw) == expected


@pytest.mark.parametrize("raw", [None, "", "   ", "n/a", "tentative", "--"])
def test_parse_numeric_rejects_non_numeric(raw):
    assert parse_numeric(raw) is None
