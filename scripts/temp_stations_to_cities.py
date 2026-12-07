import re
import numpy as np
import pandas as pd
from sklearn.neighbors import BallTree

STATIONS = "data/raw/stations.csv"
CITY_FILES = ["data/raw/cities_us.csv",
              "data/raw/cities_sa_au.csv"]
OUTPUT = "data/processed/station_cities.csv"

KEEP_PREFIXES = ("US", "AS", "SF")
OUTPUT_COLUMNS = ["STATION_ID", "nearest_city"]

def parse_point(s):
    nums = re.findall(r"-?\d+(?:\.\d+)?", str(s))
    return (float(nums[0]), float(nums[1])) if len(nums) >= 2 else (np.nan, np.nan)

def clean(s):
    s = str(s).strip().strip("<>")
    return re.sub(r"@en$", "", s).strip('"')

cities = pd.concat([pd.read_csv(f) for f in CITY_FILES], ignore_index=True)
cities.columns = [c.lstrip("?") for c in cities.columns]
cities[["lon", "lat"]] = cities["coord"].apply(lambda s: pd.Series(parse_point(s)))
cities["city_name"] = cities["cityLabel"].map(clean)
cities["city_qid"] = cities["city"].map(clean).str.split("/").str[-1]
cities = cities.dropna(subset=["lat", "lon"]).drop_duplicates("city_qid").reset_index(drop=True)

stations = pd.read_csv(STATIONS, usecols=["STATION_ID", "LAT", "LON"])
stations = stations.dropna(subset=["LAT", "LON"])
stations = stations[stations["STATION_ID"].str.strip().str.startswith(KEEP_PREFIXES)]
stations = stations.drop_duplicates("STATION_ID").reset_index(drop=True)

tree = BallTree(np.radians(cities[["lat", "lon"]].to_numpy()), metric="haversine")
dist, idx = tree.query(np.radians(stations[["LAT", "LON"]].to_numpy()), k=1)

nearest = cities.iloc[idx[:, 0]].reset_index(drop=True)
stations["nearest_city"] = nearest["city_name"]
stations["city_qid"] = nearest["city_qid"]
stations["distance_km"] = (dist[:, 0] * 6371).round(1)

stations = stations.sort_values("STATION_ID", key=lambda s: s.str.lower())
stations[OUTPUT_COLUMNS].to_csv(OUTPUT, index=False)

