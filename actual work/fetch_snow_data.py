import csv
import json
import re
from html import unescape
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin
from urllib.request import Request, urlopen


SKIRESORT_URL = (
    "https://www.skiresort.com/en/ski-resort/arapahoe-basin/snow-report/"
)
ONTHESNOW_URL = (
    "https://www.onthesnow.com/colorado/arapahoe-basin-ski-area/"
    "historical-snowfall"
)
OUTPUT_DIR = Path(__file__).parent
USER_AGENT = "Mozilla/5.0 (compatible; SnowDataProject/1.0)"


def fetch_page(url, referer=None):
    headers = {"User-Agent": USER_AGENT}
    if referer:
        headers["Referer"] = referer
    request = Request(url, headers=headers)
    with urlopen(request, timeout=30) as response:
        return response.read().decode("utf-8")


class TableParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tables = []
        self.table = None
        self.row = None
        self.cell = None

    def handle_starttag(self, tag, attrs):
        if tag == "table":
            self.table = []
        elif tag == "tr" and self.table is not None:
            self.row = []
        elif tag in ("th", "td") and self.row is not None:
            self.cell = []

    def handle_data(self, data):
        if self.cell is not None:
            self.cell.append(data)

    def handle_endtag(self, tag):
        if tag in ("th", "td") and self.cell is not None:
            self.row.append(" ".join("".join(self.cell).split()))
            self.cell = None
        elif tag == "tr" and self.row is not None:
            self.table.append(self.row)
            self.row = None
        elif tag == "table" and self.table is not None:
            self.tables.append(self.table)
            self.table = None


def find_annual_snowfall_rows(page_html):
    parser = TableParser()
    parser.feed(page_html)
    season_pattern = re.compile(
        r"^(\d{4})\s*[\u2013\u2014-]\s*(\d{4}|to date)$", re.IGNORECASE
    )

    for table in parser.tables:
        header = next(
            (
                [cell.casefold() for cell in row]
                for row in table
                if "total snowfall" in [cell.casefold() for cell in row]
            ),
            None,
        )
        if header is None:
            continue
        snowfall_column = header.index("total snowfall")
        rows = []
        for row in table:
            if not row:
                continue
            match = season_pattern.match(row[0])
            if match is None or snowfall_column >= len(row):
                continue
            snowfall = re.match(r"\s*([\d,]+(?:\.\d+)?)", row[snowfall_column])
            if snowfall is None:
                continue
            end_year = match.group(2).lower()
            season = f"{match.group(1)}-to-date" if end_year == "to date" else (
                f"{match.group(1)}-{end_year}"
            )
            status = "partial" if end_year == "to date" else "complete"
            rows.append((season, snowfall.group(1).replace(",", ""), status))
        if rows:
            return rows

    raise ValueError("Could not find the annual snowfall table on OnTheSnow.")


def find_site_average(page_html):
    text = unescape(page_html)
    match = re.search(
        r"average annual snowfall of\s+([\d.]+)\s*(?:\"|inches)",
        text,
        re.IGNORECASE,
    )
    if match is None:
        raise ValueError("Could not find OnTheSnow's reported annual average.")
    return match.group(1)


def save_onthesnow_data():
    page_html = fetch_page(ONTHESNOW_URL)
    rows = find_annual_snowfall_rows(page_html)
    rows.append(("site-reported-average", find_site_average(page_html), "site_average"))

    output = OUTPUT_DIR / "onthesnow_annual_snowfall.csv"
    with output.open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(("season", "snowfall_inches", "record_status", "source_url"))
        writer.writerows((*row, ONTHESNOW_URL) for row in rows)
    print(f"Saved {len(rows) - 1} seasons and the site average to {output.name}")


def save_skiresort_history():
    page_html = fetch_page(SKIRESORT_URL)
    endpoint = re.search(
        r"endpoint\s*=\s*baseUrl\s*\+\s*'([^']+)'", page_html
    )
    if endpoint is None:
        raise ValueError("Could not find Skiresort's history data link.")

    history_url = urljoin(SKIRESORT_URL, endpoint.group(1))
    history_json = fetch_page(history_url, referer=SKIRESORT_URL)
    records = json.loads(history_json)
    if not isinstance(records, list) or not records:
        raise ValueError("Skiresort returned no history records.")

    columns = (
        "date",
        "snow_depth_base_cm",
        "snow_depth_mountain_cm",
        "slopes_open_km",
        "slopes_total_km",
        "lifts_open",
        "lifts_total",
        "resort_open",
        "valley_run_open",
    )
    key_map = {
        "snow_depth_base_cm": "snowbase",
        "snow_depth_mountain_cm": "snowtop",
        "slopes_open_km": "slopeopen",
        "slopes_total_km": "slopetot",
        "lifts_open": "liftopen",
        "lifts_total": "liftstot",
        "resort_open": "open",
        "valley_run_open": "valleyrunstatus",
    }

    output = OUTPUT_DIR / "skiresort_max_history.csv"
    with output.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=columns)
        writer.writeheader()
        for record in records:
            values = record.get("data", {})
            row = {"date": record.get("date", "")}
            row.update(
                (column, values.get(source_key, ""))
                for column, source_key in key_map.items()
            )
            writer.writerow(row)
    print(f"Saved {len(records)} history records to {output.name}")


if __name__ == "__main__":
    save_onthesnow_data()
    save_skiresort_history()
