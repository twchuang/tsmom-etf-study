"""Core implementation of Moskowitz, Ooi, & Pedersen (2012) Time Series Momentum
and extensions for US Sector & Treasury ETF Top-N Momentum + Portfolio Optimization.

Strictly enforces point-in-time (no look-ahead) alignment:
- Signals and covariance/volatility estimates are computed using data up through month-end t.
- Portfolio weights determined at month-end t are held during month t+1.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
from scipy.optimize import minimize

SECTOR_ETFS = ["XLB", "XLE", "XLF", "XLI", "XLK", "XLP", "XLU", "XLV", "XLY", "XLRE", "XLC"]
BOND_ETFS = ["SHY", "IEI", "IEF", "TLH", "TLT"]  # Duration-bearing Treasury ladder (1-3Y to 20+Y)
ALL_INVESTABLE = SECTOR_ETFS + BOND_ETFS
CASH_PROXY = "SHV"

ANNUAL_DAYS = 261  # Paper Eq. (1) uses 261 trading days/year
EWMA_COM = 60      # Paper Section 2.4: center of mass = 60 days (delta = 60/61)


@dataclass
class BacktestResult:
    name: str
    monthly_returns_gross: pd.Series
    monthly_returns_net: pd.Series
    monthly_rf: pd.Series
    weights: pd.DataFrame          # Month-end target weights (index = formation month t, applied to t+1)
    turnover: pd.Series            # Monthly one-way turnover
    cash_weight: pd.Series         # Monthly cash allocation


def load_market_data(data_dir: Path) -> Tuple[pd.DataFrame, pd.Series, pd.DataFrame, pd.Series, pd.Series]:
    """Load daily adjusted prices, daily risk-free returns, monthly returns, and monthly RF."""
    prices = pd.read_csv(data_dir / "etf_adj_close.csv", index_col=0, parse_dates=True).sort_index()
    rf_yield = pd.read_csv(data_dir / "rf_irx.csv", index_col=0, parse_dates=True).iloc[:, 0].sort_index()

    # Daily simple returns
    daily_ret = prices.pct_change(fill_method=None)

    # Convert annualized 13-week T-bill yield (%) to daily risk-free return (floored at 0)
    rf_annual = (rf_yield.reindex(prices.index).ffill().bfill() / 100.0).clip(lower=0.0)
    daily_rf = (1.0 + rf_annual) ** (1.0 / 252.0) - 1.0

    # Month-end prices and monthly simple returns (ME = month-end)
    monthly_prices = prices.resample("ME").last()
    monthly_ret = monthly_prices.pct_change(fill_method=None)

    # Compounded monthly risk-free return
    monthly_rf = (1.0 + daily_rf).resample("ME").prod() - 1.0
    monthly_rf = monthly_rf.reindex(monthly_ret.index).ffill().fillna(0.0)

    return prices, daily_rf, daily_ret, monthly_ret, monthly_rf


def compute_ex_ante_volatility(daily_ret: pd.DataFrame, daily_rf: pd.Series) -> pd.DataFrame:
    """Compute Paper Eq. (1) annualized ex-ante volatility using EWMA with CoM = 60 days.

    sigma_t^2 = 261 * sum_{i=0}^{inf} (1 - delta) * delta^i * (r_{t-1-i} - r_bar_t)^2
    where delta / (1 - delta) = 60  =>  delta = 60/61, alpha = 1/61.

    In pandas, ewm(com=60).var(bias=False) uses alpha = 1 / (1 + 60) = 1/61.
    We sample at month-end t so sigma_t uses only daily returns up through month-end t,
    and apply it to month t+1 returns (zero look-ahead bias).
    """
    daily_excess = daily_ret.sub(daily_rf, axis=0)
    daily_var = daily_excess.ewm(com=EWMA_COM, min_periods=60).var(bias=False)
    ann_vol = np.sqrt(ANNUAL_DAYS * daily_var)
    monthly_vol = ann_vol.resample("ME").last()
    return monthly_vol


def compute_lookback_excess_return(
    monthly_ret: pd.DataFrame,
    monthly_rf: pd.Series,
    lookback: int,
    skip_recent: int = 0,
) -> pd.DataFrame:
    """Compounded cumulative excess return over past `lookback` months up to month t.
    Returns NaN if any month in the lookback window is missing (strict inception check).
    """
    gross_asset = (1.0 + monthly_ret).rolling(window=lookback, min_periods=lookback).apply(np.prod, raw=True) - 1.0
    gross_rf = (1.0 + monthly_rf).rolling(window=lookback, min_periods=lookback).apply(np.prod, raw=True) - 1.0
    excess_cum = gross_asset.sub(gross_rf, axis=0)
    if skip_recent > 0:
        excess_cum = excess_cum.shift(skip_recent)
    return excess_cum


def compute_multi_horizon_score(
    monthly_ret: pd.DataFrame,
    monthly_rf: pd.Series,
    monthly_vol: pd.DataFrame,
    horizons: Tuple[int, ...] = (3, 6, 12),
    vol_adjusted: bool = True,
) -> pd.DataFrame:
    """Average momentum score across multiple lookback horizons (e.g., 3, 6, 12 months)."""
    scores = []
    for k in horizons:
        cum_ex = compute_lookback_excess_return(monthly_ret, monthly_rf, lookback=k)
        # Annualize for comparability across horizons
        ann_ex = (1.0 + cum_ex).clip(lower=1e-6) ** (12.0 / k) - 1.0
        if vol_adjusted:
            s = ann_ex / monthly_vol.clip(lower=0.01)
        else:
            s = ann_ex
        scores.append(s)
    # Require longest horizon to exist (strictly point-in-time)
    avg_score = sum(scores) / len(scores)
    return avg_score


# ---------------------------------------------------------------------------
# Paper Replication Functions (Sections 3 & 4)
# ---------------------------------------------------------------------------

def run_pooled_lag_regressions(
    monthly_ret: pd.DataFrame,
    monthly_rf: pd.Series,
    monthly_vol: pd.DataFrame,
    tickers: List[str],
    start_date: str,
    max_lag: int = 36,
) -> pd.DataFrame:
    """Replicate Paper Eq. (2) & Eq. (3) pooled panel regressions with month-clustered SEs.

    Eq. (2): r_t^s / sigma_{t-1}^s = alpha + beta_h * (r_{t-h}^s / sigma_{t-h-1}^s) + eps
    Eq. (3): r_t^s / sigma_{t-1}^s = alpha + beta_h * sign(r_{t-h}^s) + eps
    """
    ex_ret = monthly_ret[tickers].sub(monthly_rf, axis=0)
    vol_lag = monthly_vol[tickers].shift(1)
    y_df = (ex_ret / vol_lag).loc[start_date:]

    rows = []
    for h in range(1, max_lag + 1):
        x_ret_df = (ex_ret.shift(h) / vol_lag.shift(h)).loc[start_date:]
        x_sign_df = np.sign(ex_ret.shift(h)).loc[start_date:]

        for spec, x_df in [("scaled_return", x_ret_df), ("sign", x_sign_df)]:
            stacked = pd.DataFrame({"y": y_df.stack(), "x": x_df.stack()}).dropna()
            if len(stacked) < 30:
                rows.append({"lag": h, "spec": spec, "beta": np.nan, "t_stat": np.nan, "n_obs": len(stacked)})
                continue

            dates = stacked.index.get_level_values(0)
            y = stacked["y"].values
            x = stacked["x"].values
            X = np.column_stack([np.ones(len(x)), x])
            XtX_inv = np.linalg.inv(X.T @ X)
            beta_hat = XtX_inv @ (X.T @ y)
            resid = y - X @ beta_hat

            # Cluster-robust variance by month (Paper Section 3.1)
            df_u = pd.DataFrame({"u0": X[:, 0] * resid, "u1": X[:, 1] * resid, "date": dates})
            cluster_sums = df_u.groupby("date")[["u0", "u1"]].sum().values
            G = len(cluster_sums)
            N = len(y)
            K = 2
            meat = cluster_sums.T @ cluster_sums
            dof_adj = (G / (G - 1)) * ((N - 1) / (N - K))
            cov_cl = dof_adj * (XtX_inv @ meat @ XtX_inv)
            se_beta = np.sqrt(cov_cl[1, 1])
            t_stat = beta_hat[1] / se_beta if se_beta > 0 else np.nan

            rows.append(
                {
                    "lag": h,
                    "spec": spec,
                    "beta": float(beta_hat[1]),
                    "t_stat": float(t_stat),
                    "n_obs": int(N),
                }
            )
    return pd.DataFrame(rows)


def run_single_etf_tsmom_table(
    monthly_ret: pd.DataFrame,
    monthly_rf: pd.Series,
    monthly_vol: pd.DataFrame,
    tickers: List[str],
    start_date: str,
    lookback: int = 12,
    target_vol: float = 0.40,
) -> pd.DataFrame:
    """Replicate Paper Fig. 2 per-instrument 12M TSMOM Sharpe ratios & alpha vs passive long."""
    ex_ret = monthly_ret[tickers].sub(monthly_rf, axis=0)
    cum_ex = compute_lookback_excess_return(monthly_ret[tickers], monthly_rf, lookback=lookback)

    rows = []
    for t in tickers:
        sig = np.sign(cum_ex[t].shift(1))
        vol = monthly_vol[t].shift(1)
        r_ex = ex_ret[t]

        df = pd.DataFrame({"r_ex": r_ex, "sig": sig, "vol": vol}).dropna()
        df = df.loc[start_date:]
        if len(df) < 12:
            continue

        scale = target_vol / df["vol"]
        r_tsmom_ls = df["sig"] * scale * df["r_ex"]
        r_tsmom_lo = (df["sig"] > 0).astype(float) * scale * df["r_ex"]
        r_passive_scaled = scale * df["r_ex"]
        r_passive_raw = df["r_ex"]

        # Regress TSMOM L/S on always-long vol-scaled (Paper Section 4.1)
        X = np.column_stack([np.ones(len(df)), r_passive_scaled.values])
        b = np.linalg.lstsq(X, r_tsmom_ls.values, rcond=None)[0]
        resid = r_tsmom_ls.values - X @ b
        s2 = np.sum(resid ** 2) / (len(df) - 2)
        se_alpha = np.sqrt(s2 * np.linalg.inv(X.T @ X)[0, 0])
        alpha_ann = b[0] * 12.0
        alpha_t = b[0] / se_alpha if se_alpha > 0 else np.nan

        def _sharpe(s: pd.Series) -> float:
            return float(s.mean() / s.std(ddof=1) * np.sqrt(12)) if s.std(ddof=1) > 0 else np.nan

        def _tstat(s: pd.Series) -> float:
            return float(s.mean() / (s.std(ddof=1) / np.sqrt(len(s)))) if s.std(ddof=1) > 0 else np.nan

        rows.append(
            {
                "Ticker": t,
                "Category": "Sector" if t in SECTOR_ETFS else "Bond",
                "Months": len(df),
                "Raw_Ann_Excess_Ret": float(r_passive_raw.mean() * 12),
                "Raw_Ann_Vol": float(r_passive_raw.std(ddof=1) * np.sqrt(12)),
                "BuyHold_Sharpe": _sharpe(r_passive_raw),
                "TSMOM_LS_Sharpe": _sharpe(r_tsmom_ls),
                "TSMOM_LS_tStat": _tstat(r_tsmom_ls),
                "TSMOM_LO_Sharpe": _sharpe(r_tsmom_lo),
                "Alpha_vs_Long_Ann": float(alpha_ann),
                "Alpha_tStat": float(alpha_t),
                "Pct_Long_Months": float((df["sig"] > 0).mean()),
            }
        )
    return pd.DataFrame(rows)


def run_lookback_holding_grid(
    monthly_ret: pd.DataFrame,
    monthly_rf: pd.Series,
    monthly_vol: pd.DataFrame,
    tickers: List[str],
    start_date: str,
    lookbacks: List[int] = [1, 3, 6, 9, 12, 24],
    holdings: List[int] = [1, 3, 6, 12],
    target_vol: float = 0.40,
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """Replicate Paper Section 3.2 / Table 2 Jegadeesh-Titman overlapping (k, h) grid."""
    ex_ret = monthly_ret[tickers].sub(monthly_rf, axis=0)
    vol_lag = monthly_vol[tickers].shift(1)

    sharpe_grid = pd.DataFrame(index=lookbacks, columns=holdings, dtype=float)
    tstat_grid = pd.DataFrame(index=lookbacks, columns=holdings, dtype=float)

    for k in lookbacks:
        cum_ex = compute_lookback_excess_return(monthly_ret[tickers], monthly_rf, lookback=k)
        sig_base = np.sign(cum_ex)
        for h in holdings:
            # Active portfolio average across lags 1..h (Paper Section 3.2)
            active_signals = sum(sig_base.shift(j) for j in range(1, h + 1)) / float(h)
            # Note: require valid vol_lag and active signal
            strat_asset_ret = active_signals * (target_vol / vol_lag) * ex_ret
            port_ret = strat_asset_ret.mean(axis=1).loc[start_date:].dropna()
            if len(port_ret) > 12 and port_ret.std(ddof=1) > 0:
                sharpe_grid.loc[k, h] = port_ret.mean() / port_ret.std(ddof=1) * np.sqrt(12)
                tstat_grid.loc[k, h] = port_ret.mean() / (port_ret.std(ddof=1) / np.sqrt(len(port_ret)))

    sharpe_grid.index.name = "Lookback_M"
    tstat_grid.index.name = "Lookback_M"
    return sharpe_grid, tstat_grid


def run_paper_tsmom_factor(
    monthly_ret: pd.DataFrame,
    monthly_rf: pd.Series,
    monthly_vol: pd.DataFrame,
    tickers: List[str],
    start_date: str,
    lookback: int = 12,
    asset_target_vol: float = 0.40,
    portfolio_target_vol: Optional[float] = None,
    long_only: bool = False,
    tc_bps: float = 10.0,
) -> BacktestResult:
    """Replicate Paper Eq. (5) Diversified TSMOM portfolio (Long/Short or Long-Only).

    If portfolio_target_vol is provided (e.g. 0.12), scales positions ex-ante using trailing
    12-month realized volatility of the unscaled TSMOM portfolio (capped at 2.5x) for fair comparison.
    """
    ex_ret = monthly_ret[tickers].sub(monthly_rf, axis=0)
    cum_ex = compute_lookback_excess_return(monthly_ret[tickers], monthly_rf, lookback=lookback)

    all_dates = monthly_ret.loc[start_date:].index
    # Month t weights apply to month t+1; let's compute target weights at formation month t-1 for return month t
    weight_records = {}
    gross_rets = []
    net_rets = []
    turnovers = []
    cash_weights = []

    prev_w = pd.Series(0.0, index=tickers)
    raw_port_hist: List[float] = []

    for dt in all_dates:
        idx = monthly_ret.index.get_loc(dt)
        if idx == 0:
            continue
        prev_dt = monthly_ret.index[idx - 1]

        c_prev = cum_ex.loc[prev_dt]
        v_prev = monthly_vol[tickers].loc[prev_dt]
        valid = c_prev.notna() & v_prev.notna() & (v_prev > 0) & monthly_ret[tickers].loc[dt].notna()

        w = pd.Series(0.0, index=tickers)
        n_valid = int(valid.sum())
        if n_valid > 0:
            sig = np.sign(c_prev[valid])
            if long_only:
                sig = (sig > 0).astype(float)
            raw_w = (1.0 / n_valid) * sig * (asset_target_vol / v_prev[valid])
            if long_only:
                # For unlevered long-only ETF implementation, cap sum of weights at 1.0
                gross_sum = raw_w.sum()
                if gross_sum > 1.0:
                    raw_w = raw_w / gross_sum
            elif portfolio_target_vol is not None:
                # Ex-ante scale so portfolio matches target vol (e.g. 12% like Paper Section 4.1)
                if len(raw_port_hist) >= 12:
                    est_vol = float(np.std(raw_port_hist[-36:], ddof=1) * np.sqrt(12))
                    if est_vol > 0.01:
                        scaler = min(portfolio_target_vol / est_vol, 2.0)
                        raw_w = raw_w * scaler
                else:
                    # Initial heuristic scaler before 12m realized history (paper 40% per asset -> ~12% across 58, ~24% across 16)
                    raw_w = raw_w * (portfolio_target_vol / 0.25)
            w.loc[valid.index[valid]] = raw_w

        # Compute realized raw unscaled return for vol targeting history
        r_ex_t = ex_ret.loc[dt].fillna(0.0)
        rf_t = float(monthly_rf.loc[dt])
        if n_valid > 0:
            sig_u = np.sign(c_prev[valid])
            raw_u_ret = float(((1.0 / n_valid) * sig_u * (asset_target_vol / v_prev[valid]) * r_ex_t[valid]).sum())
            raw_port_hist.append(raw_u_ret)

        # Turnover (one-way)
        to = float((w - prev_w).abs().sum()) / 2.0 if long_only else float((w - prev_w).abs().sum())
        tc = to * (tc_bps / 10000.0)

        # Total return = RF + sum(w_i * excess_ret_i)
        # (For long-only with sum(w) <= 1, cash = 1 - sum(w) earns RF, so total ret = RF + sum(w_i * (r_i - RF))!)
        r_gross = rf_t + float((w * r_ex_t).sum())
        r_net = r_gross - tc

        # Drift prev_w to end of month dt for accurate next-month turnover
        r_tot_t = monthly_ret[tickers].loc[dt].fillna(0.0)
        if long_only:
            denom = 1.0 + r_gross
            prev_w = (w * (1.0 + r_tot_t)) / denom if denom > 0 else pd.Series(0.0, index=tickers)
            cash_w = max(0.0, 1.0 - float(w.sum()))
        else:
            prev_w = w.copy()
            cash_w = 1.0  # Futures/overlay collateral sits in T-bills

        weight_records[dt] = w
        gross_rets.append((dt, r_gross))
        net_rets.append((dt, r_net))
        turnovers.append((dt, to))
        cash_weights.append((dt, cash_w))

    idx_out = [x[0] for x in gross_rets]
    name_str = f"Paper TSMOM ({'LO' if long_only else 'L/S'}, k={lookback}M)"
    if portfolio_target_vol is not None and not long_only:
        name_str = f"Paper TSMOM L/S (Vol {int(portfolio_target_vol*100)}%)"

    return BacktestResult(
        name=name_str,
        monthly_returns_gross=pd.Series([x[1] for x in gross_rets], index=idx_out),
        monthly_returns_net=pd.Series([x[1] for x in net_rets], index=idx_out),
        monthly_rf=monthly_rf.reindex(idx_out),
        weights=pd.DataFrame(weight_records).T,
        turnover=pd.Series([x[1] for x in turnovers], index=idx_out),
        cash_weight=pd.Series([x[1] for x in cash_weights], index=idx_out),
    )


# ---------------------------------------------------------------------------
# Portfolio Optimization Solvers (Simple & Robust, Long-Only)
# ---------------------------------------------------------------------------

def _shrink_cov(cov: np.ndarray, shrinkage: float = 0.20) -> np.ndarray:
    """Linear shrinkage toward diagonal matrix (constant-correlation / diagonal target)
    to ensure numerical stability and prevent extreme optimization weights.
    """
    diag_target = np.diag(np.diag(cov))
    cov_shrunk = (1.0 - shrinkage) * cov + shrinkage * diag_target
    # Tiny ridge for positive definiteness
    cov_shrunk += np.eye(cov.shape[0]) * 1e-8
    return cov_shrunk


def optimize_weights(
    method: str,
    selected_tickers: List[str],
    vols: pd.Series,
    mu_scores: pd.Series,
    daily_ret_window: pd.DataFrame,
    max_weight: float = 0.50,
    cov_shrinkage: float = 0.20,
) -> pd.Series:
    """Compute long-only weights summing to 1.0 over `selected_tickers`.

    Supported methods:
    - 'EW': Equal weight (1/m)
    - 'InvVol': Inverse ex-ante EWMA volatility (w_i proportional to 1/sigma_i)
    - 'ERC': Equal Risk Contribution / Risk Parity using shrunk covariance matrix
    - 'MinVar': Minimum Variance with weight cap
    - 'MaxSharpe': Mean-Variance Max Sharpe using positive momentum score & shrunk covariance
    """
    m = len(selected_tickers)
    if m == 0:
        return pd.Series(dtype=float)
    if m == 1 or method == "EW":
        return pd.Series(1.0 / m, index=selected_tickers)

    v = vols[selected_tickers].clip(lower=0.01).values

    if method == "InvVol":
        inv_v = 1.0 / v
        w = inv_v / inv_v.sum()
        return pd.Series(w, index=selected_tickers)

    # Estimate annualized sample covariance over trailing daily window (typically 126 trading days)
    sub_ret = daily_ret_window[selected_tickers].dropna(how="any")
    if len(sub_ret) < 30:
        inv_v = 1.0 / v
        return pd.Series(inv_v / inv_v.sum(), index=selected_tickers)

    cov = _shrink_cov(sub_ret.cov().values * 252.0, shrinkage=cov_shrinkage)

    # Dynamic weight cap: must be at least 1/m so problem is feasible
    cap = max(max_weight, 1.0 / m + 1e-4)
    cap = min(cap, 1.0)
    bounds = [(0.0, cap) for _ in range(m)]
    constraints = [{"type": "eq", "fun": lambda w: np.sum(w) - 1.0}]
    w0 = (1.0 / v) / np.sum(1.0 / v)

    if method == "ERC":
        # Equal Risk Contribution: minimize sum_i (RC_i - 1/m)^2
        def erc_obj(w: np.ndarray) -> float:
            port_var = float(w @ cov @ w)
            if port_var <= 1e-12:
                return 1e6
            mrc = cov @ w
            rc_pct = (w * mrc) / port_var
            target = 1.0 / m
            return float(np.sum((rc_pct - target) ** 2))

        res = minimize(
            erc_obj,
            w0,
            method="SLSQP",
            bounds=[(0.01 / m, 1.0) for _ in range(m)],
            constraints=constraints,
            options={"ftol": 1e-12, "maxiter": 500},
        )
        w_opt = res.x if res.success else w0
        w_opt = np.clip(w_opt, 0.0, 1.0)
        return pd.Series(w_opt / w_opt.sum(), index=selected_tickers)

    elif method == "MinVar":
        def mv_obj(w: np.ndarray) -> float:
            return float(w @ cov @ w)

        res = minimize(
            mv_obj,
            w0,
            method="SLSQP",
            bounds=bounds,
            constraints=constraints,
            options={"ftol": 1e-12, "maxiter": 500},
        )
        w_opt = res.x if res.success else w0
        w_opt = np.clip(w_opt, 0.0, cap)
        return pd.Series(w_opt / w_opt.sum(), index=selected_tickers)

    elif method == "MaxSharpe":
        # Use shrunk momentum-implied excess returns (positive by TSMOM filter)
        mu = mu_scores[selected_tickers].clip(lower=1e-4).values
        # Shrink expected returns toward their cross-sectional mean to avoid corner solutions
        mu_shrunk = 0.5 * mu + 0.5 * np.mean(mu)

        def neg_sharpe(w: np.ndarray) -> float:
            port_vol = np.sqrt(max(float(w @ cov @ w), 1e-12))
            return -float(w @ mu_shrunk) / port_vol

        res = minimize(
            neg_sharpe,
            w0,
            method="SLSQP",
            bounds=bounds,
            constraints=constraints,
            options={"ftol": 1e-12, "maxiter": 500},
        )
        w_opt = res.x if res.success else w0
        w_opt = np.clip(w_opt, 0.0, cap)
        return pd.Series(w_opt / w_opt.sum(), index=selected_tickers)

    else:
        raise ValueError(f"Unknown optimization method: {method}")


# ---------------------------------------------------------------------------
# Core Strategy Backtester: TSMOM Filter + Top-N Selection + Optimization
# ---------------------------------------------------------------------------

def run_topn_tsmom_strategy(
    daily_ret: pd.DataFrame,
    monthly_ret: pd.DataFrame,
    monthly_rf: pd.Series,
    monthly_vol: pd.DataFrame,
    tickers: List[str],
    start_date: str,
    top_n: int = 4,
    lookback: int | str = 12,
    ranking_mode: str = "vol_adj",   # "vol_adj" (R / sigma) or "raw" (R)
    opt_method: str = "ERC",         # "EW", "InvVol", "ERC", "MinVar", "MaxSharpe"
    tsmom_filter: bool = True,       # Require positive excess return over lookback
    cov_window_days: int = 126,      # ~6 months daily returns for covariance estimation
    max_weight: float = 0.50,        # Single-ETF cap inside MinVar/MaxSharpe
    tc_bps: float = 10.0,            # 10 bps one-way transaction cost
    name: Optional[str] = None,
) -> BacktestResult:
    """Backtest Monthly-Rebalanced Top-N Time-Series Momentum ETF strategy with Portfolio Optimization.

    Cash allocation rule:
    - If `m` ETFs have positive TSMOM and `m < top_n`, only `m / top_n` of portfolio capital is
      deployed into those `m` ETFs (weighted via `opt_method`), and `(top_n - m) / top_n` is held
      in Cash earning the risk-free T-bill rate (or 100% cash if m == 0).
    """
    ex_ret = monthly_ret[tickers].sub(monthly_rf, axis=0)

    if lookback == "multi":
        raw_signal = compute_multi_horizon_score(
            monthly_ret[tickers], monthly_rf, monthly_vol[tickers], horizons=(3, 6, 12), vol_adjusted=False
        )
        rank_score = compute_multi_horizon_score(
            monthly_ret[tickers], monthly_rf, monthly_vol[tickers], horizons=(3, 6, 12), vol_adjusted=(ranking_mode == "vol_adj")
        )
    else:
        k = int(lookback)
        raw_signal = compute_lookback_excess_return(monthly_ret[tickers], monthly_rf, lookback=k)
        if ranking_mode == "vol_adj":
            rank_score = raw_signal / monthly_vol[tickers].clip(lower=0.01)
        elif ranking_mode == "raw":
            rank_score = raw_signal
        else:
            raise ValueError(f"Unknown ranking_mode: {ranking_mode}")

    all_dates = monthly_ret.loc[start_date:].index
    weight_records = {}
    gross_rets = []
    net_rets = []
    turnovers = []
    cash_weights = []

    prev_w = pd.Series(0.0, index=tickers)

    for dt in all_dates:
        idx = monthly_ret.index.get_loc(dt)
        if idx == 0:
            continue
        prev_dt = monthly_ret.index[idx - 1]

        sig_prev = raw_signal.loc[prev_dt]
        score_prev = rank_score.loc[prev_dt]
        vol_prev = monthly_vol[tickers].loc[prev_dt]

        # Strictly available ETFs at month-end prev_dt (with valid next-month return)
        eligible = sig_prev.notna() & score_prev.notna() & vol_prev.notna() & monthly_ret[tickers].loc[dt].notna()
        if tsmom_filter:
            eligible = eligible & (sig_prev > 0.0)

        cand_scores = score_prev[eligible].sort_values(ascending=False)
        selected = list(cand_scores.index[:top_n])
        m = len(selected)

        w = pd.Series(0.0, index=tickers)
        if m > 0:
            # Slice daily returns strictly up to prev_dt (zero look-ahead)
            daily_slice = daily_ret.loc[:prev_dt, selected].tail(cov_window_days)
            w_sub = optimize_weights(
                method=opt_method,
                selected_tickers=selected,
                vols=vol_prev,
                mu_scores=sig_prev,
                daily_ret_window=daily_slice,
                max_weight=max_weight,
            )
            # Deploy proportional budget m / top_n (or 1.0 if top_n >= total universe)
            invested_frac = min(1.0, m / float(top_n))
            w.loc[selected] = w_sub * invested_frac

        cash_w = max(0.0, 1.0 - float(w.sum()))

        # One-way turnover = 0.5 * (sum |w_i - prev_w_i| + |cash_w - prev_cash_w|)
        prev_cash = max(0.0, 1.0 - float(prev_w.sum()))
        to = 0.5 * (float((w - prev_w).abs().sum()) + abs(cash_w - prev_cash))
        tc = to * (tc_bps / 10000.0)

        r_tot_t = monthly_ret[tickers].loc[dt].fillna(0.0)
        rf_t = float(monthly_rf.loc[dt])

        r_gross = float((w * r_tot_t).sum()) + cash_w * rf_t
        r_net = r_gross - tc

        # Drift weights to end of month dt
        denom = 1.0 + r_gross
        prev_w = (w * (1.0 + r_tot_t)) / denom if denom > 0 else pd.Series(0.0, index=tickers)

        weight_records[dt] = w
        gross_rets.append((dt, r_gross))
        net_rets.append((dt, r_net))
        turnovers.append((dt, to))
        cash_weights.append((dt, cash_w))

    idx_out = [x[0] for x in gross_rets]
    if name is None:
        lbl_rank = "VolAdj" if ranking_mode == "vol_adj" else "Raw"
        name = f"Top-{top_n} TSMOM ({opt_method}, {lbl_rank}, k={lookback})"

    return BacktestResult(
        name=name,
        monthly_returns_gross=pd.Series([x[1] for x in gross_rets], index=idx_out),
        monthly_returns_net=pd.Series([x[1] for x in net_rets], index=idx_out),
        monthly_rf=monthly_rf.reindex(idx_out),
        weights=pd.DataFrame(weight_records).T,
        turnover=pd.Series([x[1] for x in turnovers], index=idx_out),
        cash_weight=pd.Series([x[1] for x in cash_weights], index=idx_out),
    )


def run_static_benchmark(
    monthly_ret: pd.DataFrame,
    monthly_rf: pd.Series,
    weights_dict: Dict[str, float],
    start_date: str,
    name: str,
    tc_bps: float = 10.0,
) -> BacktestResult:
    """Monthly-rebalanced static benchmark (e.g., SPY 100%, or 60/40 SPY/IEF)."""
    tickers = list(weights_dict.keys())
    target = pd.Series(weights_dict)
    dates = monthly_ret.loc[start_date:].index

    gross_rets, net_rets, turnovers, cash_ws = [], [], [], []
    w_recs = {}
    prev_w = pd.Series(0.0, index=tickers)

    for i, dt in enumerate(dates):
        r_t = monthly_ret[tickers].loc[dt]
        if r_t.isna().any():
            continue
        to = 0.0 if i == 0 else 0.5 * float((target - prev_w).abs().sum())
        tc = to * (tc_bps / 10000.0)
        r_g = float((target * r_t).sum())
        r_n = r_g - tc
        prev_w = (target * (1.0 + r_t)) / (1.0 + r_g)

        w_recs[dt] = target
        gross_rets.append((dt, r_g))
        net_rets.append((dt, r_n))
        turnovers.append((dt, to))
        cash_ws.append((dt, 0.0))

    idx_out = [x[0] for x in gross_rets]
    return BacktestResult(
        name=name,
        monthly_returns_gross=pd.Series([x[1] for x in gross_rets], index=idx_out),
        monthly_returns_net=pd.Series([x[1] for x in net_rets], index=idx_out),
        monthly_rf=monthly_rf.reindex(idx_out),
        weights=pd.DataFrame(w_recs).T,
        turnover=pd.Series([x[1] for x in turnovers], index=idx_out),
        cash_weight=pd.Series([x[1] for x in cash_ws], index=idx_out),
    )


# ---------------------------------------------------------------------------
# Performance Analytics
# ---------------------------------------------------------------------------

def compute_performance_metrics(
    res: BacktestResult,
    use_net: bool = True,
    benchmark_ret: Optional[pd.Series] = None,
) -> Dict[str, float]:
    """Compute comprehensive annualized risk/return metrics."""
    r = res.monthly_returns_net if use_net else res.monthly_returns_gross
    rf = res.monthly_rf.reindex(r.index).fillna(0.0)
    ex = r - rf

    n_months = len(r)
    years = n_months / 12.0
    cum = (1.0 + r).cumprod()
    total_ret = float(cum.iloc[-1] - 1.0)
    cagr = float((1.0 + total_ret) ** (1.0 / years) - 1.0) if years > 0 else np.nan

    ann_vol = float(r.std(ddof=1) * np.sqrt(12))
    ann_ex_mean = float(ex.mean() * 12)
    ann_ex_vol = float(ex.std(ddof=1) * np.sqrt(12))
    sharpe = ann_ex_mean / ann_ex_vol if ann_ex_vol > 0 else np.nan

    downside = np.minimum(ex, 0.0)
    downside_dev = float(np.sqrt((downside ** 2).mean()) * np.sqrt(12))
    sortino = ann_ex_mean / downside_dev if downside_dev > 0 else np.nan

    running_max = cum.cummax()
    dd = cum / running_max - 1.0
    max_dd = float(dd.min())
    calmar = cagr / abs(max_dd) if max_dd < 0 else np.nan

    win_rate = float((r > 0).mean())
    ann_turnover = float(res.turnover.mean() * 12)
    avg_cash = float(res.cash_weight.mean())
    skew = float(r.skew())

    out = {
        "Strategy": res.name,
        "CAGR": cagr,
        "Ann_Vol": ann_vol,
        "Sharpe": sharpe,
        "Sortino": sortino,
        "MaxDD": max_dd,
        "Calmar": calmar,
        "Win_Rate": win_rate,
        "Skew": skew,
        "Ann_Turnover": ann_turnover,
        "Avg_Cash": avg_cash,
        "Total_Return": total_ret,
    }

    if benchmark_ret is not None:
        b = benchmark_ret.reindex(r.index).dropna()
        common = r.index.intersection(b.index)
        y = (r.loc[common] - rf.loc[common]).values
        x = (b.loc[common] - rf.loc[common]).values
        X = np.column_stack([np.ones(len(x)), x])
        coef = np.linalg.lstsq(X, y, rcond=None)[0]
        resid = y - X @ coef
        s2 = np.sum(resid ** 2) / (len(y) - 2)
        se = np.sqrt(np.diag(s2 * np.linalg.inv(X.T @ X)))
        out["Alpha_vs_SPY_Ann"] = float(coef[0] * 12)
        out["Alpha_tStat"] = float(coef[0] / se[0]) if se[0] > 0 else np.nan
        out["Beta_vs_SPY"] = float(coef[1])
        out["Corr_vs_SPY"] = float(np.corrcoef(x, y)[0, 1])

    return out
