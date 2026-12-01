import asyncio
from datetime import date

from app.config import Settings
from app.errors import SetNotFound, SetUpstreamError
from app.service import fetch_many, fetch_symbol

TODAY = date(2026, 11, 6)
S = Settings()


class FakeFetcher:
    """Maps URL path -> payload or exception."""

    def __init__(self, routes):
        self.routes = routes
        self.calls = []

    async def get_json(self, path):
        self.calls.append(path)
        value = self.routes[path]
        if isinstance(value, Exception):
            raise value
        return value


def ca_path(sym):
    return S.corporate_action_path.format(symbol=sym)


def pf_path(sym):
    return S.profile_path.format(symbol=sym)


GOOD_CA = [{"caType": "XD", "xDate": "2026-11-20", "paymentDate": "2026-12-18", "dividend": "2.5", "currency": "Baht"}]


def test_fetch_symbol_happy_path():
    f = FakeFetcher({ca_path("PTT"): GOOD_CA, pf_path("PTT"): {"paidUpShare": 28562996250}})
    out = asyncio.run(fetch_symbol("PTT", f, S, TODAY))
    assert out == {
        "symbol": "PTT",
        "dps": "2.5",
        "currency": "Baht",
        "xd_date": date(2026, 11, 20),
        "payment_date": date(2026, 12, 18),
        "paid_up_shares": 28562996250,
        "year": 2026,
        "dividends": [
            {
                "xd_date": date(2026, 11, 20),
                "payment_date": date(2026, 12, 18),
                "record_date": None,
                "dps": "2.5",
                "currency": "Baht",
            }
        ],
        "warnings": [],
    }


TWO_YEARS_CA = [
    {"caType": "XD", "xDate": "2026-08-19", "paymentDate": "2026-09-05", "dividend": "8.69"},
    {"caType": "XM", "xDate": "2026-02-27"},
    {"caType": "XD", "xDate": "2026-02-27", "paymentDate": "2026-04-24", "recordDate": "2026-03-02", "dividend": "27.41"},
    {"caType": "XD", "xDate": "2025-08-19", "paymentDate": "2025-09-05", "dividend": "6.89"},
]


def test_dividends_lists_every_xd_of_the_year_oldest_first():
    f = FakeFetcher({ca_path("ADVANC"): TWO_YEARS_CA, pf_path("ADVANC"): {"paidUpShare": 1}})
    out = asyncio.run(fetch_symbol("ADVANC", f, S, TODAY))
    assert out["year"] == 2026
    assert [(d["xd_date"], d["dps"]) for d in out["dividends"]] == [
        (date(2026, 2, 27), "27.41"),
        (date(2026, 8, 19), "8.69"),
    ]
    assert out["dividends"][0]["record_date"] == date(2026, 3, 2)
    assert out["dividends"][0]["payment_date"] == date(2026, 4, 24)


def test_dividends_for_explicit_year_and_empty_year_warning():
    f = FakeFetcher({ca_path("ADVANC"): TWO_YEARS_CA, pf_path("ADVANC"): {"paidUpShare": 1}})
    out = asyncio.run(fetch_symbol("ADVANC", f, S, TODAY, 2025))
    assert [d["dps"] for d in out["dividends"]] == ["6.89"]
    none = asyncio.run(fetch_symbol("ADVANC", f, S, TODAY, 2024))
    assert none["dividends"] == [] and "NO_DIVIDEND_IN_YEAR" in none["warnings"]


def test_missing_paid_up_gives_null_and_warning_not_error():
    f = FakeFetcher({ca_path("PTT"): GOOD_CA, pf_path("PTT"): {"name": "x"}})
    out = asyncio.run(fetch_symbol("PTT", f, S, TODAY))
    assert out["paid_up_shares"] is None
    assert "PAID_UP_SHARES_NOT_FOUND" in out["warnings"]


def test_no_dividend_history_gives_nulls_and_warning():
    f = FakeFetcher({ca_path("NEW"): [], pf_path("NEW"): {"paidUpShare": 10}})
    out = asyncio.run(fetch_symbol("NEW", f, S, TODAY))
    assert out["dps"] is None and out["xd_date"] is None
    assert "NO_DIVIDEND_FOUND" in out["warnings"]


def test_fetch_many_isolates_failures_and_classifies_them():
    f = FakeFetcher(
        {
            ca_path("GOOD"): GOOD_CA,
            pf_path("GOOD"): {"paidUpShare": 5},
            ca_path("MISSING"): SetNotFound("x"),
            pf_path("MISSING"): SetNotFound("x"),
            ca_path("DOWN"): SetUpstreamError("boom"),
            pf_path("DOWN"): {"paidUpShare": 5},
            ca_path("BAD"): {"weird": True},
            pf_path("BAD"): {"paidUpShare": 5},
        }
    )
    results, errors = asyncio.run(fetch_many(["GOOD", "MISSING", "DOWN", "BAD"], f, S, TODAY))
    assert [r["symbol"] for r in results] == ["GOOD"]
    codes = {e["symbol"]: e["code"] for e in errors}
    assert codes == {"MISSING": "NOT_FOUND", "DOWN": "UPSTREAM_ERROR", "BAD": "PARSE_ERROR"}


def test_upstream_error_detail_is_reported():
    f = FakeFetcher(
        {
            ca_path("X"): SetUpstreamError("HTTP 403 from https://www.set.or.th/api/set/stock/X/corporate-action"),
            pf_path("X"): {"paidUpShare": 5},
        }
    )
    _, errors = asyncio.run(fetch_many(["X"], f, S, TODAY))
    assert errors[0]["code"] == "UPSTREAM_ERROR" and "HTTP 403" in errors[0]["detail"]
