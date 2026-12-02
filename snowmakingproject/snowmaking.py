"""
snowmaking.py
Physics engine and hourly Open-Meteo data fetcher for multi-resort snowmaking simulations.

Features:
- Fetches hourly temperature (C), relative humidity (%), and solar radiation (W/m^2).
- Configurable number of snow guns (n_guns) and target snow volume (target_snow_m3).
- Toggleable daytime snowmelt variable (enable_melt=True/False).
- Square-cube convective/evaporative droplet freezing physics over an 8-second flight.
"""

import os
import json
import urllib.request
import numpy as np
import pandas as pd

# =============================================================================
# PHYSICAL & THERMODYNAMIC CONSTANTS
# =============================================================================
RHO_WATER = 1000.0        # Density of liquid water (kg/m^3)
RHO_SNOW = 400.0          # Density of machine-made snow (kg/m^3) -> 2.5x volume expansion
C_WATER = 4184.0          # Specific heat of water (J/(kg*K))
L_FUSION = 334000.0       # Latent heat of fusion for water (J/kg)
T_PIPE_C = 4.0            # Supply pond water temperature (deg C)

# Snow gun droplet flight & heat transfer parameters
T_HANG_SEC = 8.0          # Average droplet hang-time from a tower gun (seconds)
H_DROPLET = 600.0         # Effective coupled convective + evaporative heat transfer coeff (W/(m^2*K))
MAX_CAPTURE_EFF = 0.90    # Max fraction of frozen snow captured on trail (10% wind/sublimation loss)
MIN_FREEZE_SLUSH = 0.35   # Below 35% frozen fraction, spray runs off as slush

# Daytime snowmelt coefficients (calibrated for dense machine-made snow)
K_MELT_TEMP = 0.00035     # m of snow depth lost per hour per deg C above 0 C
K_MELT_SOLAR = 0.0000015  # m of snow depth lost per hour per W/m^2 of shortwave solar radiation

# Default Resort Presets
RESORT_PRESETS = {
    "Eldora": {
        "lat": 39.937,
        "lon": -105.583,
        "n_guns": 20,
        "target_snow_m3": 18000.0,  # 40,000 m^2 trail * 0.45 m depth
        "trail_area_m2": 40000.0,
        "max_pond_liters": 15e6,
    },
    "Breckenridge": {
        "lat": 39.480,
        "lon": -106.067,
        "n_guns": 35,
        "target_snow_m3": 30000.0,
        "trail_area_m2": 60000.0,
        "max_pond_liters": 25e6,
    },
    "A_Basin": {
        "lat": 39.62539,
        "lon": -105.86078,
        "n_guns": 25,
        "target_snow_m3": 20250.0,
        "trail_area_m2": 45000.0,
        "max_pond_liters": 10e6,
    },
}


# =============================================================================
# 1. FETCH & PROCESS: HOURLY WEATHER API
# =============================================================================
def fetch_resort_weather(
    lat,
    lon,
    start_date="2025-10-15",
    end_date="2025-11-15",
    csv_path="data/resort_weather.csv",
    timezone="America%2FDenver",
    force_refresh=False
):
    """
    Fetches HOURLY temperature (C), relative humidity (%), and solar radiation (W/m^2)
    from the keyless Open-Meteo Archive API for any resort coordinates and caches to CSV.
    """
    # Return cached CSV immediately if it exists and a refresh wasn't requested
    if os.path.exists(csv_path) and not force_refresh:
        return pd.read_csv(csv_path)

    # Ensure the output folder (e.g., "data/") exists before writing the CSV
    parent_dir = os.path.dirname(csv_path)
    if parent_dir:
        os.makedirs(parent_dir, exist_ok=True)

    # Build Open-Meteo Archive API request for hourly air temp, RH, and solar radiation
    url = (
        f"https://archive-api.open-meteo.com/v1/archive?"
        f"latitude={lat}&longitude={lon}"
        f"&start_date={start_date}&end_date={end_date}"
        f"&hourly=temperature_2m,relative_humidity_2m,shortwave_radiation"
        f"&timezone={timezone}"
    )

    # Download JSON payload from the API and parse into Python dicts
    with urllib.request.urlopen(url) as response:
        data = json.loads(response.read().decode())

    # Extract hourly arrays into a structured DataFrame
    df = pd.DataFrame({
        "time": data["hourly"]["time"],
        "t_air_c": data["hourly"]["temperature_2m"],
        "rh_pct": data["hourly"]["relative_humidity_2m"],
        "solar_wm2": data["hourly"]["shortwave_radiation"],
    })

    # Clean any missing hourly timestamps via interpolation (solar defaults to 0.0)
    df["t_air_c"] = df["t_air_c"].interpolate().bfill().ffill()
    df["rh_pct"] = df["rh_pct"].interpolate().bfill().ffill()
    df["solar_wm2"] = df["solar_wm2"].interpolate().fillna(0.0)

    # Pre-compute hourly wet-bulb temperature and cache the processed table to disk
    df["t_wb_c"] = wet_bulb_temp(df["t_air_c"].to_numpy(), df["rh_pct"].to_numpy())

    df.to_csv(csv_path, index=False)
    return df


def wet_bulb_temp(t_air_c, rh_pct):
    """
    Computes wet-bulb temperature (deg C) from dry-bulb air temperature (deg C)
    and relative humidity (%) using Stull's (2011) empirical formula.
    """
    # Clamp RH to [1, 100]% so Stull's sqrt/arctan terms remain well-defined
    rh = np.clip(rh_pct, 1.0, 100.0)
    t = t_air_c

    # Stull (2011) empirical wet-bulb approximation
    t_wb = (
        t * np.arctan(0.151977 * np.sqrt(rh + 8.313659))
        + np.arctan(t + rh)
        - np.arctan(rh - 1.676331)
        + 0.00391838 * (rh ** 1.5) * np.arctan(0.023101 * rh)
        - 4.686035
    )
    # Thermodynamic bound: wet-bulb cannot exceed dry-bulb temperature; at 100% RH T_wb == T_air
    t_wb = np.minimum(t_wb, t)
    t_wb = np.where(rh >= 99.99, t, t_wb)
    # Return a plain Python float for scalar inputs, or a numpy array for vector inputs
    if np.ndim(t_air_c) == 0 and np.ndim(rh_pct) == 0:
        return float(t_wb)
    return t_wb


# =============================================================================
# 2. DROPLET THERMODYNAMICS & FREEZING PHYSICS
# =============================================================================
def droplet_radius_m(q_gun_lpm):
    """
    Calculates mean water droplet radius (meters) from single-gun flow rate (L/min).
    Higher water flow lowers the air-to-water atomization ratio, producing larger droplets.
    Calibrated to realistic snow gun nozzle atomization spectra (SMD 150-350 microns).
    """
    # Clamp flow rate to realistic nozzle operating range (20-400 L/min)
    q_clamped = np.clip(q_gun_lpm, 20.0, 400.0)
    # Linear empirical fit for mean droplet radius in millimeters, then convert to meters
    r_mm = 0.10 + 0.0007 * q_clamped
    return r_mm * 1e-3


def freeze_fraction(t_wb_c, q_gun_lpm):
    """
    Computes the fraction (0.0 to 0.90) of sprayed water that freezes into usable
    snow crystals before hitting the ground during T_HANG_SEC using the square-cube law:
        E_lost / E_req = (3 * h * (-T_wb) * t_hang) / (rho_w * r * (c_w * T_pipe + L_f))
    """
    # Too warm for nucleation (T_wb >= -1.0 C) or guns are off -> zero snow produced
    if t_wb_c >= -1.0 or q_gun_lpm <= 0.0:
        return 0.0

    # Larger flow -> larger radius r -> lower surface-area-to-volume ratio -> slower freezing
    r = droplet_radius_m(q_gun_lpm)
    # Driving temperature gradient between freezing droplet (0 C) and wet-bulb air
    delta_t_cooling = -t_wb_c
    # Energy needed per kg of water: cool from T_PIPE_C to 0 C, then freeze (latent heat)
    specific_energy_req = C_WATER * T_PIPE_C + L_FUSION

    # Ratio of convective/evaporative heat removed during flight to total energy required
    ratio_frozen = (3.0 * H_DROPLET * delta_t_cooling * T_HANG_SEC) / (
        RHO_WATER * r * specific_energy_req
    )

    # Below 35% frozen, droplets hit the ground as wet slush and run off completely
    if ratio_frozen < MIN_FREEZE_SLUSH:
        return 0.0

    # Cap usable capture at MAX_CAPTURE_EFF (90%) to account for 10% wind/sublimation loss
    return float(MAX_CAPTURE_EFF * min(1.0, ratio_frozen))


# =============================================================================
# 3. HOURLY SNOWMAKING & MELT STEPPER
# =============================================================================
def daytime_melt_m3(t_air_c, solar_wm2, trail_area_m2=40000.0, enable_melt=True):
    """
    Calculates cubic meters (m^3) of snowpack lost in 1 hour due to warm daytime
    air temperatures and solar radiation. Returns 0.0 if enable_melt is False.
    """
    # Allow callers to disable daytime melt for sensitivity/idealized runs
    if not enable_melt:
        return 0.0

    # Sensible air melt occurs only when air temperature is above 0 C
    temp_melt_m = K_MELT_TEMP * max(0.0, t_air_c)
    # Solar melt is only active above -2.0 C (cold air suppresses surface melt in sun)
    solar_melt_m = K_MELT_SOLAR * max(0.0, solar_wm2) if t_air_c > -2.0 else 0.0

    # Convert snow depth lost (m) across the trail surface into lost volume (m^3)
    depth_lost_m = temp_melt_m + solar_melt_m
    return depth_lost_m * trail_area_m2


def step_one_hour(
    t_wb_c,
    t_air_c,
    solar_wm2,
    q_gun_lpm,
    n_guns,
    trail_area_m2=40000.0,
    enable_melt=True
):
    """
    Advances the snowpack and water usage by 1 hour.
    """
    if q_gun_lpm > 0.0 and n_guns > 0:
        # Total water pumped in 1 hour: n_guns * (L/min) * (60 min/hr), then L -> m^3
        water_pumped_liters = float(n_guns) * q_gun_lpm * 60.0
        water_pumped_m3 = water_pumped_liters / 1000.0

        # Compute fraction of sprayed water that freezes, then expand water -> snow (2.5x)
        eta = freeze_fraction(t_wb_c, q_gun_lpm)
        frozen_water_m3 = water_pumped_m3 * eta
        snow_made_m3 = frozen_water_m3 * (RHO_WATER / RHO_SNOW)
    else:
        # Guns are off for this hour -> no water pumped and no snow made
        water_pumped_liters = 0.0
        snow_made_m3 = 0.0

    # Subtract any daytime melt occurring during this hour from gross snow made
    snow_melted_m3 = daytime_melt_m3(
        t_air_c, solar_wm2, trail_area_m2=trail_area_m2, enable_melt=enable_melt
    )
    d_snow_m3 = snow_made_m3 - snow_melted_m3

    return d_snow_m3, water_pumped_liters, snow_made_m3, snow_melted_m3


# =============================================================================
# 4. FULL SEASON SIMULATOR
# =============================================================================
def simulate_season(
    weather_df,
    n_guns=20,
    target_snow_m3=18000.0,
    t_threshold=-3.0,
    q_gun_lpm=150.0,
    control_mode="wet_bulb",
    trail_area_m2=40000.0,
    max_pond_liters=15e6,
    enable_melt=True,
    return_history=False
):
    """
    Simulates snowmaking hour-by-hour over an hourly weather DataFrame until
    `target_snow_m3` is reached or the weather window ends.

    Parameters:
        weather_df (pd.DataFrame): Hourly weather with ['t_air_c', 't_wb_c', 'solar_wm2']
        n_guns (int): Number of snow guns operating
        target_snow_m3 (float): Required snow volume in cubic meters (m^3)
        t_threshold (float): Turn-on temperature threshold (deg C)
        q_gun_lpm (float): Water flow rate per gun when active (Liters/min)
        control_mode (str): "wet_bulb" or "dry_bulb"
        trail_area_m2 (float): Trail surface area (m^2)
        max_pond_liters (float): Maximum holding pond capacity (Liters)
        enable_melt (bool): Toggle daytime snowmelt on (True) or off (False)
        return_history (bool): If True, includes hourly numpy arrays in returned dict
    """
    # Extract weather columns as numpy arrays for fast hour-by-hour iteration
    t_air_arr = weather_df["t_air_c"].to_numpy()
    t_wb_arr = weather_df["t_wb_c"].to_numpy()
    solar_arr = weather_df["solar_wm2"].to_numpy()
    n_hours = len(t_air_arr)

    # Initialize cumulative season state and outcome flags
    snow_vol_m3 = 0.0
    water_used_liters = 0.0
    total_gross_snow_m3 = 0.0
    total_melted_snow_m3 = 0.0
    days_to_target = np.nan
    success = False

    if return_history:
        snow_m3_hist = np.zeros(n_hours)
        water_l_hist = np.zeros(n_hours)

    for hour in range(n_hours):
        t_air = t_air_arr[hour]
        t_wb = t_wb_arr[hour]
        solar = solar_arr[hour]

        # Select wet-bulb or dry-bulb trigger and turn guns on only if <= threshold
        trigger_temp = t_wb if control_mode == "wet_bulb" else t_air
        active_flow_lpm = q_gun_lpm if trigger_temp <= t_threshold else 0.0

        # Advance physics by 1 hour
        d_snow_m3, d_water_l, gross_made_m3, melted_m3 = step_one_hour(
            t_wb_c=t_wb,
            t_air_c=t_air,
            solar_wm2=solar,
            q_gun_lpm=active_flow_lpm,
            n_guns=n_guns,
            trail_area_m2=trail_area_m2,
            enable_melt=enable_melt,
        )

        # Check holding pond water limit; stop simulation if pond would run dry
        if water_used_liters + d_water_l > max_pond_liters:
            if return_history:
                snow_m3_hist[hour:] = snow_vol_m3
                water_l_hist[hour:] = water_used_liters
            break

        # Update cumulative water, gross snow, and clamped melt/snowpack volume (>= 0)
        water_used_liters += d_water_l
        total_gross_snow_m3 += gross_made_m3
        actual_melt_m3 = min(snow_vol_m3 + gross_made_m3, melted_m3)
        total_melted_snow_m3 += actual_melt_m3
        snow_vol_m3 = max(0.0, snow_vol_m3 + d_snow_m3)

        if return_history:
            snow_m3_hist[hour] = snow_vol_m3
            water_l_hist[hour] = water_used_liters

        # Stop early once target snow volume is reached and record elapsed days
        if snow_vol_m3 >= target_snow_m3:
            days_to_target = (hour + 1) / 24.0
            success = True
            if return_history:
                snow_m3_hist[hour:] = snow_vol_m3
                water_l_hist[hour:] = water_used_liters
            break

    # Partition total pumped water into water that froze vs. unfrozen slush/wind runoff
    frozen_water_equiv_liters = (total_gross_snow_m3 * (RHO_SNOW / RHO_WATER)) * 1000.0
    wasted_runoff_liters = max(0.0, water_used_liters - frozen_water_equiv_liters)

    result = {
        "success": success,
        "final_snow_m3": snow_vol_m3,
        "final_depth_cm": (snow_vol_m3 / trail_area_m2) * 100.0,
        "water_used_liters": water_used_liters,
        "water_used_m3": water_used_liters / 1000.0,
        "days_to_target": days_to_target,
        "wasted_runoff_liters": wasted_runoff_liters,
        "melted_snow_m3": total_melted_snow_m3,
    }

    if return_history:
        result["snow_m3_history"] = snow_m3_hist
        result["water_l_history"] = water_l_hist

    return result


if __name__ == "__main__":
    # Quick standalone sanity-check run using a single fixed wet-bulb/flow setting
    # User-configurable parameters
    RESORT_NAME = "A_Basin"
    N_GUNS = 20
    TARGET_SNOW_M3 = 20250.0
    ENABLE_MELT = True

    # Load resort geometry/pond limits and fetch (or load cached) hourly weather
    cfg = RESORT_PRESETS[RESORT_NAME]
    df_weather = fetch_resort_weather(
        lat=cfg["lat"],
        lon=cfg["lon"],
        csv_path=f"data/{RESORT_NAME.lower()}_oct15_nov15.csv"
    )

    # Run a single test simulation at -3.5 C wet-bulb and 140 L/min per gun
    sim = simulate_season(
        weather_df=df_weather,
        n_guns=N_GUNS,
        target_snow_m3=TARGET_SNOW_M3,
        t_threshold=-3.5,
        q_gun_lpm=140.0,
        control_mode="wet_bulb",
        trail_area_m2=cfg["trail_area_m2"],
        max_pond_liters=cfg["max_pond_liters"],
        enable_melt=ENABLE_MELT,
    )

    print(f"--- {RESORT_NAME} Hourly Snowmaking Test ---")
    print(f"Guns: {N_GUNS} | Target: {TARGET_SNOW_M3:,.0f} m^3 | Melt Enabled: {ENABLE_MELT}")
    print(f"Success: {sim['success']} | Final Snow: {sim['final_snow_m3']:,.0f} m^3")
    print(f"Days to Target: {sim['days_to_target']:.2f} | Water Used: {sim['water_used_liters']/1e6:.2f}M L")