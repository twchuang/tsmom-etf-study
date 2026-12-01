# Time Series Momentum — 論文研讀與美股產業/債券 ETF 回測專案

本專案以 **Tobias J. Moskowitz, Yao Hua Ooi, & Lasse Heje Pedersen (2012)** 發表於 *Journal of Financial Economics* 的經典論文 **"Time Series Momentum"** 為核心，完成論文重點整理、原版公式重現，並依照讀書會研究方向實作 **美股 11 大產業 ETF + 5 檔不同天期美國公債 ETF** 的時間序列動能選股（Top-$N$）與投資組合優化回測（2004–2026）。

---

## 專案結構

```text
量化交易讀書會/
├── README.md                                          # 本導覽文件
├── pyproject.toml                                     # Python 3.12 / uv 環境設定
├── paper/
│   └── Moskowitz_Ooi_Pedersen_2012_Time_Series_Momentum.pdf  # 原始 JFE 2012 論文 PDF
├── docs/
│   ├── Time_Series_Momentum_完整白話指南與回測報告.pdf  # 零門檻 9 頁白話 PDF 完整手冊（含圖表）
│   ├── paper_summary.md                               # 論文導讀與核心公式/實證重點整理
│   └── backtest_report.md                             # 完整回測分析報告（含圖表與量化結論）
├── data/
│   ├── etf_adj_close.csv                              # 1998–2026 19 檔 ETF 日頻還原收盤價
│   ├── rf_irx.csv                                     # 13 週美債殖利率 (^IRX)
│   └── universe_summary.csv                           # 標的池資料起訖摘要
├── src/
│   ├── fetch_data.py                                  # 由 Yahoo Finance 下載最新歷史資料
│   ├── tsmom_engine.py                                # 論文 Eq.(1)-(5) + Top-N 動能 + 5 種投組優化引擎
│   └── run_experiments.py                             # 一鍵重現所有論文檢定、回測、敏感度與圖表
└── results/
    ├── tables/                                        # 9 份完整 CSV 數據表（01–09）
    └── figures/                                       # 7 張高解析度視覺化圖表（01–07）
```

---

## 快速重現指令

```bash
# 1. （選用）更新最新 Yahoo Finance 歷史資料
uv run python src/fetch_data.py

# 2. 執行完整論文重現與回測實驗（產出 results/tables/ 與 results/figures/）
uv run python src/run_experiments.py
```

---

## 核心摘要一覽（2004-01 至 2026-11，扣除 10 bps 單邊交易成本）

| 策略 | 淨 CAGR | 年化波動 | 淨 Sharpe | MaxDD | Calmar | 2008 GFC | 2022 升息年 |
|---|---:|---:|---:|---:|---:|---:|---:|
| **SPY (S&P 500)** | 10.56% | 14.52% | 0.65 | -50.78% | 0.21 | -46.68% | -18.18% |
| **60/40 (SPY/IEF)** | 7.86% | 8.92% | 0.70 | -29.48% | 0.27 | -25.02% | -16.66% |
| **Paper TSMOM L/S (Vol 12%)** | 8.58% | 12.43% | 0.58 (毛 0.69) | -24.96% | 0.34 | **+38.61%** | **+13.93%** |
| **Top-4 TSMOM (EW, RawRank)** | **9.59%** | 11.56% | **0.70** | -18.24% | 0.53 | - | - |
| **Top-4 TSMOM (ERC, VolAdj)** | 7.24% | 9.44% | 0.61 | **-14.22%** | 0.51 | **+3.45%** | **-1.72%** |
| **Top-4 TSMOM (EW, VolAdj)** | 7.78% | 10.34% | 0.61 | -15.41% | 0.51 | **+2.04%** | **+4.59%** |
| **Top-8 TSMOM (EW, RawRank)** | 8.72% | 9.41% | **0.75** | -14.42% | **0.60** | - | - |
| **Top-16 TSMOM (EW)** | 5.99% | 5.54% | **0.76** | **-8.35%** | **0.72** | - | - |

詳細分析與所有圖表請參閱 [`docs/paper_summary.md`](docs/paper_summary.md) 與 [`docs/backtest_report.md`](docs/backtest_report.md)。
