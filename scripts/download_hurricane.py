import csv
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import requests

BASE_URL = (
    "https://www.ncei.noaa.gov/data/"
    "international-best-track-archive-for-climate-stewardship-ibtracs/"
    "v04r01/access/csv/"
)
REMOTE_FILE = "ibtracs.ALL.list.v04r01.csv"
output_file = Path("data/raw/hurricane-data-raw.csv")
REQUIRED_COLUMNS = {
    "SID", "SEASON", "NAME", "ISO_TIME", "BASIN", "LAT", "LON",
    "USA_WIND", "USA_SSHS", "DIST2LAND",
}


def validate_csv(path):
    if path.stat().st_size == 0:
        raise ValueError("Downloaded file is empty")
    years = set()
    count = 0
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f, strict=True)
        missing = REQUIRED_COLUMNS - set(reader.fieldnames or [])
        if missing:
            raise ValueError(f"Missing IBTrACS columns: {sorted(missing)}")
        for i, row in enumerate(reader):
            if None in row or any(v is None for v in row.values()):
                raise ValueError(f"Malformed CSV record {i + 2}")
            # IBTrACS includes a units row immediately after the header.
            if i == 0 and not row["SID"].strip():
                continue
            try:
                date = datetime.fromisoformat(row["ISO_TIME"].strip())
            except ValueError as exc:
                raise ValueError(f"Invalid ISO_TIME at record {i + 2}") from exc
            if not row["SID"].strip():
                raise ValueError(f"Missing SID at record {i + 2}")
            years.add(date.year)
            count += 1
    missing_years = set(range(1945, 2025)) - years
    if missing_years:
        raise ValueError(f"Missing observation years: {sorted(missing_years)}")
    return count, min(years), max(years)


def download():
    url = BASE_URL + REMOTE_FILE
    output_file.parent.mkdir(parents=True, exist_ok=True)
    temp = output_file.with_suffix(".csv.part")
    metadata = output_file.with_suffix(".metadata.json")
    metadata_temp = metadata.with_suffix(".json.part")
    digest = hashlib.sha256()
    print("Downloading", url)
    try:
        with requests.get(url, stream=True, timeout=60) as r:
            r.raise_for_status()
            if "text/html" in r.headers.get("Content-Type", "").lower():
                raise ValueError("Server returned HTML instead of CSV")
            with temp.open("wb") as f:
                for chunk in r.iter_content(chunk_size=1024 * 1024):
                    if chunk:
                        f.write(chunk)
                        digest.update(chunk)
        rows, first_year, last_year = validate_csv(temp)
        record = {
            "source_url": url,
            "downloaded_at_utc": datetime.now(timezone.utc).isoformat(),
            "sha256": digest.hexdigest(),
            "bytes": temp.stat().st_size,
            "observation_rows": rows,
            "first_observation_year": first_year,
            "last_observation_year": last_year,
        }
        metadata_temp.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
        temp.replace(output_file)
        metadata_temp.replace(metadata)
        print("Saved to", output_file)
        print("Validation passed; SHA-256:", record["sha256"])
        print("Provenance saved to", metadata)
    finally:
        temp.unlink(missing_ok=True)
        metadata_temp.unlink(missing_ok=True)


if __name__ == "__main__":
    download()