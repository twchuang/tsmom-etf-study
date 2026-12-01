"""Download historical daily price data for US Sector ETFs, Treasury Bond ETFs,
benchmarks, and the 13-week US Treasury bill yield (^IRX) via yfinance.
Saves cleaned CSVs under data/.
"""

from pathlib import Path
import pandas as pd
import yfinance as yf

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)

SECTOR_ETFS = {
    "XLB": "Materials",
    "XLE": "Energy",
    "XLF": "Financials",
    "XLI": "Industrials",
    "XLK": "Technology",
    "XLP": "Consumer Staples",
    "XLU": "Utilities",
    "XLV": "Health Care",
    "XLY": "Consumer Discretionary",
    "XLRE": "Real Estate",
    "XLC": "Communication Services",
}

BOND_ETFS = {
    "SHV": "0-1Y Treasury (Cash Proxy)",
    "SHY": "1-3Y Treasury",
    "IEI": "3-7Y Treasury",
    "IEF": "7-10Y Treasury",
    "TLH": "10-20Y Treasury",
    "TLT": "20+Y Treasury",
}

BENCHMARKS = {
    "SPY": "S&P 500",
    "AGG": "US Aggregate Bond",
}

RF_TICKER = "^IRX"  # 13-week Treasury Bill annualized yield (%)


def fetch_all(start: str = "1998-01-01") -> None:
    tickers = list(SECTOR_ETFS) + list(BOND_ETFS) + list(BENCHMARKS)
    print(f"Downloading {len(tickers)} ETFs from {start}...")
    raw = yf.download(
        tickers,
        start=start,
        auto_adjust=True,
        progress=False,
        threads=True,
    )
    if isinstance(raw.columns, pd.MultiIndex):
        prices = raw["Close"].copy()
    else:
        prices = raw[["Close"]].copy()
        prices.columns = tickers

    prices = prices[tickers].sort_index()
    prices.index = pd.to_datetime(prices.index).tz_localize(None)
    prices.index.name = "Date"
    prices.to_csv(DATA_DIR / "etf_adj_close.csv")

    print("Downloading ^IRX (13-week T-bill yield)...")
    rf_raw = yf.download(RF_TICKER, start=start, auto_adjust=False, progress=False)
    if isinstance(rf_raw.columns, pd.MultiIndex):
        rf = rf_raw["Close"].iloc[:, 0].copy()
    else:
        rf = rf_raw["Close"].copy()
    rf.name = "IRX_Yield_Pct"
    rf.index = pd.to_datetime(rf.index).tz_localize(None)
    rf.index.name = "Date"
    rf = rf.reindex(prices.index).ffill().bfill()
    rf.to_csv(DATA_DIR / "rf_irx.csv")

    print("\nData availability summary:")
    summary_rows = []
    for t in tickers:
        s = prices[t].dropna()
        summary_rows.append(
            {
                "Ticker": t,
                "Category": "Sector" if t in SECTOR_ETFS else ("Bond" if t in BOND_ETFS else "Benchmark"),
                "Name": SECTOR_ETFS.get(t) or BOND_ETFS.get(t) or BENCHMARKS.get(t),
                "Start": s.index.min().strftime("%Y-%m-%d") if len(s) else "N/A",
                "End": s.index.max().strftime("%Y-%m-%d") if len(s) else "N/A",
                "Obs": len(s),
            }
        )
    summary = pd.DataFrame(summary_rows)
    summary.to_csv(DATA_DIR / "universe_summary.csv", index=False)
    print(summary.to_string(index=False))
    print(f"\nSaved to {DATA_DIR}")


if __name__ == "__main__":
    fetch_all()
