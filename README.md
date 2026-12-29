# Hialeah's Shrinking Sponge: groundwater, sea-level rise, and flood risk in Hialeah, FL

**Bryan Santos**, Environmental Engineering student, Florida International University (FIU), December 2026

**[Open the interactive map](https://bryansantos9156.github.io/hialeah-flood-risk/website/)** · **[Read the full report (PDF)](Hialeah_Flood_Risk_Report.pdf)**

How much dry ground ("sponge") sits between Hialeah's streets and the wet-season water table, and how fast does it shrink as the sea rises?

![Dry ground above the October water table at baseline and with the water table 1 and 2 ft higher](figures/fig1_depth_to_water_3_scenarios.png)

## Key findings
- **Hialeah sits on a "plateau."** 59% of its land has 4 to 6 ft of dry ground above the average October water table (median 4.9 ft).
- **Because of that plateau, each foot of rise moves much of the city at once.** Land with less than 4 ft of dry ground goes from 21% at baseline to as much as 80% with 2 ft of sea-level rise. That is the upper bound, where groundwater rises as much as the sea. If only half the rise reaches the groundwater, it is 52%.
- **Severely low ground stays a small share.** Land with less than 1 ft goes from 1.1% to at most 5.0% with 2 ft of rise.
- **Sea level is rising faster.** NOAA's Virginia Key tide gauge (Miami) shows 9.0 mm/yr since 2010, compared with 3.7 mm/yr for 1994-2009. Published research attributes part of this speed-up to natural ocean variability, so it is not a forecast.
- **The map agrees with FEMA's flood zones.** 93% of land with less than 1 ft of dry ground is in the high-risk zone, compared with 48% citywide.
- **Checked on aerial photos:** of ten large low spots, 5 are stormwater basins (low by design), 3 are wooded land, and 2 are built up (a warehouse and the W Okeechobee Rd underpass).

![Share of land in each depth class](figures/fig2_land_by_depth_class.png)

## How much depends on the groundwater response
Canal levels around Hialeah are controlled, so inland groundwater may rise less than the sea. This chart shows the result for a range of responses instead of one worst case.

![Share of land with less than 4 ft of dry ground, for four groundwater responses](figures/fig3_groundwater_response.png)

## Method
| Step | What | Tools |
|---|---|---|
| 1 | Sea-level trend and seasonality from NOAA station 8723214 (Virginia Key) | Python (pandas, NumPy, Matplotlib), Google Colab |
| 2 | Study area (City of Hialeah, 22.8 sq mi) and research question | |
| 3 | Data: USGS 3DEP 1 m lidar DEM; USGS October groundwater contours 2000-09; city boundary | ArcGIS Pro, arcpy |
| 4 | Depth to water = ground elevation - groundwater level (ft, NAVD 88) on 5 m cells; lakes and canals masked | ArcGIS Pro Spatial Analyst |
| 5 | First figures and interactive web map | Matplotlib, HTML/JavaScript |
| 6 | First validation: FEMA flood zones, 311 tickets, 2026 aerial photos | arcpy, SciPy |
| 7 | **Current results.** Newer groundwater baseline (Miami-Dade County, 2010-19), range of groundwater responses, corrected validation | Python (rasterio, GeoPandas, SciPy) |

## What changed in Step 7
- **Newer groundwater map.** The first version used a USGS average for 2000-09. The county's 2010-19 map puts the water table about 0.7 ft higher (median), which raises the baseline share of land under 4 ft from 7% to 21%.
- **FEMA figure corrected.** The first version reported 98% for land with less than 1 ft of dry ground. That number covered only the 0-1 ft class and left out land below 0 ft. The correct first-version figure was 91%; with the new baseline it is 93%.
- **311 test corrected.** The first version treated 220 county 311 tickets as flooding reports. 180 of them are requests to clean drains, and only 23 mention flooding. Those 23 sit where dry ground is thinner (median 4.1 ft, compared with 4.9 ft citywide), but it is a small sample. The other 197 show no difference from the city.

## Limitations
- The share of sea-level rise that reaches Hialeah's groundwater is not modeled here, only shown as a range. More rain or higher Everglades water levels could also raise it.
- Average October levels, not storm peaks. Contours are interpolated.
- The two groundwater maps disagree most in south Hialeah, by up to 5 ft. The older map shows a deep dip there, likely from wellfield pumping, and the newer one does not.
- The FEMA match comes mostly from ground elevation: elevation alone predicts the zones about as well as this map does. It supports the map but does not prove the groundwater layer.
- Three low patches that are new to the top ten have not been checked on aerial photos yet.

## Repository layout
```
notebooks/   Step 1 Colab notebook (Virginia Key sea-level trend)
scripts/     Steps 3-6 run inside ArcGIS Pro, in order; Step 7 runs in regular Python
figures/     report figures
results/     step7_* files are current; the others are the first version, kept for comparison
data_small/  county groundwater contours around Hialeah (GeoJSON), Virginia Key monthly sea level (CSV)
website/     interactive map (live at https://bryansantos9156.github.io/hialeah-flood-risk/website/)
Hialeah_Flood_Risk_Report.pdf   full written report
DATA_SOURCES.txt  every dataset, link, datum and citation
requirements.txt  Python packages for Steps 1 and 7
```
Large GIS files are not stored here; `scripts/step3_get_data.py` downloads them again (about 1.7 GB). The ArcGIS scripts use a project folder set by `BASE` at the top of each file, so change it to yours first.

## Data sources
USGS 3D Elevation Program 1 m DEM (project FL_MiamiDade_D23); Miami-Dade County, Groundwater Level Average October, 2010-2019 (https://opendata.miamidade.gov/datasets/f919d99256624a73bfe2833feaa723e4); Prinos, S.T., and Dixon, J.F., 2016, USGS Scientific Investigations Report 2016-5005 and data release, https://doi.org/10.5066/F7M61H9W; NOAA CO-OPS station 8723214 (Virginia Key); City of Hialeah GIS (boundary, lakes, canals, roads, FEMA flood zones, aerial photos); Miami-Dade County 311 Service Requests (open data). Full details in `DATA_SOURCES.txt`.
