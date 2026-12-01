"""Run full empirical replication of Moskowitz, Ooi, & Pedersen (2012)
and backtest suite for US Sector + Treasury Maturity ETF Top-N TSMOM + Portfolio Optimization.

Outputs:
- results/tables/*.csv
- results/figures/*.png
"""

from __future__ import annotations

from pathlib import Path
import warnings

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
import numpy as np
import pandas as pd
import seaborn as sns

from tsmom_engine import (
    ALL_INVESTABLE,
    BOND_ETFS,
    SECTOR_ETFS,
    BacktestResult,
    compute_ex_ante_volatility,
    compute_lookback_excess_return,
    compute_performance_metrics,
    load_market_data,
    run_lookback_holding_grid,
    run_paper_tsmom_factor,
    run_pooled_lag_regressions,
    run_single_etf_tsmom_table,
    run_static_benchmark,
    run_topn_tsmom_strategy,
)

warnings.filterwarnings("ignore")

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
TABLES_DIR = ROOT / "results" / "tables"
FIGURES_DIR = ROOT / "results" / "figures"
TABLES_DIR.mkdir(parents=True, exist_ok=True)
FIGURES_DIR.mkdir(parents=True, exist_ok=True)

START_DATE = "2004-01-01"       # 9 core sectors (1998) + SHY/IEF/TLT (2002) all have >=12M history
SUBSAMPLE_START = "2008-02-01"  # All 5 Treasury maturities (SHY, IEI, IEF, TLH, TLT) have >=12M history
TC_BPS = 10.0                   # 10 bps one-way transaction cost

plt.rcParams.update(
    {
        "figure.dpi": 150,
        "savefig.dpi": 180,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.grid": True,
        "grid.alpha": 0.25,
        "font.size": 10,
    }
)


def plot_paper_lag_predictability(lag_df: pd.DataFrame) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(13, 4.5), sharey=False)
    for ax, spec, title in zip(
        axes,
        ["scaled_return", "sign"],
        [
            "Panel A: Pooled Regression on Scaled Lagged Return\n"
            r"$r_t^s/\sigma_{t-1}^s = \alpha + \beta_h (r_{t-h}^s/\sigma_{t-h-1}^s) + \varepsilon_t^s$",
            "Panel B: Pooled Regression on Sign of Lagged Return\n"
            r"$r_t^s/\sigma_{t-1}^s = \alpha + \beta_h \mathrm{sign}(r_{t-h}^s) + \varepsilon_t^s$",
        ],
    ):
        sub = lag_df[lag_df["spec"] == spec]
        colors = ["#1f77b4" if l <= 12 else "#d62728" for l in sub["lag"]]
        ax.bar(sub["lag"], sub["t_stat"], color=colors, alpha=0.82, width=0.72)
        ax.axhline(0, color="black", linewidth=0.8)
        ax.axhline(1.96, color="gray", linestyle="--", linewidth=0.9, label="95% CI (±1.96)")
        ax.axhline(-1.96, color="gray", linestyle="--", linewidth=0.9)
        ax.axvline(12.5, color="black", linestyle=":", linewidth=1.0)
        ax.set_title(title, fontsize=10.5)
        ax.set_xlabel("Lag h (Months)")
        ax.set_ylabel("Month-Clustered t-Statistic")
        ax.set_xlim(0.2, 36.8)
        ax.legend(loc="upper right", fontsize=8.5)
    fig.suptitle(
        "Replication of Moskowitz, Ooi & Pedersen (2012) Fig. 1 — US Sector & Treasury ETFs (2004–2026)",
        fontsize=12,
        fontweight="bold",
        y=1.02,
    )
    plt.tight_layout()
    plt.savefig(FIGURES_DIR / "01_paper_lag_predictability.png", bbox_inches="tight")
    plt.close()


def plot_per_etf_sharpe(etf_df: pd.DataFrame) -> None:
    df = etf_df.copy()
    x = np.arange(len(df))
    w = 0.27

    fig, ax = plt.subplots(figsize=(13.5, 5.2))
    ax.bar(x - w, df["BuyHold_Sharpe"], width=w, label="Passive Buy & Hold", color="#7f7f7f", alpha=0.85)
    ax.bar(x, df["TSMOM_LS_Sharpe"], width=w, label="12M TSMOM (Long/Short, Vol-Scaled)", color="#1f77b4", alpha=0.9)
    ax.bar(x + w, df["TSMOM_LO_Sharpe"], width=w, label="12M TSMOM (Long/Cash, Vol-Scaled)", color="#2ca02c", alpha=0.9)

    n_sectors = (df["Category"] == "Sector").sum()
    ax.axvline(n_sectors - 0.5, color="black", linestyle="--", linewidth=1.1)
    ax.text(n_sectors / 2 - 0.5, ax.get_ylim()[1] * 0.94, "US Sector ETFs (11)", ha="center", fontweight="bold")
    ax.text(n_sectors + (len(df) - n_sectors) / 2 - 0.5, ax.get_ylim()[1] * 0.94, "US Treasury ETFs (5)", ha="center", fontweight="bold")

    ax.axhline(0, color="black", linewidth=0.8)
    ax.set_xticks(x)
    ax.set_xticklabels(df["Ticker"], fontsize=9.5, fontweight="bold")
    ax.set_ylabel("Annualized Gross Sharpe Ratio")
    ax.set_title("Per-ETF 12-Month Time-Series Momentum vs Passive Buy & Hold (2004–2026)", fontsize=12, fontweight="bold")
    ax.legend(loc="lower left", frameon=True)
    plt.tight_layout()
    plt.savefig(FIGURES_DIR / "02_per_etf_tsmom_sharpe.png", bbox_inches="tight")
    plt.close()


def plot_lookback_holding_heatmap(sharpe_grid: pd.DataFrame, tstat_grid: pd.DataFrame) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.6))
    sns.heatmap(sharpe_grid, annot=True, fmt=".2f", cmap="RdYlGn", center=0.3, ax=axes[0], cbar_kws={"label": "Sharpe"})
    axes[0].set_title("Annualized Gross Sharpe Ratio (k × h)", fontweight="bold")
    axes[0].set_xlabel("Holding Period h (Months)")
    axes[0].set_ylabel("Lookback Period k (Months)")

    sns.heatmap(tstat_grid, annot=True, fmt=".2f", cmap="RdYlGn", center=1.5, ax=axes[1], cbar_kws={"label": "t-Stat"})
    axes[1].set_title("Mean Excess Return t-Statistic (k × h)", fontweight="bold")
    axes[1].set_xlabel("Holding Period h (Months)")
    axes[1].set_ylabel("Lookback Period k (Months)")

    fig.suptitle(
        "Replication of Paper Table 2 — Diversified TSMOM Across Lookback (k) & Holding (h) Horizons",
        fontsize=12,
        fontweight="bold",
        y=1.02,
    )
    plt.tight_layout()
    plt.savefig(FIGURES_DIR / "03_lookback_holding_heatmap.png", bbox_inches="tight")
    plt.close()


def plot_equity_and_drawdown(results_list: list[BacktestResult]) -> None:
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(13, 8.2), sharex=True, gridspec_kw={"height_ratios": [2.2, 1.0]})

    palette = {
        "SPY (S&P 500)": ("#444444", "--", 1.8),
        "60/40 (SPY/IEF)": ("#8c564b", "--", 1.8),
        "Paper TSMOM L/S (Vol 12%)": ("#9467bd", "-.", 1.9),
        "TSMOM LO All-Pos (InvVol)": ("#17becf", ":", 1.8),
        "Top-4 TSMOM (EW, VolAdj)": ("#1f77b4", "-", 1.8),
        "Top-4 TSMOM (InvVol, VolAdj)": ("#ff7f0e", "-", 1.9),
        "Top-4 TSMOM (ERC, VolAdj)": ("#2ca02c", "-", 2.4),
        "Top-4 TSMOM (MinVar, VolAdj)": ("#d62728", "-", 1.8),
        "Top-4 TSMOM (MaxSharpe, VolAdj)": ("#e377c2", "-", 1.8),
    }

    for res in results_list:
        r = res.monthly_returns_net
        cum = (1.0 + r).cumprod()
        dd = cum / cum.cummax() - 1.0
        color, ls, lw = palette.get(res.name, (None, "-", 1.6))
        ax1.plot(cum.index, cum.values, label=res.name, color=color, linestyle=ls, linewidth=lw)
        ax2.plot(dd.index, dd.values * 100.0, label=res.name, color=color, linestyle=ls, linewidth=lw * 0.85)

    # Highlight crisis periods
    crises = [
        ("2007-11-01", "2009-03-31", "2008 GFC"),
        ("2020-02-01", "2020-04-30", "COVID"),
        ("2022-01-01", "2022-12-31", "2022 Rate Hikes"),
    ]
    for s, e, lbl in crises:
        ax1.axvspan(pd.Timestamp(s), pd.Timestamp(e), color="red", alpha=0.07)
        ax2.axvspan(pd.Timestamp(s), pd.Timestamp(e), color="red", alpha=0.07)

    ax1.set_yscale("log")
    ax1.set_ylabel("Growth of $1 (Log Scale, Net of 10 bps TC)")
    ax1.set_title("Cumulative Performance & Drawdowns: TSMOM Top-4 + Portfolio Optimization vs Benchmarks (2004–2026)", fontsize=12, fontweight="bold")
    ax1.legend(loc="upper left", ncol=2, fontsize=8.8, frameon=True)

    ax2.set_ylabel("Drawdown (%)")
    ax2.set_xlabel("Date")
    ax2.yaxis.set_major_formatter(mtick.PercentFormatter())
    plt.tight_layout()
    plt.savefig(FIGURES_DIR / "04_main_strategies_equity_drawdown.png", bbox_inches="tight")
    plt.close()


def plot_sensitivity_grid(sens_df: pd.DataFrame) -> None:
    fig, axes = plt.subplots(1, 3, figsize=(15, 4.6))
    for ax, metric, title, fmt in zip(
        axes,
        ["Sharpe", "CAGR", "MaxDD"],
        ["Net Sharpe Ratio (Top-N × Opt)", "Net CAGR (%) (Top-N × Opt)", "Max Drawdown (%) (Top-N × Opt)"],
        [".2f", ".1f", ".1f"],
    ):
        piv = sens_df[sens_df["Ranking"] == "vol_adj"].pivot(index="Top_N", columns="Opt_Method", values=metric)
        piv = piv[["EW", "InvVol", "ERC", "MinVar", "MaxSharpe"]]
        plot_vals = piv * 100.0 if metric in ("CAGR", "MaxDD") else piv
        cmap = "RdYlGn" if metric != "MaxDD" else "RdYlGn"
        sns.heatmap(plot_vals, annot=True, fmt=fmt, cmap=cmap, ax=ax)
        ax.set_title(title, fontweight="bold", fontsize=10.5)
        ax.set_xlabel("Portfolio Optimization")
        ax.set_ylabel("Top-N Selected ETFs")

    fig.suptitle(
        "Sensitivity Analysis: Top-N Selection × Portfolio Optimization Method (12M Vol-Adjusted TSMOM, Net of 10 bps TC)",
        fontsize=12,
        fontweight="bold",
        y=1.03,
    )
    plt.tight_layout()
    plt.savefig(FIGURES_DIR / "05_topn_and_optimization_sensitivity.png", bbox_inches="tight")
    plt.close()


def plot_allocation_and_smile(flagship: BacktestResult, paper_ls: BacktestResult, spy_ret: pd.Series) -> None:
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(13, 8.2), gridspec_kw={"height_ratios": [1.25, 1.0]})

    # Panel A: Dynamic allocation (Sectors vs Bonds vs Cash)
    w = flagship.weights
    sec_cols = [c for c in SECTOR_ETFS if c in w.columns]
    bnd_cols = [c for c in BOND_ETFS if c in w.columns]
    alloc = pd.DataFrame(
        {
            "US Sector ETFs": w[sec_cols].sum(axis=1) * 100.0,
            "US Treasury ETFs": w[bnd_cols].sum(axis=1) * 100.0,
            "Cash (T-Bills)": flagship.cash_weight.reindex(w.index) * 100.0,
        }
    )
    ax1.stackplot(
        alloc.index,
        alloc["US Sector ETFs"],
        alloc["US Treasury ETFs"],
        alloc["Cash (T-Bills)"],
        labels=["US Sector ETFs", "US Treasury ETFs", "Cash (T-Bills)"],
        colors=["#1f77b4", "#2ca02c", "#d9d9d9"],
        alpha=0.85,
    )
    ax1.set_ylim(0, 100)
    ax1.set_ylabel("Portfolio Weight (%)")
    ax1.set_title(f"Dynamic Asset Allocation Over Time — {flagship.name}", fontsize=11.5, fontweight="bold")
    ax1.legend(loc="upper left", ncol=3, frameon=True)

    # Panel B: TSMOM Smile (Paper Fig. 4) — Quarterly returns vs SPY
    q_spy = (1.0 + spy_ret.reindex(paper_ls.monthly_returns_net.index)).resample("QE").prod() - 1.0
    q_ls = (1.0 + paper_ls.monthly_returns_net).resample("QE").prod() - 1.0
    q_flag = (1.0 + flagship.monthly_returns_net).resample("QE").prod() - 1.0

    common = q_spy.dropna().index.intersection(q_ls.dropna().index)
    x = q_spy.loc[common].values * 100.0
    y_ls = q_ls.loc[common].values * 100.0
    y_fl = q_flag.loc[common].values * 100.0

    ax2.scatter(x, y_ls, color="#9467bd", alpha=0.65, s=34, label="Paper TSMOM L/S (Vol 12%)")
    ax2.scatter(x, y_fl, color="#2ca02c", alpha=0.65, s=34, marker="^", label=flagship.name)

    xs = np.linspace(x.min(), x.max(), 200)
    coef_ls = np.polyfit(x, y_ls, 2)
    coef_fl = np.polyfit(x, y_fl, 2)
    ax2.plot(xs, np.polyval(coef_ls, xs), color="#9467bd", linewidth=2.2, label=f"L/S Quadratic Fit (x²={coef_ls[0]:+.4f})")
    ax2.plot(xs, np.polyval(coef_fl, xs), color="#2ca02c", linewidth=2.2, linestyle="--", label=f"Top-4 ERC Quadratic Fit (x²={coef_fl[0]:+.4f})")

    ax2.axhline(0, color="black", linewidth=0.8)
    ax2.axvline(0, color="black", linewidth=0.8)
    ax2.set_xlabel("S&P 500 (SPY) Quarterly Return (%)")
    ax2.set_ylabel("Strategy Quarterly Return (%)")
    ax2.set_title("Replication of Paper Fig. 4 — TSMOM Convexity / Smile vs S&P 500 (Quarterly, 2004–2026)", fontsize=11.5, fontweight="bold")
    ax2.legend(loc="upper center", ncol=2, fontsize=8.8, frameon=True)

    plt.tight_layout()
    plt.savefig(FIGURES_DIR / "06_allocation_timeline_and_smile.png", bbox_inches="tight")
    plt.close()


def plot_crisis_comparison(crisis_df: pd.DataFrame) -> None:
    plot_df = crisis_df.set_index("Strategy") * 100.0
    ax = plot_df.plot(kind="bar", figsize=(13, 5.2), width=0.78)
    ax.axhline(0, color="black", linewidth=0.9)
    ax.set_ylabel("Cumulative Return (%)")
    ax.set_title("Crisis & Stress Period Cumulative Returns (Net of 10 bps TC)", fontsize=12, fontweight="bold")
    ax.yaxis.set_major_formatter(mtick.PercentFormatter())
    plt.xticks(rotation=25, ha="right", fontsize=9)
    ax.legend(title="Market Regime", frameon=True)
    plt.tight_layout()
    plt.savefig(FIGURES_DIR / "07_crisis_periods_comparison.png", bbox_inches="tight")
    plt.close()


def main() -> None:
    print("Loading market data...")
    prices, daily_rf, daily_ret, monthly_ret, monthly_rf = load_market_data(DATA_DIR)
    monthly_vol = compute_ex_ante_volatility(daily_ret, daily_rf)

    # ------------------------------------------------------------------
    # 1. Paper Diagnostics on US Sector + Treasury ETFs (2004-2026)
    # ------------------------------------------------------------------
    print("\n[1/6] Running Paper Eq. (2)-(3) pooled lag regressions...")
    lag_df = run_pooled_lag_regressions(monthly_ret, monthly_rf, monthly_vol, ALL_INVESTABLE, START_DATE, max_lag=36)
    lag_df.to_csv(TABLES_DIR / "01_pooled_lag_regressions.csv", index=False)
    plot_paper_lag_predictability(lag_df)

    print("[2/6] Running Paper Fig. 2 per-ETF 12M TSMOM table...")
    etf_tsmom_df = run_single_etf_tsmom_table(monthly_ret, monthly_rf, monthly_vol, ALL_INVESTABLE, START_DATE, lookback=12)
    etf_tsmom_df.to_csv(TABLES_DIR / "02_per_etf_tsmom.csv", index=False)
    plot_per_etf_sharpe(etf_tsmom_df)

    print("[3/6] Running Paper Table 2 lookback × holding grid...")
    sharpe_grid, tstat_grid = run_lookback_holding_grid(monthly_ret, monthly_rf, monthly_vol, ALL_INVESTABLE, START_DATE)
    sharpe_grid.to_csv(TABLES_DIR / "03_lookback_holding_sharpe.csv")
    tstat_grid.to_csv(TABLES_DIR / "03_lookback_holding_tstat.csv")
    plot_lookback_holding_heatmap(sharpe_grid, tstat_grid)

    # ------------------------------------------------------------------
    # 2. Core Strategy Comparison (Benchmarks + Paper + Top-4 Optimizations)
    # ------------------------------------------------------------------
    print("[4/6] Running core strategy backtests (2004–2026)...")
    spy_bench = run_static_benchmark(monthly_ret, monthly_rf, {"SPY": 1.0}, START_DATE, "SPY (S&P 500)", tc_bps=0.0)
    b6040 = run_static_benchmark(monthly_ret, monthly_rf, {"SPY": 0.6, "IEF": 0.4}, START_DATE, "60/40 (SPY/IEF)", tc_bps=TC_BPS)
    paper_ls_raw = run_paper_tsmom_factor(
        monthly_ret, monthly_rf, monthly_vol, ALL_INVESTABLE, START_DATE,
        lookback=12, asset_target_vol=0.40, portfolio_target_vol=None, long_only=False, tc_bps=TC_BPS,
    )
    paper_ls_12 = run_paper_tsmom_factor(
        monthly_ret, monthly_rf, monthly_vol, ALL_INVESTABLE, START_DATE,
        lookback=12, asset_target_vol=0.40, portfolio_target_vol=0.12, long_only=False, tc_bps=TC_BPS,
    )
    paper_lo_all = run_topn_tsmom_strategy(
        daily_ret, monthly_ret, monthly_rf, monthly_vol, ALL_INVESTABLE, START_DATE,
        top_n=16, lookback=12, ranking_mode="vol_adj", opt_method="InvVol",
        tsmom_filter=True, tc_bps=TC_BPS, name="TSMOM LO All-Pos (InvVol)",
    )

    opt_methods = ["EW", "InvVol", "ERC", "MinVar", "MaxSharpe"]
    top4_voladj = {}
    top4_raw = {}
    for m in opt_methods:
        top4_voladj[m] = run_topn_tsmom_strategy(
            daily_ret, monthly_ret, monthly_rf, monthly_vol, ALL_INVESTABLE, START_DATE,
            top_n=4, lookback=12, ranking_mode="vol_adj", opt_method=m,
            tsmom_filter=True, tc_bps=TC_BPS, name=f"Top-4 TSMOM ({m}, VolAdj)",
        )
        top4_raw[m] = run_topn_tsmom_strategy(
            daily_ret, monthly_ret, monthly_rf, monthly_vol, ALL_INVESTABLE, START_DATE,
            top_n=4, lookback=12, ranking_mode="raw", opt_method=m,
            tsmom_filter=True, tc_bps=TC_BPS, name=f"Top-4 TSMOM ({m}, RawRank)",
        )

    # Also test Sector-Only vs Combined (Sector + Bond) to quantify the value of adding Treasury maturity ETFs!
    top4_sec_only_erc = run_topn_tsmom_strategy(
        daily_ret, monthly_ret, monthly_rf, monthly_vol, SECTOR_ETFS, START_DATE,
        top_n=4, lookback=12, ranking_mode="vol_adj", opt_method="ERC",
        tsmom_filter=True, tc_bps=TC_BPS, name="Top-4 Sector-Only TSMOM (ERC)",
    )
    # Also test Top-4 WITHOUT TSMOM absolute filter (pure cross-sectional relative momentum)
    top4_nofilter_erc = run_topn_tsmom_strategy(
        daily_ret, monthly_ret, monthly_rf, monthly_vol, ALL_INVESTABLE, START_DATE,
        top_n=4, lookback=12, ranking_mode="vol_adj", opt_method="ERC",
        tsmom_filter=False, tc_bps=TC_BPS, name="Top-4 XSMOM No-Filter (ERC)",
    )
    # Multi-horizon ensemble (3M, 6M, 12M)
    top4_multi_erc = run_topn_tsmom_strategy(
        daily_ret, monthly_ret, monthly_rf, monthly_vol, ALL_INVESTABLE, START_DATE,
        top_n=4, lookback="multi", ranking_mode="vol_adj", opt_method="ERC",
        tsmom_filter=True, tc_bps=TC_BPS, name="Top-4 Multi-Horizon TSMOM (ERC)",
    )

    main_list = [
        spy_bench,
        b6040,
        paper_ls_12,
        paper_lo_all,
        top4_voladj["EW"],
        top4_voladj["InvVol"],
        top4_voladj["ERC"],
        top4_voladj["MinVar"],
        top4_voladj["MaxSharpe"],
    ]

    all_summary_list = [
        spy_bench,
        b6040,
        paper_ls_raw,
        paper_ls_12,
        paper_lo_all,
        top4_voladj["EW"],
        top4_voladj["InvVol"],
        top4_voladj["ERC"],
        top4_voladj["MinVar"],
        top4_voladj["MaxSharpe"],
        top4_raw["EW"],
        top4_raw["InvVol"],
        top4_raw["ERC"],
        top4_sec_only_erc,
        top4_nofilter_erc,
        top4_multi_erc,
    ]

    spy_mret = spy_bench.monthly_returns_net
    summary_rows = [compute_performance_metrics(r, use_net=True, benchmark_ret=spy_mret) for r in all_summary_list]
    summary_df = pd.DataFrame(summary_rows)
    summary_df.to_csv(TABLES_DIR / "04_main_strategy_summary_net.csv", index=False)

    summary_gross_df = pd.DataFrame([compute_performance_metrics(r, use_net=False, benchmark_ret=spy_mret) for r in all_summary_list])
    summary_gross_df.to_csv(TABLES_DIR / "04_main_strategy_summary_gross.csv", index=False)

    plot_equity_and_drawdown(main_list)
    plot_allocation_and_smile(top4_voladj["ERC"], paper_ls_12, spy_mret)

    # ------------------------------------------------------------------
    # 3. Sensitivity: Top-N × Optimization × Ranking & Lookback Sweep
    # ------------------------------------------------------------------
    print("[5/6] Running Top-N × Optimization × Ranking & Lookback sensitivity sweeps...")
    sens_rows = []
    for ranking_mode in ["vol_adj", "raw"]:
        for n in [2, 3, 4, 5, 6, 8, 16]:
            for m in opt_methods:
                res = run_topn_tsmom_strategy(
                    daily_ret, monthly_ret, monthly_rf, monthly_vol, ALL_INVESTABLE, START_DATE,
                    top_n=n, lookback=12, ranking_mode=ranking_mode, opt_method=m,
                    tsmom_filter=True, tc_bps=TC_BPS,
                )
                met = compute_performance_metrics(res, use_net=True, benchmark_ret=spy_mret)
                met["Top_N"] = n
                met["Opt_Method"] = m
                met["Ranking"] = ranking_mode
                sens_rows.append(met)
    sens_df = pd.DataFrame(sens_rows)
    sens_df.to_csv(TABLES_DIR / "05_sensitivity_topn_opt.csv", index=False)
    plot_sensitivity_grid(sens_df)

    # Lookback sensitivity for Top-4 ERC (VolAdj)
    lb_rows = []
    for lb in [1, 3, 6, 9, 12, "multi"]:
        res = run_topn_tsmom_strategy(
            daily_ret, monthly_ret, monthly_rf, monthly_vol, ALL_INVESTABLE, START_DATE,
            top_n=4, lookback=lb, ranking_mode="vol_adj", opt_method="ERC",
            tsmom_filter=True, tc_bps=TC_BPS, name=f"Top-4 ERC (k={lb})",
        )
        met = compute_performance_metrics(res, use_net=True, benchmark_ret=spy_mret)
        met["Lookback"] = str(lb)
        lb_rows.append(met)
    lb_df = pd.DataFrame(lb_rows)
    lb_df.to_csv(TABLES_DIR / "06_lookback_sensitivity.csv", index=False)

    # Subsample robustness check (2008-02 to 2026-11: all 5 bond ETFs live)
    sub_list = [
        run_static_benchmark(monthly_ret, monthly_rf, {"SPY": 1.0}, SUBSAMPLE_START, "SPY (S&P 500)", tc_bps=0.0),
        run_static_benchmark(monthly_ret, monthly_rf, {"SPY": 0.6, "IEF": 0.4}, SUBSAMPLE_START, "60/40 (SPY/IEF)", tc_bps=TC_BPS),
        run_paper_tsmom_factor(
            monthly_ret, monthly_rf, monthly_vol, ALL_INVESTABLE, SUBSAMPLE_START,
            lookback=12, asset_target_vol=0.40, portfolio_target_vol=0.12, long_only=False, tc_bps=TC_BPS,
        ),
        *[
            run_topn_tsmom_strategy(
                daily_ret, monthly_ret, monthly_rf, monthly_vol, ALL_INVESTABLE, SUBSAMPLE_START,
                top_n=4, lookback=12, ranking_mode="vol_adj", opt_method=m,
                tsmom_filter=True, tc_bps=TC_BPS, name=f"Top-4 TSMOM ({m}, VolAdj)",
            )
            for m in opt_methods
        ],
    ]
    sub_spy = sub_list[0].monthly_returns_net
    sub_df = pd.DataFrame([compute_performance_metrics(r, use_net=True, benchmark_ret=sub_spy) for r in sub_list])
    sub_df.to_csv(TABLES_DIR / "07_subsample_2008_2026.csv", index=False)

    # ------------------------------------------------------------------
    # 4. Crisis Stress Tests & Latest Live Signal Snapshot
    # ------------------------------------------------------------------
    print("[6/6] Running crisis period stress tests & latest signal snapshot...")
    regimes = {
        "2008 GFC\n(07/11–09/03)": ("2007-11-01", "2009-03-31"),
        "2011 Euro/US Debt\n(11/05–11/09)": ("2011-05-01", "2011-09-30"),
        "2020 COVID Crash\n(20/02–20/03)": ("2020-02-01", "2020-03-31"),
        "2022 Rate Hikes\n(22/01–22/12)": ("2022-01-01", "2022-12-31"),
    }
    crisis_rows = []
    for res in [
        spy_bench,
        b6040,
        paper_ls_12,
        top4_voladj["EW"],
        top4_voladj["InvVol"],
        top4_voladj["ERC"],
        top4_voladj["MinVar"],
        top4_voladj["MaxSharpe"],
        top4_raw["ERC"],
    ]:
        row = {"Strategy": res.name}
        r = res.monthly_returns_net
        for lbl, (s, e) in regimes.items():
            sub_r = r.loc[s:e]
            row[lbl.replace("\n", " ")] = float((1.0 + sub_r).prod() - 1.0)
        crisis_rows.append(row)
    crisis_df = pd.DataFrame(crisis_rows)
    crisis_df.to_csv(TABLES_DIR / "08_crisis_periods.csv", index=False)
    plot_crisis_comparison(crisis_df)

    # Latest actionable signal snapshot as of last month-end in data
    cum12 = compute_lookback_excess_return(monthly_ret[ALL_INVESTABLE], monthly_rf, lookback=12)
    last_dt = cum12.dropna(how="all").index[-1]
    snap = pd.DataFrame(
        {
            "Ticker": ALL_INVESTABLE,
            "Category": ["Sector" if t in SECTOR_ETFS else "Bond" for t in ALL_INVESTABLE],
            "12M_Excess_Ret": cum12.loc[last_dt].values,
            "ExAnte_Vol_EWMA": monthly_vol[ALL_INVESTABLE].loc[last_dt].values,
        }
    )
    snap["VolAdj_Score"] = snap["12M_Excess_Ret"] / snap["ExAnte_Vol_EWMA"]
    snap["TSMOM_Signal"] = np.where(snap["12M_Excess_Ret"] > 0, "LONG (+1)", "CASH/SHORT (-1)")
    snap = snap.sort_values("VolAdj_Score", ascending=False).reset_index(drop=True)
    snap["Rank_VolAdj"] = np.arange(1, len(snap) + 1)
    snap["As_Of_Date"] = last_dt.strftime("%Y-%m-%d")
    snap.to_csv(TABLES_DIR / "09_latest_signal_snapshot.csv", index=False)

    # Print console summary
    print("\n" + "=" * 95)
    print("MAIN STRATEGY PERFORMANCE SUMMARY (2004-01 to 2026-11, Net of 10 bps TC)")
    print("=" * 95)
    disp_cols = ["Strategy", "CAGR", "Ann_Vol", "Sharpe", "Sortino", "MaxDD", "Calmar", "Ann_Turnover", "Avg_Cash", "Beta_vs_SPY"]
    disp = summary_df[disp_cols].copy()
    for c in ["CAGR", "Ann_Vol", "MaxDD", "Ann_Turnover", "Avg_Cash"]:
        disp[c] = disp[c].map(lambda x: f"{x*100:6.2f}%")
    for c in ["Sharpe", "Sortino", "Calmar", "Beta_vs_SPY"]:
        disp[c] = disp[c].map(lambda x: f"{x:6.2f}")
    print(disp.to_string(index=False))

    print("\n" + "=" * 95)
    print(f"LATEST SIGNAL SNAPSHOT (As of {last_dt.strftime('%Y-%m-%d')})")
    print("=" * 95)
    print(snap[["Rank_VolAdj", "Ticker", "Category", "12M_Excess_Ret", "ExAnte_Vol_EWMA", "VolAdj_Score", "TSMOM_Signal"]].to_string(index=False))
    print("\nAll tables and figures saved successfully!")


if __name__ == "__main__":
    main()
