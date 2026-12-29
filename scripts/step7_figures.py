"""Step 7 report figures, drawn from website/data and results (run step7_update_groundwater.py first).
    python scripts/step7_figures.py <repository folder>
"""
import base64, json, os, sys
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import BoundaryNorm, ListedColormap
from matplotlib.patches import Patch

REPO = sys.argv[1] if len(sys.argv) > 1 else "."
WEB, FIG = os.path.join(REPO, "website", "data"), os.path.join(REPO, "figures")
grid = json.load(open(os.path.join(WEB, "grid.json"))); curve = json.load(open(os.path.join(WEB, "curve.json")))
vec = json.load(open(os.path.join(WEB, "vectors.json")))
g = np.frombuffer(base64.b64decode(grid["b64"]), np.uint8).reshape(grid["h"], grid["w"])
D = np.where((g > 0) & (g < 255), (g.astype(float) - 1) * 0.05 - 2, np.nan)
H, W = g.shape
COLS = ["#730000", "#e60000", "#ffaa00", "#ffff73", "#a3ff73", "#38a800"]
LABS = ["below 0 ft", "0\u20131 ft", "1\u20132 ft", "2\u20134 ft", "4\u20136 ft", "over 6 ft"]
WATER = "#a6d4f2"
pct = {round(r, 2): np.array(p) for r, p in zip(curve["rises_ft"], curve["percent_of_land"])}
plt.rcParams.update({"font.size": 11, "axes.titlesize": 11.5, "axes.titlelocation": "left", "legend.fontsize": 10.5,
                     "xtick.labelsize": 10.5, "ytick.labelsize": 10.5, "axes.spines.top": False, "axes.spines.right": False,
                     "savefig.dpi": 250, "legend.frameon": False})
figs = {}

# ---------- Figure 1: three maps ----------
fig, axes = plt.subplots(1, 3, figsize=(10, 5.3))
for ax, (rise, title) in zip(axes, [(0, "Baseline (2010\u201319 average)"), (1, "Water table +1 ft"), (2, "Water table +2 ft")]):
    ax.imshow(np.where(g == 255, 1, np.nan), cmap=ListedColormap([WATER]), interpolation="nearest")
    ax.imshow(D - rise, cmap=ListedColormap(COLS), norm=BoundaryNorm([-100, 0, 1, 2, 4, 6, 100], 6), interpolation="nearest")
    for ring in vec["boundary"]:
        r = np.array(ring + ring[:1]); ax.plot(r[:, 0], r[:, 1], color="#111", lw=0.8)
    ax.set_title("%s\n%.0f%% of land has under 4 ft" % (title, pct[rise][:4].sum()))
    ax.set_xticks([]); ax.set_yticks([]); ax.set_xlim(-6, W + 6); ax.set_ylim(H + 6, -6)
    for s in ax.spines.values(): s.set_visible(False)
ax = axes[0]; x0, y0 = W * 0.04, H * 0.93
ax.plot([x0, x0 + 1609.34 / 20], [y0, y0], color="#111", lw=2); ax.text(x0, y0 - 12, "1 mile", fontsize=10.5)
ax.annotate("", xy=(x0 + 20, H * 0.72), xytext=(x0 + 20, H * 0.82), arrowprops=dict(arrowstyle="-|>", color="#111", lw=1.2))
ax.text(x0 + 32, H * 0.79, "N", fontsize=10.5)
fig.legend(handles=[Patch(facecolor=c, edgecolor="#777", lw=.4, label=l) for c, l in zip(COLS + [WATER], LABS + ["lakes, canals"])],
           loc="lower center", ncol=7, handlelength=1.1, columnspacing=1.2, handletextpad=.5,
           title="Dry ground above the October water table", title_fontsize=11)
fig.subplots_adjust(left=.005, right=.995, top=.89, bottom=.13, wspace=.03)
figs["fig1_depth_to_water_3_scenarios.png"] = fig

# ---------- Figure 2: share of land in each class ----------
fig, ax = plt.subplots(figsize=(8, 3.1))
for i, r in enumerate([0, 1, 2]):
    left = 0
    for j, (v, c) in enumerate(zip(pct[r], COLS)):
        ax.barh(i, v, left=left, color=c, edgecolor="#555", lw=0.4, height=.72)
        if v >= 10:
            ax.text(left + v / 2, i, "%.0f%%" % v, ha="center", va="center", color="black")
        left += v
ax.set_yticks([0, 1, 2]); ax.set_yticklabels(["Baseline", "Water table\n+1 ft", "Water table\n+2 ft"]); ax.invert_yaxis()
ax.set_xlim(0, 100.4); ax.set_xlabel("Share of Hialeah's land (%)")
fig.legend(handles=[Patch(facecolor=c, edgecolor="#777", lw=.4, label=l) for c, l in zip(COLS, LABS)], ncol=6, loc="lower center",
           handlelength=1.1, columnspacing=1.2, handletextpad=.5)
fig.subplots_adjust(left=.13, right=.98, top=.97, bottom=.32)
figs["fig2_land_by_depth_class.png"] = fig

# ---------- Figure 3: how the answer depends on groundwater response ----------
fig, ax = plt.subplots(figsize=(7, 3.9))
xs = np.linspace(0, 3, 61); rises = np.array(curve["rises_ft"]); u4 = np.array([sum(p[:4]) for p in curve["percent_of_land"]])
for f, c, ls, lab in [(1.0, "#7a1f1f", "-", "100% (upper bound)"), (0.75, "#b3541e", (0, (6, 1.5))  , "75%"),
                      (0.5, "#1f6f8b", (0, (3, 1.5)), "50%"), (0.25, "#5b5b5b", (0, (1, 1.2)), "25%")]:
    y = np.interp(xs * f, rises, u4); ax.plot(xs, y, color=c, ls=ls, lw=2.2)
    ax.text(3.05, y[-1], lab, color=c, va="center")
ax.set_xlim(0, 3.02); ax.set_ylim(0, 100); ax.set_xticks([0, 1, 2, 3]); ax.set_yticks([0, 25, 50, 75, 100]); ax.grid(axis="y", color="#ddd", lw=.7)
ax.set_axisbelow(True); ax.set_xlabel("Sea-level rise (ft)"); ax.set_ylabel("Land with under 4 ft of dry ground (%)")
ax.text(3.05, 104, "Share of the rise that\nreaches groundwater:", va="bottom", fontsize=10.5)
fig.subplots_adjust(left=.1, right=.76, top=.87, bottom=.14)
figs["fig3_groundwater_response.png"] = fig

for name, fig in figs.items():
    fig.savefig(os.path.join(FIG, name))
