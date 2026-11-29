#!/usr/bin/env python3
"""Sync public Google Scholar citation metrics (Citations, h-index, i10-index)
into assets/scholar-stats.json and publications.html.

Design goals:
- Zero external dependencies (Python 3 stdlib only).
- Never fabricates numbers and never attempts to bypass CAPTCHAs or bot blocks.
- If Google Scholar rate-limits a runner IP or returns unexpected HTML, exits 0
  and leaves previously verified numbers untouched.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STATS_PATH = ROOT / "assets" / "scholar-stats.json"
PUB_HTML = ROOT / "publications.html"
SCHOLAR_ID = "dpuZ0_IAAAAJ"
SCHOLAR_URL = f"https://scholar.google.com/citations?user={SCHOLAR_ID}&hl=en"


def fetch_via_serpapi(api_key: str) -> dict | None:
    params = urllib.parse.urlencode(
        {
            "engine": "google_scholar_author",
            "author_id": SCHOLAR_ID,
            "hl": "en",
            "api_key": api_key,
        }
    )
    url = f"https://serpapi.com/search.json?{params}"
    try:
        with urllib.request.urlopen(url, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="replace"))
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        print(f"SerpAPI request failed ({exc}); keeping existing verified metrics.")
        return None

    table = data.get("cited_by", {}).get("table", [])
    if len(table) < 3:
        print("SerpAPI response missing cited_by table; keeping existing verified metrics.")
        return None

    def extract_pair(row: dict, key: str) -> tuple[int, int, str]:
        inner = row.get(key, {})
        all_val = int(inner["all"])
        recent_key = next((k for k in inner if k.startswith("since_")), None)
        recent_val = int(inner[recent_key]) if recent_key else all_val
        label = recent_key.replace("_", " ") if recent_key else "recent"
        return all_val, recent_val, label

    try:
        c_all, c_rec, label = extract_pair(table[0], "citations")
        h_all, h_rec, _ = extract_pair(table[1], "h_index")
        i_all, i_rec, _ = extract_pair(table[2], "i10_index")
    except (KeyError, ValueError, TypeError) as exc:
        print(f"Unexpected SerpAPI table structure ({exc}); keeping existing verified metrics.")
        return None

    return {
        "citations_all": c_all,
        "citations_recent": c_rec,
        "h_index_all": h_all,
        "h_index_recent": h_rec,
        "i10_index_all": i_all,
        "i10_index_recent": i_rec,
        "recent_label": label,
        "updated_date": dt.date.today().isoformat(),
        "profile_url": f"https://scholar.google.com/citations?user={SCHOLAR_ID}",
    }


def fetch_scholar_metrics() -> dict | None:
    api_key = os.environ.get("SERPAPI_API_KEY", "").strip()
    if api_key:
        print("Using configured SERPAPI_API_KEY for Google Scholar author sync.")
        return fetch_via_serpapi(api_key)

    req = urllib.request.Request(
        SCHOLAR_URL,
        headers={
            "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
            "Accept-Language": "en-US,en;q=0.9",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            if resp.status != 200:
                print(f"Scholar returned HTTP {resp.status}; keeping existing verified metrics.")
                return None
            html = resp.read().decode("utf-8", errors="replace")
    except (urllib.error.URLError, TimeoutError) as exc:
        print(f"Scholar fetch unavailable ({exc}); keeping existing verified metrics.")
        return None

    # Detect CAPTCHA / sorry page cleanly and abort without retrying or bypassing
    if "gs_captcha" in html or "unusual traffic" in html.lower():
        print("Scholar returned a rate-limit/CAPTCHA gate; keeping existing verified metrics.")
        return None

    vals = re.findall(r'<td class="gsc_rsb_std">(\d+)</td>', html)
    hdrs = re.findall(r'<th class="gsc_rsb_sth">([^<]+)</th>', html)
    if len(vals) < 6:
        print(f"Unexpected Scholar metric table format (found {len(vals)} values); keeping existing verified metrics.")
        return None

    recent_label = hdrs[1].strip().lower() if len(hdrs) >= 2 else "recent"
    today = dt.date.today().isoformat()
    return {
        "citations_all": int(vals[0]),
        "citations_recent": int(vals[1]),
        "h_index_all": int(vals[2]),
        "h_index_recent": int(vals[3]),
        "i10_index_all": int(vals[4]),
        "i10_index_recent": int(vals[5]),
        "recent_label": recent_label,
        "updated_date": today,
        "profile_url": f"https://scholar.google.com/citations?user={SCHOLAR_ID}",
    }


def format_human_date(iso_date: str) -> str:
    d = dt.date.fromisoformat(iso_date)
    return d.strftime("%b %d, %Y").replace(" 0", " ")


def update_publications_html(stats: dict) -> bool:
    html = PUB_HTML.read_text(encoding="utf-8")
    human_date = format_human_date(stats["updated_date"])
    recent = stats["recent_label"]

    replacements = [
        (
            r'(<span data-scholar-updated="">)[^<]*(</span>)',
            rf"\g<1>{human_date}\g<2>",
        ),
        (
            r'(<strong data-scholar-citations="">)[^<]*(</strong>)',
            rf"\g<1>{stats['citations_all']:,}\g<2>",
        ),
        (
            r'(<small data-scholar-citations-recent="">)[^<]*(</small>)',
            rf"\g<1>{stats['citations_recent']:,} {recent}\g<2>",
        ),
        (
            r'(<strong data-scholar-hindex="">)[^<]*(</strong>)',
            rf"\g<1>{stats['h_index_all']:,}\g<2>",
        ),
        (
            r'(<small data-scholar-hindex-recent="">)[^<]*(</small>)',
            rf"\g<1>{stats['h_index_recent']:,} {recent}\g<2>",
        ),
        (
            r'(<strong data-scholar-i10="">)[^<]*(</strong>)',
            rf"\g<1>{stats['i10_index_all']:,}\g<2>",
        ),
        (
            r'(<small data-scholar-i10-recent="">)[^<]*(</small>)',
            rf"\g<1>{stats['i10_index_recent']:,} {recent}\g<2>",
        ),
    ]

    updated = html
    for pattern, repl in replacements:
        updated, count = re.subn(pattern, repl, updated, count=1)
        if count != 1:
            raise RuntimeError(f"Expected 1 match for {pattern} in publications.html, found {count}")

    if updated != html:
        PUB_HTML.write_text(updated, encoding="utf-8")
        return True
    return False


def main() -> int:
    stats = fetch_scholar_metrics()
    if stats is None:
        return 0

    existing = json.loads(STATS_PATH.read_text(encoding="utf-8")) if STATS_PATH.exists() else {}
    metric_keys = (
        "citations_all",
        "citations_recent",
        "h_index_all",
        "h_index_recent",
        "i10_index_all",
        "i10_index_recent",
        "recent_label",
    )
    if all(existing.get(k) == stats[k] for k in metric_keys):
        print(
            f"Google Scholar metrics unchanged: {stats['citations_all']:,} citations, "
            f"h-index {stats['h_index_all']}, i10-index {stats['i10_index_all']}."
        )
        return 0

    STATS_PATH.write_text(json.dumps(stats, indent=2) + "\n", encoding="utf-8")
    update_publications_html(stats)
    print(
        f"Updated Google Scholar metrics: {stats['citations_all']:,} citations, "
        f"h-index {stats['h_index_all']}, i10-index {stats['i10_index_all']} ({stats['updated_date']})."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
