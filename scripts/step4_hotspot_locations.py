"""List the largest low-lying patches (<1 ft of dry ground today) with lat/lon and nearest address."""
import arcpy, os, json, urllib.request, urllib.parse
BASE = r"C:\Users\verse\HialeahFloodProject"; GDB = os.path.join(BASE, "HialeahFloodProject.gdb")
wgs = arcpy.SpatialReference(4326)
rows = []
for area, shp, dist in arcpy.da.SearchCursor(os.path.join(GDB, "low_lt1ft_today"), ["SHAPE@AREA", "SHAPE@", "NEAR_DIST"]):
    if area >= 5000:
        c = shp.centroid; pt = arcpy.PointGeometry(c, shp.spatialReference).projectAs(wgs).firstPoint
        rows.append((area, dist, pt.Y, pt.X))
rows.sort(reverse=True)
out = []
for area, dist, lat, lon in rows[:10]:
    addr = ""
    try:
        q = urllib.parse.urlencode({"location": "%f,%f" % (lon, lat), "f": "json", "outSR": 4326})
        u = "https://geocode.arcgis.com/arcgis/rest/services/World/GeocodeServer/reverseGeocode?" + q
        addr = json.load(urllib.request.urlopen(u, timeout=30)).get("address", {}).get("Match_addr", "")
    except Exception as ex:
        addr = "(lookup failed)"
    out.append(dict(acres=round(area / 4046.86, 1), dist_to_water_m=round(dist), lat=round(lat, 5), lon=round(lon, 5), near=addr))
    print("%5.1f acres  %4d m from mapped water  %.5f, %.5f  %s" % (area / 4046.86, dist, lat, lon, addr))
json.dump(out, open(os.path.join(BASE, "results", "low_ground_hotspots_today.json"), "w"), indent=1)
