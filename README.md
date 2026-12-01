This project is intended to simulate early season snow making at ski areas and potentially give them an idea of how to operate their snow machines.
To start, you need internet access to use open-mateo, and must pip install numpy pandas matplotlib pytest.

Within the snowmaking project folder, there are 5 .py files. Three of these, snowmaking.py, wetbulb_sweep.py, and multi_year_analysis.py are essential
for this program. The other two, (thermometer_rule.py and test_snowmaking.py are for testing and reference).

The snowmaking.py file contains the physics engine for this project. In order to choose a resort for us to run you must look at the available options under
resort presets starting at line 38.

The presets are formatted as such:
```
RESORT_PRESETS = {
    "Eldora": {
        "lat": 39.937,     #Latitude of ski area
        "lon": -105.583,   #Longitude of ski area
        "n_guns": 20,      #Number of snow guns
        "target_snow_m3": 18000.0,  # 40,000 m^2 trail * 0.45 m depth
        "trail_area_m2": 40000.0, #Area of trail
        "max_pond_liters": 15e6, #Volume of snowmaking pond in litres
```

There are several presets already given. If you wish to simulate a resort not listed already, simply copy this formatting and add it within RESORT_PRESETS.

Then, within each file (other than snowmaking_test.py), there is a section that looks like this:

```
if __name__ == "__main__":
    # User-configurable parameters
    RESORT_NAME = "A_Basin" #Put preset name here
    N_GUNS = 20
    TARGET_SNOW_M3 = 20250.0
    ENABLE_MELT = True
```

    For thermometer_rule.py, this is located on line 190
    For snowmaking.py this is located on line 339
    For wetbulb_sweep.py this is located at line 215
    For multi_year_analysis.py this is located on line 80

    Ensure all of these match with your chosen preset before running each file. Changing enable_melt to false will remove accounting for snow melt within the simulation.

    Now, you are ready to run files. Run snowmaking.py to ensure you have no errors from incorrectly inputting your resort.
    This will output snowmaking results for a specific wetbulb and flow rate. (Note, this data itself is not insightful, its simply the starting value for the sweep)
    Now you may run wetbulb_sweep.py.

    This will output a set of results as follows:
    ```
    === Strategy 2: Wet-Bulb 2D Sweep (A_Basin) ===
Guns: 20 | Target Snow: 20,250 m^3 | Melt Enabled: True
Optimal Wet-Bulb Threshold: -7.42 °C
Optimal Nozzle Flow Rate:   290.5 L/min per gun
Minimum Water Used:         9.06 Million L
Days to Reach Target:       3.12 days
```

These results are the optimal wet-bulb temperature and flow rate for that that given years early season snowmaking.
Note: (By default, this is set to 2025. It can be changed by altering the start and end date on lines 72 and 73 of snowmaking.py)

This file will also output some graphs to compare each value in the sweep. They should look similar to the following examples:

<img width="1800" height="1200" alt="image" src="https://github.com/user-attachments/assets/9453aedd-a40e-4cf0-9ad4-4791cff325fe" />
<img width="1800" height="1200" alt="image" src="https://github.com/user-attachments/assets/2bd2e5d8-1f58-42fe-b1c2-59c66f7790d1" />

The final main file is multi_year_analysis. This file essentially runs the sweep from wet_bulb_sweep, but for the past 10 years in order to compare the past data.
It will output a results summary of mean and median of the optimal snowmaking values over the past 10 years.


In theory, this is what ski areas could use to set their snow guns, as it gives the general most efficient values for making snow, whereas wetbulb_sweep.py
gives what in theory would have been most efficient for one specific year (which is interesting to look at, but not all that useful for making inferences)

The other two files are for reference. Simply run snowmaking_test.py after running your other files. It will run 6 checks over the physics engine to
ensure the results make sense. It will return a pass/fail for each test.

Finally, thermometer_rule.py is simply a fun tool to compare with wetbulb_sweep.py. It will run a 1d sweep for flow rate with a set wet bulb temperature.
The results will be outputted in a similar way to wetbulb_sweep. The idea here is simply to compare how much water is used for both.
This gives a fun reference for how much water you actually save by considering real world temperature data and simulating as we have done.
In most of my tests, the optimum in thermometer_rule.py uses around 1 million more liters than in wetbulb_sweep.py.
