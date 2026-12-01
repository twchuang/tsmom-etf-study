# Time Series Momentum — 論文研讀與美股產業/債券 ETF 回測專案

本專案以 **Tobias J. Moskowitz, Yao Hua Ooi, & Lasse Heje Pedersen (2012)** 發表於 *Journal of Financial Economics* 的經典論文 **"Time Series Momentum"** 為核心，完成論文重點整理、原版公式重現，並依照讀書會研究方向實作 **美股 11 大產業 ETF + 5 檔不同天期美國公債 ETF** 的時間序列動能選股（Top-$N$）與投資組合優化回測（2004–2026）。

---

## 專案結構

```text
tsmom-etf-study/
├── README.md                                          # 本導覽文件與組員上手指南
├── pyproject.toml                                     # Python 3.12 / uv 環境與套件設定
├── uv.lock                                            # 鎖定套件版本（確保跨電腦環境一致）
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
│   ├── run_experiments.py                             # 一鍵重現所有論文檢定、回測、敏感度與圖表 (01–07)
│   ├── plot_capital_flow.py                           # 產出 Top-4 策略資金流向與危機轉換對照圖 (08)
│   └── build_pdf_guide.py                             # 自動編排產出 docs/ 白話指南 PDF
└── results/
    ├── tables/                                        # 9 份完整 CSV 數據表（01–09）
    └── figures/                                       # 8 張高解析度視覺化圖表（01–08）
```

---

## 組員快速上手指南（Clone 後如何執行）

本專案使用 [`uv`](https://docs.astral.sh/uv/) 管理環境並已附上 `uv.lock` 與 `data/` 歷史資料，**不需要手動安裝 Python 3.12 或逐一安裝套件**，照著以下 3 步即可完整重現所有數據與圖表：

### 0. 安裝 `uv`（若電腦尚未安裝，只需執行一次）

- **macOS / Linux**：
  ```bash
  curl -LsSf https://astral.sh/uv/install.sh | sh
  ```
  *(macOS 亦可使用 `brew install uv`)*
- **Windows (PowerShell)**：
  ```powershell
  powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
  ```

### 1. 下載專案並一鍵建置環境

```bash
git clone https://github.com/twchuang/tsmom-etf-study.git
cd tsmom-etf-study

# 自動準備 Python 3.12 虛擬環境 (.venv) 並安裝鎖定版本的套件
uv sync
```

### 2. 執行回測與產出圖表

專案 `data/` 內已包含整理好的 ETF 與美債殖利率資料，可直接執行：

```bash
# 1. 執行完整論文重現與回測實驗（產出 results/tables/ 01~09 與 results/figures/ 01~07）
uv run python src/run_experiments.py

# 2. 產出 Top-4 策略資金流向與 2008/2020/2022 危機轉換圖（results/figures/08_*.png）
uv run python src/plot_capital_flow.py

# 3. （選用）從 Yahoo Finance 重新抓取最新收盤價更新 data/
uv run python src/fetch_data.py

# 4. （選用）重新編譯 docs/ 白話指南 PDF（需安裝 Edge 或 Chrome 瀏覽器）
uv run python src/build_pdf_guide.py
```

> **只想閱讀報告與結論？** 不必跑程式，直接打開 [`docs/Time_Series_Momentum_完整白話指南與回測報告.pdf`](docs/Time_Series_Momentum_完整白話指南與回測報告.pdf)、[`docs/paper_summary.md`](docs/paper_summary.md) 或 [`docs/backtest_report.md`](docs/backtest_report.md) 即可。

### 3. 日後同步最新進度

當遠端有新程式碼或報告更新時，在專案目錄執行：

```bash
git pull
uv sync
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
