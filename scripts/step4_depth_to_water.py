"""
Hialeah Flood-Risk Project -- Step 4: depth to the wet-season water table
Runs inside ArcGIS Pro (notebook or Python window).

  depth to water (ft) = ground elevation (ft NAVD88) - October groundwater level (ft NAVD88)

Scenarios: today, +1 ft and +2 ft of sea-level rise. Simplifying assumption: the water
table rises 1:1 with sea level (an upper-bound assumption -- see notes in the report).
Lakes and canals are masked out so open water is not counted as land.

First version (2000-09 groundwater). step7_update_groundwater.py has the current baseline.
"""
import os, json, time, csv, urllib.request, urllib.parse
import arcpy, numpy as np
from arcpy.sa import *

BASE = r"C:\Users\verse\HialeahFloodProject"
RAW, OUT, GDB = (os.path.join(BASE, "data_raw"), os.path.join(BASE, "data"),
                 os.path.join(BASE, "HialeahFloodProject.gdb"))
RES = os.path.join(BASE, "results"); os.makedirs(RES, exist_ok=True)
LOG = os.path.join(BASE, "step4_log.txt")
arcpy.env.overwriteOutput = True
arcpy.env.addOutputsToMap = False
# start from clean processing settings (they persist between runs in the same session)
arcpy.env.cellSize = "MAXOF"; arcpy.env.snapRaster = None; arcpy.env.extent = None; arcpy.env.mask = None
CELL = 5                     # analysis cell size in meters
SQM_PER_SQMI = 2589988.11

def log(msg):
    line = time.strftime("%H:%M:%S") + "  " + str(msg)
    print(line)
    with open(LOG, "a") as f:
        f.write(line + "\n")

def get_geojson(layer_url, out_path, bbox=(-80.40, 25.78, -80.22, 25.955), fields="*"):
    """Download every feature of an ArcGIS REST layer inside a lon/lat box, page by page."""
    feats, offset, page = [], 0, 1000
    while True:
        q = {"where": "1=1", "geometry": "%f,%f,%f,%f" % bbox, "geometryType": "esriGeometryEnvelope",
             "inSR": 4326, "spatialRel": "esriSpatialRelIntersects", "outFields": fields,
             "returnGeometry": "true", "outSR": 4326, "f": "geojson",
             "resultOffset": offset, "resultRecordCount": page}
        url = layer_url + "/query?" + urllib.parse.urlencode(q)
        with urllib.request.urlopen(url, timeout=120) as r:
            js = json.load(r)
        batch = js.get("features", [])
        feats += batch
        if len(batch) < page and not js.get("exceededTransferLimit") and not js.get("properties", {}).get("exceededTransferLimit"):
            break
        offset += page
    with open(out_path, "w") as f:
        json.dump({"type": "FeatureCollection", "features": feats}, f)
    return out_path, len(feats)

log("===== STEP 4 START =====")
arcpy.CheckOutExtension("Spatial")
bnd = os.path.join(GDB, "hialeah_boundary")
sr = arcpy.Describe(bnd).spatialReference

# ---------- 1. Water mask (lakes + canals) ----------
log("1) Water mask from City of Hialeah GIS (Lakes + Canals)")
hy = "https://hgis.hialeahfl.gov/arcgis/rest/services/Environmental/Hydrology_Layers/MapServer"
lk_json, n_lk = get_geojson(hy + "/1", os.path.join(RAW, "lakes.geojson"), fields="NAME,ACRES")
cn_json, n_cn = get_geojson(hy + "/0", os.path.join(RAW, "canals.geojson"), fields="NAME,TYPE,SFWMDNAME")
log("  downloaded %d lake polygons and %d canal lines" % (n_lk, n_cn))
arcpy.conversion.JSONToFeatures(lk_json, os.path.join(GDB, "lakes_wgs84"), "POLYGON")
arcpy.conversion.JSONToFeatures(cn_json, os.path.join(GDB, "canals_wgs84"), "POLYLINE")
lakes = os.path.join(GDB, "lakes"); canals = os.path.join(GDB, "canals")
arcpy.management.Project(os.path.join(GDB, "lakes_wgs84"), lakes, sr)
arcpy.management.Project(os.path.join(GDB, "canals_wgs84"), canals, sr)
# Canals are mapped as center lines, so give them a width. Primary canals (like the Miami
# Canal, C-6) are much wider than secondary ones. Lake outlines are buffered 10 m so the
# shoreline/bank strip (where lidar water level and mapped outline don't match) is not
# counted as low-lying land. (v1 of this analysis used a single 10 m canal buffer and no
# lake buffer -- results kept in results/v1_*.)
arcpy.management.MakeFeatureLayer(canals, "primary_cn", "TYPE LIKE '%PRIMARY%'")
arcpy.management.MakeFeatureLayer(canals, "other_cn", "TYPE NOT LIKE '%PRIMARY%' OR TYPE IS NULL")
cp1 = os.path.join(GDB, "canals_primary_buffer_25m"); cp2 = os.path.join(GDB, "canals_other_buffer_10m")
arcpy.analysis.Buffer("primary_cn", cp1, "25 Meters", dissolve_option="ALL")   # ~50 m wide
arcpy.analysis.Buffer("other_cn", cp2, "10 Meters", dissolve_option="ALL")     # ~20 m wide
lk_buf = os.path.join(GDB, "lakes_buffer_10m")
arcpy.analysis.Buffer(lakes, lk_buf, "10 Meters", dissolve_option="ALL")
water_all = os.path.join(GDB, "water_all")
arcpy.management.Merge([lk_buf, cp1, cp2], water_all)
water = os.path.join(GDB, "water_hialeah")
arcpy.analysis.PairwiseClip(water_all, bnd, water)
water_d = os.path.join(GDB, "water_hialeah_dissolved")
arcpy.analysis.PairwiseDissolve(water, water_d)
city_m2 = sum(r[0] for r in arcpy.da.SearchCursor(bnd, ["SHAPE@AREA"]))
water_m2 = sum(r[0] for r in arcpy.da.SearchCursor(water_d, ["SHAPE@AREA"]))
log("  city area %.2f sq mi; water (lakes+canals) %.2f sq mi (%.1f%%)"
    % (city_m2 / SQM_PER_SQMI, water_m2 / SQM_PER_SQMI, 100 * water_m2 / city_m2))

# ---------- 2. Put elevation and groundwater on the same 5 m grid ----------
log("2) Resampling to a common %d m grid" % CELL)
dem1 = os.path.join(OUT, "dem_ft_navd88_1m_hialeah.tif")
dem5 = Aggregate(dem1, CELL, "MEAN", "EXPAND", "DATA")       # 1 m -> 5 m (average of 25 cells)
dem5_path = os.path.join(OUT, "dem_ft_navd88_5m_hialeah.tif"); dem5.save(dem5_path)
arcpy.env.snapRaster = dem5_path
arcpy.env.cellSize = dem5_path
arcpy.env.extent = dem5_path
gw10 = os.path.join(OUT, "gw_oct_mean_ft_navd88_10m_buffer3km.tif")
gw5_path = os.path.join(OUT, "gw_oct_mean_ft_navd88_5m.tif")
arcpy.management.Resample(gw10, gw5_path, CELL, "BILINEAR")

# land mask: inside city, not water
water_r = os.path.join(OUT, "tmp", "water_5m.tif")
arcpy.conversion.PolygonToRaster(water_d, "OBJECTID", water_r, "CELL_CENTER", "", CELL)
city_r = os.path.join(OUT, "tmp", "city_5m.tif")
arcpy.conversion.PolygonToRaster(bnd, "OBJECTID", city_r, "CELL_CENTER", "", CELL)
land = Con(IsNull(Raster(water_r)) & ~IsNull(Raster(city_r)), 1)
land_path = os.path.join(OUT, "land_mask_5m.tif"); land.save(land_path)

# ---------- 3. Depth to water: today, +1 ft, +2 ft ----------
log("3) Depth to water table")
depth_now = (Raster(dem5_path) - Raster(gw5_path)) * Raster(land_path)
scen = {"today": 0.0, "slr1ft": 1.0, "slr2ft": 2.0}
paths = {}
for name, rise in scen.items():
    d = depth_now - rise
    p = os.path.join(OUT, "depth_to_water_ft_%s.tif" % name)
    d.save(p); paths[name] = p
    log("  saved " + os.path.basename(p))

# ---------- 4. Area in each depth class ----------
log("4) Area of land in each depth class")
edges = [-1e9, 0, 1, 2, 4, 6, 1e9]
labels = ["below 0 ft (at/above surface)", "0-1 ft", "1-2 ft", "2-4 ft", "4-6 ft", "over 6 ft"]
rows = []
summary = {}
for name, p in paths.items():
    cs = arcpy.Describe(p).meanCellWidth
    assert abs(cs - CELL) < 0.01, "unexpected cell size %s" % cs
    a = arcpy.RasterToNumPyArray(p, nodata_to_value=np.nan).astype("float64")
    a = a[~np.isnan(a)]
    total = a.size
    counts, _ = np.histogram(a, bins=edges)
    for lab, c in zip(labels, counts):
        rows.append([name, lab, round(c * CELL * CELL / SQM_PER_SQMI, 3), round(100 * c / total, 2)])
    under1 = (a < 1).sum()
    summary[name] = dict(land_sqmi=total * CELL * CELL / SQM_PER_SQMI,
                         under1_sqmi=under1 * CELL * CELL / SQM_PER_SQMI,
                         under1_pct=100 * under1 / total,
                         median_ft=float(np.median(a)), mean_ft=float(a.mean()))
    log("  %-7s land %.2f sq mi | <1 ft dry ground: %.2f sq mi (%.1f%%) | median depth %.2f ft"
        % (name, summary[name]["land_sqmi"], summary[name]["under1_sqmi"], summary[name]["under1_pct"],
           summary[name]["median_ft"]))
csv_path = os.path.join(RES, "depth_class_areas.csv")
with open(csv_path, "w", newline="") as f:
    w = csv.writer(f); w.writerow(["scenario", "depth_class", "area_sq_mi", "percent_of_land"]); w.writerows(rows)
with open(os.path.join(RES, "summary.json"), "w") as f:
    json.dump(summary, f, indent=2)
log("  wrote results/depth_class_areas.csv and results/summary.json")

# ---------- 5. Add to map with a class color scheme ----------
try:
    aprx = arcpy.mp.ArcGISProject("CURRENT")
    m = aprx.listMaps()[0]
    colors = [[115, 0, 0, 100], [230, 0, 0, 100], [255, 170, 0, 100],
              [255, 255, 115, 100], [163, 255, 115, 100], [56, 168, 0, 100]]
    uppers = [0, 1, 2, 4, 6, 60]
    for old_lyr in m.listLayers():          # remove layers from an earlier run
        if old_lyr.name.startswith("Depth to water") or old_lyr.name.startswith("Lakes and canals"):
            m.removeLayer(old_lyr)
    m.addDataFromPath(water_d).name = "Lakes and canals (masked)"
    for name, nice in [("slr2ft", "Depth to water: +2 ft sea-level rise"),
                       ("slr1ft", "Depth to water: +1 ft sea-level rise"),
                       ("today", "Depth to water: today (ft)")]:
        lyr = m.addDataFromPath(paths[name]); lyr.name = nice
        try:
            sym = lyr.symbology
            sym.updateColorizer("RasterClassifyColorizer")
            sym.colorizer.classificationField = "Value"
            sym.colorizer.breakCount = len(uppers)
            for brk, up, lab, col in zip(sym.colorizer.classBreaks, uppers, labels, colors):
                brk.upperBound = up; brk.label = lab; brk.color = {"RGB": col}
            lyr.symbology = sym
        except Exception as ex:
            log("  (styling skipped for %s: %s)" % (nice, ex))
        lyr.visible = (name == "today")
    aprx.save()
    log("5) layers added to map and project saved")
except Exception as ex:
    log("5) could not add layers automatically: %s" % ex)

arcpy.CheckInExtension("Spatial")
log("===== STEP 4 DONE =====")
