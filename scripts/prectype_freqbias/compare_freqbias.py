"""
Compare the frequency bias (FBI vs precipitation rate threshold) of two or
more runs in the same plots, e.g. an experiment against the operational ENS.

Reads freqbias_counts_by_step.parquet written by compute_freqbias.py for each
run, optionally keeps only the (forecast_date, forecast_step) pairs present in
every run (--common-cases), and recomputes

    FBI = sum(forecast member fraction) / sum(observed occurrences)

per type, threshold and lead-time group.  One figure per lead-time group,
one panel per precipitation type; the dotted vertical line marks the threshold
used operationally (config.PRECIP_THRESHOLD).

Usage:
    python compare_freqbias.py --common-cases \\
        --series DATA_freqbias/2026_cold_enfo_0001 "IFS-op ENS" \\
        --series DATA_freqbias/2026_cold_enfo_j1l9 "ENS hybrid (j1l9)" \\
        --out-dir verification_results/2026_cold_enfo_j1l9_vs_0001/freqbias
"""

import sys
import argparse
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(_ROOT))
sys.path.insert(0, str(_ROOT / "scripts" / "prectype_verif"))

from config import BIAS_GROUPS, BIAS_THRESHOLDS, COLORS, NICE_NAMES, PRECIP_THRESHOLD
from compare_seasons_aroc import PRECIP_TYPES, _style_for

LEAD_LABELS = {
    "day1": "lead time 0–24 h (day 1)",
    "day2": "lead time 24–48 h (day 2)",
    "day5": "lead time 96–120 h (day 5)",
}
_CASE_KEYS = ["forecast_date", "forecast_step"]


def load_counts(data_dir: Path) -> pd.DataFrame:
    path = data_dir / "freqbias_counts_by_step.parquet"
    if not path.exists():
        raise FileNotFoundError(f"{path} not found: run compute_freqbias.py for this run")
    return pd.read_parquet(path)


def restrict_to_common_cases(dfs: list[pd.DataFrame]) -> list[pd.DataFrame]:
    """Keep only the (forecast_date, forecast_step) pairs present in every run."""
    common = None
    for df in dfs:
        keys = set(map(tuple, df[_CASE_KEYS].drop_duplicates().to_numpy()))
        common = keys if common is None else common & keys
    idx = pd.MultiIndex.from_tuples(sorted(common), names=_CASE_KEYS)
    return [df[pd.MultiIndex.from_frame(df[_CASE_KEYS]).isin(idx)] for df in dfs]


def aggregate(df: pd.DataFrame) -> pd.DataFrame:
    """FBI per (type, threshold, lead-time group) from the summed counts."""
    g = (df.groupby(["type", "threshold_mmh", "lead_time_group"], as_index=False)
           [["sum_prob", "sum_obs", "n"]].sum())
    g["fbi"] = np.where(g["sum_obs"] > 0, g["sum_prob"] / g["sum_obs"].where(g["sum_obs"] > 0), np.nan)
    return g


def plot_group(series: list, grp: str, out: Path, title: str | None) -> None:
    n = len(series)
    fig, axes = plt.subplots(3, 2, figsize=(16, 13), constrained_layout=True)
    fig.suptitle((title or "Frequency bias — " + " vs ".join(l for l, _ in series))
                 + "\n" + LEAD_LABELS.get(grp, grp), fontsize=18, fontweight="bold")
    axes = axes.flatten()
    for ax, ptype in zip(axes, PRECIP_TYPES):
        ymax = 2.0
        n_obs = None
        for idx, (label, agg) in enumerate(series):
            sub = agg[(agg["type"] == ptype) & (agg["lead_time_group"] == grp)] \
                .sort_values("threshold_mmh")
            if sub.empty:
                continue
            ls, marker, alpha = _style_for(idx, n)
            ax.plot(sub["threshold_mmh"], sub["fbi"], linestyle=ls, marker=marker,
                    markersize=8, linewidth=2.5, color=COLORS[ptype], alpha=alpha)
            finite = sub["fbi"].replace([np.inf, -np.inf], np.nan).dropna()
            if len(finite):
                ymax = max(ymax, finite.max() * 1.1)
            n_obs = int(sub["sum_obs"].iloc[0])   # same obs for every threshold
        ax.axhline(1.0, color="k", linestyle="--", linewidth=1.5, alpha=0.6)
        thr = PRECIP_THRESHOLD.get(ptype)
        if thr is not None:
            ax.axvline(thr, color="0.4", linestyle=":", linewidth=1.5)
        ax.set_xlim(min(BIAS_THRESHOLDS) * 0.8, max(BIAS_THRESHOLDS) * 1.05)
        ax.set_ylim(0, ymax)
        ax.set_xlabel("Precipitation rate threshold (mm h$^{-1}$)", fontsize=13)
        ax.set_ylabel("Frequency bias index", fontsize=13)
        obs_txt = f"  ({n_obs:,} observed)" if n_obs is not None else ""
        ax.set_title(NICE_NAMES[ptype] + obs_txt, fontweight="bold", fontsize=15)
        ax.tick_params(axis="both", labelsize=12)
        ax.grid(True, alpha=0.3)
    for ax in axes[len(PRECIP_TYPES):]:
        ax.set_visible(False)

    handles = [Line2D([0], [0], color="0.25", linewidth=4, linestyle=_style_for(i, n)[0],
                      marker=_style_for(i, n)[1], markersize=12, alpha=_style_for(i, n)[2])
               for i in range(n)]
    handles += [Line2D([0], [0], color="k", linestyle="--", linewidth=1.5, alpha=0.6),
                Line2D([0], [0], color="0.4", linestyle=":", linewidth=1.5)]
    labels = [l for l, _ in series] + ["FBI = 1 (unbiased)", "operational threshold"]
    fig.legend(handles, labels, loc="lower center", ncol=len(labels), fontsize=15,
               handlelength=4, bbox_to_anchor=(0.5, -0.06))
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"Saved {out}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--series", nargs=2, action="append", metavar=("DIR", "LABEL"),
                        required=True,
                        help="DATA_freqbias directory + label; the last one is drawn solid.")
    parser.add_argument("--out-dir", required=True, type=Path)
    parser.add_argument("--common-cases", action="store_true",
                        help="Use only the (forecast_date, forecast_step) pairs "
                             "present in all runs.")
    parser.add_argument("--title", help="Figure title (default: labels joined by 'vs')")
    args = parser.parse_args()

    labels = [label for _, label in args.series]
    dfs = [load_counts(Path(d)) for d, _ in args.series]
    if args.common_cases:
        dfs = restrict_to_common_cases(dfs)
    for label, df in zip(labels, dfs):
        print(f"  {label}: {df['forecast_date'].nunique()} forecast dates, "
              f"{df[_CASE_KEYS].drop_duplicates().shape[0]} (date, step) cases")
    series = [(label, aggregate(df)) for label, df in zip(labels, dfs)]

    args.out_dir.mkdir(parents=True, exist_ok=True)
    for grp in BIAS_GROUPS:
        plot_group(series, grp, args.out_dir / f"freqbias_{grp}_comparison.png", args.title)

    table = pd.concat([agg.assign(run=label) for label, agg in series], ignore_index=True)
    table.to_csv(args.out_dir / "freqbias_comparison.csv", index=False, float_format="%.4f")

    print("\nFBI at the operational threshold (config.PRECIP_THRESHOLD):")
    at_thr = table[table.apply(
        lambda r: np.isclose(r["threshold_mmh"], PRECIP_THRESHOLD.get(r["type"], np.nan)), axis=1)]
    pivot = at_thr.pivot_table(index=["type", "lead_time_group"], columns="run",
                               values="fbi")[labels]
    print(pivot.to_string(float_format="{:.3f}".format))


if __name__ == "__main__":
    main()
