"""Summarize integrated shark and weather records. Run from repository root."""

import argparse
from pathlib import Path

import numpy as np
import pandas as pd


def save(table, output_dir, name):
    """Write a table to CSV in output_dir and print it."""
    table.to_csv(output_dir / f"{name}.csv")
    print(f"\n{name}\n", table.to_string())


# ---------------------------------------------------------------------------
# Arguments and input data
# ---------------------------------------------------------------------------
parser = argparse.ArgumentParser()
parser.add_argument("--regional", default="results/region_month_frequency.csv")
parser.add_argument("--individual", default="results/shark_attacks_integrated.csv")
parser.add_argument("--output", default="results/analysis")
args = parser.parse_args()

output_dir = Path(args.output)
output_dir.mkdir(parents=True, exist_ok=True)

regional_raw = pd.read_csv(args.regional)
incidents = pd.read_csv(args.individual)

regional = regional_raw.loc[regional_raw.year.between(1945, 2024)].copy()
regional["country"] = regional.country.replace({"Usa": "United States"})
incidents["Country"] = incidents.Country.replace({"Usa": "United States"})

assert not regional.duplicated(["country", "region", "year", "month"]).any()
assert regional.attack_count.notna().all() and (regional.attack_count >= 0).all()

# ---------------------------------------------------------------------------
# Country, annual and monthly summaries
# ---------------------------------------------------------------------------
country_summary = regional.groupby("country")[
    ["attack_count", "unprovoked_count", "fatal_count"]
].sum()
country_summary["fatal_percentage"] = (
    100 * country_summary.fatal_count / country_summary.attack_count.replace(0, np.nan)
)
save(country_summary, output_dir, "country_summary")

annual_counts = (
    regional.groupby(["year", "country"]).attack_count.sum().unstack(fill_value=0)
)
save(annual_counts, output_dir, "annual_counts")

monthly_counts = (
    regional.groupby(["month", "country"])
    .attack_count.sum()
    .unstack(fill_value=0)
    .reindex(range(1, 13), fill_value=0)
)
save(monthly_counts, output_dir, "monthly_counts")

# ---------------------------------------------------------------------------
# Correlations between weather variables and incident counts
# ---------------------------------------------------------------------------
correlations = []
for country_name, group in regional.groupby("country"):
    for column in ["mean_temp_c", "mean_temp_anomaly_c", "max_storm_wind_kt"]:
        if column == "max_storm_wind_kt":
            values = group[group.storm_count.gt(0)]
        else:
            values = group
        values = values.dropna(subset=[column, "attack_count"])

        has_enough_data = (
            len(values) >= 30
            and values[column].nunique() > 1
            and values.attack_count.nunique() > 1
        )
        correlation = (
            values[column].corr(values.attack_count) if has_enough_data else np.nan
        )

        correlations.append(
            {
                "country": country_name,
                "variable": column,
                "observations": len(values),
                "incidents": values.attack_count.sum(),
                "correlation": correlation,
            }
        )

save(
    pd.DataFrame(correlations).set_index(["country", "variable"]),
    output_dir,
    "correlations",
)

# ---------------------------------------------------------------------------
# Temperature ranges
# ---------------------------------------------------------------------------
temperature = regional.dropna(subset=["mean_temp_c"]).copy()
temperature["temperature_bin"] = np.floor(temperature.mean_temp_c / 5) * 5

temperature_ranges = temperature.groupby(
    ["country", "temperature_bin"]
).attack_count.agg(observations="size", incidents="sum", average="mean")
save(temperature_ranges, output_dir, "temperature_ranges")

# ---------------------------------------------------------------------------
# Storm activity
# ---------------------------------------------------------------------------
storms = regional.dropna(subset=["storm_count"]).copy()
storms["storm_activity"] = np.where(
    storms.storm_count.gt(0), "Storm recorded", "No storm recorded"
)

storm_summary = storms.groupby(["country", "storm_activity"]).agg(
    region_months=("attack_count", "size"),
    incidents=("attack_count", "sum"),
    fatal_incidents=("fatal_count", "sum"),
    average=("attack_count", "mean"),
)
storm_summary["fatal_percentage"] = (
    100 * storm_summary.fatal_incidents / storm_summary.incidents.replace(0, np.nan)
)
save(storm_summary, output_dir, "storm_summary")

# ---------------------------------------------------------------------------
# Individual incidents: temperature by outcome
# ---------------------------------------------------------------------------
individual = incidents[
    incidents.Year.between(1945, 2024)
    & incidents.Type.isin(["Provoked", "Unprovoked"])
].copy()
individual["outcome"] = (
    individual["Fatal Y/N"]
    .astype(str)
    .str.strip()
    .str.upper()
    .map({"Y": "Fatal", "YES": "Fatal", "N": "Nonfatal", "NO": "Nonfatal"})
)

matched = individual.dropna(subset=["Month Temp (C)", "outcome"])
temperature_severity = matched.groupby(["Country", "outcome"])["Month Temp (C)"].agg(
    ["count", "mean", "median"]
)
save(temperature_severity, output_dir, "individual_temperature_severity")

# ---------------------------------------------------------------------------
# Data coverage and missing values
# ---------------------------------------------------------------------------
coverage = pd.Series(
    {
        "All individual records": len(incidents),
        "Coordinates available": incidents[["Geo Latitude", "Geo Longitude"]]
        .notna()
        .all(axis=1)
        .sum(),
        "Temperature matched": incidents["Month Temp (C)"].notna().sum(),
        "Storm proximity checked": incidents["Storm Count"].notna().sum(),
        "Nearby storm identified": incidents["Storm Count"].gt(0).sum(),
    },
    name="records",
)
save(coverage, output_dir, "integration_coverage")

save(regional.isna().sum().rename("missing"), output_dir, "regional_missing_values")

print(
    "\nRegional rows:", len(regional),
    "Incidents:", regional.attack_count.sum(),
    "Full input incidents:", regional_raw.attack_count.sum(),
)