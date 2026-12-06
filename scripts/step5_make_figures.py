"""Step 5 report figures, rebuilt from the exported web data (results/web)."""
import json, sys, os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap, BoundaryNorm
from matplotlib.patches import Patch

WEB = sys.argv[1] if len(sys.argv) > 1 else "web"
OUTDIR = sys.argv[2] if len(sys.argv) > 2 else "figures"
os.makedirs(OUTDIR, exist_ok=True)
meta = json.load(open(os.path.join(WEB, "meta.json")))
curve = json.load(open(os.path.join(WEB, "curve.json")))
vec = json.load(open(os.path.join(WEB, "vectors.json")))
g = np.fromfile(os.path.join(WEB, "depth_today_20m.bin"), dtype="<i2").reshape(meta["height"], meta["width"])
water = g == -32767
land = g > -32767
D = np.where(land, g / 100.0, np.nan)
H, W = g.shape

cols = ["#730000", "#e60000", "#ffaa00", "#ffff73", "#a3ff73", "#38a800"]
labels = ["below 0 ft", "0-1 ft", "1-2 ft", "2-4 ft", "4-6 ft", "over 6 ft"]
cmap = ListedColormap(cols)
norm = BoundaryNorm([-100, 0, 1, 2, 4, 6, 100], cmap.N)
pct = {r: p for r, p in zip(curve["rises_ft"], curve["percent_of_land"])}

# ---------- Figure 1: three scenarios ----------
fig, axes = plt.subplots(1, 3, figsize=(15, 6.6), dpi=200)
for ax, (rise, title) in zip(axes, [(0.0, "Today"), (1.0, "+1 ft sea-level rise"), (2.0, "+2 ft sea-level rise")]):
    ax.imshow(np.where(water, 1, np.nan), cmap=ListedColormap(["#a6d4f2"]), interpolation="nearest")
    ax.imshow(D - rise, cmap=cmap, norm=norm, interpolation="nearest")
    for ring in vec["boundary"]:
        r = np.array(ring)
        ax.plot(r[:, 0], r[:, 1], color="#111", lw=0.9)
    under1 = pct[rise][0] + pct[rise][1]          # from the 5 m analysis
    ax.set_title("%s\n%.1f%% of land has less than 1 ft of dry ground" % (title, under1), fontsize=11)
    ax.set_xticks([]); ax.set_yticks([]); ax.set_aspect("equal")
    for s in ax.spines.values():
        s.set_visible(False)
    x0, y0 = W * 0.05, H * 0.95
    ax.plot([x0, x0 + 1609.34 / meta["cell_m"]], [y0, y0], color="#111", lw=2)
    ax.text(x0, y0 - H * 0.02, "1 mile", fontsize=8)
    ax.annotate("N", xy=(W * 0.08, H * 0.80), xytext=(W * 0.08, H * 0.88), ha="center", fontsize=9,
                arrowprops=dict(arrowstyle="-|>", color="#111", lw=1.2))
handles = [Patch(color=c, label=l) for c, l in zip(cols, labels)] + [Patch(color="#a6d4f2", label="lakes and canals")]
fig.legend(handles=handles, loc="lower center", ncol=7, frameon=False, fontsize=9,
           title="Depth to the October water table (dry ground above groundwater)")
fig.suptitle("Hialeah, FL: depth to the wet-season water table today and with sea-level rise", fontsize=14, y=0.99)
fig.text(0.01, 0.005, "Data: USGS 3DEP 1 m lidar (FL_MiamiDade_D23); USGS SIR 2016-5005 Map 02 (Oct mean water level, 2000-09); "
         "City of Hialeah GIS. Analysis on 5 m cells, shown at 20 m. Water table raised 1:1 with sea level (upper bound). "
         "Map: B. Santos, 2026.", fontsize=7, color="#555")
plt.subplots_adjust(left=0.01, right=0.99, top=0.86, bottom=0.12, wspace=0.03)
fig.savefig(os.path.join(OUTDIR, "fig1_depth_to_water_3_scenarios.png"))
plt.close(fig)

# ---------- Figure 2: share of land in each class ----------
fig, ax = plt.subplots(figsize=(9, 3.6), dpi=200)
for i, r in enumerate([0.0, 1.0, 2.0]):
    left = 0
    for v, c in zip(pct[r], cols):
        ax.barh(i, v, left=left, color=c, edgecolor="white", lw=0.5)
        left += v
ax.set_yticks([0, 1, 2]); ax.set_yticklabels(["Today", "+1 ft", "+2 ft"]); ax.invert_yaxis()
ax.set_xlim(0, 100); ax.set_xlabel("Percent of Hialeah's land area")
ax.set_title("How Hialeah's 'sponge' shrinks with sea-level rise", fontsize=12, loc="left")
ax.legend(handles=[Patch(color=c, label=l) for c, l in zip(cols, labels)], ncol=6, fontsize=8, frameon=False,
          loc="upper center", bbox_to_anchor=(0.5, -0.28))
for s in ("top", "right"):
    ax.spines[s].set_visible(False)
plt.tight_layout()
fig.savefig(os.path.join(OUTDIR, "fig2_land_by_depth_class.png"))
plt.close(fig)
print("figures written to", OUTDIR)
