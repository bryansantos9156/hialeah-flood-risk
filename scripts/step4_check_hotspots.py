"""Check: are the low (<1 ft) areas real land, or leftover canal/lake water the mask missed?"""
import arcpy, os
from arcpy.sa import *
BASE = r"C:\Users\verse\HialeahFloodProject"
GDB = os.path.join(BASE, "HialeahFloodProject.gdb"); OUT = os.path.join(BASE, "data")
arcpy.env.overwriteOutput = True; arcpy.env.addOutputsToMap = False
arcpy.env.cellSize = "MAXOF"; arcpy.env.snapRaster = None; arcpy.env.extent = None
arcpy.CheckOutExtension("Spatial")
d = Raster(os.path.join(OUT, "depth_to_water_ft_today.tif"))
low = Con(d < 1, 1)
low_poly = os.path.join(GDB, "low_lt1ft_today")
arcpy.conversion.RasterToPolygon(low, low_poly, "NO_SIMPLIFY")
arcpy.analysis.Near(low_poly, [os.path.join(GDB, "canals"), os.path.join(GDB, "lakes")])
bins = {"<=15 m from canal/lake": 0, "15-40 m": 0, "40-100 m": 0, ">100 m": 0}
big = []
for area, dist, fid, oid in arcpy.da.SearchCursor(low_poly, ["SHAPE@AREA", "NEAR_DIST", "NEAR_FC", "OID@"]):
    k = "<=15 m from canal/lake" if dist <= 15 else "15-40 m" if dist <= 40 else "40-100 m" if dist <= 100 else ">100 m"
    bins[k] += area
    big.append((area, dist, os.path.basename(fid or ""), oid))
tot = sum(bins.values())
for k, v in bins.items():
    print("%-24s %.3f sq mi (%.0f%%)" % (k, v / 2589988.11, 100 * v / tot))
print("largest low patches (area m2, distance to water m, nearest layer):")
for a, dist, fc, oid in sorted(big, reverse=True)[:12]:
    print("  %8.0f m2   %6.1f m   %s" % (a, dist, fc))
# which canals are near the low ground?
arcpy.management.MakeFeatureLayer(os.path.join(GDB, "canals"), "cn")
arcpy.management.SelectLayerByLocation("cn", "WITHIN_A_DISTANCE", low_poly, "40 Meters")
names = {}
for n, t, s in arcpy.da.SearchCursor("cn", ["NAME", "TYPE", "SFWMDNAME"]):
    key = "%s | %s | %s" % (n, t, s); names[key] = names.get(key, 0) + 1
print("canals near low ground:", sorted(names.items(), key=lambda x: -x[1])[:10])
