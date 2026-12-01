"""
multi_year_analysis.py
Optional standalone script that runs the entire data-fetch and 2D wet-bulb sweep
across a changeable number of years without impacting any other project files.

Outputs the mean, median, and mode of the optimal operating settings
(wet-bulb threshold and nozzle flow rate) across all tested years.
"""

import statistics
import numpy as np
import pandas as pd
from snowmakingproject.snowmaking import RESORT_PRESETS, fetch_resort_weather
from snowmakingproject.wetbulb_sweep import run_2d_sweep


def compute_stats(values, round_decimals=1):
    """Returns mean, median, and mode (rounded for continuous physical binning)."""
    clean = [float(v) for v in values if not np.isnan(v)]
    if not clean:
        return np.nan, np.nan, np.nan

    mean_val = statistics.mean(clean)
    median_val = statistics.median(clean)
    rounded = [round(v, round_decimals) for v in clean]
    mode_val = statistics.multimode(rounded)[0]
    return mean_val, median_val, mode_val


def run_multi_year_sweep(
    resort_name="Eldora",
    years=(2020, 2021, 2022, 2023, 2024, 2025),
    n_guns=20,
    target_snow_m3=18000.0,
    enable_melt=True,
):
    cfg = RESORT_PRESETS[resort_name]
    records = []

    for yr in years:
        print(f"Fetching hourly data & running 2D sweep for Oct 15 - Nov 15, {yr}...")
        df_yr = fetch_resort_weather(
            lat=cfg["lat"],
            lon=cfg["lon"],
            start_date=f"{yr}-10-15",
            end_date=f"{yr}-11-15",
            csv_path=f"data/{resort_name.lower()}_oct15_nov15_{yr}.csv",
        )

        sweep = run_2d_sweep(
            weather_df=df_yr,
            n_guns=n_guns,
            target_snow_m3=target_snow_m3,
            trail_area_m2=cfg["trail_area_m2"],
            max_pond_liters=cfg["max_pond_liters"],
            enable_melt=enable_melt,
        )

        records.append({
            "year": yr,
            "best_t_wb": sweep["best_t_wb"],
            "best_q_lpm": sweep["best_q_lpm"],
            "min_water_ml": sweep["min_water_liters"] / 1e6,
            "days_to_target": sweep["best_days"],
        })

    results_df = pd.DataFrame(records)
    t_mean, t_med, t_mode = compute_stats(results_df["best_t_wb"], round_decimals=1)
    q_mean, q_med, q_mode = compute_stats(results_df["best_q_lpm"], round_decimals=0)

    print("\n=== Per-Year Optimal Settings ===")
    print(results_df.to_string(index=False))

    print(f"\n=== Multi-Year Summary ({len(years)} Years | {n_guns} Guns | {target_snow_m3:,.0f} m³ | Melt={enable_melt}) ===")
    print(f"Wet-Bulb Threshold (°C) -> Mean: {t_mean:.2f} | Median: {t_med:.2f} | Mode: {t_mode:.1f}")
    print(f"Nozzle Flow (L/min)     -> Mean: {q_mean:.1f} | Median: {q_med:.1f} | Mode: {q_mode:.0f}")
    return results_df


if __name__ == "__main__":
    # Changeable settings for multi-year analysis
    YEARS_TO_RUN = list(range(2016, 2026))  # Changeable number of years (e.g., 10 years)
    RESORT = "A_Basin"
    NUM_GUNS = 20
    TARGET_VOLUME_M3 = 20250.0
    TOGGLE_MELT = True

    run_multi_year_sweep(
        resort_name=RESORT,
        years=YEARS_TO_RUN,
        n_guns=NUM_GUNS,
        target_snow_m3=TARGET_VOLUME_M3,
        enable_melt=TOGGLE_MELT,
    )