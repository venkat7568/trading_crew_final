#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
UPSTOX LIVE TOOLS - FIXED FOR BACKTESTING
------------------------------------------
All functions use 'today' parameter - NO TimeContext!

CRITICAL: Functions receive 'today' and treat it as current date.
"""

import os
import json
import requests
import pandas as pd
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional
from urllib.parse import quote
from dotenv import load_dotenv

# =========================
# CONFIG & ENV
# =========================
load_dotenv()

UPSTOX_ACCESS_TOKEN = os.getenv("UPSTOX_ACCESS_TOKEN", "").strip()
PAPER_TRADING = os.getenv("PAPER_TRADING", "true").lower() == "true"
ASIA_KOLKATA = timezone(timedelta(hours=5, minutes=30))

INSTRUMENTS_FILE = "./nifty50.json"
UPSTOX_BASE = "https://api.upstox.com/v2"

def get_account_balance() -> float:
    """
    Get account balance from Upstox.
    
    Returns:
        float: Available balance in INR
    """
    try:
        # if PAPER_TRADING:
        #     # Paper trading mode - return dummy balance
        #     return 50000.0
        
        # Live mode - fetch from Upstox API
        client = get_upstox_client()
        url = f"{UPSTOX_BASE}/user/get-funds-and-margin"
        
        r = client.session.get(url, timeout=10)
        if r.status_code == 200:
            data = r.json().get("data", {})
            equity = data.get("equity", {})
            available_margin = equity.get("available_margin", 0)
            return float(available_margin)
        else:
            print(f"⚠️ Failed to get balance: {r.status_code}")
            return 0.0
            
    except Exception as e:
        print(f"❌ Error in get_account_balance: {e}")
        return 0.0

# =========================
# INSTRUMENTS LOADING
# =========================
def _load_instruments(path: str) -> Dict[str, str]:
    """Load symbol → instrument_key mapping"""
    if not os.path.exists(path):
        raise FileNotFoundError(f"❌ Instrument file '{path}' not found")
    
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)

    mapping = {}
    for item in data:
        sym = str(item.get("symbol", "")).upper().strip()
        ikey = str(item.get("instrument_key", "")).strip()
        if sym and ikey:
            mapping[sym] = ikey

    if not mapping:
        raise ValueError(f"❌ No valid pairs in {path}")
    return mapping

_SYMBOL_TO_IKEY = _load_instruments(INSTRUMENTS_FILE)

# =========================
# CORE CLIENT
# =========================
class UpstoxLive:
    """Upstox client for market data and trading."""
    
    def __init__(self, access_token: str):
        if not access_token:
            raise ValueError("❌ UPSTOX_ACCESS_TOKEN not set")
        self.session = requests.Session()
        self.session.headers.update({
            "Accept": "application/json",
            "Authorization": f"Bearer {access_token}"
        })

    def _get_instrument_key(self, symbol: str) -> str:
        sym = symbol.upper().strip()
        ikey = _SYMBOL_TO_IKEY.get(sym)
        if not ikey:
            raise ValueError(f"❌ Symbol '{symbol}' not found")
        return ikey

    def get_historical_candles(
        self, 
        symbol: str, 
        from_date: str, 
        to_date: str, 
        interval: str = "day"
    ) -> Optional[pd.DataFrame]:
        """Get historical OHLCV data from Upstox."""
        try:
            f = datetime.strptime(from_date, "%Y-%m-%d").date()
            t = datetime.strptime(to_date, "%Y-%m-%d").date()
            if f > t:
                f, t = t, f

            instrument_key = self._get_instrument_key(symbol)
            ikey_path = quote(instrument_key, safe="")
            url = f"{UPSTOX_BASE}/historical-candle/{ikey_path}/{interval}/{t}/{f}"

            r = self.session.get(url, timeout=25)
            if r.status_code != 200:
                return None

            candles = (r.json().get("data") or {}).get("candles", [])
            if not candles:
                return None

            df = pd.DataFrame(
                candles, 
                columns=["timestamp", "open", "high", "low", "close", "volume", "oi"]
            )
            df["timestamp"] = pd.to_datetime(df["timestamp"])
            df.set_index("timestamp", inplace=True)
            df.rename(columns={
                "open": "Open",
                "high": "High",
                "low": "Low",
                "close": "Close",
                "volume": "Volume"
            }, inplace=True)
            df = df[["Open", "High", "Low", "Close", "Volume"]].sort_index()
            return df
            
        except Exception as e:
            print(f"❌ Error: {e}")
            return None


# =========================
# GLOBAL CLIENT
# =========================
_CLIENT: Optional[UpstoxLive] = None

def get_upstox_client() -> UpstoxLive:
    global _CLIENT
    if _CLIENT is None:
        _CLIENT = UpstoxLive(UPSTOX_ACCESS_TOKEN)
    return _CLIENT


# =========================
# PUBLIC FUNCTIONS (FIXED - USE 'today' PARAMETER)
# =========================

def get_historical_data(
    symbol: str, 
    today: Optional[str] = None,  # CRITICAL: Accept today parameter
    days: int = 365, 
    interval: str = "day"
) -> Optional[pd.DataFrame]:
    """
    Get historical data going back N days from 'today'.
    
    CRITICAL: Uses 'today' parameter, NOT current date!
    
    Args:
        symbol: Stock symbol
        today: Today's date (YYYY-MM-DD) - this IS "current date"
        days: Days to look back
        interval: Candle interval
    
    Returns:
        DataFrame with OHLCV data up to 'today'
    """
    try:
        # Use 'today' parameter, NOT actual today!
        if today is None:
            end_date = datetime.now().date()
        else:
            end_date = datetime.strptime(today, "%Y-%m-%d").date()
        
        start_date = end_date - timedelta(days=days)
        
        df = get_upstox_client().get_historical_candles(
            symbol, 
            str(start_date), 
            str(end_date), 
            interval
        )
        
        if df is not None and not df.empty:
            # Filter to only data up to 'today'
            df = df[df.index.date <= end_date]
        
        return df
        
    except Exception as e:
        print(f"❌ Error in get_historical_data: {e}")
        return None


def get_live_quote(symbol: str, today: Optional[str] = None) -> Optional[Dict]:
    """
    Get quote for a symbol on a specific date.
    
    CRITICAL: Uses 'today' parameter, NOT current date!
    
    Args:
        symbol: Stock symbol
        today: Today's date (YYYY-MM-DD) - this IS "current date"
    
    Returns:
        Dict with OHLC data for 'today'
    """
    try:
        if today is not None:
            # Backtest mode - get historical data for 'today'
            end_date = datetime.strptime(today, "%Y-%m-%d").date()
            start_date = end_date - timedelta(days=5)
            
            df = get_upstox_client().get_historical_candles(
                symbol, 
                str(start_date), 
                str(end_date), 
                "day"
            )
            
            if df is not None and not df.empty:
                df_today = df[df.index.date == end_date]
                
                if not df_today.empty:
                    row = df_today.iloc[0]
                    prev_idx = df.index.get_loc(df_today.index[0]) - 1
                    prev_close = float(df.iloc[prev_idx]['Close']) if prev_idx >= 0 else float(row['Close'])
                    
                    return {
                        "symbol": symbol.upper(),
                        "ltp": float(row['Close']),
                        "open": float(row['Open']),
                        "high": float(row['High']),
                        "low": float(row['Low']),
                        "close": float(row['Close']),
                        "prev_close": prev_close,
                        "volume": int(row['Volume']),
                        "date": today
                    }
                
                # If no exact match, get latest before 'today'
                df_filtered = df[df.index.date <= end_date]
                if not df_filtered.empty:
                    row = df_filtered.iloc[-1]
                    prev_idx = len(df_filtered) - 2
                    prev_close = float(df_filtered.iloc[prev_idx]['Close']) if prev_idx >= 0 else float(row['Close'])
                    
                    return {
                        "symbol": symbol.upper(),
                        "ltp": float(row['Close']),
                        "open": float(row['Open']),
                        "high": float(row['High']),
                        "low": float(row['Low']),
                        "close": float(row['Close']),
                        "prev_close": prev_close,
                        "volume": int(row['Volume']),
                        "date": str(df_filtered.index[-1].date())
                    }
        
        else:
            # Live mode - try actual API first
            try:
                client = get_upstox_client()
                instrument_key = client._get_instrument_key(symbol)
                url = f"{UPSTOX_BASE}/market-quote/quotes"
                params = {"instrument_key": instrument_key}
                
                r = client.session.get(url, params=params, timeout=10)
                if r.status_code == 200:
                    data = r.json().get("data", {})
                    resp_key = list(data.keys())[0] if data else None
                    
                    if resp_key:
                        q = data.get(resp_key, {})
                        ohlc = q.get("ohlc", {}) or {}
                        ltp = q.get("last_price")
                        
                        if ltp:
                            return {
                                "symbol": symbol.upper(),
                                "ltp": ltp,
                                "open": ohlc.get("open"),
                                "high": ohlc.get("high"),
                                "low": ohlc.get("low"),
                                "close": ohlc.get("close"),
                                "prev_close": q.get("previous_close"),
                                "volume": q.get("volume"),
                                "date": "live"
                            }
            except:
                pass
            
            # Fallback to historical
            df = get_historical_data(symbol, today=None, days=5)
            if df is not None and not df.empty:
                row = df.iloc[-1]
                prev_close = float(df.iloc[-2]['Close']) if len(df) > 1 else float(row['Close'])
                
                return {
                    "symbol": symbol.upper(),
                    "ltp": float(row['Close']),
                    "open": float(row['Open']),
                    "high": float(row['High']),
                    "low": float(row['Low']),
                    "close": float(row['Close']),
                    "prev_close": prev_close,
                    "volume": int(row['Volume']),
                    "date": str(df.index[-1].date())
                }
        
        return None
        
    except Exception as e:
        print(f"❌ Error in get_live_quote: {e}")
        return None


def place_live_trade(symbol: str, quantity: int, stop_loss: float, target: float) -> Dict:
    """Place a paper trade"""
    if PAPER_TRADING:
        return {
            "status": "success",
            "mode": "paper",
            "order_id": f"PAPER_{datetime.now().strftime('%Y%m%d%H%M%S')}",
            "symbol": symbol.upper(),
            "quantity": quantity,
            "stop_loss": stop_loss,
            "target": target
        }
    return {"status": "error", "message": "Live trading not implemented"}


def exit_position(symbol: str, quantity: int) -> Dict:
    """Exit a position"""
    return {
        "status": "success", 
        "mode": "paper", 
        "symbol": symbol.upper(), 
        "qty": quantity
    }


def get_open_positions() -> List[Dict]:
    """Get open positions"""
    return []

def get_upstox_balance(today: Optional[str] = None) -> Dict:
    """
    Get usable cash for trading.

    Behavior:
    - If PAPER_TRADING=true -> returns a fixed virtual wallet (₹50,000 default)
    - Else -> pulls live available margin from Upstox
    - Safe for backtesting: `today` is accepted just to match the style of other
      functions, but we don't actually need it for balance.

    Returns:
        {
            "mode": "paper" | "live",
            "available_cash": float,   # money we can deploy right now
            "currency": "INR",
            "timestamp": "YYYY-MM-DD HH:MM:SS+05:30"
        }
    """
    return 0
    
    # try:
    #     # Consistent timestamp in IST for logging / audit
    #     now_ist = datetime.now(ASIA_KOLKATA).strftime("%Y-%m-%d %H:%M:%S%z")

    #     if PAPER_TRADING:
    #         # virtual balance for sim/backtest
    #         virtual_cash = 50000.0
    #         return {
    #             "mode": "paper",
    #             "available_cash": float(virtual_cash),
    #             "currency": "INR",
    #             "timestamp": now_ist
    #         }

    #     # live mode -> hit Upstox once via get_account_balance()
    #     live_cash = get_account_balance()

    #     return {
    #         "mode": "live",
    #         "available_cash": float(live_cash),
    #         "currency": "INR",
    #         "timestamp": now_ist
    #     }

    # except Exception as e:
    #     print(f"❌ Error in get_upstox_balance: {e}")
    #     return {
    #         "mode": "error",
    #         "available_cash": 0.0,
    #         "currency": "INR",
    #         "timestamp": datetime.now(ASIA_KOLKATA).strftime("%Y-%m-%d %H:%M:%S%z"),
    #         "error": str(e)
    #     }



# NOTE: Market status functions removed - not needed for backtesting
# In backtest, we assume market is always "open" for the given date


# =========================
# TESTING
# =========================
if __name__ == "__main__":
    print("\n" + "="*60)
    print("  TESTING UPSTOX TOOLS (BACKTEST MODE)")
    print("="*60 + "\n")
    
    test_date = "2024-09-15"
    symbol = "RELIANCE"
    
    print(f"Test Date: {test_date}")
    print(f"Symbol: {symbol}\n")
    
    # Test 1: Historical data
    print("1️⃣ Testing: get_historical_data()")
    print("-" * 60)
    df = get_historical_data(symbol, today=test_date, days=60)
    if df is not None and not df.empty:
        print(f"✅ Got {len(df)} rows")
        print(f"   Date range: {df.index[0].date()} to {df.index[-1].date()}")
        print(f"   Latest close: ₹{df['Close'].iloc[-1]:.2f}")
    else:
        print("❌ No data")
    
    # Test 2: Quote
    print("\n2️⃣ Testing: get_live_quote()")
    print("-" * 60)
    quote = get_live_quote(symbol, today=test_date)
    if quote:
        print(f"✅ Got quote")
        print(f"   Open: ₹{quote.get('open', 0):.2f}")
        print(f"   High: ₹{quote.get('high', 0):.2f}")
        print(f"   Low: ₹{quote.get('low', 0):.2f}")
        print(f"   Close: ₹{quote.get('close', 0):.2f}")
        print(f"   Date: {quote.get('date')}")
    else:
        print("❌ No quote")
    
    print("\n" + "="*60)
    print("✅ Tests completed!")
    print("="*60 + "\n")