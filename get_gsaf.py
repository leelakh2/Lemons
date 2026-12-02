#!/usr/bin/env python3
"""Download the Global Shark Attack File (GSAF) incident log spreadsheet (GSAF5.xls) with plain HTTP requests.

There is no API and no API key: the old site (https://www.sharkattackfile.net/incidentlog.htm) was a static page
whose "download the Incident Log" link points straight at https://www.sharkattackfile.net/spreadsheets/GSAF5.xls.
That domain has since expired and now serves a registrar parking page for every URL (HTTP 200, text/html), so
this script
  1. tries the live URLs and checks the response really is an Excel file (not the parking page),
  2. otherwise falls back to the Internet Archive's Wayback Machine, listing captures of the spreadsheet through
     the public CDX API and downloading the newest one (or the one you pick with --timestamp).
Archived copies are only as recent as their capture date; the script says so. Standard library only.

Examples
  python3 get_gsaf.py --list                      # show the archived captures, newest last, nothing downloaded
  python3 get_gsaf.py                             # live first, then newest archive capture -> GSAF5.xls
  python3 get_gsaf.py --source wayback --timestamp 20251221203247 --out gsaf_2025-12-21.xls
  python3 get_gsaf.py --source live               # live only; exits non-zero if the site is still parked
  python3 get_gsaf.py --verify GSAF5.xls          # check that a local file is a real Excel 97-2003 workbook

Environment: UA (optional) - a User-Agent that identifies you; be polite to archive.org (the script retries with backoff).
"""
import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

LIVE_URLS = [
    'https://www.sharkattackfile.net/spreadsheets/GSAF5.xls',
    'https://sharkattackfile.net/spreadsheets/GSAF5.xls',
]
CDX = 'https://web.archive.org/cdx/search/cdx'
UA = os.environ.get('UA', 'gsaf-downloader/1.0 (research use; set the UA env var to your contact)')
OLE2_MAGIC = b'\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1'      # every .xls (Excel 97-2003) file starts with this
MIN_BYTES = 100_000                                   # the real workbook is megabytes; a parking page is not


def get(url, tries=5, timeout=120):
    """GET with retries/backoff on 429, 5xx and connection errors. Returns (status, content_type, bytes)."""
    delay = 4
    for attempt in range(tries):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': UA})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.status, r.headers.get('Content-Type', ''), r.read()
        except urllib.error.HTTPError as e:
            if e.code == 429 or e.code >= 500:
                retry_after = e.headers.get('Retry-After', '')
                time.sleep(int(retry_after) if retry_after.isdigit() else delay)
                delay *= 2
                continue
            return e.code, e.headers.get('Content-Type', ''), b''
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            if attempt == tries - 1:
                raise
            time.sleep(delay)
            delay *= 2
    raise RuntimeError('retries exhausted for ' + url)


def looks_like_xls(data):
    return data[:8] == OLE2_MAGIC and len(data) >= MIN_BYTES


def try_live():
    for url in LIVE_URLS:
        try:
            status, ctype, data = get(url, tries=2, timeout=30)
        except Exception as e:                       # DNS failure, timeout, ...
            print(f'  live  {url}: {e!r}')
            continue
        if looks_like_xls(data):
            print(f'  live  {url}: OK ({len(data):,} bytes)')
            return data, {'source': 'live', 'url': url}
        why = 'parking/placeholder page' if b'html' in data[:400].lower() else 'not an Excel file'
        print(f'  live  {url}: HTTP {status} {ctype!r}, {len(data):,} bytes -> {why}')
    return None, None


def archive_captures():
    """All archived 200-status captures of the spreadsheet: [(timestamp, original_url, archived_bytes), ...]."""
    seen = {}
    for url in LIVE_URLS:
        q = urllib.parse.urlencode({'url': url, 'output': 'json', 'filter': ['statuscode:200', 'mimetype:application/vnd.ms-excel'],
                                    'fl': 'timestamp,original,length'}, doseq=True)
        status, _, body = get(f'{CDX}?{q}')
        rows = json.loads(body)[1:] if status == 200 and body.strip() else []
        for ts, original, length in rows:
            seen[ts] = (ts, original, int(length))
    return [seen[k] for k in sorted(seen)]


def try_wayback(timestamp=None):
    caps = archive_captures()
    if not caps:
        print('  wayback: no captures found')
        return None, None
    if timestamp:
        caps = [c for c in caps if c[0].startswith(timestamp)]
        if not caps:
            print(f'  wayback: no capture matching {timestamp}')
            return None, None
    # newest first; an "id_" URL returns the original bytes without the Wayback toolbar/rewriting
    for ts, original, _ in reversed(caps):
        url = f'https://web.archive.org/web/{ts}id_/{original}'
        status, ctype, data = get(url)
        if looks_like_xls(data):
            print(f'  wayback capture {ts[:4]}-{ts[4:6]}-{ts[6:8]}: OK ({len(data):,} bytes)')
            return data, {'source': 'wayback', 'url': url, 'captured': f'{ts[:4]}-{ts[4:6]}-{ts[6:8]}'}
        print(f'  wayback capture {ts}: HTTP {status}, not a valid workbook, trying an older one')
        if timestamp:
            break
    return None, None


def main():
    ap = argparse.ArgumentParser(description='Download the GSAF incident log spreadsheet.')
    ap.add_argument('--source', choices=['auto', 'live', 'wayback'], default='auto')
    ap.add_argument('--timestamp', help='wayback capture to use, e.g. 20251221203247 (a prefix such as 2025 also works)')
    ap.add_argument('--out', default='GSAF5.xls')
    ap.add_argument('--force', action='store_true', help='overwrite --out if it already exists')
    ap.add_argument('--list', action='store_true', help='list archived captures and exit (downloads nothing)')
    ap.add_argument('--verify', metavar='FILE', help='check a local file is a valid .xls workbook and exit')
    a = ap.parse_args()

    if a.verify:
        data = open(a.verify, 'rb').read()
        ok = looks_like_xls(data)
        print(f'{a.verify}: {len(data):,} bytes, {"valid Excel 97-2003 workbook" if ok else "NOT a valid .xls workbook"}')
        sys.exit(0 if ok else 1)

    if a.list:
        for ts, original, length in archive_captures():
            print(f'{ts}  {ts[:4]}-{ts[4:6]}-{ts[6:8]}  {length:>10,} bytes (as archived)  {original}')
        return

    if os.path.exists(a.out) and not a.force:
        sys.exit(f'{a.out} already exists; use --force to overwrite or --out to choose another name')

    data = meta = None
    if a.source in ('auto', 'live'):
        data, meta = try_live()
    if data is None and a.source in ('auto', 'wayback'):
        data, meta = try_wayback(a.timestamp)
    if data is None:
        tried = {'auto': 'the live site (parked) and the Wayback Machine', 'live': 'the live site (parked)',
                 'wayback': 'the Wayback Machine'}[a.source]
        sys.exit(f'Could not obtain a valid spreadsheet from {tried}.')

    tmp = a.out + '.part'
    with open(tmp, 'wb') as f:
        f.write(data)
    os.replace(tmp, a.out)
    print(f'saved {a.out} ({len(data):,} bytes) from {meta["source"]}: {meta["url"]}')
    if meta['source'] == 'wayback':
        print(f'NOTE: this is the archived copy from {meta["captured"]}; incidents recorded after that date are not in it.')


if __name__ == '__main__':
    main()
