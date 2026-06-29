#!/usr/bin/env python3
"""
kariera_scan.py - Scan kariera.gr for IT / computer-sector job openings
filtered by seniority (entry level & junior by default), and print them.

No third-party packages required (uses only the Python standard library).

Examples:
    python kariera_scan.py                      # IT sector, entry + junior
    python kariera_scan.py --seniority ENTRY_JUNIOR
    python kariera_scan.py --category engineering-jobs
    python kariera_scan.py --json jobs.json     # also save results to JSON
    python kariera_scan.py --csv jobs.csv       # also save results to CSV

How it works:
    kariera.gr is a Next.js site. The job results are embedded in the page's
    server-rendered "flight" payload as  "jobAds":{"items":[...]}.  We download
    the listing page (with the right filters in the URL), pull that JSON out,
    and print the fields we care about.
"""

import argparse
import csv
import json
import sys
import time
import urllib.parse
import urllib.request

BASE = "https://www.kariera.gr/en/jobs"

# Seniority codes kariera.gr understands (left = code used in URL/data,
# right = human label shown on the site).
SENIORITY_LABELS = {
    "NO_EXPERIENCE_NO_DEGREE": "No experience / No degree",
    "ENTRY_JUNIOR": "Entry / Junior",
    "MID_LEVEL": "Mid-level",
    "SENIOR": "Senior",
    "EXECUTIVE": "C-level / Executive",
    "NOT_APPLICABLE": "Not specified",
}

# "Entry level and junior" maps to these two codes on kariera.gr.
DEFAULT_SENIORITY = ["ENTRY_JUNIOR", "NO_EXPERIENCE_NO_DEGREE"]

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
)


def fetch(url):
    """Download a URL and return the decoded HTML text."""
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=30) as resp:
        raw = resp.read()
    return raw.decode("utf-8", errors="replace")


def extract_items(html):
    """
    Pull the job list out of the Next.js flight payload.

    The payload is a JS string literal in which JSON quotes appear as \\" and
    JSON backslashes as \\\\. We unescape those, locate "jobAds":{"items":[ ,
    then do a string-aware balanced-bracket scan to grab the array and parse it.
    """
    text = html.replace('\\"', '"').replace("\\\\", "\\")
    marker = '"jobAds":{"items":['
    pos = text.find(marker)
    if pos == -1:
        return []

    start = text.index("[", pos)
    depth = 0
    in_str = False
    escaped = False
    end = None
    for i in range(start, len(text)):
        ch = text[i]
        if in_str:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_str = False
        else:
            if ch == '"':
                in_str = True
            elif ch == "[":
                depth += 1
            elif ch == "]":
                depth -= 1
                if depth == 0:
                    end = i + 1
                    break
    if end is None:
        return []

    try:
        return json.loads(text[start:end])
    except json.JSONDecodeError:
        return []


def total_count(html):
    """Best-effort read of the '<N> Jobs' figure from the page <title>."""
    import re
    m = re.search(r"<title>\s*(\d+)\s+", html)
    return int(m.group(1)) if m else None


def normalize(item):
    """Turn a raw job record into a flat, friendly dict."""
    company = item.get("company") or {}
    loc = item.get("location") or {}
    city = loc.get("city") or ""
    region = loc.get("region") or ""
    where = ", ".join(p for p in (city, region) if p) or "—"
    if item.get("remote") not in (None, "DISABLED"):
        where += " (remote-friendly)"

    published = (item.get("publishedAt") or "")[:10]  # YYYY-MM-DD
    sen = item.get("seniority") or ""

    return {
        "id": item.get("id"),
        "title": (item.get("title") or "").strip(),
        "company": (company.get("name") or "—").strip(),
        "location": where,
        "seniority": SENIORITY_LABELS.get(sen, sen or "—"),
        "type": (item.get("occupationType") or "—").replace("_", " ").title(),
        "category": item.get("category") or "—",
        "published": published or "—",
        "url": f"https://www.kariera.gr/en/jobs/{item.get('id')}",
    }


def scan(category, seniority, max_pages=10, page_size=50, pause=1.0):
    """Page through the listing and collect matching jobs."""
    params = {}
    if seniority:
        params["seniority"] = ",".join(seniority)

    jobs = []
    seen = set()
    for page in range(max_pages):
        query = dict(params, page=page)
        url = f"{BASE}/{category}?" + urllib.parse.urlencode(query, safe=",")
        html = fetch(url)
        items = extract_items(html)
        if not items:
            break

        new = 0
        for it in items:
            jid = it.get("id")
            if jid in seen:
                continue
            seen.add(jid)
            jobs.append(normalize(it))
            new += 1

        # Last page reached (fewer than a full page, or nothing new).
        if len(items) < page_size or new == 0:
            break
        time.sleep(pause)  # be polite to the server

    return jobs


def print_table(jobs):
    if not jobs:
        print("No matching jobs found.")
        return
    for i, j in enumerate(jobs, 1):
        print(f"\n{i:>2}. {j['title']}")
        print(f"    Company  : {j['company']}")
        print(f"    Location : {j['location']}")
        print(f"    Level    : {j['seniority']}   |   Type: {j['type']}")
        print(f"    Posted   : {j['published']}   |   Category: {j['category']}")
        print(f"    Apply    : {j['url']}")


def main(argv=None):
    # Print Greek correctly even on legacy Windows consoles (cp1252).
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

    ap = argparse.ArgumentParser(
        description="Scan kariera.gr for IT/computer-sector jobs by seniority."
    )
    ap.add_argument(
        "--category",
        default="it-jobs",
        help="kariera.gr sector slug (default: it-jobs = computer/IT sector). "
             "Other examples: engineering-jobs, e-commerce-or-digital-services-jobs",
    )
    ap.add_argument(
        "--seniority",
        nargs="+",
        default=DEFAULT_SENIORITY,
        choices=list(SENIORITY_LABELS.keys()),
        help="Seniority code(s) to include (default: ENTRY_JUNIOR + "
             "NO_EXPERIENCE_NO_DEGREE = entry level & junior).",
    )
    ap.add_argument("--json", metavar="FILE", help="Save results to a JSON file.")
    ap.add_argument("--csv", metavar="FILE", help="Save results to a CSV file.")
    ap.add_argument("--max-pages", type=int, default=10,
                    help="Safety cap on pages to fetch (default: 10).")
    args = ap.parse_args(argv)

    levels = ", ".join(SENIORITY_LABELS.get(s, s) for s in args.seniority)
    print(f"Scanning kariera.gr  -  sector: {args.category}  -  level: {levels}")
    print("=" * 70)

    try:
        jobs = scan(args.category, args.seniority, max_pages=args.max_pages)
    except urllib.error.URLError as e:
        print(f"Network error: {e}", file=sys.stderr)
        return 1

    print_table(jobs)
    print("\n" + "=" * 70)
    print(f"Found {len(jobs)} matching job(s).")

    if args.json:
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump(jobs, f, ensure_ascii=False, indent=2)
        print(f"Saved JSON -> {args.json}")
    if args.csv:
        with open(args.csv, "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(jobs[0].keys()) if jobs else [])
            w.writeheader()
            w.writerows(jobs)
        print(f"Saved CSV  -> {args.csv}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
