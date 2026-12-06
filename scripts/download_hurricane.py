import os
import requests

BASE_URL = (
    "https://www.ncei.noaa.gov/data/"
    "international-best-track-archive-for-climate-stewardship-ibtracs/"
    "v04r01/access/csv/"
)
REMOTE_FILE = "ibtracs.ALL.list.v04r01.csv"
output_file = "data/raw/hurricane-data-raw.csv"

url = BASE_URL + REMOTE_FILE
os.makedirs(os.path.dirname(output_file), exist_ok=True)

print("Downloading", url)
with requests.get(url, stream=True, timeout=60) as r:
    r.raise_for_status()
    with open(output_file, "wb") as f:
        for chunk in r.iter_content(chunk_size=1024 * 1024):
            f.write(chunk)

print("Saved to", output_file)