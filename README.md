# kariera-scan

A small Python script that scans **kariera.gr** for **IT / computer-sector** job
openings and filters them by seniority (entry level & junior by default).

No third-party packages are required — it uses only the Python standard library.

## Usage

```bash
python kariera_scan.py                       # IT sector, entry + junior (default)
python kariera_scan.py --seniority ENTRY_JUNIOR     # junior only
python kariera_scan.py --json jobs.json      # also save results to JSON
python kariera_scan.py --csv jobs.csv        # also save results to CSV
python kariera_scan.py --category engineering-jobs  # scan a different sector
python kariera_scan.py -h                    # all options
```

For each job it prints the title, company, location, seniority, employment
type, posting date, and a direct link.

## How it works

kariera.gr is a Next.js site, so the listings are not in plain HTML — they are
embedded in the page's server-rendered "flight" payload as
`"jobAds":{"items":[…]}`. The script downloads the filtered listing page,
extracts that JSON, handles pagination, and prints the fields that matter.

## Notes

- Scrapers depend on the site's structure; if kariera.gr changes its pages, the
  script may need updating.
- The script pauses briefly between pages to be polite to the server.
