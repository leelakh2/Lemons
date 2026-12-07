import os
import tarfile
import pandas as pd

raw_file = "data/raw/ghcnm.raw.gz"
output_file = "data/processed/temp-data-processed.csv"

DAT_NAME = "./ghcnm.v4.0.1.20261010/ghcnm.tavg.v4.0.1.20261010.qcf.dat"
INV_NAME = "./ghcnm.v4.0.1.20261010/ghcnm.tavg.v4.0.1.20261010.qcf.inv"

KEEP_PREFIXES = ("US", "AS", "SF")

os.makedirs("results", exist_ok=True)
os.makedirs(os.path.dirname(output_file), exist_ok=True)

tar = tarfile.open(raw_file, "r:gz")
input_data = tar.extractfile(DAT_NAME)
input_stations = tar.extractfile(INV_NAME)

months = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN",
          "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]

# Read station locations (fixed-width text file)
stations = pd.read_fwf(
    input_stations,
    colspecs=[(0, 11), (12, 20), (21, 30)],
    names=["STATION_ID", "LAT", "LON"]
)

stations = stations[stations["STATION_ID"].str.startswith(KEEP_PREFIXES)]

# Keep stations between 60S and 60N (where shark attacks and hurricanes occur)
stations = stations[(stations["LAT"] >= -60) & (stations["LAT"] <= 60)]
stations["LAT"] = stations["LAT"].round(2)
stations["LON"] = stations["LON"].round(2)

# Read monthly temperatures: one row per station per year, 12 months across
df = pd.read_fwf(
    input_data,
    colspecs=[(0, 11), (11, 15)] + [(19 + 8*i, 24 + 8*i) for i in range(12)],
    names=["STATION_ID", "YEAR"] + months
)

# Keep only 1945-present
df = df[df["STATION_ID"].str.startswith(KEEP_PREFIXES) & (df["YEAR"] >= 1945)].copy()

# -9999 means missing; convert hundredths of a degree to °C (1 decimal)
for m in months:
    df[m] = (df[m].where(df[m] != -9999) / 100).round(1)

# Drop station-years with no temperature data at all
df = df.dropna(subset=months, how="all")

# Add latitude and longitude so it can be joined with the other datasets
df = stations.merge(df, on="STATION_ID")

# Save final smaller dataset (compressed to fit GitHub's upload limit)
df.to_csv(output_file, index=False)

print("Done!")
print("Rows:", len(df))
print("Columns:", len(df.columns))
print("File created:", output_file)
print("Size:", round(os.path.getsize(output_file) / 1e6, 1), "MB")

tar.close()