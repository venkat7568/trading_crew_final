#project\tools\take_trade.py
# -*- coding: utf-8 -*-
"""
take_trade.py
=============
Unified trade execution tools for your AI agents.

Modes:
- PaperTradeEngine → logs trades locally (JSON)
- UpstoxTradeEngine → executes live orders via Upstox REST API

Usage:
    from take_trade import take_trade

    # Paper trade
    take_trade("RELIANCE", side="BUY", qty=2, stop_loss=1350, target=1400)

    # or force live
    take_trade("RELIANCE", side="BUY", qty=1, stop_loss=1350, target=1400, live=True)
"""

import os
import json
import time
from datetime import datetime, timezone, timedelta
from typing import Dict, List, Optional

from dotenv import load_dotenv
from tools.upstox_live_tools import get_upstox_client

load_dotenv()

# Config
PAPER_MODE = os.getenv("PAPER_TRADING", "true").lower() == "true"
TRADE_LOG_FILE = os.getenv("TRADE_LOG_FILE", "paper_trades.json")

ASIA_KOLKATA = timezone(timedelta(hours=5, minutes=30))


# ============================================================
# PAPER TRADE ENGINE
# ============================================================
class PaperTradeEngine:
    """Simulated trading for testing and backtesting."""

    def __init__(self, log_path: str = TRADE_LOG_FILE):
        self.log_path = log_path
        if not os.path.exists(log_path):
            with open(log_path, "w", encoding="utf-8") as f:
                json.dump([], f)

    def _load_trades(self) -> List[Dict]:
        try:
            with open(self.log_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return []

    def _save_trades(self, trades: List[Dict]):
        with open(self.log_path, "w", encoding="utf-8") as f:
            json.dump(trades, f, indent=2)

    def place_order(
        self,
        symbol: str,
        side: str,
        qty: int,
        stop_loss: float,
        target: float
    ) -> Dict:
        """Place a simulated paper order."""
        trade_id = f"PAPER_{int(time.time())}"
        entry_price = round((stop_loss + target) / 2, 2)  # mock midprice
        now = datetime.now(ASIA_KOLKATA).isoformat()

        trade = {
            "id": trade_id,
            "symbol": symbol.upper(),
            "side": side.upper(),
            "quantity": qty,
            "entry_price": entry_price,
            "stop_loss": stop_loss,
            "target": target,
            "timestamp": now,
            "status": "OPEN",
            "mode": "paper"
        }

        trades = self._load_trades()
        trades.append(trade)
        self._save_trades(trades)

        print(f"🧾 Paper trade placed: {trade}")
        return trade

    def close_order(self, trade_id: str, exit_price: float, status: str = "CLOSED"):
        trades = self._load_trades()
        for t in trades:
            if t["id"] == trade_id:
                t["exit_price"] = exit_price
                t["status"] = status
                t["exit_time"] = datetime.now(ASIA_KOLKATA).isoformat()
                break
        self._save_trades(trades)
        print(f"✅ Paper trade {trade_id} closed at ₹{exit_price}")
        return True

    def get_all_trades(self) -> List[Dict]:
        return self._load_trades()


# ============================================================
# UPSTOX LIVE TRADE ENGINE
# ============================================================
class UpstoxTradeEngine:
    """Executes live orders via Upstox API."""

    def __init__(self):
        self.client = get_upstox_client()

    def place_order(
        self,
        symbol: str,
        side: str,
        qty: int,
        stop_loss: float,
        target: float
    ) -> Dict:
        """Place live order through Upstox."""
        try:
            order = self.client.place_bracket_order(
                symbol=symbol,
                quantity=qty,
                side=side,
                stop_loss=stop_loss,
                target=target,
                product="I"
            )
            print(f"🚀 Live order placed: {order}")
            return order
        except Exception as e:
            print(f"❌ Live order failed: {e}")
            return {"status": "error", "message": str(e)}

    def exit_order(self, symbol: str, qty: int):
        """Close or square off position."""
        try:
            res = self.client.place_bracket_order(
                symbol=symbol,
                quantity=qty,
                side="SELL",
                stop_loss=0,
                target=0,
                product="I"
            )
            print(f"🧹 Live order exited: {res}")
            return res
        except Exception as e:
            print(f"❌ Exit failed: {e}")
            return {"status": "error", "message": str(e)}


# ============================================================
# UNIFIED WRAPPER
# ============================================================
def take_trade(
    symbol: str,
    side: str,
    qty: int = 1,
    stop_loss: float = 0.0,
    target: float = 0.0,
    live: bool = False
) -> Dict:
    """
    Take a trade automatically — decides between paper or live mode.
    """
    if live or not PAPER_MODE:
        engine = UpstoxTradeEngine()
        print(f"\n🔴 LIVE TRADE MODE ACTIVE\n")
    else:
        engine = PaperTradeEngine()
        print(f"\n🧾 PAPER TRADE MODE ACTIVE\n")

    result = engine.place_order(
        symbol=symbol, side=side, qty=qty, stop_loss=stop_loss, target=target
    )
    return result


# ============================================================
# CLI DEMO
# ============================================================
if __name__ == "__main__":
    symbol = input("Enter stock symbol (e.g. RELIANCE): ").strip().upper() or "RELIANCE"
    side = input("Buy or Sell: ").strip().upper() or "BUY"
    qty = int(input("Quantity: ").strip() or 1)
    sl = float(input("Stop loss: ").strip() or 2800)
    tgt = float(input("Target: ").strip() or 2900)
    mode = input("Live mode? (y/n): ").strip().lower()

    live = mode == "y"
    take_trade(symbol, side, qty, sl, tgt, live)
