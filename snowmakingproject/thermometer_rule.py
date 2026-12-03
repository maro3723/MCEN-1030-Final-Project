"""
thermometer_rule.py
Strategy 1 (Baseline): Naive Dry-Bulb Thermometer Trigger (T_air <= -2.0 C).

Uses a 1D shooting method (bisection search) over nozzle flow rate q_gun_lpm
to find the constant flow rate required to hit `target_snow_m3` with `n_guns`,
audits water losses (retained snow, unfrozen runoff, daytime melt), and plots
the Strategy 1 timeline.
"""

import os
import numpy as np
import matplotlib.pyplot as plt
# Shared physics engine, resort presets, and weather fetcher all live in snowmaking.py
from snowmaking import (
    RESORT_PRESETS,
    RHO_SNOW,
    RHO_WATER,
    fetch_resort_weather,
    simulate_season,
)


def shoot_for_target_volume(
    weather_df,
    n_guns=20,
    target_snow_m3=18000.0,
    t_dry_thresh=-2.0,
    trail_area_m2=40000.0,
    max_pond_liters=15e6,
    enable_melt=True,
    q_min=20.0,
    q_max=350.0,
    tol=0.1,
):
    """
    1D shooting method (bisection search) to find the minimum constant single-gun
    flow rate `q_gun_lpm` needed for the dry-bulb strategy to reach `target_snow_m3`.
    """

    # Test run at the maximum flow rate (note: this result is not used further below)
    # Check if even the maximum flow rate can reach the target
    high_res = simulate_season(
        weather_df=weather_df,
        n_guns=n_guns,
        target_snow_m3=target_snow_m3,
        t_threshold=t_dry_thresh,
        q_gun_lpm=q_max,
        control_mode="dry_bulb", # Guns trigger on air temperature, not wet-bulb
        trail_area_m2=trail_area_m2,
        max_pond_liters=max_pond_liters,
        enable_melt=enable_melt,
    )

    # Coarse scan of 200 evenly spaced flow rates; high flow can backfire because
    # larger droplets freeze less (slush), so success is not guaranteed to rise with flow
    # Scan across flow rates in case high flow causes severe slush penalty
    test_flows = np.linspace(q_min, q_max, 200)
    valid_runs = []
    for q in test_flows:
        res = simulate_season(
            weather_df=weather_df,
            n_guns=n_guns,
            target_snow_m3=target_snow_m3,
            t_threshold=t_dry_thresh,
            q_gun_lpm=q,
            control_mode="dry_bulb",
            trail_area_m2=trail_area_m2,
            max_pond_liters=max_pond_liters,
            enable_melt=enable_melt,
        )
        # Keep only flow rates that actually reached the target snow volume
        if res["success"]:
            valid_runs.append((q, res))

    if not valid_runs:
        # Return best-effort run (highest final snow volume) if target is unreachable
        # No flow rate reached the target, so fall back to the max flow rate run
        # (this is what happens when the pond runs dry before the target is reached)
        best_q = q_max
        best_res = simulate_season(
            weather_df=weather_df,
            n_guns=n_guns,
            target_snow_m3=target_snow_m3,
            t_threshold=t_dry_thresh,
            q_gun_lpm=best_q,
            control_mode="dry_bulb",
            trail_area_m2=trail_area_m2,
            max_pond_liters=max_pond_liters,
            enable_melt=enable_melt,
            return_history=True, # Keep hourly arrays so the timeline can be plotted
        )
        return best_q, best_res

    # Refine the minimum-water successful flow rate via bisection
    # Sort successful runs by water used and take the best one as the starting point
    valid_runs.sort(key=lambda item: item[1]["water_used_liters"])
    low = max(q_min, valid_runs[0][0] - 5.0)
    high = min(q_max, valid_runs[0][0] + 5.0)

 # Bisection: repeatedly test the midpoint and shrink the window until it is within tol
    for _ in range(25):
        if high - low < tol:
            break
        mid = 0.5 * (low + high)
        res_mid = simulate_season(
            weather_df=weather_df,
            n_guns=n_guns,
            target_snow_m3=target_snow_m3,
            t_threshold=t_dry_thresh,
            q_gun_lpm=mid,
            control_mode="dry_bulb",
            trail_area_m2=trail_area_m2,
            max_pond_liters=max_pond_liters,
            enable_melt=enable_melt,
        )
        # If the midpoint succeeds, try lower flow; if it fails, the answer is higher
        if res_mid["success"]:
            high = mid
        else:
            low = mid
    # Rerun once at the final flow rate to get the full result with hourly history
    best_q = high
    final_res = simulate_season(
        weather_df=weather_df,
        n_guns=n_guns,
        target_snow_m3=target_snow_m3,
        t_threshold=t_dry_thresh,
        q_gun_lpm=best_q,
        control_mode="dry_bulb",
        trail_area_m2=trail_area_m2,
        max_pond_liters=max_pond_liters,
        enable_melt=enable_melt,
        return_history=True,
    )
    return best_q, final_res


def audit_water_losses(sim_result):
    """
    Partitions total pond water pumped into:
    1. Retained water in final snowpack (Liters and m^3)
    2. Unfrozen spray / slush runoff loss (Liters)
    3. Daytime snowmelt water-equivalent loss (Liters and m^3)
    """
    # Convert snow volume back to liquid-water equivalent (snow is 40% as dense as water)
    retained_water_l = sim_result["final_snow_m3"] * (RHO_SNOW / RHO_WATER) * 1000.0
    runoff_water_l = sim_result["wasted_runoff_liters"]
    # Melted snow is converted to water the same way, from m^3 of snow to liters
    melted_water_l = sim_result["melted_snow_m3"] * (RHO_SNOW / RHO_WATER) * 1000.0

    return {
        "total_pumped_l": sim_result["water_used_liters"],
        "retained_snow_l": retained_water_l,
        "retained_snow_m3": sim_result["final_snow_m3"],
        "unfrozen_runoff_l": runoff_water_l,
        "daytime_melt_l": melted_water_l,
        "melted_snow_m3": sim_result["melted_snow_m3"],
    }


def plot_strategy1_diagnostics(
    weather_df,
    sim_result,
    best_q,
    n_guns,
    target_snow_m3,
    enable_melt=True,
    save_path="figures/strategy1_timeline.png",
):
    """
    Generates a 2-panel diagnostic figure of snow volume build-up and water usage.
    """
    # Make sure the figures folder exists before saving
    os.makedirs(os.path.dirname(save_path), exist_ok=True)
    # Convert hour index to days for the x-axis (24 hours per day)
    days = np.arange(len(weather_df)) / 24.0

    # Two stacked panels that share the same days axis
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(10, 7), sharex=True)

    # Panel 1: Snow Volume Accumulation
    ax1.plot(days, sim_result["snow_m3_history"], color="#1f77b4", lw=2, label="Snowpack Volume (m³)")
    # Dashed line marks the target the snowpack needs to reach
    ax1.axhline(target_snow_m3, color="#d62728", ls="--", lw=1.5, label=f"Target ({target_snow_m3:,.0f} m³)")
    ax1.set_ylabel("Snow Volume (m³)")
    melt_tag = "Melt ON" if enable_melt else "Melt OFF"
    ax1.set_title(
        f"Strategy 1 (Dry-Bulb <= -2°C) | {n_guns} Guns @ {best_q:.1f} L/min | {melt_tag}"
    )
    ax1.legend(loc="upper left")
    ax1.grid(True, alpha=0.3)

    # Panel 2: Cumulative Water Pumped
    water_ml = sim_result["water_l_history"] / 1e6 # liters -> million liters
    ax2.plot(days, water_ml, color="#ff7f0e", lw=2, label="Cumulative Water Pumped (Million L)")
    ax2.set_xlabel("Days Since Oct 15")
    ax2.set_ylabel("Water Pumped (Million L)")
    ax2.legend(loc="upper left")
    ax2.grid(True, alpha=0.3)

    plt.tight_layout()
    plt.savefig(save_path, dpi=200)
    plt.close()


if __name__ == "__main__": 
    # User-configurable inputs (these should match the chosen resort preset)
    RESORT_NAME = "A_Basin"
    N_GUNS = 20
    TARGET_SNOW_M3 = 20250.0
    ENABLE_MELT = True

    # Load resort geometry/pond limits and fetch (or load cached) hourly weather
    cfg = RESORT_PRESETS[RESORT_NAME]
    df_weather = fetch_resort_weather(
        lat=cfg["lat"],
        lon=cfg["lon"],
        csv_path=f"data/{RESORT_NAME.lower()}_oct15_nov15.csv",
    )

    # Find the flow rate the dry-bulb rule needs, then audit where the water went
    best_q, res = shoot_for_target_volume(
        weather_df=df_weather,
        n_guns=N_GUNS,
        target_snow_m3=TARGET_SNOW_M3,
        trail_area_m2=cfg["trail_area_m2"],
        max_pond_liters=cfg["max_pond_liters"],
        enable_melt=ENABLE_MELT,
    )
    audit = audit_water_losses(res)

    # Print a summary of the baseline run (days_to_target shows nan if the target was missed)
    print(f"=== Strategy 1: Dry-Bulb Thermometer Rule ({RESORT_NAME}) ===")
    print(f"Guns: {N_GUNS} | Target Snow: {TARGET_SNOW_M3:,.0f} m^3 | Melt Enabled: {ENABLE_MELT}")
    print(f"Required Flow Rate:  {best_q:.1f} L/min per gun")
    print(f"Reached Target?:     {res['success']} ({res['days_to_target']:.2f} days)")
    print(f"Final Snow Volume:   {res['final_snow_m3']:,.0f} m^3")
    print(f"Total Water Pumped:  {audit['total_pumped_l']/1e6:.2f} Million L")
    print(f"  - Retained Snow:   {audit['retained_snow_m3']:,.0f} m^3 ({audit['retained_snow_l']/1e6:.2f} Million L water)")
    print(f"  - Unfrozen Runoff: {audit['unfrozen_runoff_l']/1e6:.2f} Million L")
    print(f"  - Daytime Melt:    {audit['melted_snow_m3']:,.0f} m^3 ({audit['daytime_melt_l']/1e6:.2f} Million L water)")

    # Save the two-panel timeline figure to figures/strategy1_timeline.png
    plot_strategy1_diagnostics(
        df_weather, res, best_q, N_GUNS, TARGET_SNOW_M3, enable_melt=ENABLE_MELT
    )
