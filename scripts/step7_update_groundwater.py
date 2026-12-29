"""
Hialeah Flood-Risk Project -- Step 7: newer groundwater baseline and corrected validation

Replaces the 2000-09 USGS October groundwater map used in Steps 3-6 with Miami-Dade County's
2010-19 October average, then recomputes every result, figure and web-map file.

Runs in regular Python (not ArcGIS Pro):   pip install -r requirements.txt
    python scripts/step7_update_groundwater.py  <project folder>  <repository folder>

Needs from Steps 3-6 (project folder):
    data/dem_ft_navd88_5m_hialeah.tif        ground elevation, ft NAVD 88, 5 m cells
    data/depth_to_water_ft_today.tif         first-version depth grid (gives the land mask)
    data/gw_oct_mean_ft_navd88_5m.tif        first-version groundwater surface (for comparison)
    data_raw/fema_flood_zones.geojson, HialeahFloodProject.gdb (311 reports), results/web/meta.json
In the repository:
    data_small/gw_oct_mean_2010_2019_contours_hialeah.geojson   county contours around Hialeah
        source: https://services.arcgis.com/8Pc9XBTAsYuxx9Ny/arcgis/rest/services/GWLevelAvgOctober_gdb/FeatureServer/0
"""
import base64, csv, json, os, sys
import geopandas as gpd
import numpy as np
import rasterio
from rasterio.features import rasterize
from rasterio.warp import transform as warp_xy, transform_geom
from scipy.interpolate import LinearNDInterpolator, NearestNDInterpolator
from scipy.ndimage import label, map_coordinates, uniform_filter
from scipy.stats import mannwhitneyu

BASE, REPO = sys.argv[1], sys.argv[2]
RES, WEB = os.path.join(REPO, "results"), os.path.join(REPO, "website", "data")
SQM_PER_SQMI, SQM_PER_ACRE = 2589988.11, 4046.86
CELL = 5
EDGES = [0, 1, 2, 4, 6]
LABELS = ["below 0 ft", "0-1 ft", "1-2 ft", "2-4 ft", "4-6 ft", "over 6 ft"]
SCENARIOS = [("baseline", 0.0), ("slr1ft", 1.0), ("slr2ft", 2.0)]


def read(name):
    with rasterio.open(os.path.join(BASE, "data", name)) as src:
        z = src.read(1).astype("float64")
        z[np.abs(z) > 1e6] = np.nan          # nodata
        return z, src.transform, src.crs


# ---------- 1. Grids ----------
elev, T, crs = read("dem_ft_navd88_5m_hialeah.tif")
depth_v1, T1, _ = read("depth_to_water_ft_today.tif")
gw_v1, Tg, _ = read("gw_oct_mean_ft_navd88_5m.tif")
off = int(round((Tg.f - T.f) / CELL))        # the v1 groundwater grid starts one row higher
gw_v1 = gw_v1[off:off + elev.shape[0], :]
assert T == T1 and elev.shape == depth_v1.shape == gw_v1.shape
land = ~np.isnan(depth_v1)                   # inside the city, lakes and canals removed (Step 4)
assert np.nanmax(np.abs(depth_v1 - (elev - gw_v1))) < 0.001, "v1 depth grid does not reproduce"

# ---------- 2. Groundwater surface from the county's 0.2 ft contours ----------
# Linear interpolation between contour vertices (added every 100 m), computed every 20 m and
# resampled to 5 m. Run on the older USGS contours, the same method matches ArcGIS Topo to Raster
# with a median difference of 0.01 ft (95% of land within 0.25 ft).
gj = json.load(open(os.path.join(REPO, "data_small", "gw_oct_mean_2010_2019_contours_hialeah.geojson")))
pts, vals = [], []
for ft in gj["features"]:
    a = np.array(ft["geometry"]["coordinates"], float)
    for p, q in zip(a[:-1], a[1:]):
        n = max(1, int(np.ceil(np.hypot(*(q - p)) / 100)))
        pts += [p + (q - p) * t / n for t in range(n)]; vals += [ft["properties"]["Elevation_ft_NAVD88"]] * n
    pts.append(a[-1]); vals.append(ft["properties"]["Elevation_ft_NAVD88"])
pts, first = np.unique(np.array(pts), axis=0, return_index=True); vals = np.array(vals)[first]
k = 4
rows = np.arange(0, elev.shape[0] + k, k); cols = np.arange(0, elev.shape[1] + k, k)
X, Y = np.meshgrid(T.c + (cols + .5) * T.a, T.f + (rows + .5) * T.e)
g = LinearNDInterpolator(pts, vals)(X, Y)
miss = np.isnan(g); g[miss] = NearestNDInterpolator(pts, vals)(X[miss], Y[miss])
R, C = np.meshgrid(np.arange(elev.shape[0]) / k, np.arange(elev.shape[1]) / k, indexing="ij")
gw = map_coordinates(g, [R, C], order=1)

depth = np.where(land, elev - gw, np.nan)
d = depth[land]; land_sqmi = d.size * CELL ** 2 / SQM_PER_SQMI
out = {"land_sqmi": land_sqmi,
       "groundwater_ft_navd88": dict(mean=gw[land].mean(), min=gw[land].min(), max=gw[land].max()),
       "groundwater_v1_ft_navd88": dict(mean=gw_v1[land].mean(), min=gw_v1[land].min(), max=gw_v1[land].max()),
       "groundwater_change_ft_percentiles_5_50_95": np.percentile((gw - gw_v1)[land], [5, 50, 95]).tolist()}

# ---------- 3. Land in each depth class ----------
def classes(a, rise):
    counts = np.histogram(a - rise, bins=[-1e9] + EDGES + [1e9])[0]
    return 100 * counts / a.size

with open(os.path.join(RES, "step7_depth_class_areas.csv"), "w", newline="") as f:
    w = csv.writer(f); w.writerow(["scenario", "depth_class", "area_sq_mi", "percent_of_land"])
    for name, rise in SCENARIOS:
        for lab, p in zip(LABELS, classes(d, rise)):
            w.writerow([name, lab, round(p / 100 * land_sqmi, 3), round(p, 2)])
def summary(a):
    return {n: dict(under1_pct=100 * (a - r < 1).mean(), under1_sqmi=(a - r < 1).mean() * land_sqmi,
                    under2_pct=100 * (a - r < 2).mean(), under4_pct=100 * (a - r < 4).mean(),
                    between4and6_pct=100 * ((a - r >= 4) & (a - r < 6)).mean(), median_ft=float(np.median(a - r)))
            for n, r in SCENARIOS}
out["scenarios_full_response"] = summary(d)
out["scenarios_v1_2000_2009_baseline"] = summary(depth_v1[land])
# If only part of the sea-level rise reaches the water table under Hialeah:
out["under4_pct_by_response"] = {"%d%%" % (100 * f): {"slr%dft" % s: 100 * (d - f * s < 4).mean() for s in (1, 2, 3)}
                                 for f in (0.25, 0.5, 0.75, 1.0)}

# ---------- 4. FEMA flood zones (AE and AH) ----------
fema = json.load(open(os.path.join(BASE, "data_raw", "fema_flood_zones.geojson")))
zone = rasterize([(transform_geom("EPSG:4326", crs, f["geometry"]),
                   2 if (f["properties"].get("FZONE") or "").strip().upper().startswith("A") else 1)
                  for f in fema["features"] if f["geometry"]], out_shape=depth.shape, transform=T, fill=0)
L = land & (zone > 0); high = zone == 2
fr = [["citywide", round(L.sum() * 25 / SQM_PER_SQMI, 3), round(100 * high[L].mean(), 1)]]
for lab, lo, hi in [(LABELS[i], ([-1e9] + EDGES)[i], (EDGES + [1e9])[i]) for i in range(6)] + \
                   [("all land under 1 ft", -1e9, 1), ("all land under 2 ft", -1e9, 2)]:
    m = L & (depth >= lo) & (depth < hi)
    fr.append([lab, round(m.sum() * 25 / SQM_PER_SQMI, 3), round(100 * high[m].mean(), 1)])
with open(os.path.join(RES, "step7_fema_by_depth_class.csv"), "w", newline="") as f:
    w = csv.writer(f); w.writerow(["depth_class_baseline", "land_sq_mi", "percent_in_FEMA_AE_AH"]); w.writerows(fr)
m1 = L & (depth_v1 < 1)
out["fema"] = dict(citywide_pct=fr[0][2], under1ft_pct=fr[7][2], v1_under1ft_pct_corrected=round(100 * high[m1].mean(), 1))
def auc(score):                                    # chance that high-risk land scores above other land
    hi_, lo_ = score[L & high], score[L & ~high]
    rng = np.random.default_rng(0)
    return mannwhitneyu(rng.choice(hi_, 60000), rng.choice(lo_, 60000)).statistic / 60000 ** 2
out["fema"]["auc_depth"], out["fema"]["auc_elevation_only"] = auc(-depth), auc(-elev)

# ---------- 5. 311 tickets, split by what they are ----------
rep = gpd.read_file(os.path.join(BASE, "HialeahFloodProject.gdb"), layer="reports_311_with_depth")
def focal(a):                                      # 35 m average, land cells only
    s = uniform_filter(np.where(land, a, 0), 7); n = uniform_filter(land.astype(float), 7)
    return np.where(n > 1e-6, s / np.maximum(n, 1e-9), np.nan)
fd = focal(depth); inv = ~T
rc = [inv * (x, y) for x, y in zip(rep.geometry.x, rep.geometry.y)]
rep["dry_ft"] = [fd[int(r), int(c)] for c, r in rc]
rep["is_flood"] = rep.ISSUE.str.contains("FLOOD", case=False)
city = fd[land]; samp = np.random.default_rng(1).choice(city, 50000)
with open(os.path.join(RES, "step7_311_ticket_types.csv"), "w", newline="") as f:
    w = csv.writer(f); w.writerow(["ticket_type", "count", "counted_as_flooding"])
    for t, n in rep.ISSUE.value_counts().items():
        w.writerow([t, n, "yes" if "flood" in t.lower() else "no"])
def tickets(a):
    a = np.asarray(a)
    return dict(n=int(a.size), median_ft=float(np.median(a)), under4_pct=100 * float((a < 4).mean()),
                p_less_than_city=float(mannwhitneyu(a, samp, alternative="less").pvalue))
fl = rep[rep.is_flood]
uniq = fl.assign(x=fl.geometry.x.round(), y=fl.geometry.y.round()).drop_duplicates(["x", "y"])
out["tickets_311"] = dict(total=len(rep), city_median_ft=float(np.median(city)), city_under4_pct=100 * float((city < 4).mean()),
                          drain_cleaning=int(rep.ISSUE.str.contains("CLOG|TOPS CLEANED", case=False).sum()),
                          flooding=tickets(fl.dry_ft), flooding_unique_locations=tickets(uniq.dry_ft),
                          other_tickets=tickets(rep[~rep.is_flood].dry_ft))

# ---------- 6. Low spots: the ten checked on aerial photos, and the largest on the new map ----------
lb, _ = label(land & (depth < 1), structure=np.ones((3, 3)))
size = np.bincount(lb.ravel()); size[0] = 0
lb1, _ = label(land & (depth_v1 < 1)); size1 = np.bincount(lb1.ravel()); size1[0] = 0
vec = json.load(open(os.path.join(WEB, "vectors.json")))
checked, ids_seen = [], []
for h, v in zip(json.load(open(os.path.join(RES, "low_ground_hotspots_today.json"))), vec["hotspots"]):
    x, y = warp_xy("EPSG:4326", crs, [h["lon"]], [h["lat"]]); c, r = (int(a) for a in inv * (x[0], y[0]))
    win = lb1[max(r - 40, 0):r + 41, max(c - 40, 0):c + 41]              # same patch on the first map (by size) ...
    i1 = min((a for a in np.unique(win) if a), key=lambda a: abs(size1[a] * 25 / SQM_PER_ACRE - h["acres"]))
    assert abs(size1[i1] * 25 / SQM_PER_ACRE - h["acres"]) < 0.2, h
    i = int(np.bincount(lb[(lb1 == i1) & (lb > 0)]).argmax())               # ... and what it became on the new map
    ids_seen.append(i)
    checked.append(dict(near=h["near"], lat=h["lat"], lon=h["lon"], aerial_check=v["note"], acres_v1=h["acres"],
                        acres=round(float(size[i] * 25 / SQM_PER_ACRE), 1), rank_on_new_map=int((size > size[i]).sum() + 1)))
unchecked = []
for i in np.argsort(-size)[:10]:
    if i not in ids_seen:
        rr, cc = np.where(lb == i); x, y = T * (cc.mean(), rr.mean()); lo, la = warp_xy(crs, "EPSG:4326", [x], [y])
        unchecked.append(dict(lat=round(la[0], 5), lon=round(lo[0], 5), acres=round(float(size[i] * 25 / SQM_PER_ACRE), 1),
                              rank_on_new_map=int((size > size[i]).sum() + 1), aerial_check="not checked yet"))
json.dump(dict(checked=checked, new_top10_not_checked=unchecked), open(os.path.join(RES, "step7_low_spots.json"), "w"), indent=1)

# ---------- 7. Web-map data (20 m display grid, rise curve, low spots) ----------
meta = json.load(open(os.path.join(BASE, "results", "web", "meta.json")))
old = np.frombuffer(base64.b64decode(json.load(open(os.path.join(WEB, "grid.json")))["b64"]), np.uint8).reshape(meta["height"], meta["width"])
rr, cc = np.where(land)
gx = ((T.c + (cc + .5) * CELL - meta["xmin"]) // 20).astype(int); gy = ((meta["ymax"] - (T.f - (rr + .5) * CELL)) // 20).astype(int)
idx = gy * meta["width"] + gx; N = old.size
n = np.bincount(idx, minlength=N); mean20 = np.bincount(idx, weights=depth[land], minlength=N) / np.maximum(n, 1)
show = (old.ravel() > 0) & (old.ravel() < 255)
assert (n[show] == 0).mean() < 0.001
new = old.ravel().copy(); ok = show & (n > 0)
new[ok] = np.clip(np.round((mean20[ok] + 2.0) / 0.05) + 1, 1, 254).astype(np.uint8)
json.dump(dict(w=meta["width"], h=meta["height"], cell_m=20,
               encoding="uint8 row-major from top-left; 0 = outside Hialeah, 255 = lake/canal, 1-254: depth to water ft = (v-1)*0.05 - 2.0",
               b64=base64.b64encode(new.tobytes()).decode()), open(os.path.join(WEB, "grid.json"), "w"))
rises = [round(0.05 * i, 2) for i in range(61)]
json.dump(dict(rises_ft=rises, step_ft=0.05, classes=LABELS, percent_of_land=[[round(p, 2) for p in classes(d, r)] for r in rises],
               land_sq_mi=round(land_sqmi, 2), median_depth_baseline_ft=round(float(np.median(d)), 2),
               source="5 m cells; Miami-Dade County October groundwater 2010-19; rises_ft = rise of the water table"),
          open(os.path.join(WEB, "curve.json"), "w"))
for v, h in zip(vec["hotspots"], checked): v["acres"] = h["acres"]
json.dump(vec, open(os.path.join(WEB, "vectors.json"), "w"), separators=(",", ":"))
json.dump(out, open(os.path.join(RES, "step7_summary.json"), "w"), indent=1)
print(json.dumps(out, indent=1)); print(fr); print(json.dumps(checked)); print(unchecked)
