"""Trend keywords.

Two sources:
- data/keywords.csv: your own keyword list (always used, no account needed).
- Pinterest Trends API: top trending keywords, used when PINTEREST_ACCESS_TOKEN
  is set. See https://developers.pinterest.com/docs/analytics-and-reports/trends/
"""

from __future__ import annotations

import csv
import logging
from dataclasses import dataclass
from pathlib import Path

import httpx

log = logging.getLogger(__name__)

PINTEREST_TRENDS_URL = "https://api.pinterest.com/v5/trends/keywords/{region}/top/{trend_type}"


@dataclass(frozen=True)
class Keyword:
    keyword: str
    source: str  # "manual" or "pinterest"
    growth_wow: float | None = None  # week-over-week growth, percent
    note: str = ""


def load_manual_keywords(path: Path) -> list[Keyword]:
    """Read data/keywords.csv (columns: keyword,note)."""
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as f:
        return [
            Keyword(row["keyword"].strip(), "manual", note=(row.get("note") or "").strip())
            for row in csv.DictReader(f)
            if row.get("keyword", "").strip()
        ]


def fetch_pinterest_trends(
    access_token: str,
    region: str = "US",
    trend_type: str = "growing",
    interests: list[str] | None = None,
    limit: int = 20,
    client: httpx.Client | None = None,
) -> list[Keyword]:
    """Fetch top trending Pinterest keywords. Returns [] on any API error."""
    params: dict = {"limit": limit}
    if interests:
        params["interests"] = ",".join(interests)
    http = client or httpx.Client(timeout=20)
    try:
        resp = http.get(
            PINTEREST_TRENDS_URL.format(region=region, trend_type=trend_type),
            params=params,
            headers={"Authorization": f"Bearer {access_token}"},
        )
        resp.raise_for_status()
        data = resp.json()
    except (httpx.HTTPError, ValueError) as exc:
        log.warning("Pinterest Trends request failed: %s", exc)
        return []
    finally:
        if client is None:
            http.close()
    return [
        Keyword(t["keyword"], "pinterest", growth_wow=t.get("pct_growth_wow"))
        for t in data.get("trends", [])
        if t.get("keyword")
    ]


def get_keywords(
    manual_path: Path,
    pinterest_token: str | None = None,
    region: str = "US",
    interests: list[str] | None = None,
) -> list[Keyword]:
    keywords = load_manual_keywords(manual_path)
    if pinterest_token:
        keywords += fetch_pinterest_trends(pinterest_token, region=region, interests=interests)
    seen: set[str] = set()
    unique = []
    for k in keywords:
        key = k.keyword.lower()
        if key not in seen:
            seen.add(key)
            unique.append(k)
    return unique
