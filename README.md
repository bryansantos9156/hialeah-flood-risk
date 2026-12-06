# Hialeah's Shrinking Sponge: groundwater, sea-level rise, and flood risk in Hialeah, FL

**Bryan Santos**, B.S. Environmental Engineering, Florida International University (FIU), December 2026

**[Open the interactive map](https://bryansantos9156.github.io/hialeah-flood-risk/website/)** · **[Read the full report (PDF)](Hialeah_Flood_Risk_Report.pdf)**

How much dry ground ("sponge") sits between Hialeah's streets and the wet-season water table, and how fast does it shrink as the sea rises?

![Depth to the October water table today and with 1 and 2 ft of sea-level rise](figures/fig1_depth_to_water_3_scenarios.png)

## Key findings
- **Sea level is rising faster.** NOAA's Virginia Key tide gauge (Miami) shows 6.4 mm/yr of rise from 1994 to 2026, and 9.0 mm/yr since 2010 versus 3.7 mm/yr before. Water peaks every September to November, about 10 inches above the February low.
- **Hialeah sits on a "plateau."** 57% of its land has 4 to 6 ft of dry ground above the October water table today (median 5.6 ft).
- **Because of that plateau, each foot of rise moves much of the city at once.** Land with less than 4 ft of dry ground goes from 7% today to 28% with 1 ft and 64% with 2 ft of rise. The severe class (less than 1 ft) grows about 3.5x, from 0.6% to 2.2% of land.
- **The map matches independent evidence.** 98% of land with less than 1 ft of dry ground lies in FEMA's high-risk flood zone (48% citywide), and Miami-Dade 311 flooding reports come disproportionately from lower-lying areas (Mann-Whitney p = 0.001).
- **Ground-truthing with aerial photos:** of the 10 largest low spots today, 5 are stormwater basins (low by design), 3 are wooded land, and 2 are built up (a warehouse and the W Okeechobee Rd underpass).

![Share of land in each depth class](figures/fig2_land_by_depth_class.png)

## Method
| Step | What | Tools |
|---|---|---|
| 1 | Sea-level trend and seasonality from NOAA station 8723214 (Virginia Key) | Python (pandas, NumPy, Matplotlib), Google Colab |
| 2 | Study area (City of Hialeah, 22.8 sq mi) and research question | |
| 3 | Data: USGS 3DEP 1 m lidar DEM; USGS mean October groundwater contours 2000-09; city boundary | ArcGIS Pro, arcpy |
| 4 | Depth to water = ground elevation - groundwater level (ft, NAVD 88) on 5 m cells; lakes and canals masked; +1 and +2 ft scenarios | ArcGIS Pro Spatial Analyst |
| 5 | Report figures and an interactive web map with a sea-level slider | Matplotlib, HTML/JavaScript |
| 6 | Validation against FEMA flood zones, 311 flooding reports and 2026 aerial photos | arcpy, SciPy |

## Limitations
- Raising the water table 1:1 with sea level is an upper bound; Hialeah is inland and its canals are regulated by flood-control structures.
- The groundwater surface is a 2000-09 average; sea level has risen about 0.4 ft since then, so present conditions likely fall between "baseline" and "+1 ft".
- Average October levels, not storm peaks. Contours are 1 ft apart and interpolated.
- County 311 data is a small sample for Hialeah, which handles most drainage complaints itself.

## Repository layout
```
notebooks/   Step 1 Colab notebook (Virginia Key sea-level trend)
scripts/     Steps 3-6, run inside ArcGIS Pro (Python window or notebook), in order
figures/     report figures
results/     tables and summaries (depth classes, validation, step notes)
website/     interactive map (live at https://bryansantos9156.github.io/hialeah-flood-risk/website/)
Hialeah_Flood_Risk_Report.pdf   full written report
DATA_SOURCES.txt  every dataset, link, datum and citation
```
Large GIS files are not stored here; `scripts/step3_get_data.py` downloads them again (about 1.7 GB).

## Data sources
USGS 3D Elevation Program 1 m DEM (project FL_MiamiDade_D23); Prinos, S.T., and Dixon, J.F., 2016, USGS Scientific Investigations Report 2016-5005 and data release, https://doi.org/10.5066/F7M61H9W; NOAA CO-OPS station 8723214 (Virginia Key); City of Hialeah GIS (boundary, lakes, canals, roads, FEMA flood zones, aerial photos); Miami-Dade County 311 Service Requests (open data). Full details in `DATA_SOURCES.txt`.
