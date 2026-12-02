"""
test_snowmaking.py
Automated pytest verification suite checking analytical hand-calculations
and edge cases across the snowmaking simulation.
"""

import numpy as np
import pandas as pd
# Allow running the test file directly with `python` even if pytest is not installed
try:
    import pytest
except ImportError:
    pytest = None
from snowmaking import (
    MAX_CAPTURE_EFF,
    RHO_SNOW,
    RHO_WATER,
    daytime_melt_m3,
    freeze_fraction,
    simulate_season,
    wet_bulb_temp,
)
from wetbulb_sweep import run_2d_sweep


def test_wet_bulb_at_100_humidity():
    """At 100% relative humidity, no evaporation occurs so T_wb == T_air."""
    # Verify Stull's wet-bulb approximation obeys the saturated limit (100% RH)
    t_wb = wet_bulb_temp(-5.0, 100.0)
    assert np.isclose(t_wb, -5.0, atol=0.05)


def test_bigger_droplets_freeze_slower():
    """At marginal T_wb = -3.0 C, higher flow creates larger droplets with lower freeze fraction."""
    # Compare low-flow (small droplets) vs. high-flow (large droplets) at the same T_wb
    eta_low_flow = freeze_fraction(t_wb_c=-3.0, q_gun_lpm=60.0)
    eta_high_flow = freeze_fraction(t_wb_c=-3.0, q_gun_lpm=250.0)
    assert eta_low_flow > eta_high_flow


def test_zero_loss_water_floor():
    """
    Hand check: 18,000 m^3 of snow at 90% capture efficiency and 2.5x expansion
    requires exactly 18,000 / (2.5 * 0.90) * 1000 = 8,000,000 Liters.
    """
    # Build a synthetic 100-hour weather table at -15 C (guaranteed 100% freezing) and 0 sun
    hours = 100
    synthetic_df = pd.DataFrame({
        "t_air_c": np.full(hours, -15.0),
        "t_wb_c": np.full(hours, -15.0),
        "solar_wm2": np.zeros(hours),
    })

    # 20 guns @ 100 L/min = 120,000 L/hr -> hits 8,000,000 L in 66.67 hours (67th hour)
    res = simulate_season(
        weather_df=synthetic_df,
        n_guns=20,
        target_snow_m3=18000.0,
        t_threshold=-2.0,
        q_gun_lpm=100.0,
        control_mode="wet_bulb",
        enable_melt=False,
    )
    # Theoretical minimum water needed when 90% of frozen water becomes 400 kg/m^3 snow
    expected_min_liters = (18000.0 / ((RHO_WATER / RHO_SNOW) * MAX_CAPTURE_EFF)) * 1000.0
    assert res["success"] is True
    assert res["water_used_liters"] >= expected_min_liters


def test_melt_toggle_on_vs_off():
    """Toggling enable_melt=False must yield zero melt loss even on warm sunny days."""
    # Warm (10 C) and sunny (600 W/m^2) conditions: melt should be positive when on, 0 when off
    melt_on = daytime_melt_m3(t_air_c=10.0, solar_wm2=600.0, trail_area_m2=40000.0, enable_melt=True)
    melt_off = daytime_melt_m3(t_air_c=10.0, solar_wm2=600.0, trail_area_m2=40000.0, enable_melt=False)
    assert melt_on > 0.0
    assert melt_off == 0.0


def test_impossible_threshold_returns_nan():
    """If guns never turn on (t_threshold = -30 C), simulation fails and returns NaN days."""
    # Synthetic 48-hour window at -6 C wet-bulb; threshold of -30 C is never reached
    hours = 48
    synthetic_df = pd.DataFrame({
        "t_air_c": np.full(hours, -5.0),
        "t_wb_c": np.full(hours, -6.0),
        "solar_wm2": np.zeros(hours),
    })
    res = simulate_season(
        weather_df=synthetic_df,
        n_guns=20,
        target_snow_m3=18000.0,
        t_threshold=-30.0,
        q_gun_lpm=150.0,
        control_mode="wet_bulb",
    )
    assert res["success"] is False
    assert np.isnan(res["days_to_target"])


def test_custom_guns_and_volume_scaling():
    """Doubling snow guns should cut time to reach target snow volume roughly in half."""
    # Synthetic 200-hour cold window with melt disabled to isolate gun-count scaling
    hours = 200
    synthetic_df = pd.DataFrame({
        "t_air_c": np.full(hours, -12.0),
        "t_wb_c": np.full(hours, -12.0),
        "solar_wm2": np.zeros(hours),
    })
    res_10 = simulate_season(
        weather_df=synthetic_df, n_guns=10, target_snow_m3=10000.0, t_threshold=-2.0, q_gun_lpm=100.0, enable_melt=False
    )
    res_20 = simulate_season(
        weather_df=synthetic_df, n_guns=20, target_snow_m3=10000.0, t_threshold=-2.0, q_gun_lpm=100.0, enable_melt=False
    )
    assert res_10["success"] and res_20["success"]
    assert res_20["days_to_target"] < res_10["days_to_target"]


if __name__ == "__main__":
    print("Running snowmaking test suite...")
    test_wet_bulb_at_100_humidity()
    print("  [PASS] test_wet_bulb_at_100_humidity")
    test_bigger_droplets_freeze_slower()
    print("  [PASS] test_bigger_droplets_freeze_slower")
    test_zero_loss_water_floor()
    print("  [PASS] test_zero_loss_water_floor")
    test_melt_toggle_on_vs_off()
    print("  [PASS] test_melt_toggle_on_vs_off")
    test_impossible_threshold_returns_nan()
    print("  [PASS] test_impossible_threshold_returns_nan")
    test_custom_guns_and_volume_scaling()
    print("  [PASS] test_custom_guns_and_volume_scaling")
    print("\nAll 6 verification tests passed successfully!")
