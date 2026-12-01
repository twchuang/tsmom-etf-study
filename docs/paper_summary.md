# 論文導讀：Time Series Momentum (Moskowitz, Ooi, & Pedersen, 2012)

- **標題**：*Time series momentum*
- **作者**：Tobias J. Moskowitz（Chicago Booth & NBER）、Yao Hua Ooi（AQR Capital Management）、Lasse Heje Pedersen（NYU, CBS, AQR & NBER）
- **期刊**：*Journal of Financial Economics*, Vol. 104, No. 2 (2012), pp. 228–250 (`doi:10.1016/j.jfineco.2011.11.003`)
- **本機原文 PDF**：[`paper/Moskowitz_Ooi_Pedersen_2012_Time_Series_Momentum.pdf`](../paper/Moskowitz_Ooi_Pedersen_2012_Time_Series_Momentum.pdf)

---

## 1. 核心概念：時間序列動能 (TSMOM) vs 橫斷面動能 (XSMOM)

傳統動能文獻（Jegadeesh & Titman, 1993 等）主要研究**橫斷面動能（Cross-Sectional Momentum, XSMOM）**，比較不同資產之間的「相對強弱」（做多過去表現勝過同儕的資產、放空相對弱勢的資產）。

本文提出並系統性檢驗**時間序列動能（Time Series Momentum, TSMOM）**，又稱趨勢追蹤（Trend-Following）：
- **只看資產「自身過去的絕對超額報酬」**：若資產 $s$ 過去 $k$ 個月的超額報酬為正（$r_{t-k,t}^s > 0$），下一期做多；若為負，則放空。
- 直接呼應行為財務學（初始反應不足 *under-reaction* 與延遲過度反應 *delayed over-reaction*）以及理性定價理論針對「單一風險資產」的報酬可預測性推論。

---

## 2. 樣本資料與事前波動率估計 (Section 2)

### 2.1 標的範圍
- 涵蓋全球 **58 檔高流動性期貨與遠期合約**（1965–2009，主實證樣本為 1985–2009）：
  - **24 檔商品期貨**（原油、黃金、農產品、基本金屬等）
  - **12 組外匯遠期**（來自 9 種主要貨幣）
  - **9 檔已開發市場股指期貨**（S&P 500, DAX, FTSE 100, TOPIX 等）
  - **13 檔已開發國家公債期貨**（含美國 2Y, 5Y, 10Y, 30Y 公債等）

### 2.2 事前年化波動率估計（Eq. 1）
由於不同資產波動率差異極大（例如天然氣期貨波動率 53.3% 約為美國 2 年期公債 1.86% 的近 30 倍，文內最極端達 50 倍），作者對每一檔資產皆計算**指數加權移動平均（EWMA）事前年化波動率** $\sigma_t$：

$$\sigma_t^2 = 261 \sum_{i=0}^{\infty} (1-\delta)\delta^i \left(r_{t-1-i} - \bar{r}_t\right)^2 \tag{1}$$

- **261**：年化交易日數。
- **$\delta$**：權重質心（Center of Mass）設定為 **60 個交易日**，即 $\sum_{i=0}^\infty (1-\delta)\delta^i \cdot i = \frac{\delta}{1-\delta} = 60 \implies \delta = \frac{60}{61} \approx 0.9836$（在 `pandas` 中精確等價於 `ewm(com=60).var()`）。
- **無前視偏誤（No Look-Ahead Bias）**：於 $t-1$ 期計算的 $\sigma_{t-1}$ 僅用於縮放 $t$ 期報酬。

---

## 3. 核心實證與策略公式 (Sections 3–4)

### 3.1 跨期預測迴歸（Eq. 2 & Eq. 3，Fig. 1）
作者進行波動率標準化後的面板迴歸（依月份聚類標準誤）：

$$\frac{r_t^s}{\sigma_{t-1}^s} = \alpha + \beta_h \frac{r_{t-h}^s}{\sigma_{t-h-1}^s} + \varepsilon_t^s \tag{2}$$

$$\frac{r_t^s}{\sigma_{t-1}^s} = \alpha + \beta_h \cdot \mathrm{sign}\left(r_{t-h}^s\right) + \varepsilon_t^s \tag{3}$$

**關鍵發現**：
- **前 1–12 個月（$h = 1, \dots, 12$）**：全部呈現正向顯著趨勢延續（9 個月達統計顯著）。
- **第 13–60 個月**：多數轉為負向，呈現**長期部分反轉（Reversal）**，與「初期反應不足、後期過度反應」一致。

### 3.2 分散化 TSMOM 因子建構（Eq. 5，Section 4.1）
聚焦最經典的 **12 個月回溯期（$k=12$）、1 個月持有期（$h=1$）** 策略，每檔標的按目標年化波動率 **40%** 進行波動率倒數縮放（Inverse Volatility Scaling）：

$$r_{t,t+1}^{\text{TSMOM}, s} = \mathrm{sign}\left(r_{t-12,t}^s\right) \frac{40\%}{\sigma_t^s} r_{t,t+1}^s \tag{5}$$

跨所有當期可用標的 $S_t$ 等權平均，組成全市場分散化 TSMOM 投組（在 58 檔期貨下，組合年化波動率約為 **12%**）：

$$r_{t,t+1}^{\text{TSMOM}} = \frac{1}{S_t} \sum_{s=1}^{S_t} \mathrm{sign}\left(r_{t-12,t}^s\right) \frac{40\%}{\sigma_t^s} r_{t,t+1}^s$$

### 3.3 論文主要實證數據（1985–2009）
1. **58 檔合約全數獲利（Fig. 2）**：58 檔期貨 12M TSMOM 報酬**全數為正**，其中 **52 檔在 5% 水準下顯著大於零**；對被動長期做多迴歸後，90% 標的呈現正 Alpha。其中美國 **2 年期公債期貨**單一標的夏普值高達 ~1.05，冠居全場。
2. **回溯期 × 持有期穩健性（Table 2）**：$(k=12, h=1)$ 表現最強，多因子 Alpha 的 **$t$-統計量高達 6.61**；跨 1–12 個月回溯與持有期皆高度顯著，超過 24 個月後才遞減。
3. **極高風險調整報酬與因子獨立性（Table 3）**：
   - 多資產 TSMOM 年化夏普值超過 **1.0**（約為同期股票市場的 2.5 倍）；1966–1985 樣本外回測夏普值同樣高達 **1.1**。
   - 對 MSCI World、SMB、HML、UMD 迴歸，月 Alpha 高達 **1.58%（$t = 7.99$）**；即使控制全球跨資產價值與橫斷面動能（VAL / MOM Everywhere），月 Alpha 仍高達 **1.09%（$t = 5.40$）**。
4. **「動能微笑曲線」（TSMOM Smile，Fig. 4 & Table 3 Panel C）**：
   - TSMOM 對大盤一次項 Beta 接近 0（-0.01），但對**大盤報酬平方項顯著為正（係數 1.99，$t = 3.88$）**。
   - 類似跨式選擇權（Option Straddle）的**凸性報酬（Crisis Alpha）**：在極端大漲與極端崩盤（如 2008 年 Q4 金融海嘯）表現最好，但在危機結束急反轉時（如 2009 年 3–5 月）容易回吐。

---

## 4. TSMOM 與 XSMOM 的理論分解與市場微觀結構 (Sections 5–6)

1. **報酬來源分解（Eq. 6 & Eq. 7，Table 5）**：
   - 依 Lo & MacKinlay (1990) 與 Lewellen (2002) 分解，XSMOM 報酬包含「自身序列自共變異（Auto）」、「跨資產領先落後（Cross）」與「平均報酬變異（Mean）」。
   - 實證顯示，不論 TSMOM 或 XSMOM，**主要獲利來源皆為正的「自身序列自共變異（Auto）」**；而跨資產領先落後項對 XSMOM 反而造成負貢獻。因此 TSMOM 能完全解釋 XSMOM 與 Fama-French UMD 因子（Table 5 Panel C），反過來 XSMOM 卻無法完全解釋 TSMOM。
2. **投機者 vs 避險者（CFTC COT 籌碼分析，Section 6）**：
   - 透過 CFTC 持倉與 VAR 脈衝反應分析發現：**投機者（Speculators）順應 12 個月趨勢建倉並在約第 12 個月反轉前獲利了結**，本質上是向需要穩定避險部位的**避險者（Hedgers）**提供流動性並賺取趨勢溢酬。
   - 將期貨報酬拆為現貨價格變動（資訊擴散）與轉倉收益 Roll Yield（避險壓力）後發現：兩者皆貢獻 TSMOM，但僅現貨價格變動在 12 個月後出現部分反轉。

---

## 5. 從論文（期貨）落地到本研究（美股產業＋美債 ETF）的關鍵轉化

| 面向 | 論文原設定（期貨） | 本專案實作（美股產業 + 不同天期美債 ETF） |
|---|---|---|
| **標的池** | 58 檔全球股、債、匯、商品期貨 | **11 檔美股產業 ETF**（SPDR Select Sector）+ **5 檔不同天期美國公債 ETF**（SHY 1-3Y 至 TLT 20+Y） |
| **超額報酬** | 期貨本質即為超額報酬 | 以日頻還原報酬扣除 13 週美國國庫券利率（`^IRX`）計算超額報酬 |
| **槓桿與放空** | 期貨低保證金可輕易 20x+ 做多/放空低波動短債（如 2Y 債） | 現貨 ETF **無槓桿做多（Long-Only + Cash）** 為主，並同步保留論文原版 L/S 作為基準對照 |
| **集中度與優化** | 全標的等權風險平均（1/S） | 依讀書會方向：先以 **TSMOM > 0 濾網**汰除空頭資產，再選取**動能前 $n$ 大 ETF**，搭配 **EW / InvVol / ERC 風險平價 / MinVar / MaxSharpe** 五種投資組合優化 |
| **防禦機制** | 負動能時直接放空 | 負動能時不持有；當正動能標的數 $m < n$ 時，剩餘 $(n-m)/n$ 資金自動停泊現金（賺取無風險利率） |
