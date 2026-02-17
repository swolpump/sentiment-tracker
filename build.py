#!/usr/bin/env python3
"""
Stock Market Sentiment Tracker — Data Fetcher & Dashboard Generator
Fetches live data from Yahoo Finance (free, no key required), computes 8
sentiment indicators, and generates a self-contained HTML dashboard.

Usage: python3 build-sentiment.py
Output: sentiment-tracker.html (open in any browser)
"""

import json, math, urllib.request, time, os
from datetime import datetime

OUTPUT_DIR = os.environ.get("OUTPUT_DIR", os.path.dirname(os.path.abspath(__file__)))
YF_BASE = "https://query1.finance.yahoo.com/v8/finance/chart"
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36"

def fetch_yahoo(symbol, label=""):
    """Fetch 1 year of daily data from Yahoo Finance."""
    print(f"  Fetching {label} ({symbol})...", end=" ", flush=True)
    url = f"{YF_BASE}/{symbol}?range=1y&interval=1d"
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read().decode())
            result = data["chart"]["result"][0]
            timestamps = result["timestamp"]
            quote = result["indicators"]["quote"][0]
            closes = quote["close"]
            volumes = quote.get("volume", [])
            points = []
            for i, ts in enumerate(timestamps):
                c = closes[i]
                if c is None:
                    continue
                d = datetime.utcfromtimestamp(ts).strftime("%Y-%m-%d")
                v = volumes[i] if i < len(volumes) and volumes[i] is not None else 0
                points.append({"date": d, "close": c, "volume": v})
            print(f"OK -> {len(points)} days")
            return points
    except Exception as e:
        print(f"FAILED: {e}")
        return []

print("=" * 60)
print("Stock Market Sentiment Tracker - Fetching Live Data")
print("=" * 60)

sp500   = fetch_yahoo("%5EGSPC", "S&P 500")
time.sleep(0.5)
vix     = fetch_yahoo("%5EVIX", "VIX")
time.sleep(0.5)
hyg     = fetch_yahoo("HYG", "High Yield Bond ETF")
time.sleep(0.5)
lqd     = fetch_yahoo("LQD", "IG Corp Bond ETF")
time.sleep(0.5)
iwm     = fetch_yahoo("IWM", "Russell 2000 Small Cap")
time.sleep(0.5)
spy     = fetch_yahoo("SPY", "S&P 500 ETF")

if not sp500:
    print("\nERROR: Could not fetch S&P 500 data. Exiting.")
    exit(1)

print("\nComputing indicators...")

def norm(value, lo, hi):
    """Normalize to 0-100 greed scale."""
    return max(0, min(100, round(((value - lo) / (hi - lo)) * 100)))

def compute_rsi(prices, period=14):
    results = []
    for i in range(period, len(prices)):
        gains, losses = 0, 0
        for j in range(i - period + 1, i + 1):
            chg = prices[j]["close"] - prices[j-1]["close"]
            if chg > 0: gains += chg
            else: losses -= chg
        rs = 100 if losses == 0 else gains / losses
        rsi = 100 - (100 / (1 + rs))
        results.append({"date": prices[i]["date"], "value": round(rsi, 2)})
    return results

def compute_volatility(prices, window=30):
    results = []
    for i in range(window, len(prices)):
        sl = prices[i-window:i]
        returns = []
        for j in range(1, len(sl)):
            if sl[j-1]["close"] > 0 and sl[j]["close"] > 0:
                returns.append(math.log(sl[j]["close"] / sl[j-1]["close"]))
        if not returns:
            continue
        mean = sum(returns) / len(returns)
        var = sum((r - mean)**2 for r in returns) / max(len(returns)-1, 1)
        ann_vol = math.sqrt(var) * math.sqrt(252) * 100
        results.append({"date": prices[i]["date"], "value": round(ann_vol, 2)})
    return results

def compute_ma(prices, window=200):
    results = []
    for i in range(window - 1, len(prices)):
        avg = sum(prices[j]["close"] for j in range(i - window + 1, i + 1)) / window
        results.append({"date": prices[i]["date"], "ma": avg, "price": prices[i]["close"]})
    return results

date_map = {}

if vix:
    for d in vix:
        date_map.setdefault(d["date"], {})
        date_map[d["date"]]["vix"] = 100 - norm(d["close"], 12, 35)
        date_map[d["date"]]["_raw_vix"] = round(d["close"], 2)
    print(f"  VIX: {len(vix)} days")

if len(sp500) > 14:
    rsi_data = compute_rsi(sp500)
    for d in rsi_data:
        date_map.setdefault(d["date"], {})
        date_map[d["date"]]["rsi"] = norm(d["value"], 25, 75)
        date_map[d["date"]]["_raw_rsi"] = d["value"]
    print(f"  S&P 500 RSI: {len(rsi_data)} days")

if len(sp500) > 30:
    vol_data = compute_volatility(sp500, 30)
    for d in vol_data:
        date_map.setdefault(d["date"], {})
        date_map[d["date"]]["volatility"] = 100 - norm(d["value"], 8, 40)
        date_map[d["date"]]["_raw_volatility"] = d["value"]
    print(f"  Realized Volatility: {len(vol_data)} days")

if len(sp500) > 200:
    ma_data = compute_ma(sp500, 200)
    for d in ma_data:
        pct = ((d["price"] - d["ma"]) / d["ma"]) * 100
        date_map.setdefault(d["date"], {})
        date_map[d["date"]]["pricevma"] = norm(pct, -15, 25)
        date_map[d["date"]]["_raw_pricevma"] = round(pct, 2)
    print(f"  Price vs 200d MA: {len(ma_data)} days")
else:
    print(f"  Price vs 200d MA: SKIPPED (only {len(sp500)} days, need >200)")

if sp500:
    ath = 0
    dd_count = 0
    for d in sp500:
        if d["close"] > ath:
            ath = d["close"]
        dd = ((d["close"] - ath) / ath) * 100
        date_map.setdefault(d["date"], {})
        date_map[d["date"]]["drawdown"] = norm(dd, -25, 0)
        date_map[d["date"]]["_raw_drawdown"] = round(dd, 2)
        dd_count += 1
    print(f"  Drawdown from ATH: {dd_count} days")

if len(sp500) > 30:
    vt_count = 0
    for i in range(30, len(sp500)):
        avg = sum(sp500[j]["volume"] for j in range(i-30, i)) / 30
        if avg > 0:
            ratio = sp500[i]["volume"] / avg
            dt = sp500[i]["date"]
            date_map.setdefault(dt, {})
            date_map[dt]["volumetrend"] = norm(ratio, 0.5, 2.0)
            date_map[dt]["_raw_volumetrend"] = round(ratio, 3)
            vt_count += 1
    print(f"  Volume Trend: {vt_count} days")

if hyg and lqd:
    hyg_map = {d["date"]: d["close"] for d in hyg}
    lqd_map = {d["date"]: d["close"] for d in lqd}
    hy_count = 0
    for dt in hyg_map:
        if dt in lqd_map and lqd_map[dt] > 0:
            ratio = hyg_map[dt] / lqd_map[dt]
            date_map.setdefault(dt, {})
            date_map[dt]["hyspread"] = norm(ratio, 0.65, 0.80)
            date_map[dt]["_raw_hyspread"] = round(ratio, 4)
            hy_count += 1
    print(f"  High Yield Spread (HYG/LQD): {hy_count} days")

if iwm and spy:
    iwm_map = {d["date"]: d["close"] for d in iwm}
    spy_map = {d["date"]: d["close"] for d in spy}
    sc_count = 0
    for dt in iwm_map:
        if dt in spy_map and spy_map[dt] > 0:
            ratio = iwm_map[dt] / spy_map[dt]
            date_map.setdefault(dt, {})
            date_map[dt]["smallcap"] = norm(ratio, 0.30, 0.45)
            date_map[dt]["_raw_smallcap"] = round(ratio, 4)
            sc_count += 1
    print(f"  Small Cap/Large Cap (IWM/SPY): {sc_count} days")

indicator_keys = ["vix","rsi","volatility","pricevma","drawdown","volumetrend","hyspread","smallcap"]
daily_data = []
for date in sorted(date_map.keys()):
    entry = {"date": date}
    entry.update(date_map[date])
    count = sum(1 for k in indicator_keys if k in entry)
    if count >= 3:
        daily_data.append(entry)

print(f"\n  Total: {len(daily_data)} days with 3+ indicators")
if daily_data:
    print(f"  Date range: {daily_data[0]['date']} -> {daily_data[-1]['date']}")
else:
    print("  ERROR: No data available!")
    exit(1)

print("\nGenerating dashboard HTML...")

data_json = json.dumps(daily_data)
fetch_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

html_template = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "template.html"), "r").read()
html = html_template.replace("__DATA_JSON__", data_json).replace("__FETCH_TIME__", fetch_time)

output_path = os.path.join(OUTPUT_DIR, "index.html")
with open(output_path, "w", encoding="utf-8") as f:
    f.write(html)

print(f"\n" + "=" * 60)
print(f"Dashboard saved to: {output_path}")
print(f"Open it in your browser - no API calls needed, all data is embedded!")
print("=" * 60)
