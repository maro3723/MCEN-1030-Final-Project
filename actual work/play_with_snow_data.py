import csv
from datetime import datetime
from pathlib import Path
from statistics import mean

import matplotlib.dates as mdates
import matplotlib.pyplot as plt


PACKED_SNOW_DENSITY = 300
FRESH_SNOW_DENSITY = 100

data_dir = Path(__file__).parent
snowfall_file = data_dir / "onthesnow_annual_snowfall.csv"

with snowfall_file.open(newline="", encoding="utf-8") as file:
    seasons = list(csv.DictReader(file))

complete_seasons = [
    (row["season"], int(row["snowfall_inches"]))
    for row in seasons
    if row["record_status"] == "complete"
]

if not complete_seasons:
    raise ValueError("The CSV does not contain any complete seasons.")

average_snowfall = mean(total for _, total in complete_seasons)
snowiest_season, snowiest_total = max(complete_seasons, key=lambda season: season[1])

print(f"Complete seasons analyzed: {len(complete_seasons)}")
print(f"Average snowfall: {average_snowfall:.1f} inches")
print(f"Snowiest season: {snowiest_season} ({snowiest_total} inches)")
print("\nSnowfall by season (each # is about 10 inches):")

for season, total in complete_seasons:
    print(f"{season}: {total:>3} inches {'#' * round(total / 10)}")

site_average = next(
    (
        float(row["snowfall_inches"])
        for row in seasons
        if row["record_status"] == "site_average"
    ),
    None,
)

history_file = data_dir / "skiresort_max_history.csv"
with history_file.open(newline="", encoding="utf-8") as file:
    history = list(csv.DictReader(file))

dates = [datetime.strptime(row["date"], "%Y-%m-%d") for row in history]
base_depths = [
    float(row["snow_depth_base_cm"]) if row["snow_depth_base_cm"].strip() else None
    for row in history
]
mountain_depths = [
    float(row["snow_depth_mountain_cm"])
    if row["snow_depth_mountain_cm"].strip()
    else None
    for row in history
]
density_ratio = PACKED_SNOW_DENSITY / FRESH_SNOW_DENSITY
fresh_base_depths = [
    depth * density_ratio if depth is not None else None for depth in base_depths
]
fresh_mountain_depths = [
    depth * density_ratio if depth is not None else None
    for depth in mountain_depths
]
yearly_fresh_base = {}
yearly_fresh_mountain = {}
for date, base_depth, mountain_depth in zip(
    dates, fresh_base_depths, fresh_mountain_depths
):
    if base_depth is not None:
        yearly_fresh_base.setdefault(date.year, []).append(base_depth)
    if mountain_depth is not None:
        yearly_fresh_mountain.setdefault(date.year, []).append(mountain_depth)

average_years = sorted(set(yearly_fresh_base) | set(yearly_fresh_mountain))
average_dates = [datetime(year, 7, 1) for year in average_years]
average_base_depths = [
    mean(yearly_fresh_base[year]) if year in yearly_fresh_base else None
    for year in average_years
]
average_mountain_depths = [
    mean(yearly_fresh_mountain[year]) if year in yearly_fresh_mountain else None
    for year in average_years
]

figure, (snowfall_axis, depth_axis) = plt.subplots(
    2, 1, figsize=(12, 9), constrained_layout=True
)

seasons_axis = [season for season, _ in complete_seasons]
snowfall_values = [total for _, total in complete_seasons]
snowfall_axis.bar(seasons_axis, snowfall_values, color="steelblue")
if site_average is not None:
    snowfall_axis.axhline(
        site_average,
        color="darkorange",
        linestyle="--",
        label=f"OnTheSnow reported average ({site_average:g} in)",
    )
    snowfall_axis.legend()
snowfall_axis.set_title("Arapahoe Basin Annual Snowfall")
snowfall_axis.set_xlabel("Season")
snowfall_axis.set_ylabel("Snowfall (inches)")
snowfall_axis.tick_params(axis="x", labelrotation=45)

depth_axis.plot(dates, base_depths, label="Base", linewidth=1)
depth_axis.plot(dates, mountain_depths, label="Mountain", linewidth=1)
depth_axis.set_title("Arapahoe Basin Snow Depth")
depth_axis.set_xlabel("Date")
depth_axis.set_ylabel("Snow depth (cm)")
depth_axis.xaxis.set_major_locator(mdates.YearLocator())
depth_axis.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
depth_axis.legend()
depth_axis.grid(True, alpha=0.3)

figure.suptitle("Arapahoe Basin Snow Data")
output_file = data_dir / "snow_data_graphs.png"
figure.savefig(output_file, dpi=150)
print(f"\nSaved graphs to {output_file.name}")

fresh_figure, fresh_axis = plt.subplots(figsize=(12, 6), constrained_layout=True)
fresh_axis.plot(
    dates, fresh_base_depths, label="Base daily", color="tab:blue", linewidth=1
)
fresh_axis.plot(
    dates,
    fresh_mountain_depths,
    label="Mountain daily",
    color="tab:orange",
    linewidth=1,
)
fresh_axis.plot(
    average_dates,
    average_base_depths,
    label="Base yearly average",
    color="tab:blue",
    linestyle="--",
    marker="o",
    linewidth=2,
)
fresh_axis.plot(
    average_dates,
    average_mountain_depths,
    label="Mountain yearly average",
    color="tab:orange",
    linestyle="--",
    marker="o",
    linewidth=2,
)
fresh_axis.set_title(
    "Estimated Fresh Snow Depth and Calendar-Year Averages "
    f"(packed density {PACKED_SNOW_DENSITY}, fresh density "
    f"{FRESH_SNOW_DENSITY} kg/m³)"
)
fresh_axis.set_xlabel("Date")
fresh_axis.set_ylabel("Estimated fresh snow depth (cm)")
fresh_axis.xaxis.set_major_locator(mdates.YearLocator())
fresh_axis.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
fresh_axis.legend()
fresh_axis.grid(True, alpha=0.3)

fresh_output_file = data_dir / "fresh_snow_depth_graph.png"
fresh_figure.savefig(fresh_output_file, dpi=150)
print(f"Saved fresh snow graph to {fresh_output_file.name}")
plt.show()
