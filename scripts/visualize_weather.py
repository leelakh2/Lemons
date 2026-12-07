"""Create figures from analyze_weather.py output tables."""

import argparse
import calendar
from pathlib import Path

import matplotlib
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402  (must follow matplotlib.use)


def read_table(input_dir, name):
    """Read an analysis table with its first column as the index."""
    return pd.read_csv(input_dir / f"{name}.csv", index_col=0)


def finish(ax, output_dir, name, title, xlabel, ylabel):
    """Label, style, save and close a figure."""
    ax.set(title=title, xlabel=xlabel, ylabel=ylabel)
    ax.grid(axis="y", alpha=0.2)
    ax.figure.tight_layout()
    ax.figure.savefig(output_dir / f"{name}.png", dpi=220, bbox_inches="tight")
    plt.close(ax.figure)


# ---------------------------------------------------------------------------
# Arguments
# ---------------------------------------------------------------------------
parser = argparse.ArgumentParser()
parser.add_argument("--input", default="results/analysis")
parser.add_argument("--output", default="results/visualizations")
args = parser.parse_args()

input_dir = Path(args.input)
output_dir = Path(args.output)
output_dir.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------------------
# Incidents by country
# ---------------------------------------------------------------------------
country_summary = read_table(input_dir, "country_summary")

ax = country_summary.attack_count.plot.bar(rot=0, figsize=(8, 5))
ax.bar_label(ax.containers[0])
finish(
    ax, output_dir, "country_counts",
    "Recorded shark incidents, 1945–2024", "Country", "Incidents",
)

# ---------------------------------------------------------------------------
# Incidents by decade
# ---------------------------------------------------------------------------
yearly = read_table(input_dir, "annual_counts")
decade = yearly.groupby(yearly.index // 10 * 10).sum()

ax = decade.plot(marker="o", figsize=(9, 5))
finish(
    ax, output_dir, "decade_counts",
    "Recorded incidents by decade (edge decades incomplete)", "Decade", "Incidents",
)

# ---------------------------------------------------------------------------
# Incidents by calendar month
# ---------------------------------------------------------------------------
monthly = read_table(input_dir, "monthly_counts")
monthly.index = [calendar.month_abbr[i] for i in monthly.index]

ax = monthly.plot.bar(rot=0, figsize=(10, 5))
finish(
    ax, output_dir, "monthly_counts",
    "Recorded incidents by calendar month", "Month", "Incidents",
)

# ---------------------------------------------------------------------------
# Temperature correlations
# ---------------------------------------------------------------------------
correlations = pd.read_csv(input_dir / "correlations.csv")

temperature_correlations = (
    correlations[correlations.variable != "max_storm_wind_kt"]
    .pivot(index="country", columns="variable", values="correlation")
    .rename(
        columns={
            "mean_temp_c": "Mean temperature",
            "mean_temp_anomaly_c": "Temperature anomaly",
        }
    )
)

ax = temperature_correlations.plot.bar(rot=0, figsize=(9, 5))
ax.set_ylim(-0.1, 0.1)
ax.axhline(0, color="black", linewidth=0.8)
finish(
    ax, output_dir, "temperature_correlations",
    "Temperature and incident frequency", "Country", "Pearson correlation",
)

# ---------------------------------------------------------------------------
# Incidents by temperature range
# ---------------------------------------------------------------------------
temperature_ranges = pd.read_csv(input_dir / "temperature_ranges.csv")

fig, ax = plt.subplots(figsize=(9, 5))
for country, group in temperature_ranges[
    temperature_ranges.observations >= 30
].groupby("country"):
    ax.plot(group.temperature_bin, group.average, marker="o", label=country)
ax.legend()
finish(
    ax, output_dir, "temperature_ranges",
    "Mean incidents by 5°C temperature interval",
    "Lower interval bound (°C)", "Incidents per region-month",
)

# ---------------------------------------------------------------------------
# Storm activity (only countries with >= 30 region-months in both groups)
# ---------------------------------------------------------------------------
storm_summary = pd.read_csv(input_dir / "storm_summary.csv")

sizes = storm_summary.pivot(
    index="country", columns="storm_activity", values="region_months"
).dropna()
eligible = sizes.index[sizes.min(axis=1) >= 30]

storm_averages = storm_summary.pivot(
    index="country", columns="storm_activity", values="average"
).loc[eligible]

if not storm_averages.empty:
    ax = storm_averages.plot.bar(rot=0, figsize=(9, 5))
    finish(
        ax, output_dir, "storm_activity",
        "Incident frequency by recorded storm activity",
        "Country", "Incidents per region-month",
    )

# ---------------------------------------------------------------------------
# Storm intensity correlations
# ---------------------------------------------------------------------------
wind_correlations = correlations[
    correlations.variable == "max_storm_wind_kt"
].dropna(subset=["correlation"])

if not wind_correlations.empty:
    ax = wind_correlations.set_index("country").correlation.plot.bar(
        rot=0, figsize=(8, 5)
    )
    ax.axhline(0, color="black", linewidth=0.8)
    ax.set_ylim(-0.1, 0.1)
    finish(
        ax, output_dir, "storm_intensity",
        "Storm wind speed and incident frequency", "Country", "Pearson correlation",
    )

# ---------------------------------------------------------------------------
# Fatality percentage
# ---------------------------------------------------------------------------
ax = country_summary.fatal_percentage.plot.bar(rot=0, figsize=(8, 5))
ax.bar_label(ax.containers[0], fmt="%.1f%%")
finish(
    ax, output_dir, "fatality_percentage",
    "Share of all recorded incidents classified as fatal", "Country", "Percentage",
)

# ---------------------------------------------------------------------------
# Integration coverage
# ---------------------------------------------------------------------------
coverage = read_table(input_dir, "integration_coverage")

ax = coverage.records.plot.barh(figsize=(10, 5))
ax.bar_label(ax.containers[0])
ax.invert_yaxis()
finish(
    ax, output_dir, "integration_coverage",
    "Individual incident integration coverage (all years)", "Records", "",
)

print("Saved", len(list(output_dir.glob("*.png"))), "figures to", output_dir)