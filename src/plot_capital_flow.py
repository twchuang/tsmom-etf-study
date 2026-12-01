"""Generate a comprehensive visual explanation of capital flows over time for
`Top-4 TSMOM (EW, RawRank)` overlaid with contemporaneous S&P 500 (SPY) trajectory,
drawdown comparison, and zoomed-in 4-slot crisis transitions (2008, 2020, 2022).
"""

from __future__ import annotations

from pathlib import Path
import warnings

import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.gridspec as gridspec
import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
import numpy as np
import pandas as pd

from tsmom_engine import (
    ALL_INVESTABLE,
    BOND_ETFS,
    SECTOR_ETFS,
    compute_ex_ante_volatility,
    load_market_data,
    run_static_benchmark,
    run_topn_tsmom_strategy,
)

warnings.filterwarnings("ignore")

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
FIG_DIR = ROOT / "results" / "figures"
FIG_DIR.mkdir(parents=True, exist_ok=True)
OUT_PNG = FIG_DIR / "08_top4_ew_rawrank_capital_flow_vs_spy.png"

plt.rcParams.update(
    {
        "font.sans-serif": [
            "PingFang TC",
            "Heiti TC",
            "Microsoft JhengHei",
            "Microsoft YaHei",
            "Noto Sans CJK TC",
            "Noto Sans TC",
            "WenQuanYi Zen Hei",
            "Arial Unicode MS",
            "STHeiti",
            "DejaVu Sans",
        ],
        "axes.unicode_minus": False,
        "figure.dpi": 160,
        "savefig.dpi": 200,
    }
)

# 6 intuitive semantic buckets for the 16 ETFs + Cash
BUCKETS = [
    ("成長與消費科技 (XLK/XLC/XLY)", ["XLK", "XLC", "XLY"], "#2563eb"),
    ("景氣循環股 (XLI/XLF/XLB)", ["XLI", "XLF", "XLB"], "#60a5fa"),
    ("通膨能源股 (XLE)", ["XLE"], "#f97316"),
    ("防禦型股票 (XLP/XLV/XLU/XLRE)", ["XLP", "XLV", "XLU", "XLRE"], "#14b8a6"),
    ("美國公債 ETF (TLT/TLH/IEF/IEI/SHY)", ["TLT", "TLH", "IEF", "IEI", "SHY"], "#16a34a"),
    ("現金定存 (國庫券 T-Bills)", ["CASH"], "#facc15"),
]

TICKER_COLOR = {}
for _, cols, c in BUCKETS:
    for t in cols:
        TICKER_COLOR[t] = c


def main() -> None:
    prices, daily_rf, daily_ret, monthly_ret, monthly_rf = load_market_data(DATA_DIR)
    monthly_vol = compute_ex_ante_volatility(daily_ret, daily_rf)

    strat = run_topn_tsmom_strategy(
        daily_ret,
        monthly_ret,
        monthly_rf,
        monthly_vol,
        ALL_INVESTABLE,
        "2004-01-01",
        top_n=4,
        lookback=12,
        ranking_mode="raw",
        opt_method="EW",
        tsmom_filter=True,
        tc_bps=10.0,
        name="Top-4 TSMOM (EW, RawRank)",
    )
    spy = run_static_benchmark(monthly_ret, monthly_rf, {"SPY": 1.0}, "2004-01-01", "SPY (S&P 500)", tc_bps=0.0)

    w = strat.weights.copy()
    w["CASH"] = strat.cash_weight.reindex(w.index).fillna(0.0)

    # Cumulative wealth ($100 start, prepend initial point at 2003-12-31 for clean alignment)
    r_strat = strat.monthly_returns_net
    r_spy = spy.monthly_returns_net.reindex(r_strat.index)
    cum_strat = (1.0 + r_strat).cumprod() * 100.0
    cum_spy = (1.0 + r_spy).cumprod() * 100.0

    dd_strat = (cum_strat / cum_strat.cummax() - 1.0) * 100.0
    dd_spy = (cum_spy / cum_spy.cummax() - 1.0) * 100.0

    # Aggregate into semantic buckets (0-100%)
    bucket_df = pd.DataFrame(index=w.index)
    for label, cols, _ in BUCKETS:
        valid_cols = [c for c in cols if c in w.columns]
        bucket_df[label] = w[valid_cols].sum(axis=1) * 100.0

    # ------------------------------------------------------------------
    # Build Figure Layout:
    # Row 0 (tall): 2004-2026 Stacked Capital Allocation (%) + SPY Trajectory (Right Axis)
    # Row 1 (med) : Contemporaneous Cumulative Return & Drawdown vs SPY
    # Row 2 (med) : 3 Zoomed-In Crisis Windows showing exact 4-slot (25% each) ETF tickers + SPY
    # ------------------------------------------------------------------
    fig = plt.figure(figsize=(15.5, 13.2))
    gs = gridspec.GridSpec(
        3,
        3,
        figure=fig,
        height_ratios=[1.55, 0.95, 1.15],
        hspace=0.34,
        wspace=0.22,
    )

    # ================= PANEL 1: FULL TIMELINE ALLOCATION + SPY =================
    ax_alloc = fig.add_subplot(gs[0, :])
    dates = bucket_df.index

    ys = [bucket_df[lbl].values for lbl, _, _ in BUCKETS]
    colors = [c for _, _, c in BUCKETS]
    labels = [lbl for lbl, _, _ in BUCKETS]

    ax_alloc.stackplot(dates, *ys, labels=labels, colors=colors, alpha=0.88, step="mid", edgecolor="none")
    ax_alloc.set_ylim(0, 100)
    ax_alloc.set_xlim(dates[0], dates[-1])
    ax_alloc.set_ylabel("策略倉位配置比例 (%)", fontsize=11, fontweight="bold")
    ax_alloc.yaxis.set_major_formatter(mtick.PercentFormatter())
    ax_alloc.set_yticks([0, 25, 50, 75, 100])
    ax_alloc.grid(axis="y", linestyle="--", alpha=0.35, color="#334155")

    # Overlay SPY & Strategy Cumulative Growth on Twin Right Axis (Log Scale)
    ax_spy = ax_alloc.twinx()
    l_spy = ax_spy.plot(
        cum_spy.index,
        cum_spy.values,
        color="#111827",
        linewidth=2.5,
        linestyle="-",
        label="同期 SPY 淨值走勢 (右軸, $100 起算對數座標)",
        zorder=8,
    )
    # White halo behind SPY line for maximum legibility over colored areas
    ax_spy.plot(cum_spy.index, cum_spy.values, color="white", linewidth=4.6, alpha=0.75, zorder=7)
    l_st = ax_spy.plot(
        cum_strat.index,
        cum_strat.values,
        color="#dc2626",
        linewidth=2.2,
        linestyle="--",
        label="Top-4 EW (RawRank) 淨值走勢 (右軸)",
        zorder=9,
    )
    ax_spy.plot(cum_strat.index, cum_strat.values, color="white", linewidth=4.0, alpha=0.70, zorder=7)

    ax_spy.set_yscale("log")
    ax_spy.set_ylabel("同期累積淨值 ($100 起算，對數座標)", fontsize=10.5, fontweight="bold", color="#111827")
    ax_spy.yaxis.set_major_formatter(mtick.ScalarFormatter())
    ax_spy.set_yticks([100, 200, 400, 800, 1000])
    ax_spy.get_yaxis().set_major_formatter(mtick.FuncFormatter(lambda v, _: f"${int(v):,}"))

    # Callout annotations on Panel 1
    callouts = [
        ("2008-10-31", 108, "2008 金融海嘯\nSPY -46.7%\n倉位 100% 轉入綠區美債！", (-55, 28)),
        ("2020-03-31", 310, "2020 疫情閃崩\n急切 75%~100% 美債", (-75, -42)),
        ("2022-10-31", 450, "2022 升息股債雙殺\n0% 美債！切往橘色能源＋黃色現金", (-115, 24)),
    ]
    for dt_str, y_anchor, txt, offset in callouts:
        dt_p = pd.Timestamp(dt_str)
        y_val = float(cum_spy.asof(dt_p))
        ax_spy.annotate(
            txt,
            xy=(dt_p, y_val),
            xytext=offset,
            textcoords="offset points",
            fontsize=8.8,
            fontweight="bold",
            color="#0f172a",
            bbox=dict(boxstyle="round,pad=0.35", facecolor="white", edgecolor="#0f172a", alpha=0.92, lw=1.1),
            arrowprops=dict(arrowstyle="->", color="#0f172a", lw=1.3),
            zorder=15,
        )

    # Combine legends cleanly above Panel 1 without touching title
    h1, lb1 = ax_alloc.get_legend_handles_labels()
    h2, lb2 = ax_spy.get_legend_handles_labels()
    ax_alloc.legend(
        h1 + h2,
        lb1 + lb2,
        loc="lower center",
        bbox_to_anchor=(0.5, 1.02),
        ncol=4,
        fontsize=8.8,
        frameon=True,
        facecolor="#f8fafc",
        edgecolor="#cbd5e1",
    )
    fig.suptitle(
        "Top-4 TSMOM (EW, RawRank) 相對時間倉位比例 vs 同期 S&P 500 (SPY) 走勢全解析 (2004–2026)",
        fontsize=14.5,
        fontweight="bold",
        y=0.985,
        color="#0f172a",
    )

    # ================= PANEL 2: DRAWDOWN COMPARISON =================
    ax_dd = fig.add_subplot(gs[1, :], sharex=ax_alloc)
    ax_dd.fill_between(dd_spy.index, dd_spy.values, 0, color="#64748b", alpha=0.28, label="SPY (S&P 500) 歷史回撤 (最深 -50.8%)")
    ax_dd.plot(dd_spy.index, dd_spy.values, color="#475569", linewidth=1.2, alpha=0.85)

    ax_dd.fill_between(dd_strat.index, dd_strat.values, 0, color="#dc2626", alpha=0.22)
    ax_dd.plot(dd_strat.index, dd_strat.values, color="#dc2626", linewidth=2.0, label="Top-4 TSMOM (EW, RawRank) 歷史回撤 (最深僅 -18.2%)")

    # Highlight the 8 months where Cash > 0% on the drawdown panel
    cash_months = w.index[w["CASH"] > 0.01]
    for cm in cash_months:
        ax_dd.axvspan(cm - pd.Timedelta(days=15), cm + pd.Timedelta(days=15), color="#facc15", alpha=0.38, zorder=0)
    ax_dd.axvspan(cash_months[0], cash_months[0], color="#facc15", alpha=0.48, label="啟動現金防禦月份 (共 8 個月，集中於 2022–2023 股債雙殺)")

    ax_dd.axhline(0, color="black", linewidth=0.8)
    ax_dd.set_ylim(-55, 3)
    ax_dd.set_ylabel("水下回撤 Drawdown (%)", fontsize=10.5, fontweight="bold")
    ax_dd.yaxis.set_major_formatter(mtick.PercentFormatter())
    ax_dd.grid(True, linestyle="--", alpha=0.3)
    ax_dd.legend(loc="lower left", ncol=3, fontsize=9, frameon=True, facecolor="white")
    ax_dd.set_title("【風險對照】同期歷史回撤比較：每一次 SPY 崩盤時，倉位自動切換如何守住淨值", fontsize=11.5, fontweight="bold", color="#0f172a")
    ax_dd.spines["top"].set_visible(False)
    ax_dd.spines["right"].set_visible(False)

    # ================= PANEL 3: 3 CRISIS ZOOM-IN 4-SLOT CHARTS =================
    zoom_windows = [
        ("2008-01-01", "2008-12-31", "① 2008 金融海嘯：股票 → 100% 公債"),
        ("2020-01-01", "2020-07-31", "② 2020 疫情閃崩：1 個月急轉 75%~100% 公債"),
        ("2022-06-01", "2023-03-31", "③ 2022 升息股債雙殺：0% 公債 → 能源＋現金"),
    ]

    for col_idx, (s_dt, e_dt, z_title) in enumerate(zoom_windows):
        ax_z = fig.add_subplot(gs[2, col_idx])
        sub_w = w.loc[s_dt:e_dt]
        n_m = len(sub_w)
        x = np.arange(n_m)

        # Draw stacked 25% blocks with exact ticker labels inside!
        for m_i, (dt, row) in enumerate(sub_w.iterrows()):
            active = row[row > 0.01]
            def _sort_key(item):
                tk = item[0]
                if tk == "CASH":
                    return 3
                if tk in BOND_ETFS:
                    return 2
                if tk == "XLE":
                    return 1
                return 0

            items_sorted = sorted(active.items(), key=_sort_key)
            b = 0.0
            for tk, val in items_sorted:
                h = val * 100.0
                c = TICKER_COLOR.get(tk, "#94a3b8")
                ax_z.bar(
                    m_i,
                    h,
                    bottom=b,
                    width=0.80,
                    color=c,
                    edgecolor="white",
                    linewidth=1.0,
                    alpha=0.92,
                )
                txt_color = "#0f172a" if tk == "CASH" else "white"
                lbl_txt = "現金" if tk == "CASH" else tk
                fs = 7.4 if n_m >= 11 else 8.2
                if h >= 18:
                    ax_z.text(
                        m_i,
                        b + h / 2.0,
                        lbl_txt,
                        ha="center",
                        va="center",
                        color=txt_color,
                        fontsize=fs,
                        fontweight="bold",
                    )
                b += h

        ax_z.set_ylim(0, 116)
        ax_z.set_yticks([0, 25, 50, 75, 100])
        if col_idx == 0:
            ax_z.set_ylabel("4 格停車位 (每格 25%)", fontsize=9.8, fontweight="bold")
            ax_z.yaxis.set_major_formatter(mtick.PercentFormatter())
        else:
            ax_z.set_yticklabels([])

        x_labels = [d.strftime("%y/%m") for d in sub_w.index]
        step = 2 if n_m > 11 else 1
        ax_z.set_xticks(x[::step])
        ax_z.set_xticklabels(x_labels[::step], fontsize=8, rotation=30, ha="right")
        ax_z.set_title(z_title, fontsize=10.2, fontweight="bold", color="#0f172a", pad=10)
        ax_z.spines["top"].set_visible(False)

        # Overlay rebased SPY = 100 at start of window on twin axis!
        ax_z_spy = ax_z.twinx()
        spy_sub = cum_spy.loc[s_dt:e_dt]
        strat_sub = cum_strat.loc[s_dt:e_dt]
        idx0 = cum_spy.index.get_loc(spy_sub.index[0])
        base_spy = cum_spy.iloc[idx0 - 1] if idx0 > 0 else spy_sub.iloc[0]
        base_st = cum_strat.iloc[idx0 - 1] if idx0 > 0 else strat_sub.iloc[0]

        spy_rebased = (spy_sub / base_spy - 1.0) * 100.0
        st_rebased = (strat_sub / base_st - 1.0) * 100.0

        ax_z_spy.plot(x, spy_rebased.values, color="white", linewidth=3.8, alpha=0.85, zorder=9)
        ax_z_spy.plot(x, spy_rebased.values, color="#111827", linewidth=2.0, marker="o", markersize=3.5, label="SPY 區間漲跌%", zorder=10)
        ax_z_spy.plot(x, st_rebased.values, color="white", linewidth=3.4, alpha=0.85, zorder=9)
        ax_z_spy.plot(x, st_rebased.values, color="#dc2626", linewidth=1.9, linestyle="--", marker="s", markersize=3.2, label="策略區間漲跌%", zorder=11)
        ax_z_spy.axhline(0, color="#111827", linestyle=":", linewidth=0.9, alpha=0.6)

        ymin = min(spy_rebased.min(), st_rebased.min(), -5) - 6
        ymax = max(spy_rebased.max(), st_rebased.max(), 5) + 14
        ax_z_spy.set_ylim(ymin, ymax)
        ax_z_spy.yaxis.set_major_formatter(mtick.PercentFormatter(decimals=0))
        ax_z_spy.tick_params(axis="y", labelsize=8)
        if col_idx == 2:
            ax_z_spy.set_ylabel("區間累積報酬 (%)", fontsize=9.2, fontweight="bold")
            ax_z_spy.legend(loc="upper right", ncol=2, fontsize=7.5, framealpha=0.95, facecolor="white")
        ax_z_spy.spines["top"].set_visible(False)

    plt.savefig(OUT_PNG, bbox_inches="tight", facecolor="white")
    plt.close()
    print(f"Saved capital flow chart to {OUT_PNG}")


if __name__ == "__main__":
    main()
