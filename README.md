# V30 Trend Rider - Standalone Backtester

This repository contains the standalone, fully executable backtester for the **V30 Trend Rider** strategy. 

## Strategy Logic (V30)
The V30 strategy is a pure intermediate-term trend following system for Indian Equities (NSE). It captures broad market moves by identifying established trends and entering on momentum surges.

### Entry Criteria (Long Only)
1. **Trend**: 50 SMA > 200 SMA (Golden Cross state) AND Close > 50 SMA
2. **Momentum**: ADX(14) > 25 (Strong trend environment)
3. **Trigger**: Close > 20 EMA

### Exit Criteria
- **Stop Loss**: Initial stop placed at the Supertrend (10, 3) value. 
- **Trailing Stop**: The stop loss trails the Supertrend UPWARDS only. If price breaks below Supertrend or gaps down below it, the position is closed.

## Usage

This is a single-file implementation with no external proprietary dependencies. It fetches 5 years of historical end-of-day data directly from Yahoo Finance across a sample mini-universe (top 10 Nifty stocks) and executes the backtester.

### Dependencies
```bash
pip install pandas numpy yfinance
```

### Execution
Simply run the script:
```bash
python v30_backtest.py
```

The script will:
1. Download 5 years of daily data for the sample universe.
2. Calculate RSI, SMA50/200, EMA20, ATR14, ADX14, and Supertrend.
3. Simulate trade entries and exits.
4. Output a summary to the console and save a detailed `v30_backtest_trades.csv` report.

*Note: Transaction costs (Brokerage+STT+Stamp) are modeled at a flat 0.325% per round trip.*
