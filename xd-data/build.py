#!/usr/bin/env python3
"""Turn raw rows read from SETTRADE rights-benefits pages into published JSON.

Input  : xd-data/raw.json   (written by the collector, Thai dates as shown on the page)
Output : xd-data/all.json   (every tracked symbol)
         xd-data/<SYMBOL>.json (one file per symbol)

If a symbol fails today, its last good data is kept and marked "stale",
so IT never loses data because of one bad run.

Usage: python3 xd-data/build.py [--check]   (--check validates raw.json only)
"""
from __future__ import annotations

import json
import re
import sys
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
TZ = ZoneInfo("Asia/Bangkok")
SOURCE_URL = "https://www.settrade.com/th/equities/quote/{symbol}/rights-benefits"

TH_MONTHS = {
    "ม.ค.": 1, "ก.พ.": 2, "มี.ค.": 3, "เม.ย.": 4, "พ.ค.": 5, "มิ.ย.": 6,
    "ก.ค.": 7, "ส.ค.": 8, "ก.ย.": 9, "ต.ค.": 10, "พ.ย.": 11, "ธ.ค.": 12,
}
EMPTY = (None, "", "-", "--")


class BadRow(ValueError):
    pass


def th_date(text: str | None) -> str | None:
    """'19 พ.ค. 2569' -> '2026-05-19'. '-' or empty -> None."""
    if text is None or str(text).strip() in EMPTY:
        return None
    m = re.fullmatch(r"\s*(\d{1,2})\s+(\S+)\s+(\d{4})\s*", str(text))
    if not m or m.group(2) not in TH_MONTHS:
        raise BadRow(f"unrecognised Thai date {text!r}")
    day, month, year = int(m.group(1)), TH_MONTHS[m.group(2)], int(m.group(3))
    if year > 2400:
        year -= 543
    return date(year, month, day).isoformat()


def dps_value(text: str | None) -> str | None:
    """'1.40 บาท' -> '1.40' (string, keeps the page's decimals)."""
    if text is None or str(text).strip() in EMPTY:
        return None
    cleaned = str(text).replace("บาท", "").replace(",", "").strip()
    try:
        value = Decimal(cleaned)
    except InvalidOperation as exc:
        raise BadRow(f"unrecognised DPS {text!r}") from exc
    if value < 0:
        raise BadRow(f"negative DPS {text!r}")
    return cleaned


def clean_text(text: str | None) -> str | None:
    return None if text is None or str(text).strip() in EMPTY else str(text).strip()


def build_entry(raw: dict, checked_at: str) -> dict:
    symbol = raw["symbol"].strip().upper()
    status = raw.get("status", "ok")
    entry = {
        "symbol": symbol,
        "company": clean_text(raw.get("company")),
        "status": status,
        "checked_at": checked_at,
        "last_success_at": checked_at if status in ("ok", "not_found") else None,
        "source_url": SOURCE_URL.format(symbol=symbol),
        "dividends": [],
        "note": clean_text(raw.get("note")),
    }
    if status not in ("ok", "not_found", "error"):
        raise BadRow(f"{symbol}: status must be ok/not_found/error, got {status!r}")
    for row in raw.get("rows", []):
        xd = th_date(row.get("xd_date"))
        if xd is None:
            raise BadRow(f"{symbol}: row without XD date: {row}")
        pay = th_date(row.get("payment_date"))
        if pay is not None and pay < xd:
            raise BadRow(f"{symbol}: payment date {pay} before XD {xd}")
        entry["dividends"].append(
            {
                "xd_date": xd,
                "payment_date": pay,
                "record_date": th_date(row.get("record_date")),
                "dps": dps_value(row.get("dps")),
                "currency": "THB",
                "operating_period": clean_text(row.get("operating_period")),
                "dividend_source": clean_text(row.get("dividend_source")),
                "remark": clean_text(row.get("remark")),
            }
        )
    entry["dividends"].sort(key=lambda d: d["xd_date"])
    if status == "ok" and not entry["dividends"]:
        entry["status"] = "not_found"
    return entry


def main() -> int:
    check_only = "--check" in sys.argv
    raw = json.loads((HERE / "raw.json").read_text(encoding="utf-8"))
    checked_at = raw.get("checked_at") or datetime.now(TZ).replace(microsecond=0).isoformat()
    year = int(raw.get("year") or datetime.now(TZ).year)

    watchlist = [s.strip().upper() for s in (HERE / "symbols.txt").read_text().split() if s.strip()]
    entries = {}
    for item in raw["symbols"]:
        e = build_entry(item, checked_at)
        entries[e["symbol"]] = e
    missing = [s for s in watchlist if s not in entries]
    if missing:
        raise BadRow(f"raw.json has no entry for: {missing}")
    if check_only:
        print(f"raw.json OK: {len(entries)} symbols")
        return 0

    previous = {}
    all_path = HERE / "all.json"
    if all_path.exists():
        for e in json.loads(all_path.read_text(encoding="utf-8")).get("results", []):
            previous[e["symbol"]] = e

    results = []
    for symbol in watchlist:
        e = entries[symbol]
        old = previous.get(symbol)
        if e["status"] == "error" and old and old.get("status") in ("ok", "not_found", "stale"):
            kept = dict(old)
            kept["status"] = "stale"
            kept["checked_at"] = checked_at
            kept["note"] = f"ตรวจรอบนี้ไม่สำเร็จ ({e['note'] or 'unknown'}) ใช้ข้อมูลรอบล่าสุดที่สำเร็จ"
            e = kept
        results.append(e)

    doc = {
        "source": "SETTRADE rights-benefits (XD เงินปันผล)",
        "generated_at": checked_at,
        "year_from": year,
        "results": results,
    }
    all_path.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for e in results:
        one = {"source": doc["source"], "generated_at": checked_at, "year_from": year, **e}
        (HERE / f"{e['symbol']}.json").write_text(json.dumps(one, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    bad = [e["symbol"] for e in results if e["status"] in ("error", "stale")]
    print(f"wrote all.json + {len(results)} symbol files; problems: {bad or 'none'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
