import os
import pandas as pd
import numpy as np
import yfinance as yf
from datetime import datetime, timedelta

# ==============================================================================
# V30 TREND RIDER - STANDALONE BACKTESTER
# ==============================================================================

# --- STRATEGY PARAMETERS ---
CAPITAL_PER_TRADE = 20000
TRANSACTION_COST_PCT = 0.325  # 0.325% per round trip (buy + sell + taxes)

def calculate_indicators(df):
    """Calculates necessary technical indicators for V30 Trend Rider."""
    df = df.copy()
    
    # 1. RSI 14
    delta = df['Close'].diff()
    gain = (delta.where(delta > 0, 0)).rolling(14).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(14).mean()
    df['rsi_14'] = 100 - (100 / (1 + (gain / loss)))
    
    # 2. Moving Averages
    df['ema_20'] = df['Close'].ewm(span=20, adjust=False).mean()
    df['sma_50'] = df['Close'].rolling(50).mean()
    df['sma_200'] = df['Close'].rolling(200).mean()
    
    # 3. ATR 14
    high_low = df['High'] - df['Low']
    high_close = (df['High'] - df['Close'].shift()).abs()
    low_close = (df['Low'] - df['Close'].shift()).abs()
    true_range = pd.concat([high_low, high_close, low_close], axis=1).max(axis=1)
    df['atr_14'] = true_range.rolling(14).mean()
    
    # 4. Supertrend (10, 3)
    m = 3
    mid = (df['High'] + df['Low']) / 2
    atr = df['atr_14']
    upper = (mid + (m * atr)).values
    lower = (mid - (m * atr)).values
    close_arr = df['Close'].values
    
    st = np.zeros(len(df))
    st_dir = np.ones(len(df))
    
    for i in range(1, len(df)):
        if np.isnan(upper[i]) or np.isnan(lower[i]): continue
        if upper[i] > upper[i-1] and close_arr[i-1] <= upper[i-1]: upper[i] = upper[i-1]
        if lower[i] < lower[i-1] and close_arr[i-1] >= lower[i-1]: lower[i] = lower[i-1]
        
        if st_dir[i-1] == 1:
            st_dir[i] = -1 if close_arr[i] < lower[i] else 1
        else:
            st_dir[i] = 1 if close_arr[i] > upper[i] else -1
                
        st[i] = lower[i] if st_dir[i] == 1 else upper[i]
        
    df['supertrend'] = st
    
    # 5. ADX (14)
    plus_dm = df['High'].diff()
    minus_dm = df['Low'].diff().abs()
    plus_dm = plus_dm.where((plus_dm > minus_dm) & (plus_dm > 0), 0)
    minus_dm_clean = minus_dm.where((minus_dm > plus_dm.abs()) & (minus_dm > 0), 0)
    alpha = 1 / 14
    adx_atr = true_range.ewm(alpha=alpha, adjust=False).mean()
    plus_dm_smoothed = plus_dm.ewm(alpha=alpha, adjust=False).mean()
    minus_dm_smoothed = minus_dm_clean.ewm(alpha=alpha, adjust=False).mean()
    plus_di = 100 * (plus_dm_smoothed / adx_atr)
    minus_di = 100 * (minus_dm_smoothed / adx_atr)
    dx = 100 * ((plus_di - minus_di).abs() / (plus_di + minus_di))
    df['adx'] = dx.ewm(alpha=alpha, adjust=False).mean()
    
    df.dropna(inplace=True)
    return df

def simulate_v30(df, symbol):
    """Simulates the V30 Trend Rider Strategy."""
    trades = []
    in_trade = False
    entry_price = 0
    entry_date = None
    stop_loss = 0
    highest_high = 0
    
    # Needs at least 200 days warmup for SMA200
    if len(df) < 200: return []
    
    for i in range(200, len(df)):
        row = df.iloc[i]
        
        if in_trade:
            curr_price = row['Close']
            curr_low = row['Low']
            curr_high = row['High']
            signal_exit = False
            exit_reason = ""
            
            # SL hit check (gap handling using Open)
            if row['Open'] < stop_loss:
                signal_exit = True
                exit_price = row['Open']
                exit_reason = "SL_Gap"
            elif curr_low < stop_loss:
                signal_exit = True
                exit_price = stop_loss
                exit_reason = "SL"
                
            # Trailing Stop Update (Supertrend Trailing)
            if row['supertrend'] > stop_loss:
                stop_loss = row['supertrend']
                
            if curr_high > highest_high:
                highest_high = curr_high
                
            if signal_exit:
                gross_pnl = (exit_price - entry_price) / entry_price
                net_pnl = gross_pnl - (TRANSACTION_COST_PCT / 100)
                trades.append({
                    'symbol': symbol,
                    'entry_date': entry_date,
                    'entry_price': entry_price,
                    'exit_date': row.name.date(),
                    'exit_price': exit_price,
                    'net_pnl': net_pnl,
                    'exit_reason': exit_reason
                })
                in_trade = False
                
        else:
            # V30 Entry Logic
            is_uptrend = (row['sma_50'] > row['sma_200']) and (row['Close'] > row['sma_50'])
            is_momentum = row['adx'] > 25
            is_trigger = row['Close'] > row['ema_20']
            
            # Additional V30 constraints (Volume > SMA20, RSI > 50)
            # Keeping it pure price-action for standalone demo
            if is_uptrend and is_momentum and is_trigger:
                in_trade = True
                entry_price = row['Close']
                entry_date = row.name.date()
                highest_high = row['High']
                stop_loss = row['supertrend'] if row['supertrend'] > 0 else row['Close'] * 0.95
                
    return trades

def fetch_data(symbol, start_date, end_date):
    print(f"Fetching {symbol}...")
    try:
        df = yf.download(f"{symbol}.NS", start=start_date, end=end_date, progress=False, auto_adjust=True)
        if df.empty:
            return None
        # Handle multi-index columns from yfinance
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)
        return df
    except Exception as e:
        print(f"Failed to fetch {symbol}: {e}")
        return None

def main():
    # Nifty 50 Sample Universe
    universe = [
        "RELIANCE", "TCS", "HDFCBANK", "ICICIBANK", "BHARTIARTL", 
        "INFY", "ITC", "SBIN", "LNT", "BAJFINANCE"
    ]
    
    end_date = datetime.now()
    start_date = end_date - timedelta(days=365*5) # 5 Years
    
    all_trades = []
    
    for sym in universe:
        df = fetch_data(sym, start_date.strftime("%Y-%m-%d"), end_date.strftime("%Y-%m-%d"))
        if df is not None and len(df) > 200:
            df = calculate_indicators(df)
            trades = simulate_v30(df, sym)
            all_trades.extend(trades)
            
    if all_trades:
        trades_df = pd.DataFrame(all_trades)
        trades_df.to_csv("v30_backtest_trades.csv", index=False)
        wins = len(trades_df[trades_df['net_pnl'] > 0])
        total = len(trades_df)
        win_rate = (wins / total) * 100
        avg_pnl = trades_df['net_pnl'].mean() * 100
        
        print("\n=== V30 SUMMARY ===")
        print(f"Total Trades: {total}")
        print(f"Win Rate: {win_rate:.2f}%")
        print(f"Average PnL per Trade: {avg_pnl:.2f}%")
        print("Detailed trades saved to 'v30_backtest_trades.csv'")
    else:
        print("No trades generated.")

if __name__ == "__main__":
    main()
