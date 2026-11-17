import csv
from pathlib import Path
from statistics import mean


data_file = Path(__file__).with_name("onthesnow_annual_snowfall.csv")

with data_file.open(newline="", encoding="utf-8") as file:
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
