"""Differential expression for small GEO cohorts.

Uses Welch's t-test with Benjamini-Hochberg FDR. This is deliberately conservative and less
powerful than an empirical-Bayes moderated test (limma/eBayes), which is not available here;
the limitation is reported rather than hidden, and effect sizes are always given alongside
p-values so a reader is not left with significance alone.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats


def benjamini_hochberg(p: np.ndarray) -> np.ndarray:
    p = np.asarray(p, dtype=float)
    ok = ~np.isnan(p)
    q = np.full_like(p, np.nan)
    pv = p[ok]
    n = pv.size
    order = np.argsort(pv)
    ranked = pv[order] * n / (np.arange(n) + 1)
    ranked = np.minimum.accumulate(ranked[::-1])[::-1]
    out = np.empty(n)
    out[order] = np.clip(ranked, 0, 1)
    q[ok] = out
    return q


def differential_expression(expr: pd.DataFrame, group_a: list[str], group_b: list[str],
                            log_scale: bool = True, min_expr: float | None = None) -> pd.DataFrame:
    """Compare group_a against group_b. Returns one row per probe.

    ``log2_fold_change`` is a - b, so positive means higher in group_a.
    """
    a = expr[group_a].to_numpy(dtype=float)
    b = expr[group_b].to_numpy(dtype=float)
    if not log_scale:
        a, b = np.log2(a + 1), np.log2(b + 1)

    mean_a, mean_b = np.nanmean(a, axis=1), np.nanmean(b, axis=1)
    t, p = stats.ttest_ind(a, b, axis=1, equal_var=False, nan_policy="omit")
    t = np.asarray(t, dtype=float); p = np.asarray(p, dtype=float)

    res = pd.DataFrame({
        "probe_id": expr.index.astype(str),
        "mean_a": mean_a, "mean_b": mean_b,
        "log2_fold_change": mean_a - mean_b,
        "base_mean": (mean_a * len(group_a) + mean_b * len(group_b)) / (len(group_a) + len(group_b)),
        "t_stat": t, "p_value": p,
    }).set_index("probe_id")

    if min_expr is not None:
        res = res[res["base_mean"] >= min_expr]
    res["adjusted_p_value"] = benjamini_hochberg(res["p_value"].to_numpy())
    return res.sort_values("p_value")


def dose_response(expr: pd.DataFrame, samples: list[str], dose: np.ndarray,
                  min_expr: float | None = None) -> pd.DataFrame:
    """Spearman correlation between expression and dose across irradiated samples."""
    x = expr[samples].to_numpy(dtype=float)
    rho = np.full(x.shape[0], np.nan)
    pv = np.full(x.shape[0], np.nan)
    for i in range(x.shape[0]):
        row = x[i]
        ok = ~np.isnan(row)
        if ok.sum() >= 5 and np.unique(dose[ok]).size >= 3:
            r, p = stats.spearmanr(row[ok], dose[ok])
            rho[i], pv[i] = r, p
    res = pd.DataFrame({"probe_id": expr.index.astype(str), "spearman_rho": rho,
                        "p_value": pv, "base_mean": np.nanmean(x, axis=1)}).set_index("probe_id")
    if min_expr is not None:
        res = res[res["base_mean"] >= min_expr]
    res["adjusted_p_value"] = benjamini_hochberg(res["p_value"].to_numpy())
    return res.sort_values("p_value")
