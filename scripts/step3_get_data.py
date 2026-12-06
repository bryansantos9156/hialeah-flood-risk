"""
Hialeah Flood-Risk Project -- Step 3: gather the data
Runs inside ArcGIS Pro's Python window. Downloads:
  1. City of Hialeah boundary (City of Hialeah GIS)
  2. Ground elevation: USGS 3DEP 1-meter lidar DEM, FL_MiamiDade_D23 (4 tiles)
  3. Groundwater: USGS mean October water-level contours, 2000-2009 (Prinos & Dixon 2016, Map 02)
Then clips everything to Hialeah, converts elevation to feet, interpolates the
groundwater contours into a surface, and adds the layers to the map.
Vertical datum for both elevation and groundwater: NAVD 88.
"""
import os, time, zipfile, urllib.request
import arcpy
from arcpy.sa import *

BASE = r"C:\Users\verse\HialeahFloodProject"
RAW  = os.path.join(BASE, "data_raw")
OUT  = os.path.join(BASE, "data")
GDB  = os.path.join(BASE, "HialeahFloodProject.gdb")
LOG  = os.path.join(BASE, "step3_log.txt")
for d in (RAW, OUT, os.path.join(RAW, "dem_tiles"), os.path.join(RAW, "groundwater"), os.path.join(OUT, "tmp")):
    os.makedirs(d, exist_ok=True)
arcpy.env.overwriteOutput = True

def log(msg):
    line = time.strftime("%H:%M:%S") + "  " + str(msg)
    print(line)
    with open(LOG, "a") as f:
        f.write(line + "\n")

def download(url, path, min_bytes=1000):
    if os.path.exists(path) and os.path.getsize(path) >= min_bytes:
        log("  already downloaded: " + os.path.basename(path))
        return path
    tmp = path + ".part"
    req = urllib.request.Request(url, headers={"User-Agent": "FIU-student-flood-project"})
    with urllib.request.urlopen(req, timeout=180) as r, open(tmp, "wb") as f:
        total = int(r.headers.get("Content-Length") or 0)
        done, last = 0, 0
        while True:
            chunk = r.read(1 << 20)
            if not chunk:
                break
            f.write(chunk)
            done += len(chunk)
            if done - last >= 50 << 20:
                last = done
                pct = (" (%d%%)" % (100 * done / total)) if total else ""
                log("    %s: %d MB%s" % (os.path.basename(path), done >> 20, pct))
    os.replace(tmp, path)
    log("  downloaded %s (%d MB)" % (os.path.basename(path), os.path.getsize(path) >> 20))
    return path

log("===== STEP 3 START =====")
if arcpy.CheckExtension("Spatial") != "Available":
    raise RuntimeError("Spatial Analyst extension is not available on this license")
arcpy.CheckOutExtension("Spatial")
log("Spatial Analyst checked out")

# ---------- 1. Hialeah boundary ----------
log("1) City of Hialeah boundary")
# Source: City of Hialeah GIS (copy of Miami-Dade County's municipal boundary layer;
# checked identical to the county layer, 22.9 sq mi)
bnd_url = ("https://hgis.hialeahfl.gov/arcgis/rest/services/EnerGov/Properties/MapServer/8/query"
           "?where=1%3D1&outFields=NAME&returnGeometry=true&outSR=4326&f=geojson")
bnd_json = download(bnd_url, os.path.join(RAW, "hialeah_boundary.geojson"), 100)
bnd_wgs = os.path.join(GDB, "hialeah_boundary_wgs84")
arcpy.conversion.JSONToFeatures(bnd_json, bnd_wgs, "POLYGON")

# ---------- 2. Elevation tiles ----------
log("2) USGS 1 m lidar elevation tiles (about 1.7 GB total)")
tiles = []
for t in ["x56y286", "x56y287", "x57y286", "x57y287"]:
    name = "USGS_1M_17_%s_FL_MiamiDade_D23.tif" % t
    url = "https://prd-tnm.s3.amazonaws.com/StagedProducts/Elevation/1m/Projects/FL_MiamiDade_D23/TIFF/" + name
    tiles.append(download(url, os.path.join(RAW, "dem_tiles", name), 10 << 20))

sr = arcpy.Describe(tiles[0]).spatialReference
log("  DEM coordinate system: %s (units: %s)" % (sr.name, sr.linearUnitName))
try:
    log("  DEM vertical system: %s" % sr.VCS.name)
except Exception:
    log("  DEM vertical system: (not stored in file; USGS 3DEP standard is NAVD 88, meters)")

# Boundary in the DEM's coordinate system + buffers for processing extents
bnd = os.path.join(GDB, "hialeah_boundary")
arcpy.management.Project(bnd_wgs, bnd, sr)
buf500 = os.path.join(GDB, "hialeah_buffer_500m")
buf3k = os.path.join(GDB, "hialeah_buffer_3km")
arcpy.analysis.Buffer(bnd, buf500, "500 Meters", dissolve_option="ALL")
arcpy.analysis.Buffer(bnd, buf3k, "3000 Meters", dissolve_option="ALL")
area_sqmi = sum(r[0] for r in arcpy.da.SearchCursor(bnd, ["SHAPE@AREA"])) / 2589988.11
log("  Hialeah area: %.1f sq mi" % area_sqmi)

e = arcpy.Describe(buf500).extent
rect = "%f %f %f %f" % (e.XMin, e.YMin, e.XMax, e.YMax)
clipped = []
for i, t in enumerate(tiles):
    te = arcpy.Describe(t).extent
    if te.XMax < e.XMin or te.XMin > e.XMax or te.YMax < e.YMin or te.YMin > e.YMax:
        continue
    o = os.path.join(OUT, "tmp", "dem_clip_%d.tif" % i)
    arcpy.management.Clip(t, rect, o, "#", "-999999", "NONE", "NO_MAINTAIN_EXTENT")
    clipped.append(o)
    log("  clipped tile %d" % (i + 1))
arcpy.management.MosaicToNewRaster(clipped, os.path.join(OUT, "tmp"), "dem_m_mosaic.tif", sr,
                                   "32_BIT_FLOAT", None, 1, "MEAN", "FIRST")
dem_m = os.path.join(OUT, "tmp", "dem_m_mosaic.tif")

arcpy.env.snapRaster = dem_m
dem_ft = Raster(dem_m) * 3.28084
dem_ft_path = os.path.join(OUT, "dem_ft_navd88_1m_buffer500m.tif")
dem_ft.save(dem_ft_path)
dem_h = ExtractByMask(dem_ft_path, bnd)
dem_h_path = os.path.join(OUT, "dem_ft_navd88_1m_hialeah.tif")
dem_h.save(dem_h_path)
log("  elevation saved (feet, NAVD 88)")

# ---------- 3. Groundwater contours ----------
log("3) USGS mean October water-level contours (2000-2009)")
gw_zip = download("https://www.sciencebase.gov/catalog/file/get/56980701e4b039675d03d960",
                  os.path.join(RAW, "groundwater", "Map02.zip"), 1000)
with zipfile.ZipFile(gw_zip) as z:
    z.extractall(os.path.join(RAW, "groundwater"))
shp = None
for root, _, files in os.walk(os.path.join(RAW, "groundwater")):
    for f in files:
        if f.lower().endswith(".shp"):
            shp = os.path.join(root, f)
log("  shapefile: " + str(shp))
log("  contour coordinate system: " + arcpy.Describe(shp).spatialReference.name)
fields = [f.name for f in arcpy.ListFields(shp)]
log("  fields: " + ", ".join(fields))
zfield = "Contour" if "Contour" in fields else [f.name for f in arcpy.ListFields(shp)
                                                if f.type in ("Double", "Single", "Integer", "SmallInteger")
                                                and f.name.upper() not in ("FID", "ID", "OBJECTID", "SHAPE_LENG")][0]
log("  using elevation field: " + zfield)
gw_lines = os.path.join(GDB, "gw_oct_mean_contours")
arcpy.management.Project(shp, gw_lines, sr)
vals = sorted({r[0] for r in arcpy.da.SearchCursor(gw_lines, [zfield])})
log("  contour values (ft NAVD 88): %s" % vals)

e3 = arcpy.Describe(buf3k).extent
arcpy.env.extent = arcpy.Extent(e3.XMin, e3.YMin, e3.XMax, e3.YMax)
gw = TopoToRaster([TopoContour([[gw_lines, zfield]])], 10)
gw_path = os.path.join(OUT, "gw_oct_mean_ft_navd88_10m_buffer3km.tif")
gw.save(gw_path)
arcpy.env.extent = None
gw_h = ExtractByMask(gw_path, bnd)
gw_h_path = os.path.join(OUT, "gw_oct_mean_ft_navd88_10m_hialeah.tif")
gw_h.save(gw_h_path)
log("  groundwater surface saved (feet, NAVD 88, 10 m cells)")

# ---------- 4. Quick check ----------
log("4) Quick check of values inside Hialeah")
for label, p in [("Ground elevation (ft)", dem_h_path), ("Oct groundwater (ft)", gw_h_path)]:
    arcpy.management.CalculateStatistics(p)
    st = [float(arcpy.management.GetRasterProperties(p, k).getOutput(0).replace(",", "."))
          for k in ("MINIMUM", "MAXIMUM", "MEAN")]
    log("  %-22s min %.2f   max %.2f   mean %.2f" % (label, st[0], st[1], st[2]))

# ---------- 5. Add to map ----------
try:
    aprx = arcpy.mp.ArcGISProject("CURRENT")
    m = aprx.activeMap or aprx.listMaps()[0]
    for p in [dem_h_path, gw_h_path, gw_lines, bnd]:
        m.addDataFromPath(p)
    try:
        aprx.activeView.camera.setExtent(arcpy.Describe(buf500).extent)
    except Exception:
        pass
    aprx.save()
    log("5) layers added to map and project saved")
except Exception as ex:
    log("5) could not add layers automatically: %s" % ex)

arcpy.CheckInExtension("Spatial")
log("===== STEP 3 DONE =====")
