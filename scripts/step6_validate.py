"""
Hialeah Flood-Risk Project -- Step 6: does the map match real flood evidence?
  Test 1: FEMA flood zones (City of Hialeah GIS copy of the FEMA FIRM): is low ground more often in the
          Special Flood Hazard Area (zones AE/AH)?
  Test 2: Miami-Dade 311 "flooding or drainage" reports in Hialeah, 2013-2026: do reports come from places
          with less dry ground than the city as a whole?
Also adds FEMA zones, 311 points, hotspot points and city aerial photos to the map for a visual check.

First version (2000-09 groundwater). step7_update_groundwater.py has the current baseline and corrects Test 2:
most of the 311 tickets matched here are drain-cleaning requests, not flooding.
"""
import os, json, time, csv, urllib.request, urllib.parse
import arcpy, numpy as np
from arcpy.sa import *
BASE = r"C:\Users\verse\HialeahFloodProject"
OUT, GDB, RES, RAW = (os.path.join(BASE, d) for d in ("data", "HialeahFloodProject.gdb", "results", "data_raw"))
arcpy.env.overwriteOutput = True; arcpy.env.addOutputsToMap = False
arcpy.env.cellSize = "MAXOF"; arcpy.env.snapRaster = None; arcpy.env.extent = None; arcpy.env.mask = None
arcpy.env.outputCoordinateSystem = None
arcpy.CheckOutExtension("Spatial")
LOG = os.path.join(BASE, "step6_log.txt")
def log(m):
    line = time.strftime("%H:%M:%S") + "  " + str(m); print(line); open(LOG, "a").write(line + "\n")
def getjson(url, params):
    return json.load(urllib.request.urlopen(url + "?" + urllib.parse.urlencode(params), timeout=120))

log("===== STEP 6 START =====")
bnd = os.path.join(GDB, "hialeah_boundary"); sr = arcpy.Describe(bnd).spatialReference
depth = os.path.join(OUT, "depth_to_water_ft_today.tif")
CLASSES = [(-1e9, 0, "below 0 ft"), (0, 1, "0-1 ft"), (1, 2, "1-2 ft"), (2, 4, "2-4 ft"), (4, 6, "4-6 ft"), (6, 1e9, "over 6 ft")]

# ---------- Test 1: FEMA flood zones ----------
log("Test 1: FEMA flood zones")
feats, off = [], 0
while True:
    js = getjson("https://hgis.hialeahfl.gov/arcgis/rest/services/Environmental/Flood/MapServer/3/query",
                 {"where": "1=1", "outFields": "FZONE,ELEV", "returnGeometry": "true", "outSR": 4326, "f": "geojson",
                  "resultOffset": off, "resultRecordCount": 1000})
    b = js.get("features", []); feats += b
    if len(b) < 1000: break
    off += 1000
fz_json = os.path.join(RAW, "fema_flood_zones.geojson")
json.dump({"type": "FeatureCollection", "features": feats}, open(fz_json, "w"))
arcpy.conversion.JSONToFeatures(fz_json, os.path.join(GDB, "fema_wgs84"), "POLYGON")
fema = os.path.join(GDB, "fema_flood_zones")
arcpy.management.Project(os.path.join(GDB, "fema_wgs84"), fema, sr)
arcpy.management.AddField(fema, "SFHA", "SHORT")
with arcpy.da.UpdateCursor(fema, ["FZONE", "SFHA"]) as cur:
    for r in cur:
        r[1] = 1 if (r[0] or "").strip().upper().startswith("A") else 0; cur.updateRow(r)
arcpy.env.snapRaster = depth; arcpy.env.extent = depth; arcpy.env.cellSize = depth
fz_r = os.path.join(OUT, "tmp", "sfha_5m.tif")
arcpy.conversion.PolygonToRaster(fema, "SFHA", fz_r, "CELL_CENTER", "", depth)
D = arcpy.RasterToNumPyArray(depth, nodata_to_value=np.nan)
ext = arcpy.Describe(depth).extent; cs = arcpy.Describe(depth).meanCellWidth
S = arcpy.RasterToNumPyArray(fz_r, arcpy.Point(ext.XMin, ext.YMin), D.shape[1], D.shape[0], nodata_to_value=-1)
land = ~np.isnan(D) & (S >= 0)
fema_rows = []
overall = 100 * (S[land] == 1).mean()
log("  share of Hialeah land inside the FEMA high-risk zone (AE/AH): %.1f%%" % overall)
for lo, hi, lab in CLASSES:
    m = land & (D >= lo) & (D < hi)
    n = int(m.sum())
    share = 100 * (S[m] == 1).mean() if n else float("nan")
    fema_rows.append([lab, round(n * cs * cs / 2589988.11, 3), round(share, 1)])
    log("  %-11s land %.2f sq mi -> %.1f%% in FEMA AE/AH" % (lab, fema_rows[-1][1], share))
arcpy.env.snapRaster = None; arcpy.env.extent = None; arcpy.env.cellSize = "MAXOF"

# ---------- Test 2: 311 flooding/drainage reports ----------
log("Test 2: Miami-Dade 311 flooding/drainage reports")
base = "https://services.arcgis.com/8Pc9XBTAsYuxx9Ny/arcgis/rest/services/"
svcs = ["data_311_2013", "data_311_2014", "data_311_2015", "data_311_2016", "data_311_2017", "data_311_2018",
        "data_311_2019", "data_311_2020", "data_311_2021", "data_311_2022", "data_311_2023",
        "311_Service_Requests_-_Miami-Dade_County_-_2024_-_Jan_-_Aug", "data_311_2024_Aug_Dec",
        "data_311_2025", "data_311_2026"]
pts = []
for s in svcs:
    url = base + s + "/FeatureServer/0"
    try:
        info = getjson(url, {"f": "json"})
        names = [f["name"] for f in info.get("fields", [])]
    except Exception as ex:
        log("  %s: not available (%s)" % (s, ex)); continue
    low = {n.lower(): n for n in names}
    cityF = low.get("city") or low.get("municipality")
    subjF = low.get("issue_type") or low.get("subject")
    latF = next((n for n in names if n.lower() in ("latitude", "lat", "y_lat")), None)
    lonF = next((n for n in names if n.lower() in ("longitude", "lon", "long", "x_long")), None)
    dateF = next((n for n in names if n.lower() in ("created_date", "ticket_created_date_time", "created_date_time")), None)
    if not (cityF and subjF and latF and lonF):
        log("  %s: missing fields, skipped (%s)" % (s, ", ".join(names[:12]))); continue
    where = ("UPPER(%s) LIKE '%%HIALEAH%%' AND UPPER(%s) NOT LIKE '%%GARDENS%%' AND "
             "(UPPER(%s) LIKE '%%FLOOD%%' OR UPPER(%s) LIKE '%%DRAIN%%')" % (cityF, cityF, subjF, subjF))
    got, off = 0, 0
    while True:
        js = getjson(url + "/query", {"where": where, "outFields": ",".join(x for x in (subjF, latF, lonF, dateF) if x),
                                      "f": "json", "resultOffset": off, "resultRecordCount": 1000})
        fs = js.get("features", [])
        for f in fs:
            a = f["attributes"]
            try:
                la, lo = float(a[latF]), float(a[lonF])
            except (TypeError, ValueError):
                continue
            if 25.7 < la < 26.0 and -80.45 < lo < -80.2:
                pts.append((lo, la, s, str(a.get(subjF))))
                got += 1
        if len(fs) < 1000: break
        off += 1000
    log("  %s: %d reports with coordinates" % (s, got))
fc = os.path.join(GDB, "reports_311_flooding")
arcpy.management.CreateFeatureclass(GDB, "reports_311_flooding", "POINT", spatial_reference=arcpy.SpatialReference(4326))
arcpy.management.AddField(fc, "SOURCE", "TEXT", field_length=80); arcpy.management.AddField(fc, "ISSUE", "TEXT", field_length=120)
with arcpy.da.InsertCursor(fc, ["SHAPE@XY", "SOURCE", "ISSUE"]) as cur:
    for lo, la, s, t in pts:
        cur.insertRow(((lo, la), s, t[:120]))
fcp = os.path.join(GDB, "reports_311_flooding_hialeah")
arcpy.management.MakeFeatureLayer(fc, "r311")
arcpy.management.SelectLayerByLocation("r311", "WITHIN", bnd)
arcpy.management.Project("r311", fcp, sr)
n_in = int(arcpy.management.GetCount(fcp)[0])
log("  %d reports fall inside the city limits" % n_in)

# depth at each report: average over a 35 m window (reports are located at street addresses)
sm = FocalStatistics(depth, NbrRectangle(7, 7, "CELL"), "MEAN", "DATA")
sm_path = os.path.join(OUT, "tmp", "depth_today_focal35m.tif"); sm.save(sm_path)
ExtractValuesToPoints(fcp, sm_path, os.path.join(GDB, "reports_311_with_depth"), "NONE", "VALUE_ONLY")
rep = np.array([r[0] for r in arcpy.da.SearchCursor(os.path.join(GDB, "reports_311_with_depth"), ["RASTERVALU"])
                if r[0] is not None and r[0] > -9000], dtype=float)
allv = arcpy.RasterToNumPyArray(sm_path, nodata_to_value=np.nan)
allv = allv[~np.isnan(allv) & ~np.isnan(D)]
res311 = dict(n_reports=int(rep.size), median_reports_ft=float(np.median(rep)) if rep.size else None,
              median_city_ft=float(np.median(allv)),
              share_reports_lt4ft=float(100 * (rep < 4).mean()) if rep.size else None,
              share_city_lt4ft=float(100 * (allv < 4).mean()),
              share_reports_lt5ft=float(100 * (rep < 5).mean()) if rep.size else None,
              share_city_lt5ft=float(100 * (allv < 5).mean()))
try:
    from scipy.stats import mannwhitneyu
    rng = np.random.default_rng(1)
    sample = rng.choice(allv, size=min(50000, allv.size), replace=False)
    res311["mann_whitney_p_reports_lower"] = float(mannwhitneyu(rep, sample, alternative="less").pvalue)
except Exception as ex:
    res311["mann_whitney_p_reports_lower"] = "not computed: %s" % ex
for k, v in res311.items():
    log("  %s: %s" % (k, round(v, 3) if isinstance(v, float) else v))

json.dump(dict(fema_by_class=fema_rows, fema_overall_pct=round(overall, 1), reports_311=res311),
          open(os.path.join(RES, "step6_validation.json"), "w"), indent=1)
with open(os.path.join(RES, "step6_fema_by_depth_class.csv"), "w", newline="") as f:
    w = csv.writer(f); w.writerow(["depth_class_today", "land_sq_mi", "percent_in_FEMA_AE_AH"]); w.writerows(fema_rows)

# ---------- Hotspot points + map layers for the visual check ----------
hs = os.path.join(GDB, "low_ground_hotspots")
arcpy.management.CreateFeatureclass(GDB, "low_ground_hotspots", "POINT", spatial_reference=arcpy.SpatialReference(4326))
for fld, t in (("RANK", "SHORT"), ("ACRES", "DOUBLE"), ("NEAR_ADDR", "TEXT"), ("AERIAL_NOTE", "TEXT")):
    arcpy.management.AddField(hs, fld, t)
with arcpy.da.InsertCursor(hs, ["SHAPE@XY", "RANK", "ACRES", "NEAR_ADDR"]) as cur:
    for i, h in enumerate(json.load(open(os.path.join(RES, "low_ground_hotspots_today.json"))), 1):
        cur.insertRow(((h["lon"], h["lat"]), i, h["acres"], h["near"]))
try:
    aprx = arcpy.mp.ArcGISProject("CURRENT"); m = aprx.listMaps()[0]
    for l in m.listLayers():
        if l.name in ("FEMA flood zones", "311 flooding reports (2013-2026)", "Low-ground hotspots", "City aerial photos 2026"):
            m.removeLayer(l)
    try:
        ae = m.addDataFromPath("https://hgis.hialeahfl.gov/arcgis/rest/services/Aerials/2026_Aerials/MapServer")
        ae.name = "City aerial photos 2026"; ae.visible = False
    except Exception as ex:
        log("  aerials not added: %s" % ex)
    fl = m.addDataFromPath(fema); fl.name = "FEMA flood zones"; fl.visible = False
    rl = m.addDataFromPath(fcp); rl.name = "311 flooding reports (2013-2026)"
    hl = m.addDataFromPath(hs); hl.name = "Low-ground hotspots"
    try:
        hl.showLabels = True
        for lc in hl.listLabelClasses(): lc.expression = "$feature.RANK"; lc.visible = True
    except Exception:
        pass
    aprx.save(); log("map layers added and project saved")
except Exception as ex:
    log("map layers not added: %s" % ex)
arcpy.CheckInExtension("Spatial")
log("===== STEP 6 DONE =====")
