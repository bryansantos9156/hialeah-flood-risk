"""Step 3 tidy-up: keep only the four final layers, give them readable names, style them."""
import arcpy, os
aprx = arcpy.mp.ArcGISProject("CURRENT")
m = aprx.listMaps()[0]
BASE = r"C:\Users\verse\HialeahFloodProject"
final = {
    os.path.join(BASE, "HialeahFloodProject.gdb", "hialeah_boundary").lower(): "Hialeah city limits",
    os.path.join(BASE, "HialeahFloodProject.gdb", "gw_oct_mean_contours").lower(): "Groundwater contours, Oct mean 2000-09 (USGS, ft NAVD88)",
    os.path.join(BASE, "data", "gw_oct_mean_ft_navd88_10m_hialeah.tif").lower(): "October groundwater level (ft NAVD88)",
    os.path.join(BASE, "data", "dem_ft_navd88_1m_hialeah.tif").lower(): "Ground elevation (ft NAVD88)",
}
seen = set()
for lyr in m.listLayers():
    if lyr.isBasemapLayer:
        continue
    src = ""
    try:
        src = lyr.dataSource.lower()
    except Exception:
        pass
    if src in final and src not in seen:
        seen.add(src)
        lyr.name = final[src]
    else:
        m.removeLayer(lyr)
print("kept:", [l.name for l in m.listLayers()])

for lyr in m.listLayers():
    if lyr.name == "Hialeah city limits":
        sym = lyr.symbology
        sym.renderer.symbol.color = {"RGB": [0, 0, 0, 0]}
        sym.renderer.symbol.outlineColor = {"RGB": [20, 20, 20, 100]}
        sym.renderer.symbol.outlineWidth = 2
        lyr.symbology = sym
    if lyr.name.startswith("Groundwater contours"):
        sym = lyr.symbology
        sym.renderer.symbol.color = {"RGB": [0, 92, 230, 100]}
        sym.renderer.symbol.size = 1
        lyr.symbology = sym
        lyr.showLabels = True
        for lc in lyr.listLabelClasses():
            lc.expression = "$feature.Contour + ' ft'"
            lc.visible = True
    if lyr.name.startswith("October groundwater"):
        lyr.visible = False   # turn on when you want to see it
aprx.save()
print("map tidied and project saved")
