"""
wetbulb_sweep.py
Strategy 2 (Optimization): 2D Brute-Force Grid Search over Wet-Bulb Threshold
and Single-Gun Nozzle Flow Rate.

Supports configurable number of snow guns (n_guns), target snow volume (target_snow_m3),
and daytime snowmelt toggle (enable_melt).
"""

import os
import numpy as np
import matplotlib.pyplot as plt
from snowmakingproject.snowmaking import RESORT_PRESETS, fetch_resort_weather, simulate_season
from snowmakingproject.thermometer_rule import shoot_for_target_volume


def run_2d_sweep(
    weather_df,
    n_guns=20,
    target_snow_m3=18000.0,
    trail_area_m2=40000.0,
    max_pond_liters=15e6,
    enable_melt=True,
    t_wb_grid=None,
    q_gun_grid=None,
):
    """
    Sweeps across a 2D grid of:
      Knob 1: Wet-bulb turn-on threshold t_wb_grid (deg C)
      Knob 2: Single-gun nozzle flow rate q_gun_grid (L/min)

    Returns a dictionary containing grids, water_used_matrix, days_matrix,
    and the optimal (minimum-water) settings.
    """
    if t_wb_grid is None:
        t_wb_grid = np.linspace(-1.5, -8.0, 80)
    if q_gun_grid is None:
        q_gun_grid = np.linspace(50.0, 300.0, 80)

    n_t = len(t_wb_grid)
    n_q = len(q_gun_grid)
    water_used_matrix = np.full((n_t, n_q), np.nan)
    days_matrix = np.full((n_t, n_q), np.nan)

    for i, t_thresh in enumerate(t_wb_grid):
        for j, q_flow in enumerate(q_gun_grid):
            res = simulate_season(
                weather_df=weather_df,
                n_guns=n_guns,
                target_snow_m3=target_snow_m3,
                t_threshold=float(t_thresh),
                q_gun_lpm=float(q_flow),
                control_mode="wet_bulb",
                trail_area_m2=trail_area_m2,
                max_pond_liters=max_pond_liters,
                enable_melt=enable_melt,
            )
            if res["success"]:
                water_used_matrix[i, j] = res["water_used_liters"]
                days_matrix[i, j] = res["days_to_target"]

    # Extract optimal minimum-water operating point
    if np.all(np.isnan(water_used_matrix)):
        best_t_wb = np.nan
        best_q_lpm = np.nan
        min_water_l = np.nan
        best_days = np.nan
    else:
        best_i, best_j = np.unravel_index(
            np.nanargmin(water_used_matrix), water_used_matrix.shape
        )
        best_t_wb = float(t_wb_grid[best_i])
        best_q_lpm = float(q_gun_grid[best_j])
        min_water_l = float(water_used_matrix[best_i, best_j])
        best_days = float(days_matrix[best_i, best_j])

    return {
        "t_wb_grid": t_wb_grid,
        "q_gun_grid": q_gun_grid,
        "water_used_matrix": water_used_matrix,
        "days_matrix": days_matrix,
        "best_t_wb": best_t_wb,
        "best_q_lpm": best_q_lpm,
        "min_water_liters": min_water_l,
        "best_days": best_days,
    }


def find_pareto_front(water_matrix, days_matrix):
    """
    Extracts the Pareto frontier: the minimum water required for each achievable
    opening time (days).
    """
    valid_mask = ~np.isnan(water_matrix) & ~np.isnan(days_matrix)
    if not np.any(valid_mask):
        return np.array([]), np.array([])

    waters = water_matrix[valid_mask]
    days = days_matrix[valid_mask]

    order = np.argsort(days)
    days_sorted = days[order]
    waters_sorted = waters[order]

    pareto_days = []
    pareto_waters = []
    current_min_water = np.inf

    for d, w in zip(days_sorted, waters_sorted):
        if w < current_min_water:
            pareto_days.append(d)
            pareto_waters.append(w)
            current_min_water = w

    return np.array(pareto_days), np.array(pareto_waters)


def plot_heatmap_and_tradeoff(
    sweep_res,
    baseline_res=None,
    n_guns=20,
    target_snow_m3=18000.0,
    enable_melt=True,
    heatmap_path="figures/sweep_heatmap.png",
    tradeoff_path="figures/tradeoff_scatter.png",
):
    """
    Generates the 2D parameter sweep heatmap and the Water vs. Days trade-off plot.
    """
    os.makedirs(os.path.dirname(heatmap_path), exist_ok=True)
    os.makedirs(os.path.dirname(tradeoff_path), exist_ok=True)

    t_grid = sweep_res["t_wb_grid"]
    q_grid = sweep_res["q_gun_grid"]
    water_ml = sweep_res["water_used_matrix"] / 1e6
    days_mat = sweep_res["days_matrix"]
    melt_tag = "Melt ON" if enable_melt else "Melt OFF"

    # 1. 2D Heatmap
    fig, ax = plt.subplots(figsize=(9, 6))
    T_MESH, Q_MESH = np.meshgrid(t_grid, q_grid, indexing="ij")
    pcm = ax.pcolormesh(T_MESH, Q_MESH, water_ml, shading="auto", cmap="viridis_r")
    cbar = fig.colorbar(pcm, ax=ax)
    cbar.set_label("Total Water Used (Million Liters)")

    if not np.isnan(sweep_res["best_t_wb"]):
        ax.plot(
            sweep_res["best_t_wb"],
            sweep_res["best_q_lpm"],
            marker="*",
            color="red",
            markersize=16,
            markeredgecolor="white",
            label=(
                f"Optimum: Twb={sweep_res['best_t_wb']:.2f}°C, "
                f"Q={sweep_res['best_q_lpm']:.0f} L/min "
                f"({sweep_res['min_water_liters']/1e6:.2f}M L)"
            ),
        )
        ax.legend(loc="upper right")

    ax.set_xlabel("Wet-Bulb Turn-On Threshold (°C)")
    ax.set_ylabel("Nozzle Flow Rate per Gun (L/min)")
    ax.set_title(f"Wet-Bulb Sweep ({n_guns} Guns | Target: {target_snow_m3:,.0f} m³ | {melt_tag})")
    plt.tight_layout()
    plt.savefig(heatmap_path, dpi=200)
    plt.close()

    # 2. Trade-off Scatter Plot
    fig, ax = plt.subplots(figsize=(9, 6))
    valid = ~np.isnan(water_ml)
    ax.scatter(
        days_mat[valid],
        water_ml[valid],
        s=12,
        alpha=0.35,
        color="#1f77b4",
        label="Strategy 2: Wet-Bulb Runs",
    )

    p_days, p_waters = find_pareto_front(sweep_res["water_used_matrix"], days_mat)
    if len(p_days) > 0:
        ax.plot(p_days, p_waters / 1e6, color="#2ca02c", lw=2, label="Pareto Frontier")

    if not np.isnan(sweep_res["best_days"]):
        ax.plot(
            sweep_res["best_days"],
            sweep_res["min_water_liters"] / 1e6,
            marker="*",
            color="red",
            markersize=15,
            label="Strategy 2 Min-Water Optimum",
        )

    if baseline_res is not None and baseline_res["success"]:
        ax.plot(
            baseline_res["days_to_target"],
            baseline_res["water_used_liters"] / 1e6,
            marker="s",
            color="#ff7f0e",
            markersize=11,
            label="Strategy 1: Thermometer Baseline",
        )

    ax.set_xlabel("Time to Reach Target Snow Volume (Days)")
    ax.set_ylabel("Total Pond Water Used (Million Liters)")
    ax.set_title(f"Water vs. Speed Trade-Off ({n_guns} Guns | {target_snow_m3:,.0f} m³ | {melt_tag})")
    ax.legend()
    ax.grid(True, alpha=0.3)
    plt.tight_layout()
    plt.savefig(tradeoff_path, dpi=200)
    plt.close()


if __name__ == "__main__":
    # User-configurable inputs
    RESORT_NAME = "A_Basin"
    N_GUNS = 20
    TARGET_SNOW_M3 = 20250.0
    ENABLE_MELT = True

    cfg = RESORT_PRESETS[RESORT_NAME]
    df_weather = fetch_resort_weather(
        lat=cfg["lat"],
        lon=cfg["lon"],
        csv_path=f"data/{RESORT_NAME.lower()}_oct15_nov15.csv",
    )

    _, baseline_res = shoot_for_target_volume(
        weather_df=df_weather,
        n_guns=N_GUNS,
        target_snow_m3=TARGET_SNOW_M3,
        trail_area_m2=cfg["trail_area_m2"],
        max_pond_liters=cfg["max_pond_liters"],
        enable_melt=ENABLE_MELT,
    )

    sweep_res = run_2d_sweep(
        weather_df=df_weather,
        n_guns=N_GUNS,
        target_snow_m3=TARGET_SNOW_M3,
        trail_area_m2=cfg["trail_area_m2"],
        max_pond_liters=cfg["max_pond_liters"],
        enable_melt=ENABLE_MELT,
    )

    print(f"=== Strategy 2: Wet-Bulb 2D Sweep ({RESORT_NAME}) ===")
    print(f"Guns: {N_GUNS} | Target Snow: {TARGET_SNOW_M3:,.0f} m^3 | Melt Enabled: {ENABLE_MELT}")
    print(f"Optimal Wet-Bulb Threshold: {sweep_res['best_t_wb']:.2f} °C")
    print(f"Optimal Nozzle Flow Rate:   {sweep_res['best_q_lpm']:.1f} L/min per gun")
    print(f"Minimum Water Used:         {sweep_res['min_water_liters']/1e6:.2f} Million L")
    print(f"Days to Reach Target:       {sweep_res['best_days']:.2f} days")

    plot_heatmap_and_tradeoff(
        sweep_res,
        baseline_res=baseline_res,
        n_guns=N_GUNS,
        target_snow_m3=TARGET_SNOW_M3,
        enable_melt=ENABLE_MELT,
    )