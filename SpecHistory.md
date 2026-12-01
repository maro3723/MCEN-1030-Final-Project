# Specification & Prompt History: Snowmaking Optimization Project

## November 4–5, 2026 — Initial Brainstorming, Architecture, and Topic Selection
- **Initial Direction:** Explored MCEN 1030 project ideas capable of supporting a clean 3-person split across the core course themes (Fetch, Process, Simulate, Analyze) with built-in analytical verification checks.
- **Architectural Alignment:** Adopted the structure of the class Moon-transfer example: one shared physics engine, one baseline "textbook" strategy solved via a 1D search, one "clever" strategy solved via a 2-knob brute-force grid search, and an automated hand-check suite.
- **Scope Narrowing:** Shifted away from complex orbital or multi-body mechanics toward simpler 1D/2D physics that still supported modular multi-file design, and added a requirement to pull live data from a free, keyless API to satisfy the Fetch standard.
- **Topic Selected (Spec v1):** Chose early-season snowmaking optimization at Eldora Mountain Resort using the Open-Meteo Archive API. The initial goal was to build a 45 cm snow base over three weeks in November while minimizing water drawn from a 15-million-liter holding pond, comparing a naive dry-bulb thermometer rule (turning guns on below -2°C) against a wet-bulb temperature strategy.
- **Sweep Refinement:** Clarified the purpose of the 2D sweep—filtering out combinations that fail to open the trail, finding the minimum-water optimum, and mapping the trade-off between water used and days to open. Simplified the second swept knob from a linear flow ramp rate to a fixed single-gun flow rate paired with the wet-bulb turn-on threshold.

---

## ~November 5–10, 2026 — Physics Model Upgrade & 3-Person File Map
- **Identifying a Modeling Gap:** Hand-calculated the theoretical conservation-of-mass water floor (7.2 million liters at 100% efficiency, or 8.0 million liters at a 90% capture cap). Recognized that a simple efficiency lookup table would not create a strong enough physical trade-off to satisfy course expectations.
- **Physics Revision (Spec v2):** Upgraded the shared physics engine to model three coupled loss mechanisms:
  - Pneumatic atomization, where cranking up nozzle flow rate increases average water droplet radius.
  - Single-droplet heat transfer over an 8-second hang time (larger droplets freeze more slowly in marginal wet-bulb temperatures), combined with a 35% slush-runoff cutoff where overly wet spray yields zero usable snow.
  - Daytime snowpack melt driven by above-freezing air temperatures and shortwave solar radiation.
- **Modular Execution Plan:** Divided the project into four files for a 3-person team: a shared data-fetch and physics engine (Person 1), a dry-bulb baseline and water-loss audit script (Person 2), a 10,000-run 2D wet-bulb sweep and plotting script (Person 3), and a shared six-test verification file (two hand-checks per teammate).

---

## November 10, 2026 — Generalizing for Multiple Resorts and Target Volumes
- **Prompt Update:** Requested expanding the physics engine beyond a hardcoded Eldora trail so the model could be applied to any ski resort or geographic location.
- **Spec Revision (Spec v3):** Replaced the fixed 45 cm depth target with user-configurable inputs for resort coordinates, number of snow guns, and required snow volume in cubic meters. Updated the season simulator to track snow accumulation directly in cubic meters while still calculating equivalent depth in centimeters for reference.

---

## November 12, 2026 — Technical Summary & Verification Lock-In
- **Prompt Update:** Requested an updated technical specification summary and a standalone 3-person File Map ahead of Pin-Up #1.
- **Spec Revision (Spec v4):** Formalized configurable resort presets (Eldora, Breckenridge, Steamboat, and custom coordinates) and finalized the six analytical verification checks covering the 100% humidity wet-bulb bound, droplet-size freezing sensitivity, the zero-loss mass conservation floor, warm-day melt clamping, impossible-threshold failure handling, and head-to-head wet-bulb vs. dry-bulb performance.

---

## November 17, 2026 — Final Pre-Build Features & Execution Workflow
- **Prompt Update:** Before generating the full multi-file codebase, added a final set of usability and analysis requirements:
  - Confirmed selectable snow gun counts and target snow volume inputs across all scripts.
  - Added an on/off toggle for the daytime snowmelt variable to isolate melt effects from nozzle freezing losses.
  - Explicitly confirmed that all weather data pulled from the API must be hourly.
  - Added a fifth, optional standalone multi-year analysis script that does not interfere with the core files; it runs the full weather fetch and 2D sweep across a changeable number of years and outputs the mean, median, and mode of the optimal wet-bulb threshold and nozzle flow rate.
- **Execution & Dependency Clarifications:** Confirmed that the dry-bulb baseline script is independent and does not need to be executed before running the 2D sweep or multi-year analysis, updated the automated verification suite to cover the new melt toggle and gun-count scaling, and finalized the local VS Code folder structure and virtual environment setup.
