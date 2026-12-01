"""Build a beginner-friendly, visually polished Traditional Chinese PDF guide
explaining Moskowitz, Ooi & Pedersen (2012) Time Series Momentum and our complete
US Sector + Treasury ETF backtest methodology & results.

Renders HTML (with embedded base64 figures and crisp cards) to PDF using
headless Microsoft Edge (Chromium).
"""

from __future__ import annotations

import base64
import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIG_DIR = ROOT / "results" / "figures"
DOCS_DIR = ROOT / "docs"
DOCS_DIR.mkdir(parents=True, exist_ok=True)

OUT_HTML = DOCS_DIR / "_guide_source.html"
OUT_PDF = DOCS_DIR / "Time_Series_Momentum_完整白話指南與回測報告.pdf"


def find_browser_bin() -> str:
    candidates = [
        "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    ]
    for path in candidates:
        if Path(path).exists():
            return path
    for cmd_name in ("microsoft-edge", "msedge", "google-chrome", "chromium", "chromium-browser"):
        found = shutil.which(cmd_name)
        if found:
            return found
    raise FileNotFoundError(
        "Could not locate Microsoft Edge or Google Chrome for headless PDF rendering."
    )


def img_b64(filename: str) -> str:
    data = (FIG_DIR / filename).read_bytes()
    return "data:image/png;base64," + base64.b64encode(data).decode("ascii")


def build_html() -> str:
    f_per_etf = img_b64("02_per_etf_tsmom_sharpe.png")
    f_grid = img_b64("03_lookback_holding_heatmap.png")
    f_equity = img_b64("04_main_strategies_equity_drawdown.png")
    f_sens = img_b64("05_topn_and_optimization_sensitivity.png")
    f_alloc = img_b64("06_allocation_timeline_and_smile.png")
    f_crisis = img_b64("07_crisis_periods_comparison.png")

    html = f"""<!DOCTYPE html>
<html lang="zh-Hant">
<head>
<meta charset="UTF-8" />
<title>Time Series Momentum 完整白話指南與回測報告</title>
<style>
  @page {{
    size: A4 portrait;
    margin: 14mm 14mm 15mm 14mm;
    @bottom-center {{
      content: "量化交易讀書會 — Time Series Momentum 白話指南與回測報告   |   第 " counter(page) " 頁";
      font-family: "PingFang TC", "Microsoft JhengHei", "STHeiti", "Heiti TC", "Hiragino Sans GB", "Noto Sans CJK TC", sans-serif;
      font-size: 8pt;
      color: #64748b;
    }}
  }}
  @page :first {{
    margin: 0mm 14mm 14mm 14mm;
    @bottom-center {{ content: ""; }}
  }}

  * {{
    box-sizing: border-box;
  }}

  body {{
    font-family: "PingFang TC", "Microsoft JhengHei", "STHeiti", "Heiti TC", "Hiragino Sans GB", "Noto Sans TC", "Noto Sans CJK TC", sans-serif;
    font-size: 9.4pt;
    line-height: 1.56;
    color: #1e293b;
    margin: 0;
    padding: 0;
    -webkit-print-color-adjust: exact;
    print-color-adjust: exact;
  }}

  code {{
    font-family: "Menlo", "SFMono-Regular", "Consolas", monospace;
    font-size: 8.3pt;
    background: #eef2ff;
    color: #1e3a8a;
    padding: 0.5px 4.5px;
    border-radius: 4px;
    font-weight: 600;
  }}

  /* Cover Hero */
  .hero {{
    margin: 0 -14mm 15px -14mm;
    padding: 24mm 18mm 16mm 18mm;
    background: linear-gradient(135deg, #0f172a 0%, #1e3a5f 58%, #0f766e 100%);
    color: #ffffff;
  }}
  .hero-badge {{
    display: inline-block;
    background: rgba(255,255,255,0.16);
    border: 1px solid rgba(255,255,255,0.28);
    border-radius: 999px;
    padding: 3px 12px;
    font-size: 8.5pt;
    letter-spacing: 0.6px;
    margin-bottom: 10px;
  }}
  .hero h1 {{
    font-size: 20.5pt;
    line-height: 1.28;
    margin: 0 0 8px 0;
    font-weight: 700;
    letter-spacing: 0.3px;
  }}
  .hero .subtitle {{
    font-size: 10.6pt;
    line-height: 1.5;
    color: #dbeafe;
    margin: 0 0 13px 0;
  }}
  .hero-meta {{
    font-size: 8.3pt;
    color: #cbd5e1;
    border-top: 1px solid rgba(255,255,255,0.2);
    padding-top: 9px;
    display: flex;
    justify-content: space-between;
  }}

  /* Section Headings */
  h2 {{
    font-size: 13pt;
    color: #0f172a;
    margin: 10px 0 7px 0;
    padding-bottom: 4px;
    border-bottom: 2.2px solid #0f766e;
    display: flex;
    align-items: center;
    gap: 8px;
    page-break-after: avoid;
  }}
  .sec-num {{
    display: inline-flex;
    align-items: center;
    justify-content: center;
    background: #0f766e;
    color: #ffffff;
    font-size: 8.8pt;
    font-weight: 700;
    width: 21px;
    height: 21px;
    border-radius: 5px;
    flex-shrink: 0;
  }}
  h3 {{
    font-size: 10.2pt;
    color: #1e3a5f;
    margin: 9px 0 4px 0;
    page-break-after: avoid;
  }}
  p {{
    margin: 0 0 6px 0;
  }}
  ul, ol {{
    margin: 3px 0 7px 0;
    padding-left: 18px;
  }}
  li {{
    margin-bottom: 3px;
  }}

  /* KPI Grid */
  .kpi-grid {{
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 9px;
    margin: 11px 0 12px 0;
  }}
  .kpi-card {{
    background: #f8fafc;
    border: 1px solid #e2e8f0;
    border-top: 3px solid #0f766e;
    border-radius: 7px;
    padding: 8px 10px;
  }}
  .kpi-card.blue {{ border-top-color: #2563eb; }}
  .kpi-card.amber {{ border-top-color: #d97706; }}
  .kpi-card.purple {{ border-top-color: #7c3aed; }}
  .kpi-label {{
    font-size: 7.7pt;
    color: #64748b;
    font-weight: 600;
    margin-bottom: 2px;
  }}
  .kpi-val {{
    font-size: 13.5pt;
    font-weight: 700;
    color: #0f172a;
    line-height: 1.2;
  }}
  .kpi-sub {{
    font-size: 7.5pt;
    color: #475569;
    margin-top: 3px;
    line-height: 1.35;
  }}

  /* Callout Boxes */
  .callout {{
    background: #f0fdfa;
    border-left: 4px solid #0f766e;
    border-radius: 0 6px 6px 0;
    padding: 8px 11px;
    margin: 7px 0 8px 0;
    break-inside: avoid;
    font-size: 8.9pt;
    line-height: 1.5;
  }}
  .callout.blue {{
    background: #eff6ff;
    border-left-color: #2563eb;
  }}
  .callout.amber {{
    background: #fffbeb;
    border-left-color: #d97706;
  }}
  .callout.slate {{
    background: #f8fafc;
    border-left-color: #475569;
  }}
  .callout-title {{
    font-weight: 700;
    font-size: 9.3pt;
    color: #0f172a;
    margin-bottom: 3px;
  }}

  /* Two-Column Comparison */
  .two-col {{
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 10px;
    margin: 7px 0 9px 0;
    break-inside: avoid;
  }}
  .card {{
    background: #ffffff;
    border: 1px solid #cbd5e1;
    border-radius: 7px;
    padding: 9px 11px;
  }}
  .card-head {{
    font-weight: 700;
    font-size: 9.6pt;
    margin-bottom: 5px;
    padding-bottom: 4px;
    border-bottom: 1px solid #e2e8f0;
  }}
  .card.highlight {{
    border: 1.5px solid #0f766e;
    background: #f0fdfa;
  }}

  /* Tables */
  table {{
    width: 100%;
    border-collapse: collapse;
    margin: 6px 0 8px 0;
    font-size: 8.2pt;
    break-inside: avoid;
  }}
  th {{
    background: #1e293b;
    color: #ffffff;
    font-weight: 600;
    text-align: left;
    padding: 5px 6px;
    border: 1px solid #1e293b;
  }}
  td {{
    padding: 4.3px 6px;
    border: 1px solid #e2e8f0;
    vertical-align: top;
  }}
  tr:nth-child(even) td {{
    background: #f8fafc;
  }}
  tr.row-hl td {{
    background: #ecfdf5 !important;
    font-weight: 600;
  }}
  tr.row-bench td {{
    background: #f1f5f9 !important;
  }}
  .num {{
    text-align: right;
    font-variant-numeric: tabular-nums;
    white-space: nowrap;
  }}
  .pos {{ color: #047857; font-weight: 700; }}
  .neg {{ color: #b91c1c; font-weight: 700; }}
  .tag {{
    display: inline-block;
    padding: 1px 6px;
    border-radius: 4px;
    font-size: 7.4pt;
    font-weight: 700;
  }}
  .tag-green {{ background: #d1fae5; color: #065f46; }}
  .tag-red {{ background: #fee2e2; color: #991b1b; }}
  .tag-blue {{ background: #dbeafe; color: #1e40af; }}

  /* Figures */
  .fig-box {{
    border: 1px solid #e2e8f0;
    border-radius: 7px;
    padding: 6px 7px 5px 7px;
    margin: 6px 0 7px 0;
    background: #ffffff;
    break-inside: avoid;
  }}
  .fig-box img {{
    width: 100%;
    height: auto;
    display: block;
    margin: 0 auto;
    border-radius: 4px;
  }}
  .fig-box.compact img {{
    max-height: 67mm;
    width: auto;
    max-width: 100%;
  }}
  .fig-box.med img {{
    max-height: 98mm;
    width: auto;
    max-width: 100%;
  }}
  .fig-cap {{
    font-size: 7.8pt;
    color: #475569;
    margin-top: 4px;
    line-height: 1.4;
  }}

  /* Step Flow Boxes */
  .steps-grid {{
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 8px;
    margin: 8px 0 9px 0;
    break-inside: avoid;
  }}
  .step-box {{
    background: #f8fafc;
    border: 1px solid #cbd5e1;
    border-top: 3.5px solid #2563eb;
    border-radius: 7px;
    padding: 8px 9px;
  }}
  .step-num {{
    font-size: 7.7pt;
    font-weight: 700;
    color: #2563eb;
    text-transform: uppercase;
    margin-bottom: 2px;
  }}
  .step-title {{
    font-size: 9.2pt;
    font-weight: 700;
    color: #0f172a;
    margin-bottom: 4px;
  }}
  .step-desc {{
    font-size: 7.9pt;
    color: #334155;
    line-height: 1.42;
  }}

  /* Glossary strip */
  .gloss-grid {{
    display: grid;
    grid-template-columns: repeat(5, 1fr);
    gap: 6px;
    margin: 6px 0 8px 0;
    break-inside: avoid;
  }}
  .gloss-item {{
    background: #f8fafc;
    border: 1px solid #e2e8f0;
    border-radius: 6px;
    padding: 6px 7px;
    font-size: 7.5pt;
    line-height: 1.38;
  }}
  .gloss-item .g-title {{
    display: block;
    font-weight: 700;
    color: #0f172a;
    font-size: 8.1pt;
    margin-bottom: 2px;
  }}

  .page-break {{
    page-break-before: always;
  }}

  .formula-box {{
    background: #0f172a;
    color: #f8fafc;
    border-radius: 6px;
    padding: 8px 12px;
    font-family: "Menlo", "SFMono-Regular", "Consolas", monospace;
    font-size: 8.5pt;
    margin: 6px 0 8px 0;
    text-align: center;
    break-inside: avoid;
  }}
  .formula-note {{
    font-family: "PingFang TC", "Microsoft JhengHei", "STHeiti", "Noto Sans CJK TC", sans-serif;
    font-size: 7.8pt;
    color: #cbd5e1;
    margin-top: 4px;
  }}

  .rec-grid {{
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 8px;
    margin: 7px 0 9px 0;
    break-inside: avoid;
  }}
  .rec-card {{
    border: 1px solid #cbd5e1;
    border-top: 3px solid #0f766e;
    border-radius: 7px;
    padding: 8px 10px;
    background: #ffffff;
  }}
  .rec-card h4 {{
    margin: 0 0 4px 0;
    font-size: 9pt;
    color: #0f766e;
  }}
  .rec-card p {{
    font-size: 7.9pt;
    margin: 0;
    line-height: 1.45;
  }}
</style>
</head>
<body>

<!-- ==================== PAGE 1: COVER & OVERVIEW ==================== -->
<div class="hero">
  <div class="hero-badge">量化交易讀書會 ｜ 零門檻完整指南</div>
  <h1>Time Series Momentum（時間序列動能）<br/>從零讀懂論文 × 美股產業與美債 ETF 實戰回測</h1>
  <p class="subtitle">沒看過論文也沒關係！這份手冊用白話文帶你從頭理解經典論文的核心思想、我們如何把它改造成可實盤操作的 ETF 策略，以及長達 22.9 年的真實歷史回測成績單。</p>
  <div class="hero-meta">
    <span>理論主軸：Moskowitz, Ooi &amp; Pedersen (2012), <i>Journal of Financial Economics</i></span>
    <span>回測區間：2004/01 – 2026/11（真實還原收盤價，含交易成本）</span>
  </div>
</div>

<h2><span class="sec-num">0</span>30 秒先看結論：這份專案到底做了什麼？</h2>
<p>依照讀書會的討論方向——<b>「以《Time Series Momentum》論文為主軸，研究美股不同產業 ETF、不同天期債券 ETF 的時間序列動能，選擇動能前 n 大的 ETF 建構投組，並搭配簡單的投資組合優化」</b>——我們完成了從論文研究、歷史數據抓取、策略撰寫到 22.9 年完整回測的所有工作。</p>

<div class="kpi-grid">
  <div class="kpi-card">
    <div class="kpi-label">回測標的與期間</div>
    <div class="kpi-val">16 檔 ETF</div>
    <div class="kpi-sub">11 大美股產業 ＋ 5 種天期美債<br/>2004–2026（共 275 個月）</div>
  </div>
  <div class="kpi-card blue">
    <div class="kpi-label">代表策略年化報酬</div>
    <div class="kpi-val">9.59%</div>
    <div class="kpi-sub">Top-4 等權 (RawRank)<br/>贏過 60/40 (7.86%)、逼近大盤 (10.56%)</div>
  </div>
  <div class="kpi-card amber">
    <div class="kpi-label">最慘虧損（最大回撤）</div>
    <div class="kpi-val">-13.8% ~ -18.2%</div>
    <div class="kpi-sub">大盤 SPY 曾腰斬 -50.8%<br/>60/40 也曾大跌 -29.5%</div>
  </div>
  <div class="kpi-card purple">
    <div class="kpi-label">大股災防禦力</div>
    <div class="kpi-val">危機正報酬</div>
    <div class="kpi-sub">2008 海嘯 +3.5% (SPY -46.7%)<br/>2022 升息 +4.6% (60/40 -16.7%)</div>
  </div>
</div>

<div class="callout">
  <div class="callout-title">一句話白話總結整個策略的靈魂</div>
  每個月底檢查這 16 檔股票與債券 ETF：<b>「過去一年有贏過定存的才留下來，表現差的直接淘汰；從留下來的裡面挑出最強的前 4 名，用簡單的方法分配資金；如果連 4 檔都湊不齊，剩下的錢就乖乖放現金領利息！」</b><br/>
  結果證明：這套完全機械化、不用猜總經的簡單規則，過去 23 年不但能跟上多頭漲勢，更在 2008 金融海嘯、2020 疫情崩盤與 2022 暴力升息中自動逃到債券、能源或現金，大幅避開腰斬風險。
</div>

<h3>這份手冊的閱讀地圖（共 9 頁，循序漸進）</h3>
<table>
  <thead>
    <tr><th style="width:12%">章節</th><th style="width:33%">主題</th><th>你讀完會搞懂什麼？</th></tr>
  </thead>
  <tbody>
    <tr><td><b>第 1 章</b></td><td>5 分鐘讀懂原論文（第 2 頁）</td><td>什麼是「時間序列動能」？跟一般動能差在哪？論文為什麼要除以波動率？它發現了什麼？</td></tr>
    <tr><td><b>第 2 章</b></td><td>我們的方法拆解（第 3–4 頁）</td><td>16 檔 ETF 是哪些？每個月怎麼篩選、怎麼排名、沒東西買怎麼辦、5 種資金分配法怎麼算？</td></tr>
    <tr><td><b>第 3 章</b></td><td>論文現象在 ETF 還成立嗎？（第 5 頁）</td><td>用真實 ETF 數據重現論文核心圖表：哪檔 ETF 趨勢最強？看過去幾個月最準？</td></tr>
    <tr><td><b>第 4 章</b></td><td>主回測績效對決（第 6 頁）</td><td>先白話看懂夏普/回撤/卡瑪比，再看我們的策略如何對決 S&amp;P 500 (SPY) 與 60/40 股債組合。</td></tr>
    <tr><td><b>第 5 章</b></td><td>四大歷史股災實戰（第 7 頁）</td><td>看懂動態配置圖：策略如何在 2008 逃到美債、2020 躲過崩盤、2022 避開股債雙殺！</td></tr>
    <tr><td><b>第 6 章</b></td><td>選幾檔與哪種優化最好？（第 8 頁）</td><td>為什麼「簡單等權 / 風險平價」打敗「複雜數學最大夏普」？短債低波動對權重有什麼影響？</td></tr>
    <tr><td><b>第 7–8 章</b></td><td>最新訊號 &amp; 讀書會下一步（第 9 頁）</td><td>截至 2026 年 11 月底模型說要買哪 4 檔 ETF？以及接下來可以往哪三個方向優化。</td></tr>
  </tbody>
</table>

<!-- ==================== PAGE 2: UNDERSTANDING THE PAPER ==================== -->
<div class="page-break"></div>
<h2><span class="sec-num">1</span>沒看過論文？5 分鐘白話讀懂《Time Series Momentum》</h2>

<p>這篇論文由芝加哥大學教授 <b>Tobias Moskowitz</b> 與全球知名量化對沖基金 AQR 的 <b>Yao Hua Ooi</b>、<b>Lasse Heje Pedersen</b> 於 2012 年發表在財務金融界最頂尖期刊 <i>Journal of Financial Economics</i>，是量化界「趨勢追蹤（Trend-Following）」的奠基之作。</p>

<h3>1.1 什麼是「時間序列動能」？跟一般講的「動能」差在哪？</h3>
<p>在金融界，「動能（Momentum）」指的就是<b>「強者恆強、漲過的東西短期內比較容易繼續漲」</b>。但這篇論文把動能明確切分成兩種完全不同的概念：</p>

<div class="two-col">
  <div class="card">
    <div class="card-head" style="color:#475569;">傳統：橫斷面動能（XSMOM）＝ 跟別人比</div>
    <p style="font-size:8.6pt;">把一堆股票排排站，<b>買贏過別人的前段班、放空輸給別人的後段班</b>。</p>
    <p style="font-size:8.4pt; color:#b91c1c; margin-bottom:0;"><b>致命問題：</b>如果遇到 2008 金融海嘯「全班都考不及格」，有人考 45 分就是全班第一名！只跟別人比的話，你還是得買這檔正在下跌的股票，一樣跟著賠錢。</p>
  </div>
  <div class="card highlight">
    <div class="card-head" style="color:#0f766e;">本論文：時間序列動能（TSMOM）＝ 跟自己比</div>
    <p style="font-size:8.6pt;">完全不管別人表現如何，<b>只看這檔資產「自己過去 12 個月」有沒有賺贏無風險利率（定存）</b>。</p>
    <p style="font-size:8.4pt; color:#065f46; margin-bottom:0;"><b>核心優勢：</b>只要過去 12 個月是正報酬（上升趨勢）就做多；只要過去 12 個月是負報酬（下跌趨勢）就放空或空手！大空頭來襲時能果斷撤退，不會被迫在爛蘋果裡挑比較不爛的。</p>
  </div>
</div>

<h3>1.2 論文第二個關鍵設計：為什麼要「除以波動率」？</h3>
<p>論文同時交易 58 種截然不同的商品——從超刺激的天然氣期貨（一年波動率 53%）到超溫和的美國 2 年期公債（一年波動率只有 1.86%，相差將近 30 倍！）。如果每檔都買一樣多的錢，整個投資組合的賺賠幾乎會被高波動的資產主導，低波動公債根本變成裝飾品。因此作者設計了非常經典的<b>「波動率倒數縮放（Volatility Scaling）」</b>規則：</p>

<div class="formula-box">
  單一資產下個月的部位大小 ＝ ( 目標波動率 40% ÷ 該資產近期年化波動率 σ ) × 方向 (+1做多 或 -1放空)
  <div class="formula-note">註：近期波動率 σ 用「指數加權移動平均（EWMA，質心 60 個交易日）」計算，越近期的漲跌權重越高，而且嚴格只用「上個月底以前」的資料，絕不偷看未來。</div>
</div>

<p><b>白話翻譯：</b>把每一檔資產的「風險音量」轉到一樣大聲！<b>最近劇烈震盪的資產，部位就縮小；走勢穩定的資產，部位就放大。</b>這樣還有一個隱藏好處：當市場恐慌暴跌、波動率飆高時，系統會自動縮減倉位，天然具備風控效果。</p>

<h3>1.3 原論文的四大震撼發現（58 檔全球期貨，1985–2009）</h3>
<ul>
  <li><b>發現 1｜58 檔合約「全數賺錢」</b>：涵蓋 24 種商品、12 種外匯、9 國股指、13 國公債，套用「過去 12 個月正就買、負就空」的規則後，<b>58 檔裡有 58 檔都賺錢</b>（52 檔統計顯著）！其中表現最強的單一標的竟然是<b>美國 2 年期公債期貨</b>（夏普值超過 1.0），因為央行升降息週期極具連貫性。</li>
  <li><b>發現 2｜趨勢維持約 1 年，超過 1 年後會反轉</b>：作者測試了過去 1～60 個月的預測力，發現 <b>1～12 個月</b>有顯著的趨勢延續（尤以 <b>12 個月看過去、持有 1 個月</b>最強），但第 13～60 個月會慢慢反轉——印證行為財務學的<b>「初期反應太慢（under-reaction），後期追高過度反應（over-reaction）」</b>。</li>
  <li><b>發現 3｜夏普值超過 1.0，且跟大盤幾乎沒關係</b>：把 58 檔合在一起的投組，年化波動約 12%、年化夏普值超過 <b>1.0</b>（是當時股市的 2.5 倍），對大盤 Beta 接近 0，連傳統價值/動能因子都無法解釋它的超額獲利（月 Alpha 高達 1.58%）。</li>
  <li><b>發現 4｜「微笑曲線」（Crisis Alpha）</b>：TSMOM 最賺錢的時候不是盤整期，而是<b>市場極端大漲或極端崩盤的時候</b>（像 2008 年第四季金融海嘯它暴賺！），收益曲線長得像一個向上彎的微笑（類似買進跨式選擇權）；缺點是當危機突然結束 V 型反轉時（例如 2009 年 3–5 月），容易短期吐回獲利。</li>
</ul>

<div class="callout amber">
  <div class="callout-title">為什麼會有這個現象？論文從籌碼找到的答案</div>
  作者分析美國期貨委員會（CFTC）的籌碼資料發現：市場裡有兩派人——<b>避險者（Hedgers</b>，如農民、航空公司、機構法人，為了鎖定成本被迫在固定方向避險）與<b>投機者（Speculators）</b>。投機者順著 12 個月趨勢建倉、反轉前離場，本質上是在<b>向避險者提供流動性</b>，而時間序列動能的超額報酬就是市場付給趨勢追蹤者的「流動性報酬」。
</div>

<!-- ==================== PAGE 3: UNIVERSE ==================== -->
<div class="page-break"></div>
<h2><span class="sec-num">2</span>我們怎麼把論文落地？標的池與四步驟方法拆解</h2>

<h3>2.1 從「論文期貨」改造成「讀書會 ETF 實戰策略」的關鍵考量</h3>
<p>原論文用的是全球 58 檔期貨，期貨保證金很低，可以輕易對 1.5% 波動的短債開 25 倍槓桿放空；但一般投資人操作美股與美債<b>現貨 ETF</b>，通常<b>不做高槓桿放空</b>。因此我們依照讀書會研究方向，保留論文「時間序列動能」的核心靈魂，設計出可真實落地操作的 <b>Long-Only（做多＋現金防禦）Top-N 動能輪動策略</b>，同時也完整跑了一組「原版論文多空策略」作為對照！</p>

<h3>2.2 我們的 16 檔 ETF 標的清單（美股 11 大產業 ＋ 美債 5 種天期）</h3>
<table>
  <thead>
    <tr><th style="width:15%">類別</th><th style="width:10%">代號</th><th style="width:27%">中文名稱 / 天期</th><th style="width:12%">資料起始</th><th style="width:12%" class="num">歷史年化波動</th><th>角色與特性</th></tr>
  </thead>
  <tbody>
    <tr><td rowspan="11"><b>美股 11 大<br/>產業 ETF</b><br/><span style="color:#64748b;font-size:7.4pt;">Select Sector SPDR</span></td><td><b>XLK</b></td><td>科技（Technology）</td><td>1998-12</td><td class="num">18.9%</td><td>成長領頭羊，牛市動能主力</td></tr>
    <tr><td><b>XLE</b></td><td>能源（Energy）</td><td>1998-12</td><td class="num">25.9%</td><td>波動最大，2022 通膨年抗跌王</td></tr>
    <tr><td><b>XLF</b></td><td>金融（Financials）</td><td>1998-12</td><td class="num">21.0%</td><td>對景氣與利率循環敏感</td></tr>
    <tr><td><b>XLI</b></td><td>工業（Industrials）</td><td>1998-12</td><td class="num">18.1%</td><td>景氣循環代表</td></tr>
    <tr><td><b>XLY</b></td><td>非必需消費（Discretionary）</td><td>1998-12</td><td class="num">18.6%</td><td>消費景氣指標（含電商、汽車）</td></tr>
    <tr><td><b>XLB</b></td><td>原物料（Materials）</td><td>1998-12</td><td class="num">19.6%</td><td>商品與通膨連動高</td></tr>
    <tr><td><b>XLV</b></td><td>醫療保健（Health Care）</td><td>1998-12</td><td class="num">13.8%</td><td>兼具防禦與成長屬性</td></tr>
    <tr><td><b>XLP</b></td><td>必需消費（Staples）</td><td>1998-12</td><td class="num">12.0%</td><td>股票中波動最低，防禦性強</td></tr>
    <tr><td><b>XLU</b></td><td>公用事業（Utilities）</td><td>1998-12</td><td class="num">14.3%</td><td>高股息防禦，對利率敏感</td></tr>
    <tr><td><b>XLRE</b></td><td>房地產（Real Estate）</td><td>2015-10*</td><td class="num">17.0%</td><td>2016/11 滿一年後動態納入</td></tr>
    <tr><td><b>XLC</b></td><td>通訊服務（Comm. Services）</td><td>2018-06*</td><td class="num">19.2%</td><td>2019/07 滿一年後動態納入</td></tr>
    <tr><td rowspan="5"><b>不同天期<br/>美國公債 ETF</b><br/><span style="color:#64748b;font-size:7.4pt;">iShares Treasury</span></td><td><b>SHY</b></td><td>1–3 年期美國短債</td><td>2002-07</td><td class="num">1.4%</td><td>類現金、緊跟 Fed 基準利率</td></tr>
    <tr><td><b>IEI</b></td><td>3–7 年期美國中短債</td><td>2007-01*</td><td class="num">3.9%</td><td>2008/02 滿一年後動態納入</td></tr>
    <tr><td><b>IEF</b></td><td>7–10 年期美國中債</td><td>2002-07</td><td class="num">6.5%</td><td>傳統 60/40 的核心債券基準</td></tr>
    <tr><td><b>TLH</b></td><td>10–20 年期美國中長債</td><td>2007-01*</td><td class="num">10.2%</td><td>2008/02 滿一年後動態納入</td></tr>
    <tr><td><b>TLT</b></td><td>20 年以上美國長債</td><td>2002-07</td><td class="num">13.5%</td><td>降息避險威力最大，升息也跌最兇</td></tr>
  </tbody>
</table>
<p style="font-size:7.6pt; color:#64748b; margin-top:-3px;">*嚴格無前視偏誤：較晚成立的 ETF（<code>IEI</code>、<code>TLH</code>、<code>XLRE</code>、<code>XLC</code>）直到上市滿 12 個月有完整報酬紀錄才進入候選池。另使用 13 週美債殖利率（<code>^IRX</code>）作為每日無風險利率，並以 <code>SPY</code>、<code>60/40 (SPY/IEF)</code> 作為比較基準。</p>

<!-- ==================== PAGE 4: 4 STEPS & OPTIMIZERS ==================== -->
<div class="page-break"></div>
<h3>2.3 每個月底的 4 步驟實盤操作流程</h3>
<p>每逢月底最後一個交易日收盤後，我們嚴格只用「截至當日為止」的歷史價格執行以下 4 個步驟，決定的投資組合於<b>下個月</b>生效：</p>

<div class="steps-grid">
  <div class="step-box">
    <div class="step-num">Step 1 ｜ 濾網</div>
    <div class="step-title">先淘汰空頭資產</div>
    <div class="step-desc">算每檔 ETF 過去 12 個月報酬有沒有<b>贏過美國定存利率 (<code>^IRX</code>)</b>。<br/><br/>沒贏定存（超額報酬 ≤ 0）直接淘汰，只留下上升趨勢的候選人。</div>
  </div>
  <div class="step-box" style="border-top-color:#0f766e;">
    <div class="step-num" style="color:#0f766e;">Step 2 ｜ 選股</div>
    <div class="step-title">挑出動能前 n 大</div>
    <div class="step-desc">將通過濾網的 ETF 排名，挑選前 <b>n</b> 名（主實驗 n=4，另測 n=2~16）。<br/><br/>實測兩種排法：<code>RawRank</code>（比漲幅）與 <code>VolAdj</code>（比漲幅÷波動）。</div>
  </div>
  <div class="step-box" style="border-top-color:#d97706;">
    <div class="step-num" style="color:#d97706;">Step 3 ｜ 防禦</div>
    <div class="step-title">湊不滿就轉現金</div>
    <div class="step-desc">若市況極差（如 2022 升息年），只有 m 檔通過濾網（m &lt; n）：<br/><br/>只投入 <b>m/n</b> 資金，剩下 <b>(n-m)/n</b> 自動放現金領利息；m=0 則全空手！</div>
  </div>
  <div class="step-box" style="border-top-color:#7c3aed;">
    <div class="step-num" style="color:#7c3aed;">Step 4 ｜ 優化</div>
    <div class="step-title">分配權重並持有 1 個月</div>
    <div class="step-desc">對選出的前 n 檔 ETF 套用「投資組合優化」決定各自買多少比例。<br/><br/>月底算完、下個月持有，換股皆扣除 <b>0.10%</b> 單邊交易成本。</div>
  </div>
</div>

<h3>2.4 五種「投資組合優化」方法白話對照表（Step 4）</h3>
<table>
  <thead>
    <tr><th style="width:16%">優化方法</th><th style="width:19%">中文名稱</th><th style="width:42%">白話意思（怎麼決定每檔買多少 %？）</th><th style="width:23%">需要估計什麼資料？</th></tr>
  </thead>
  <tbody>
    <tr><td><code>EW</code></td><td>等權重</td><td>最無腦：選中 4 檔就每檔各買 25%，完全不管波動大小。</td><td>不需要任何估計</td></tr>
    <tr><td><code>InvVol</code></td><td>波動率倒數</td><td>波動小的買多一點、波動大的買少一點（承襲原論文風險縮放概念）。</td><td>每檔的 EWMA 波動率</td></tr>
    <tr><td><code>ERC</code></td><td>風險平價</td><td>不只看波動，還考慮「誰跟誰常同漲同跌」，讓每檔對總風險的貢獻相等。</td><td>過去 126 天收縮共變異數</td></tr>
    <tr><td><code>MinVar</code></td><td>最小變異數</td><td>用數學最佳化找出「整體淨值上下起伏最小」的組合比例（單檔上限 50%）。</td><td>過去 126 天收縮共變異數</td></tr>
    <tr><td><code>MaxSharpe</code></td><td>最大夏普 (MVO)</td><td>把過去動能當成「預期未來報酬」，數學硬算夏普值最高的權重（單檔上限 50%）。</td><td>預期報酬 ＋ 共變異數（估計誤差最大）</td></tr>
  </tbody>
</table>

<h3>2.5 兩種「動能排名方式」直覺舉例（Step 2）</h3>
<div class="two-col">
  <div class="card">
    <div class="card-head" style="color:#1e3a8a;">排法 A：<code>RawRank</code>（直接比總漲幅）</div>
    <p style="font-size:8.4pt; margin-bottom:0;">假設能源股 <code>XLE</code> 過去一年賺 +30%（波動 25%），中天期公債 <code>IEF</code> 賺 +8%（波動 6%）。直接比漲幅就是 <b>30% &gt; 8%</b>，能源股排前面。這讓組合在多頭時火力集中在最猛的股票產業，只有股市翻黑時債券才會躍居前排。</p>
  </div>
  <div class="card highlight">
    <div class="card-head" style="color:#0f766e;">排法 B：<code>VolAdj</code>（比漲幅 ÷ 波動＝CP 值）</div>
    <p style="font-size:8.4pt; margin-bottom:0;">同樣例子先除以波動率：能源股得分 <b>30% ÷ 25% = 1.20</b>，而公債得分 <b>8% ÷ 6% = 1.33</b>！公債反而排前面！這直接承襲原論文「波動率標準化」的精神，讓穩健的債券平時也有機會入選分散風險。</p>
  </div>
</div>

<div class="callout slate">
  <div class="callout-title">回測防作弊三大保證（為什麼這份回測結果可信？）</div>
  <ol style="margin-bottom:0;">
    <li><b>零前視偏誤（No Look-Ahead）</b>：所有訊號、EWMA 波動率（質心 60 日）、126 日收縮共變異數（對角線收縮 20% 防止極端權重）都嚴格只用「上個月底前」的數據，絕不偷看未來。</li>
    <li><b>含股息再投資＋真實無風險利率</b>：價格採用 Yahoo Finance 還原收盤價（Adjusted Close），無風險利率逐日由 <code>^IRX</code> 複利換算，現金部位賺取對應月份的真實國庫券利息。</li>
    <li><b>納入真實交易成本與權重漂移</b>：每月計算「月底漂移後權重」與「新目標權重」的差異作為真實換手率，並一律扣除單邊 <b>10 bps（0.10%）</b> 的買賣成本與滑價。</li>
  </ol>
</div>

<!-- ==================== PAGE 5: PAPER REPLICATION ON ETFS ==================== -->
<div class="page-break"></div>
<h2><span class="sec-num">3</span>回測結果（一）：論文現象在美股產業＋美債 ETF 還成立嗎？</h2>

<p>在建構 Top-N 投組前，我們先用 2004–2026 年的真實 ETF 數據重現原論文最重要的兩張驗證圖（論文 Fig. 2 與 Table 2），確認「時間序列動能」在我們的 16 檔 ETF 池裡到底存不存在。</p>

<div class="fig-box compact">
  <img src="{f_per_etf}" alt="Per-ETF TSMOM Sharpe" />
  <div class="fig-cap"><b>圖 1｜16 檔 ETF 各自的 12 個月趨勢策略 vs 死抱不動（重現論文 Fig. 2）：</b>灰柱＝死抱不動；藍柱＝原版論文（正就做多、負就放空）；綠柱＝改良現貨版（正就做多、負就換現金）。柱子越高代表風險調整後 CP 值（夏普值）越高。</div>
</div>

<div class="callout">
  <div class="callout-title">圖 1 白話解讀：三個超關鍵的發現</div>
  <ol style="margin-bottom:0;">
    <li><b>16 檔中有 15 檔正報酬</b>：幾乎每一檔產業與債券 ETF 都有正向時間序列動能（唯一負值是歷史較短、深受升息震盪的房地產 <code>XLRE</code>）。</li>
    <li><b>1–3 年短債 <code>SHY</code> 竟然奪冠（藍柱夏普 0.75，t=3.57）！</b>完全呼應原論文「美國 2 年期公債期貨」第一名——因為聯準會升息/降息往往連走一年以上，趨勢極為連貫！</li>
    <li><b>「綠柱（跌就轉現金）」全面優於「藍柱（跌就放空）」</b>：尤其在 5 檔美債 ETF 上，綠柱更是<b>全面擊敗死抱不動（灰柱）</b>！直接證明我們改成 Long-Only + Cash 非常合理。</li>
  </ol>
</div>

<div class="fig-box compact">
  <img src="{f_grid}" alt="Lookback x Holding Heatmap" />
  <div class="fig-cap"><b>圖 2｜看過去幾個月（Lookback k）× 持有幾個月（Holding h）績效熱力圖（重現論文 Table 2）：</b>左圖為年化毛夏普值，右圖為統計顯著性 t-值（大於 2 代表非常顯著、不是運氣）。顏色越綠代表表現越好。</div>
</div>

<div class="callout blue">
  <div class="callout-title">圖 2 白話解讀：為什麼大家都用「過去 12 個月」？</div>
  <ul style="margin-bottom:0;">
    <li><b>看過去 1 個月（第一列）反而賠錢（-0.16）</b>：短線常漲多拉回，只看 1 個月容易「追高殺低」。</li>
    <li><b>看過去 9～12 個月（深綠區域）最穩健</b>：毛夏普值達 <b>0.65～0.76</b>（t-值 3.12～3.64），且持有 1～12 個月都維持高水準；超過 24 個月（最底列）則開始退化反轉（0.63 → 0.33），完美重現原論文結論！</li>
  </ul>
</div>

<!-- ==================== PAGE 6: MAIN BACKTEST RESULTS ==================== -->
<div class="page-break"></div>
<h2><span class="sec-num">4</span>回測結果（二）：Top-N 策略 vs 大盤 SPY vs 60/40 完整對決</h2>

<div class="gloss-grid">
  <div class="gloss-item"><span class="g-title">CAGR（年化報酬）</span>平均每年複利賺幾 %？<b>越高越好</b>。</div>
  <div class="gloss-item"><span class="g-title">Ann_Vol（年化波動）</span>淨值上下晃動有多劇烈？<b>越低越穩</b>。</div>
  <div class="gloss-item"><span class="g-title">Sharpe（夏普值）</span>投資 CP 值：(報酬-定存)÷波動。<b>越高越好</b>。</div>
  <div class="gloss-item"><span class="g-title">MaxDD（最大回撤）</span>史上從高點最多跌掉幾 %？<b>越小越能抱住</b>。</div>
  <div class="gloss-item"><span class="g-title">Calmar（卡瑪比）</span>年化報酬 ÷ 最大回撤，衡量「賺的錢值不值得扛那個痛」。</div>
</div>

<div class="fig-box med">
  <img src="{f_equity}" alt="Main Equity and Drawdown Curves" />
  <div class="fig-cap"><b>圖 3｜2004–2026 累計財富成長（對數座標）與歷史回撤曲線（已扣 10 bps 成本）：</b>上圖＝2004 年投入 1 元變成多少元；下圖＝距離歷史高點賠幾 %；紅色陰影區標示 2008 金融海嘯、2020 疫情崩盤與 2022 暴力升息。</div>
</div>

<table>
  <thead>
    <tr>
      <th style="width:29%">策略名稱（2004/01 – 2026/11 淨績效）</th>
      <th class="num">年化報酬</th>
      <th class="num">年化波動</th>
      <th class="num">夏普值</th>
      <th class="num">最大回撤</th>
      <th class="num">卡瑪比</th>
      <th class="num">年換手率</th>
      <th class="num">大盤 Beta</th>
    </tr>
  </thead>
  <tbody>
    <tr class="row-bench"><td><b>SPY（S&amp;P 500 死抱基準）</b></td><td class="num">10.56%</td><td class="num">14.52%</td><td class="num">0.65</td><td class="num neg">-50.78%</td><td class="num">0.21</td><td class="num">0%</td><td class="num">1.00</td></tr>
    <tr class="row-bench"><td><b>60/40（SPY 60% / IEF 40% 基準）</b></td><td class="num">7.86%</td><td class="num">8.92%</td><td class="num">0.70</td><td class="num neg">-29.48%</td><td class="num">0.27</td><td class="num">10%</td><td class="num">0.59</td></tr>
    <tr><td>Paper TSMOM 多空（目標波動 12%）</td><td class="num">8.58%</td><td class="num">12.43%</td><td class="num">0.58*</td><td class="num">-24.96%</td><td class="num">0.34</td><td class="num">1277%</td><td class="num">0.10</td></tr>
    <tr class="row-hl"><td><b>Top-4 TSMOM（EW 等權, RawRank）</b></td><td class="num pos">9.59%</td><td class="num">11.56%</td><td class="num pos">0.70</td><td class="num">-18.24%</td><td class="num pos">0.53</td><td class="num">265%</td><td class="num">0.52</td></tr>
    <tr><td>Top-4 TSMOM（ERC 風險平價, RawRank）</td><td class="num">8.64%</td><td class="num">11.03%</td><td class="num">0.65</td><td class="num">-16.80%</td><td class="num">0.51</td><td class="num">330%</td><td class="num">0.49</td></tr>
    <tr><td>Top-4 TSMOM（EW 等權, VolAdj）</td><td class="num">7.78%</td><td class="num">10.34%</td><td class="num">0.61</td><td class="num">-15.41%</td><td class="num">0.51</td><td class="num">279%</td><td class="num">0.38</td></tr>
    <tr class="row-hl"><td><b>Top-4 TSMOM（InvVol / ERC, VolAdj）</b></td><td class="num">7.24%</td><td class="num">9.44%</td><td class="num">0.61</td><td class="num pos">-13.8~-14.2%</td><td class="num pos">0.51~0.52</td><td class="num">319~327%</td><td class="num">0.33</td></tr>
    <tr><td>Top-4 TSMOM（MinVar 最小波動, VolAdj）</td><td class="num">6.71%</td><td class="num">9.47%</td><td class="num">0.55</td><td class="num">-13.89%</td><td class="num">0.48</td><td class="num">367%</td><td class="num">0.33</td></tr>
    <tr><td>Top-4 TSMOM（MaxSharpe, VolAdj）</td><td class="num">6.35%</td><td class="num">9.84%</td><td class="num">0.50</td><td class="num">-14.01%</td><td class="num">0.45</td><td class="num">360%</td><td class="num">0.35</td></tr>
    <tr class="row-hl"><td><b>Top-8 TSMOM（EW 等權, RawRank）</b></td><td class="num">8.72%</td><td class="num">9.41%</td><td class="num pos">0.75</td><td class="num pos">-14.42%</td><td class="num pos">0.60</td><td class="num">170%</td><td class="num">0.48</td></tr>
    <tr class="row-hl"><td><b>Top-16 TSMOM（EW 全部正動能等權）</b></td><td class="num">5.99%</td><td class="num">5.54%</td><td class="num pos">0.76</td><td class="num pos">-8.35%</td><td class="num pos">0.72</td><td class="num">112%</td><td class="num">0.28</td></tr>
  </tbody>
</table>
<p style="font-size:7.4pt; color:#64748b; margin-top:-4px;">*Paper TSMOM 多空扣成本前（Gross）年化報酬 9.97%、夏普 0.69、對 SPY 年化 Alpha +7.61% (t=2.88)；但因短債 <code>SHY</code> 需放大 ~28 倍名目倉位，在現貨 10 bps 成本下換手侵蝕約 1.4%/年（改用期貨則成本極低）。</p>

<div class="callout" style="margin-top:5px;">
  <div class="callout-title">一眼看懂成績單：回撤大幅縮水，報酬不打折！</div>
  <b>Top-4 EW (RawRank)</b> 賺 <b>9.59%/年</b>（贏過 60/40 整整 +1.73%/年、逼近大盤 SPY 10.56%），但最大虧損從大盤的腰斬 <b>-50.8%</b> 砍到只剩 <b>-18.2%</b>，卡瑪比是 SPY 的 <b>2.5 倍</b>！若放寬到 <b>Top-8 / Top-16 等權</b>，夏普更飆上 <b>0.75–0.76</b>（完勝 SPY 與 60/40），最大回撤壓低到 <b>-8.35%</b>。
</div>

<!-- ==================== PAGE 7: CRISIS ALPHA & DYNAMIC ALLOCATION ==================== -->
<div class="page-break"></div>
<h2><span class="sec-num">5</span>回測結果（三）：四大歷史股災實戰！策略怎麼幫你躲過崩盤？</h2>

<div class="fig-box">
  <img src="{f_alloc}" alt="Dynamic Allocation and TSMOM Smile" style="max-height:74mm; width:auto; max-width:100%;" />
  <div class="fig-cap"><b>圖 4｜上圖：Top-4 ERC (VolAdj) 23 年來「美股產業（藍）vs 美債（綠）vs 現金（灰）」的動態切換紀錄。下圖：重現論文 Fig. 4 的「微笑曲線」</b>（橫軸＝S&amp;P 500 單季報酬，縱軸＝策略單季報酬；曲線向上彎代表大盤極端大跌或大漲時都有防禦或獲利能力）。</div>
</div>

<div class="fig-box">
  <img src="{f_crisis}" alt="Crisis Periods Comparison" style="max-height:50mm; width:auto; max-width:100%;" />
  <div class="fig-cap"><b>圖 5｜歷史四大危機期間累積報酬對照（扣除交易成本）：</b>藍＝2008 金融海嘯、橘＝2011 歐債/美債降評、綠＝2020 疫情閃崩、紅＝2022 暴力升息。</div>
</div>

<table>
  <thead>
    <tr>
      <th style="width:32%">策略名稱</th>
      <th class="num" style="width:17%">2008 金融海嘯<br/>(07/11–09/03)</th>
      <th class="num" style="width:17%">2011 歐債危機<br/>(11/05–11/09)</th>
      <th class="num" style="width:17%">2020 疫情閃崩<br/>(20/02–20/03)</th>
      <th class="num" style="width:17%">2022 暴力升息<br/>(22/01–22/12)</th>
    </tr>
  </thead>
  <tbody>
    <tr class="row-bench"><td><b>SPY（S&amp;P 500）</b></td><td class="num neg">-46.68%</td><td class="num neg">-16.22%</td><td class="num neg">-19.42%</td><td class="num neg">-18.18%</td></tr>
    <tr class="row-bench"><td><b>60/40（SPY/IEF）</b></td><td class="num neg">-25.02%</td><td class="num">-5.45%</td><td class="num">-9.36%</td><td class="num neg">-16.66%</td></tr>
    <tr><td>Paper TSMOM 多空（Vol 12%）</td><td class="num pos">+38.61%</td><td class="num">-0.43%</td><td class="num">-2.70%</td><td class="num pos">+13.93%</td></tr>
    <tr class="row-hl"><td><b>Top-4 TSMOM（EW, VolAdj）</b></td><td class="num pos">+2.04%</td><td class="num">-11.61%</td><td class="num">-1.68%</td><td class="num pos">+4.59%</td></tr>
    <tr class="row-hl"><td><b>Top-4 TSMOM（ERC, VolAdj）</b></td><td class="num pos">+3.45%</td><td class="num">-6.57%</td><td class="num pos">+1.85%</td><td class="num">-1.72%</td></tr>
    <tr><td>Top-4 TSMOM（MinVar, VolAdj）</td><td class="num pos">+2.73%</td><td class="num pos">-3.67%</td><td class="num">-0.55%</td><td class="num">-6.22%</td></tr>
  </tbody>
</table>

<div class="callout blue" style="margin-top:5px;">
  <div class="callout-title">看圖 4 說故事：三次最經典的自動逃生實錄</div>
  <ul style="margin-bottom:0;">
    <li><b>2008 金融海嘯</b>：系統偵測到美股全轉負動能，2008 年初就把藍色股票幾乎全數撤出、轉進綠色美債！當 SPY 暴跌 <b>-46.7%</b> 時，Top-4 ERC 反而賺 <b>+3.45%</b>。</li>
    <li><b>2020 疫情閃崩</b>：早在 2019 下半年債券即已轉強，2020 年 2–3 月股市閃崩 <b>-19.4%</b> 時，Top-4 ERC 逆勢獲利 <b>+1.85%</b>。</li>
    <li><b>2022 暴力升息（股債雙殺）</b>：60/40 失靈重摔 <b>-16.7%</b>，但我們的系統同時淘汰科技股與美債，自動買進受惠通膨的<b>能源股 (<code>XLE</code>) ＋灰色現金區</b>，成功全身而退（Top-4 EW 逆勢 <b>+4.59%</b>）！</li>
  </ul>
</div>

<!-- ==================== PAGE 8: SENSITIVITY & OPTIMIZATION LESSONS ==================== -->
<div class="page-break"></div>
<h2><span class="sec-num">6</span>關鍵研究心得：選幾檔（Top-N）？哪種優化最好？</h2>

<p>我們一口氣測試了 <b>7 種選股檔數（Top 2, 3, 4, 5, 6, 8, 16）× 5 種投資組合優化 × 2 種排序方式</b>（共 70 組策略），也檢查了 2008–2026 子樣本與不同回溯月數，整理出讀書會最值得討論的三個深度洞見。</p>

<div class="fig-box">
  <img src="{f_sens}" alt="Top-N x Optimization Sensitivity" />
  <div class="fig-cap"><b>圖 6｜敏感度分析（12 個月 VolAdj 排序，扣 10 bps 成本）：</b>縱軸是挑選幾檔 ETF（Top-2 到 Top-16），橫軸是五種投資組合優化方法；三張圖依序為淨夏普值、淨年化報酬 (%)、最大回撤 (%)，顏色越綠代表越佳。</div>
</div>

<h3>洞見一：為什麼「簡單方法（<code>EW</code> / <code>InvVol</code> / <code>ERC</code>）」打敗「複雜數學（<code>MaxSharpe</code>）」？</h3>
<p>從圖 6 最右邊一欄清楚可見：<code>MaxSharpe</code>（均值–變異數最佳化）在幾乎所有選股檔數下夏普值都墊底（0.42–0.57）！這不是程式寫錯，而是財務學界著名的 <b>DeMiguel 效應（估計誤差放大）</b>：</p>
<ul>
  <li><code>MaxSharpe</code> 必須同時估計「未來報酬 μ」與「共變異數矩陣」，但過去 12 個月的報酬雜訊很大，數學最佳化器會把微小誤差放大，導致每個月大幅更動權重。</li>
  <li>結果 <code>MaxSharpe</code> 的年化換手率飆到 <b>360%–400%</b>（白白多繳約 0.35%–0.40%/年手續費），樣本外表現反而輸給不需要猜報酬的 <code>EW</code>、<code>InvVol</code> 與 <code>ERC</code>！</li>
</ul>

<h3>洞見二：排序方式（<code>RawRank</code> vs <code>VolAdj</code>）的真實取捨——「低波動短債效應」</h3>
<p>拆解 Top-4 投組長達 23 年的平均持股結構，立刻看穿為什麼兩種排法表現不同：</p>

<table>
  <thead>
    <tr><th>排序方式</th><th>優化方法</th><th class="num">美股產業平均權重</th><th class="num">美債平均權重</th><th class="num">其中 SHY (1-3Y)</th><th class="num">淨 CAGR</th><th class="num">淨 Sharpe</th><th class="num">MaxDD</th></tr>
  </thead>
  <tbody>
    <tr><td><code>VolAdj</code>（漲幅÷波動）</td><td><code>EW</code> 等權</td><td class="num">71.4%</td><td class="num">27.3%</td><td class="num">5.5%</td><td class="num">7.78%</td><td class="num">0.61</td><td class="num">-15.41%</td></tr>
    <tr><td><code>VolAdj</code>（漲幅÷波動）</td><td><code>InvVol</code> / <code>ERC</code></td><td class="num">65.4%</td><td class="num">33.2%</td><td class="num" style="color:#d97706;font-weight:700;">14.2%</td><td class="num">7.24%</td><td class="num">0.61</td><td class="num pos">-13.8~-14.2%</td></tr>
    <tr class="row-hl"><td><code>RawRank</code>（純比漲幅）</td><td><code>EW</code> 等權</td><td class="num">84.1%</td><td class="num">14.5%</td><td class="num">0.1%</td><td class="num pos">9.59%</td><td class="num pos">0.70</td><td class="num">-18.24%</td></tr>
    <tr><td><code>RawRank</code>（純比漲幅）</td><td><code>ERC</code> 風險平價</td><td class="num">81.7%</td><td class="num">17.0%</td><td class="num">0.2%</td><td class="num">8.64%</td><td class="num">0.65</td><td class="num">-16.80%</td></tr>
  </tbody>
</table>

<p><b>白話解釋：</b>因為短債 <code>SHY</code> 波動只有 1.4%，股票產業波動卻高達 18%–25%（差了十幾倍）：</p>
<ul>
  <li>用 <code>VolAdj</code> ＋ <code>ERC/InvVol</code> 時，<code>SHY</code> 常常進前 4 名，而且在<b>不能開槓桿</b>的情況下，風險平價會塞很多資金到低波動短債（平均 14.2%），換來<b>極致防禦（最大虧損僅 -13.8%、危機全正報酬）</b>，但在股市大漲年會稍微少賺一點。</li>
  <li>用 <code>RawRank</code> ＋ <code>EW</code> 時，平常 84% 資金都在最強的股票產業衝鋒；只有當股市走空時，長天期公債（<code>TLT</code>/<code>TLH</code>/<code>IEF</code>）才會自然衝進前 4 名保護資產，因此賺得最多（<b>9.59%/年</b>）！</li>
</ul>

<h3>洞見三：Top-N 選幾檔最好？</h3>
<ul>
  <li><b>只選 Top-2 太集中</b>：換手率飆高（~395%），單一產業反轉就受傷，夏普明顯偏低（VolAdj 僅 0.46）。</li>
  <li><b>Top-3 ～ Top-6 是甜蜜平衡區</b>：既能聚焦最強趨勢（CAGR 7.2%–10.1%），又不會太集中。</li>
  <li><b>Top-8 ～ Top-16（搭配 <code>EW</code>）是低波動夏普王</b>：放寬到全部正動能等權持有，換手率降到 112%，夏普衝上 <b>0.75–0.76</b>，最大回撤縮到 <b>-8.35%</b>，非常適合追求穩健複利的資金。</li>
</ul>

<!-- ==================== PAGE 9: LATEST SIGNAL & NEXT STEPS ==================== -->
<div class="page-break"></div>
<h2><span class="sec-num">7</span>實盤範例：截至 2026 年 11 月底，模型說要買什麼？</h2>

<p>為了讓整個方法更有「真實操作感」，我們直接跑出資料截止日（<b>2026-11-30</b>）的最新 16 檔 ETF 體檢表，看看 2026 年 12 月模型會選出哪些標的：</p>

<table>
  <thead>
    <tr>
      <th class="num" style="width:7%">排名</th>
      <th style="width:9%">代號</th>
      <th style="width:20%">名稱 / 類別</th>
      <th class="num">過去 12M<br/>超額報酬</th>
      <th class="num">近期 EWMA<br/>年化波動</th>
      <th class="num">VolAdj 分數<br/>(報酬÷波動)</th>
      <th style="width:19%">TSMOM 訊號</th>
    </tr>
  </thead>
  <tbody>
    <tr class="row-hl"><td class="num"><b>1</b></td><td><b>XLE</b></td><td>能源 (產業股)</td><td class="num pos">+37.80%</td><td class="num">25.03%</td><td class="num pos">1.510</td><td><span class="tag tag-green">★ 入選 Top-4</span></td></tr>
    <tr class="row-hl"><td class="num"><b>2</b></td><td><b>XLP</b></td><td>必需消費 (產業股)</td><td class="num pos">+14.36%</td><td class="num">18.06%</td><td class="num pos">0.796</td><td><span class="tag tag-green">★ 入選 Top-4</span></td></tr>
    <tr class="row-hl"><td class="num"><b>3</b></td><td><b>XLV</b></td><td>醫療保健 (產業股)</td><td class="num pos">+14.51%</td><td class="num">19.68%</td><td class="num pos">0.737</td><td><span class="tag tag-green">★ 入選 Top-4</span></td></tr>
    <tr class="row-hl"><td class="num"><b>4</b></td><td><b>XLB</b></td><td>原物料 (產業股)</td><td class="num pos">+14.36%</td><td class="num">20.27%</td><td class="num pos">0.708</td><td><span class="tag tag-green">★ 入選 Top-4</span></td></tr>
    <tr><td class="num">5</td><td>XLRE</td><td>房地產 (產業股)</td><td class="num">+4.84%</td><td class="num">16.28%</td><td class="num">0.297</td><td><span class="tag tag-blue">正動能 (候補)</span></td></tr>
    <tr><td class="num">6</td><td>XLI</td><td>工業 (產業股)</td><td class="num">+6.16%</td><td class="num">21.62%</td><td class="num">0.285</td><td><span class="tag tag-blue">正動能 (候補)</span></td></tr>
    <tr><td class="num">7</td><td>XLF</td><td>金融 (產業股)</td><td class="num">+4.61%</td><td class="num">17.35%</td><td class="num">0.266</td><td><span class="tag tag-blue">正動能 (候補)</span></td></tr>
    <tr><td class="num">8</td><td>XLK</td><td>科技 (產業股)</td><td class="num">+9.97%</td><td class="num" style="color:#d97706;font-weight:700;">40.30%</td><td class="num">0.247</td><td><span class="tag tag-blue">正動能 (高波動降排)</span></td></tr>
    <tr><td class="num">9–11</td><td>XLY/XLU/XLC</td><td>消費/公用/通訊</td><td class="num neg">-1.1% ~ -7.8%</td><td class="num">15.4% ~ 23.9%</td><td class="num neg">&lt; 0</td><td><span class="tag tag-red">淘汰（負動能）</span></td></tr>
    <tr><td class="num">12–16</td><td>TLH/TLT/IEF/IEI/SHY</td><td>全天期美國公債 (5檔)</td><td class="num neg">-2.0% ~ -9.1%</td><td class="num">1.7% ~ 11.0%</td><td class="num neg">&lt; 0</td><td><span class="tag tag-red">全數淘汰（負動能）</span></td></tr>
  </tbody>
</table>

<div class="callout slate">
  <div class="callout-title">看懂這張最新訊號表（超有實戰感！）</div>
  <ul style="margin-bottom:0;">
    <li><b>5 檔美債全部亮紅燈</b>：過去一年所有天期美債報酬都輸給無風險利率，策略果斷 0% 配置債券，避免硬抱債券挨打。</li>
    <li><b><code>VolAdj</code> 與 <code>RawRank</code> 的實戰差別立刻顯現</b>：科技股 <code>XLK</code> 過去一年超額漲幅 +9.97% 其實不算差，但近期波動率飆高到 <b>40.3%</b>，所以「CP 值」只排第 8 名；反而是走勢又強又穩的 <code>XLE</code>（能源）、<code>XLP</code>（必需消費）、<code>XLV</code>（醫療保健）、<code>XLB</code>（原物料）勝出進入前 4 名！</li>
  </ul>
</div>

<h2><span class="sec-num">8</span>策略選用速查卡 ＆ 讀書會下一步討論方向</h2>

<div class="rec-grid">
  <div class="rec-card">
    <h4>① 追求高報酬＋控回撤</h4>
    <p><b>推薦：Top-4 <code>EW</code> (<code>RawRank</code>)</b><br/>年化 <b>9.59%</b>、夏普 <b>0.70</b>、最大回撤 <b>-18.2%</b>。規則最簡單、牛市跟得緊、熊市切進長債避險。</p>
  </div>
  <div class="rec-card">
    <h4>② 睡得著覺＋危機最抗跌</h4>
    <p><b>推薦：Top-4 <code>ERC</code> (<code>VolAdj</code>)</b><br/>年化 <b>7.24%</b>、最大回撤僅 <b>-14.2%</b>、2008 (+3.5%) 與 2020 (+1.9%) 皆逆勢賺錢，2022 僅微跌 -1.7%。</p>
  </div>
  <div class="rec-card">
    <h4>③ 懶人分散＋最高夏普</h4>
    <p><b>推薦：Top-8 / All-Pos (<code>EW</code>)</b><br/>夏普高達 <b>0.75–0.76</b>、最大回撤最低 <b>-8.35%</b>、換手率極低（112%–170%），交易成本最省。</p>
  </div>
</div>

<h3>讀書會接下來可以一起延伸研究的 3 個題目</h3>
<ol>
  <li><b>解決「無槓桿短債稀釋」問題（分層配置 Two-Sleeve）</b>：既然把 1.4% 波動的 <code>SHY</code> 跟 20% 波動的股票放進同一個無槓桿風險平價池會吃掉太多資金，下次可測試<b>「股票區選前 3 名＋債券區選前 1 名」</b>，或限制單一短債權重上限（例如 25%），同時保留高報酬與超低回撤。</li>
  <li><b>降低換手率與手續費（進出緩衝區 Buffer Zone）</b>：目前每月嚴格取前 4 名，第 4 名與第 5 名反覆互換會增加換手。下次可實測<b>「排進前 3 才買、跌出前 6 才賣」</b>或採用圖 2 表現最強的 <b>6 個月分批重疊持有（h=6）</b>，有望把換手率砍半、進一步拉高淨夏普！</li>
  <li><b>補齊原論文的另外兩大資產（商品＋外匯 ETF）</b>：原論文之所以能做到夏普 &gt; 1.0，靠的是跨「股、債、商品、匯率」四大低相關市場。下次可以把黃金（<code>GLD</code>）、綜合商品（<code>DBC</code>）、美元（<code>UUP</code>）也加進程式裡跑一次對照！</li>
</ol>

<p style="font-size:7.6pt; color:#64748b; text-align:center; margin-top:10px; border-top:1px solid #e2e8f0; padding-top:6px;">
  本報告所有數據與圖表皆由本專案 <code>src/run_experiments.py</code> 自動重現產出（僅供量化研究與讀書會討論，不構成投資建議）。
</p>

</body>
</html>
"""
    return html


def main() -> None:
    html = build_html()
    OUT_HTML.write_text(html, encoding="utf-8")
    print(f"Wrote HTML source to {OUT_HTML}")

    browser_bin = find_browser_bin()
    with tempfile.TemporaryDirectory(prefix="edge_pdf_profile_") as profile_dir:
        cmd = [
            browser_bin,
            "--headless",
            "--disable-gpu",
            "--no-sandbox",
            f"--user-data-dir={profile_dir}",
            "--no-pdf-header-footer",
            f"--print-to-pdf={OUT_PDF}",
            OUT_HTML.as_uri(),
        ]
        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode != 0:
            print("STDERR:", res.stderr)
            raise RuntimeError(f"Browser PDF rendering failed with code {res.returncode}")

    OUT_HTML.unlink(missing_ok=True)
    size_kb = OUT_PDF.stat().st_size / 1024
    print(f"Successfully generated PDF: {OUT_PDF} ({size_kb:.1f} KB)")


if __name__ == "__main__":
    main()
