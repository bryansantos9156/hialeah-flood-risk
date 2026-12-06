"""
Hialeah Flood-Risk Project -- Step 5: export
  (a) report figures (PNG) with matplotlib
  (b) web data for the interactive map: a 20 m depth grid, a sea-level-rise curve, and vector layers
Runs inside ArcGIS Pro.
"""
import os, json, time, urllib.request, urllib.parse
import arcpy, numpy as np
from arcpy.sa import *
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap, BoundaryNorm
from matplotlib.patches import Patch

BASE = r"C:\Users\verse\HialeahFloodProject"
OUT, GDB, RES = os.path.join(BASE, "data"), os.path.join(BASE, "HialeahFloodProject.gdb"), os.path.join(BASE, "results")
WEB, FIG = os.path.join(RES, "web"), os.path.join(RES, "figures")
for d in (WEB, FIG): os.makedirs(d, exist_ok=True)
arcpy.env.overwriteOutput = True; arcpy.env.addOutputsToMap = False
arcpy.env.cellSize = "MAXOF"; arcpy.env.snapRaster = None; arcpy.env.extent = None; arcpy.env.mask = None
arcpy.env.outputCoordinateSystem = None
arcpy.CheckOutExtension("Spatial")
LOG = os.path.join(BASE, "step5_log.txt")
def log(m):
    line = time.strftime("%H:%M:%S") + "  " + str(m); print(line)
    open(LOG, "a").write(line + "\n")

log("===== STEP 5 EXPORT START =====")
bnd = os.path.join(GDB, "hialeah_boundary")
sr = arcpy.Describe(bnd).spatialReference
d5 = os.path.join(OUT, "depth_to_water_ft_today.tif")
CELL = 20
SQM_PER_SQMI = 2589988.11

# ---------- 1. Rise curve from the full-resolution 5 m grid ----------
a = arcpy.RasterToNumPyArray(d5, nodata_to_value=np.nan).astype("float64")
a = np.sort(a[~np.isnan(a)])
cell5 = arcpy.Describe(d5).meanCellWidth
land_sqmi = a.size * cell5 * cell5 / SQM_PER_SQMI
edges = [0, 1, 2, 4, 6]
labels = ["below 0 ft", "0-1 ft", "1-2 ft", "2-4 ft", "4-6 ft", "over 6 ft"]
rises = [round(r, 1) for r in np.arange(0, 3.01, 0.1)]
pct = []
for r in rises:
    cum = [np.searchsorted(a, e + r, side="left") for e in edges]   # depth - r < e  <=>  depth < e + r
    counts = np.diff([0] + cum + [a.size])
    pct.append([round(100 * c / a.size, 2) for c in counts])
curve = dict(rises_ft=rises, classes=labels, percent_of_land=pct, land_sq_mi=round(land_sqmi, 2),
             median_depth_today_ft=round(float(np.median(a)), 2),
             source="computed on 5 m cells; water table raised 1:1 with sea level")
json.dump(curve, open(os.path.join(WEB, "curve.json"), "w"))
log("1) rise curve written (%d steps)" % len(rises))

# ---------- 2. 20 m display grid ----------
e = arcpy.Describe(bnd).extent
xmin = np.floor(e.XMin / CELL) * CELL; ymax = np.ceil(e.YMax / CELL) * CELL
xmax = np.ceil(e.XMax / CELL) * CELL;  ymin = np.floor(e.YMin / CELL) * CELL
arcpy.env.extent = arcpy.Extent(xmin, ymin, xmax, ymax)
arcpy.env.outputCoordinateSystem = sr
d20 = Aggregate(d5, 4, "MEAN", "EXPAND", "DATA")
d20p = os.path.join(OUT, "tmp", "depth_today_20m.tif"); d20.save(d20p)
w20 = os.path.join(OUT, "tmp", "water_20m.tif")
arcpy.conversion.PolygonToRaster(os.path.join(GDB, "water_hialeah_dissolved"), "OBJECTID", w20, "MAXIMUM_AREA", "", CELL)
c20 = os.path.join(OUT, "tmp", "city_20m.tif")
arcpy.conversion.PolygonToRaster(bnd, "OBJECTID", c20, "MAXIMUM_AREA", "", CELL)
ll = arcpy.Point(xmin, ymin); ncols = int((xmax - xmin) / CELL); nrows = int((ymax - ymin) / CELL)
D = arcpy.RasterToNumPyArray(d20p, ll, ncols, nrows, nodata_to_value=np.nan)
W = arcpy.RasterToNumPyArray(w20, ll, ncols, nrows, nodata_to_value=0)
C = arcpy.RasterToNumPyArray(c20, ll, ncols, nrows, nodata_to_value=0)
grid = np.full(D.shape, -32768, dtype="<i2")                       # outside city
inside = C > 0
grid[inside & (W > 0)] = -32767                                    # water
ok = inside & (W == 0) & ~np.isnan(D)
grid[ok] = np.clip(np.round(D[ok] * 100), -32000, 32000).astype("<i2")   # depth in hundredths of a ft
grid.tofile(os.path.join(WEB, "depth_today_20m.bin"))
meta = dict(width=ncols, height=nrows, cell_m=CELL, xmin=float(xmin), ymax=float(ymax), crs=sr.name,
            encoding="int16 little-endian, row-major from top-left; value = depth to water in ft x 100; "
                     "-32768 = outside Hialeah, -32767 = lake or canal")
json.dump(meta, open(os.path.join(WEB, "meta.json"), "w"))
log("2) 20 m grid written: %d x %d" % (ncols, nrows))
arcpy.env.extent = None; arcpy.env.outputCoordinateSystem = None

# ---------- 3. Vector layers in grid pixel coordinates ----------
def px(pt):
    return [round((pt.X - xmin) / CELL, 1), round((ymax - pt.Y) / CELL, 1)]
def parts(geom, tol):
    g = geom.generalize(tol) if tol else geom
    res = []
    for part in g:
        pts = []
        for p in part:
            if p is None:            # a None separates an outer ring from an inner ring (hole)
                if len(pts) > 1: res.append(pts)
                pts = []
            else:
                pts.append(px(p))
        if len(pts) > 1: res.append(pts)
    return res

def get_geojson(url, path, where="1=1", fields="*", bbox=(-80.40, 25.78, -80.22, 25.955)):
    feats, off = [], 0
    while True:
        q = {"where": where, "geometry": "%f,%f,%f,%f" % bbox, "geometryType": "esriGeometryEnvelope", "inSR": 4326,
             "spatialRel": "esriSpatialRelIntersects", "outFields": fields, "returnGeometry": "true", "outSR": 4326,
             "f": "geojson", "resultOffset": off, "resultRecordCount": 1000}
        js = json.load(urllib.request.urlopen(url + "/query?" + urllib.parse.urlencode(q), timeout=120))
        b = js.get("features", []); feats += b
        if len(b) < 1000: break
        off += 1000
    json.dump({"type": "FeatureCollection", "features": feats}, open(path, "w")); return path

buf = os.path.join(GDB, "hialeah_buffer_500m")
rd_json = get_geojson("https://hgis.hialeahfl.gov/arcgis/rest/services/Transportation/BaseRoads/MapServer/11",
                      os.path.join(BASE, "data_raw", "major_roads.geojson"), "CLASS IN ('1','2')", "SNAME,CLASS")
arcpy.conversion.JSONToFeatures(rd_json, os.path.join(GDB, "roads_wgs84"), "POLYLINE")
arcpy.management.Project(os.path.join(GDB, "roads_wgs84"), os.path.join(GDB, "roads"), sr)
arcpy.analysis.PairwiseClip(os.path.join(GDB, "roads"), buf, os.path.join(GDB, "roads_hialeah"))
arcpy.analysis.PairwiseClip(os.path.join(GDB, "canals"), buf, os.path.join(GDB, "canals_hialeah"))
arcpy.analysis.PairwiseClip(os.path.join(GDB, "lakes"), bnd, os.path.join(GDB, "lakes_hialeah"))

vec = {"boundary": [], "lakes": [], "canals": [], "roads": [], "hotspots": []}
for (g,) in arcpy.da.SearchCursor(bnd, ["SHAPE@"]):
    vec["boundary"] += parts(g, 3)
for (g,) in arcpy.da.SearchCursor(os.path.join(GDB, "lakes_hialeah"), ["SHAPE@"]):
    vec["lakes"] += parts(g, 3)
for g, t, n in arcpy.da.SearchCursor(os.path.join(GDB, "canals_hialeah"), ["SHAPE@", "TYPE", "NAME"]):
    for p in parts(g, 3):
        vec["canals"].append({"p": 1 if (t or "").upper().find("PRIMARY") >= 0 else 0, "n": (n or "").strip().title(), "c": p})
for g, n, c in arcpy.da.SearchCursor(os.path.join(GDB, "roads_hialeah"), ["SHAPE@", "SNAME", "CLASS"]):
    for p in parts(g, 5):
        vec["roads"].append({"k": int(c or 2), "n": (n or "").strip().title(), "c": p})
wgs = arcpy.SpatialReference(4326)
for h in json.load(open(os.path.join(RES, "low_ground_hotspots_today.json"))):
    pt = arcpy.PointGeometry(arcpy.Point(h["lon"], h["lat"]), wgs).projectAs(sr).firstPoint
    vec["hotspots"].append(dict(xy=px(pt), acres=h["acres"], near=h["near"]))
json.dump(vec, open(os.path.join(WEB, "vectors.json"), "w"), separators=(",", ":"))
log("3) vectors written: %d lake rings, %d canal lines, %d road lines" %
    (len(vec["lakes"]), len(vec["canals"]), len(vec["roads"])))

# ---------- 4. Report figures ----------
# NOTE: final report figures are made by scripts/step5_make_figures.py from results/web
# (titles there use the 5 m percentages from curve.json).
cols = ["#730000", "#e60000", "#ffaa00", "#ffff73", "#a3ff73", "#38a800"]
cmap = ListedColormap(cols); norm = BoundaryNorm([-100, 0, 1, 2, 4, 6, 100], cmap.N)
fig, axes = plt.subplots(1, 3, figsize=(15, 6.6), dpi=200)
for ax, (rise, title) in zip(axes, [(0, "Today"), (1, "+1 ft sea-level rise"), (2, "+2 ft sea-level rise")]):
    show = np.where(ok, D - rise, np.nan)
    ax.imshow(np.where(inside & (W > 0), 1, np.nan), cmap=ListedColormap(["#a6d4f2"]), interpolation="nearest")
    ax.imshow(show, cmap=cmap, norm=norm, interpolation="nearest")
    for ring in vec["boundary"]:
        r = np.array(ring); ax.plot(r[:, 0], r[:, 1], color="#111", lw=0.9)
    under1 = np.nansum(show < 1) / ok.sum() * 100
    ax.set_title("%s\n%.1f%% of land has < 1 ft of dry ground" % (title, under1), fontsize=11)
    ax.set_xticks([]); ax.set_yticks([]); ax.set_aspect("equal")
    for s in ax.spines.values(): s.set_visible(False)
    ax.plot([ncols * 0.06, ncols * 0.06 + 1609.34 / CELL], [nrows * 0.96] * 2, color="#111", lw=2)
    ax.text(ncols * 0.06, nrows * 0.94, "1 mile", fontsize=8)
handles = [Patch(color=c, label=l) for c, l in zip(cols, labels)] + [Patch(color="#a6d4f2", label="lakes and canals")]
fig.legend(handles=handles, loc="lower center", ncol=7, frameon=False, fontsize=9,
           title="Depth to the October water table (dry ground above groundwater)")
fig.suptitle("Hialeah, FL: depth to the wet-season water table today and with sea-level rise", fontsize=14, y=0.99)
fig.text(0.01, 0.005, "Data: USGS 3DEP 1 m lidar (FL_MiamiDade_D23); USGS SIR 2016-5005 Map 02 (Oct mean water level, 2000-09); "
         "City of Hialeah GIS. Water table raised 1:1 with sea level (upper bound). Map: B. Santos, 2026.", fontsize=7, color="#555")
plt.subplots_adjust(left=0.01, right=0.99, top=0.86, bottom=0.12, wspace=0.03)
f1 = os.path.join(FIG, "fig1_depth_to_water_3_scenarios.png"); fig.savefig(f1); plt.close(fig)

fig, ax = plt.subplots(figsize=(9, 3.6), dpi=200)
for i, r in enumerate([0, 1, 2]):
    row = pct[rises.index(float(r))]; left = 0
    for v, c in zip(row, cols):
        ax.barh(i, v, left=left, color=c, edgecolor="white", lw=0.5); left += v
ax.set_yticks([0, 1, 2]); ax.set_yticklabels(["Today", "+1 ft", "+2 ft"]); ax.invert_yaxis()
ax.set_xlim(0, 100); ax.set_xlabel("Percent of Hialeah's land area")
ax.set_title("How Hialeah's 'sponge' shrinks with sea-level rise", fontsize=12, loc="left")
ax.legend(handles=[Patch(color=c, label=l) for c, l in zip(cols, labels)], ncol=6, fontsize=8, frameon=False,
          loc="upper center", bbox_to_anchor=(0.5, -0.28))
for s in ("top", "right"): ax.spines[s].set_visible(False)
plt.tight_layout(); f2 = os.path.join(FIG, "fig2_land_by_depth_class.png"); fig.savefig(f2); plt.close(fig)
log("4) figures saved: " + ", ".join(os.path.basename(f) for f in (f1, f2)))
arcpy.CheckInExtension("Spatial")
log("===== STEP 5 EXPORT DONE =====")
