"""Step 7: stricter test of the sea-level trend at Virginia Key.
Fits a straight line plus a seasonal cycle (yearly and half-yearly waves). The 95% ranges use
Newey-West standard errors (24-month lags), because neighboring months are not independent.
    python scripts/step7_trend_check.py <repository folder>
Input: data_small/virginia_key_monthly_msl.csv, saved by the Step 1 notebook.
"""
import os, sys
import numpy as np
import pandas as pd
import statsmodels.api as sm

REPO = sys.argv[1] if len(sys.argv) > 1 else "."
d = pd.read_csv(os.path.join(REPO, "data_small", "virginia_key_monthly_msl.csv"))
d["t"] = d.year + (d.month - 0.5) / 12
d["mm"] = d.MSL * 304.8                       # ft -> mm
lines = []
for name, x in [("1994-2026", d), ("1994-2009", d[d.year < 2010]), ("2010-2026", d[d.year >= 2010])]:
    X = pd.DataFrame({"const": 1.0, "trend": x.t - 2010})
    for k in (1, 2):
        X["sin%d" % k] = np.sin(2 * np.pi * k * x.t); X["cos%d" % k] = np.cos(2 * np.pi * k * x.t)
    r = sm.OLS(x.mm, X).fit(cov_type="HAC", cov_kwds={"maxlags": 24})
    lo, hi = r.conf_int().loc["trend"]
    lines.append("%s: %d months, simple line %.1f mm/yr; seasonal cycle removed %.1f mm/yr (95%% range %.1f to %.1f)"
                 % (name, len(x), np.polyfit(x.t, x.mm, 1)[0], r.params["trend"], lo, hi))
print("\n".join(lines))
open(os.path.join(REPO, "results", "step7_trend_check.txt"), "w").write("\n".join(lines) + "\n")
