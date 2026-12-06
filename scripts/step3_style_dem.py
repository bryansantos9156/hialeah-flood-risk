"""Color the elevation layer so low ground is easy to spot (stretch clipped to 1-99 percentiles)."""
import arcpy
aprx = arcpy.mp.ArcGISProject("CURRENT")
m = aprx.listMaps()[0]
ramps = aprx.listColorRamps("Elevation #1") or aprx.listColorRamps("*Elevation*")
for lyr in m.listLayers():
    if lyr.name.startswith("Ground elevation") or lyr.name.startswith("October groundwater"):
        sym = lyr.symbology
        if hasattr(sym, "colorizer") and sym.colorizer.type == "RasterStretchColorizer":
            sym.colorizer.stretchType = "PercentClip"
            sym.colorizer.minPercent = 1.0
            sym.colorizer.maxPercent = 1.0
            if ramps:
                sym.colorizer.colorRamp = ramps[0]
            lyr.symbology = sym
            print("styled", lyr.name)
aprx.save()
