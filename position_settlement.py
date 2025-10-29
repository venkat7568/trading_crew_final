#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
position_settlement.py - COMPLETE EOD SETTLEMENT SYSTEM
========================================================
Handles position closing, P&L calculation, and capital management.

KEY FEATURES:
✅ Fetches actual OHLC (Open, High, Low, Close) data
✅ Determines exit: Target hit, Stop hit, or EOD close
✅ Calculates realistic P&L with brokerage
✅ Validates capital and position sizes
✅ Prevents negative capital
✅ Works for both BUY and SELL positions

IMPORTANT: This is NOT a tool for agents!
This is internal system code for settlement after day ends.
"""

from datetime import datetime, timedelta
from typing import Dict, Optional, Tuple
import json

# Import your existing data fetcher
try:
    from tools.upstox_live_tools import get_historical_data
except ImportError:
    from upstox_live_tools import get_historical_data


# ============================================================================
# TRADING DAY CHECKER
# ============================================================================

def is_trading_day(date_str: str) -> bool:
    """
    Check if a date is a trading day by trying to fetch data.
    
    Args:
        date_str: Date in YYYY-MM-DD format
    
    Returns:
        True if it's a trading day, False otherwise
    """
    # Quick check: weekends
    date_obj = datetime.strptime(date_str, '%Y-%m-%d')
    if date_obj.weekday() >= 5:  # Saturday=5, Sunday=6
        return False
    
    # Try to fetch data for this date to confirm
    try:
        df = get_historical_data(
            symbol="RELIANCE",  # Use a liquid stock
            today=date_str,
            days=5,
            interval='day'
        )
        
        if df is None or df.empty:
            return False
        
        target_date = date_obj.date()
        date_matches = [idx for idx in df.index if idx.date() == target_date]
        
        return len(date_matches) > 0
        
    except:
        return False


def get_next_trading_day(date_str: str, max_days: int = 10) -> Optional[str]:
    """
    Find the next trading day after given date.
    
    Args:
        date_str: Starting date (YYYY-MM-DD)
        max_days: Maximum days to search ahead
    
    Returns:
        Next trading day as string (YYYY-MM-DD) or None
    """
    current = datetime.strptime(date_str, '%Y-%m-%d')
    
    for i in range(1, max_days + 1):
        next_date = current + timedelta(days=i)
        next_str = next_date.strftime('%Y-%m-%d')
        
        if is_trading_day(next_str):
            return next_str
    
    return None


def get_previous_trading_day(date_str: str, max_days: int = 10) -> Optional[str]:
    """
    Find the previous trading day before given date.
    
    Args:
        date_str: Starting date (YYYY-MM-DD)
        max_days: Maximum days to search back
    
    Returns:
        Previous trading day as string (YYYY-MM-DD) or None
    """
    current = datetime.strptime(date_str, '%Y-%m-%d')
    
    for i in range(1, max_days + 1):
        prev_date = current - timedelta(days=i)
        prev_str = prev_date.strftime('%Y-%m-%d')
        
        if is_trading_day(prev_str):
            return prev_str
    
    return None


# ============================================================================
# CONSTANTS
# ============================================================================

BROKERAGE_PER_TRADE = 30.0  # ₹30 per trade (entry + exit = ₹60 total)


# ============================================================================
# OHLC DATA FETCHER
# ============================================================================

def get_day_ohlc(symbol: str, date: str) -> Optional[Dict]:
    """
    Get OHLC (Open, High, Low, Close) prices for a specific date.
    
    HANDLES NON-TRADING DAYS:
    - If date is weekend/holiday, finds previous trading day
    - Returns OHLC from last trading day before requested date
    
    This is NOT a CrewAI tool. This is internal function used AFTER
    the trading day ends to settle positions.
    
    Args:
        symbol: Stock symbol (e.g., "RELIANCE", "TCS")
        date: Date in YYYY-MM-DD format
    
    Returns:
        {
            'date': '2025-08-01',
            'actual_date': '2025-08-01',  # May differ if date was non-trading day
            'open': 2845.50,
            'high': 2920.00,
            'low': 2780.00,
            'close': 2895.75,
            'volume': 1500000,
            'is_trading_day': True/False
        }
        
        Returns None if data not available.
    
    Example:
        # If requesting Saturday
        prices = get_day_ohlc("RELIANCE", "2024-09-14")  # Saturday
        # Returns Friday's data: {'date': '2024-09-13', 'is_trading_day': False}
    """
    try:
        requested_date = date
        actual_date = date
        is_trading = True
        
        # Check if it's a trading day
        if not is_trading_day(date):
            print(f"⚠️  {date} is not a trading day (weekend/holiday)")
            
            # Find previous trading day
            prev_trading = get_previous_trading_day(date)
            
            if not prev_trading:
                print(f"❌ Cannot find previous trading day for {date}")
                return None
            
            print(f"📅 Using previous trading day: {prev_trading}")
            actual_date = prev_trading
            is_trading = False
        
        # Fetch historical data
        historical_data = get_historical_data(
            symbol=symbol,
            today=actual_date,
            days=5,
            interval='day'
        )
        
        if historical_data is None or historical_data.empty:
            print(f"⚠️  No OHLC data for {symbol} on {actual_date}")
            return None
        
        # Filter to get data for our specific date
        target_date = datetime.strptime(actual_date, '%Y-%m-%d').date()
        
        # Try to find exact date match
        date_matches = [idx for idx in historical_data.index if idx.date() == target_date]
        
        if date_matches:
            # Found exact match
            row = historical_data.loc[date_matches[0]]
        else:
            # No exact match - get latest data before or on our date
            filtered = historical_data[historical_data.index.date <= target_date]
            if filtered.empty:
                print(f"⚠️  No data on or before {actual_date} for {symbol}")
                return None
            row = filtered.iloc[-1]
            actual_date = str(filtered.index[-1].date())
        
        # Parse OHLC from the row
        ohlc = {
            'date': requested_date,  # Original requested date
            'actual_date': actual_date,  # Actual date data is from
            'open': float(row['Open']),
            'high': float(row['High']),
            'low': float(row['Low']),
            'close': float(row['Close']),
            'volume': int(row['Volume']) if 'Volume' in row else 0,
            'is_trading_day': is_trading
        }
        
        return ohlc
        
    except Exception as e:
        print(f"❌ Error fetching OHLC for {symbol} on {date}: {e}")
        return None


# ============================================================================
# EXIT PRICE CALCULATOR
# ============================================================================

def calculate_exit_price_and_reason(
    position: Dict,
    ohlc: Dict
) -> Tuple[float, str, bool, bool]:
    """
    Determine how position should exit based on intraday price movement.
    
    Logic:
    ------
    For BUY positions:
        - If high >= target → EXIT at target (profit)
        - Else if low <= stop_loss → EXIT at stop_loss (loss)
        - Else → EXIT at closing price (partial profit/loss)
    
    For SELL positions:
        - If low <= target → EXIT at target (profit, because we sold high and buy back low)
        - Else if high >= stop_loss → EXIT at stop_loss (loss)
        - Else → EXIT at closing price (partial profit/loss)
    
    Args:
        position: Position dict with entry_price, target, stop_loss, direction
        ohlc: OHLC data with open, high, low, close
    
    Returns:
        Tuple of (exit_price, exit_reason, hit_target, hit_stop)
    
    Example:
        exit_price, reason, hit_target, hit_stop = calculate_exit_price_and_reason(
            position={'direction': 'BUY', 'target': 2900, 'stop_loss': 2800},
            ohlc={'high': 2920, 'low': 2780, 'close': 2895}
        )
        # Returns: (2900, "TARGET_HIT", True, False)
    """
    direction = position.get('direction', 'BUY')
    target = position.get('target', 0)
    stop_loss = position.get('stop_loss', 0)
    
    high = ohlc['high']
    low = ohlc['low']
    close = ohlc['close']
    
    if direction == 'BUY':
        # For BUY: Want price to go UP
        # Check if target was hit (high reached target)
        if high >= target:
            return target, "TARGET_HIT", True, False
        
        # Check if stop loss was hit (low reached stop)
        elif low <= stop_loss:
            return stop_loss, "STOP_HIT", False, True
        
        # Neither hit - close at closing price
        else:
            return close, "EOD_CLOSE", False, False
    
    else:  # SELL
        # For SELL: Want price to go DOWN
        # We sold at entry_price, want to buy back cheaper
        # Target is LOWER than entry (profit when price drops)
        # Stop is HIGHER than entry (loss when price rises)
        
        # Check if target was hit (low reached target - good for SELL)
        if low <= target:
            return target, "TARGET_HIT", True, False
        
        # Check if stop loss was hit (high reached stop - bad for SELL)
        elif high >= stop_loss:
            return stop_loss, "STOP_HIT", False, True
        
        # Neither hit - close at closing price
        else:
            return close, "EOD_CLOSE", False, False


# ============================================================================
# P&L CALCULATOR
# ============================================================================

def calculate_pnl(
    direction: str,
    entry_price: float,
    exit_price: float,
    quantity: int,
    brokerage_per_trade: float = BROKERAGE_PER_TRADE
) -> Dict:
    """
    Calculate complete P&L for a trade including brokerage.
    
    Args:
        direction: 'BUY' or 'SELL'
        entry_price: Entry price per share
        exit_price: Exit price per share
        quantity: Number of shares
        brokerage_per_trade: Brokerage per transaction (default ₹30)
    
    Returns:
        {
            'gross_pnl': 450.0,           # Before brokerage
            'total_brokerage': 60.0,      # Entry + Exit brokerage
            'net_pnl': 390.0,             # After brokerage
            'pnl_pct': 3.2,               # % return
            'entry_value': 12345.0,       # Total entry cost
            'exit_value': 12795.0         # Total exit value
        }
    
    Example:
        # BUY at 100, SELL at 105, 10 shares
        pnl = calculate_pnl('BUY', 100, 105, 10)
        # gross_pnl = (105 - 100) * 10 = 50
        # brokerage = 30 + 30 = 60
        # net_pnl = 50 - 60 = -10 (loss due to brokerage)
    """
    # Calculate price difference
    if direction == 'BUY':
        # BUY: Profit when exit > entry
        price_diff = exit_price - entry_price
    else:  # SELL
        # SELL: Profit when exit < entry (sold high, bought back low)
        price_diff = entry_price - exit_price
    
    # Calculate values
    entry_value = entry_price * quantity
    exit_value = exit_price * quantity
    gross_pnl = price_diff * quantity
    
    # Brokerage: Entry + Exit
    total_brokerage = brokerage_per_trade * 2  # ₹30 × 2 = ₹60
    
    # Net P&L
    net_pnl = gross_pnl - total_brokerage
    
    # Percentage return (based on entry value)
    pnl_pct = (net_pnl / entry_value * 100) if entry_value > 0 else 0
    
    return {
        'gross_pnl': round(gross_pnl, 2),
        'total_brokerage': round(total_brokerage, 2),
        'net_pnl': round(net_pnl, 2),
        'pnl_pct': round(pnl_pct, 2),
        'entry_value': round(entry_value, 2),
        'exit_value': round(exit_value, 2)
    }


# ============================================================================
# POSITION CLOSER
# ============================================================================

def close_position(position: Dict, date: str) -> Optional[Dict]:
    """
    Close a position at EOD with complete P&L calculation.
    
    This is the MAIN function that:
    1. Fetches OHLC data for the day
    2. Determines exit price (target/stop/close)
    3. Calculates P&L
    4. Returns closed position with all details
    
    Args:
        position: Open position dict with:
            - symbol: Stock symbol
            - direction: 'BUY' or 'SELL'
            - entry_price: Entry price
            - quantity: Number of shares
            - target: Target price
            - stop_loss: Stop loss price
            - opened_at: Date opened
        date: Date to close (YYYY-MM-DD)
    
    Returns:
        Complete closed position dict with:
        - All original position fields
        - exit_price: Exit price
        - exit_reason: Why it exited
        - hit_target: Boolean
        - hit_stop: Boolean
        - gross_pnl: P&L before brokerage
        - net_pnl: P&L after brokerage
        - pnl_pct: % return
        - closed_at: Date closed
        
        Returns None if cannot close (no data)
    
    Example:
        position = {
            'symbol': 'RELIANCE',
            'direction': 'BUY',
            'entry_price': 2845.50,
            'quantity': 10,
            'target': 2900.00,
            'stop_loss': 2800.00,
            'opened_at': '2025-08-01'
        }
        
        closed = close_position(position, '2025-08-01')
        if closed:
            print(f"Exit: ₹{closed['exit_price']:.2f}")
            print(f"P&L: ₹{closed['net_pnl']:.2f}")
            print(f"Reason: {closed['exit_reason']}")
    """
    symbol = position.get('symbol')
    
    print(f"\n  📊 Closing {symbol} ({position.get('direction')})...")
    
    # Step 1: Get OHLC data for the day
    ohlc = get_day_ohlc(symbol, date)
    
    if not ohlc:
        print(f"  ⚠️  Cannot close {symbol} - No OHLC data")
        return None
    
    print(f"     OHLC: O={ohlc['open']:.2f} H={ohlc['high']:.2f} L={ohlc['low']:.2f} C={ohlc['close']:.2f}")
    
    # Step 2: Determine exit price and reason
    exit_price, exit_reason, hit_target, hit_stop = calculate_exit_price_and_reason(
        position, ohlc
    )
    
    print(f"     Exit: ₹{exit_price:.2f} ({exit_reason})")
    
    # Step 3: Calculate P&L
    pnl = calculate_pnl(
        direction=position.get('direction'),
        entry_price=position.get('entry_price'),
        exit_price=exit_price,
        quantity=position.get('quantity')
    )
    
    print(f"     P&L: ₹{pnl['net_pnl']:,.2f} ({pnl['pnl_pct']:+.2f}%)")
    
    # Step 4: Create closed position record
    closed_position = {
        # Original position data
        **position,
        
        # Exit data
        'exit_price': exit_price,
        'exit_reason': exit_reason,
        'hit_target': hit_target,
        'hit_stop': hit_stop,
        'closed_at': date,
        
        # OHLC for reference
        'day_open': ohlc['open'],
        'day_high': ohlc['high'],
        'day_low': ohlc['low'],
        'day_close': ohlc['close'],
        
        # P&L
        'gross_pnl': pnl['gross_pnl'],
        'total_brokerage': pnl['total_brokerage'],
        'net_pnl': pnl['net_pnl'],
        'pnl_pct': pnl['pnl_pct'],
        'entry_value': pnl['entry_value'],
        'exit_value': pnl['exit_value']
    }
    
    return closed_position


# ============================================================================
# POSITION SIZE VALIDATOR
# ============================================================================

def validate_position_size(
    position_value: float,
    available_capital: float,
    max_position_pct: float = 25.0
) -> Tuple[bool, str]:
    """
    Validate if position size is acceptable.
    
    Checks:
    1. Capital must be positive
    2. Position value must not exceed available capital
    3. Position value must not exceed max % of total capital
    
    Args:
        position_value: Total value of position (price × quantity)
        available_capital: Available capital in account
        max_position_pct: Maximum % of capital per position (default 25%)
    
    Returns:
        Tuple of (is_valid: bool, reason: str)
    
    Example:
        valid, reason = validate_position_size(
            position_value=30000,
            available_capital=100000,
            max_position_pct=25.0
        )
        # Returns: (False, "Position ₹30,000 exceeds 25% limit (₹25,000)")
    """
    # Check 1: Capital must be positive
    if available_capital <= 0:
        return False, f"❌ No capital available (₹{available_capital:,.2f})"
    
    # Check 2: Position must not exceed available capital
    if position_value > available_capital:
        return False, f"❌ Position ₹{position_value:,.2f} exceeds available capital ₹{available_capital:,.2f}"
    
    # Check 3: Position must not exceed max % limit
    max_position_value = available_capital * (max_position_pct / 100)
    if position_value > max_position_value:
        return False, f"❌ Position ₹{position_value:,.2f} exceeds {max_position_pct}% limit (₹{max_position_value:,.2f})"
    
    # All checks passed
    return True, f"✅ Position ₹{position_value:,.2f} is valid"


# ============================================================================
# CAPITAL MANAGER
# ============================================================================

class CapitalManager:
    """
    Manages capital, validates trades, prevents bankruptcy.
    
    Features:
    - Tracks available capital
    - Validates position sizes
    - Prevents negative capital
    - Stops trading on bankruptcy
    """
    
    def __init__(self, initial_capital: float, max_position_pct: float = 25.0):
        """
        Initialize capital manager.
        
        Args:
            initial_capital: Starting capital
            max_position_pct: Max % of capital per position (default 25%)
        """
        self.initial_capital = initial_capital
        self.current_capital = initial_capital
        self.max_position_pct = max_position_pct
        self.is_bankrupt = False
        
        print(f"💰 Capital Manager Initialized: ₹{initial_capital:,.2f}")
    
    def can_trade(self) -> bool:
        """Check if trading is allowed."""
        if self.current_capital <= 0:
            self.is_bankrupt = True
            return False
        return True
    
    def validate_trade(self, position_value: float) -> Tuple[bool, str]:
        """
        Validate if a trade can be taken.
        
        Args:
            position_value: Total value of proposed position
        
        Returns:
            Tuple of (is_valid: bool, reason: str)
        """
        # Check bankruptcy
        if not self.can_trade():
            return False, "❌ BANKRUPT - Trading stopped"
        
        # Validate position size
        return validate_position_size(
            position_value,
            self.current_capital,
            self.max_position_pct
        )
    
    def reserve_capital(self, amount: float) -> bool:
        """
        Reserve capital for a position.
        
        Args:
            amount: Amount to reserve
        
        Returns:
            True if successful, False otherwise
        """
        if amount > self.current_capital:
            print(f"⚠️  Cannot reserve ₹{amount:,.2f} - Only ₹{self.current_capital:,.2f} available")
            return False
        
        self.current_capital -= amount
        print(f"  💵 Reserved: ₹{amount:,.2f} | Remaining: ₹{self.current_capital:,.2f}")
        return True
    
    def release_capital(self, amount: float, pnl: float):
        """
        Release capital after position closes.
        
        Args:
            amount: Original position value
            pnl: Profit/Loss on the position
        """
        # Return original capital + P&L
        self.current_capital += (amount + pnl)
        
        print(f"  💵 Released: ₹{amount:,.2f} + P&L ₹{pnl:,.2f} = ₹{self.current_capital:,.2f}")
        
        # Check bankruptcy
        if self.current_capital <= 0:
            self.is_bankrupt = True
            print(f"  ⚠️  BANKRUPT! Capital: ₹{self.current_capital:,.2f}")
    
    def get_status(self) -> Dict:
        """Get current capital status."""
        return {
            'initial_capital': self.initial_capital,
            'current_capital': self.current_capital,
            'total_pnl': self.current_capital - self.initial_capital,
            'pnl_pct': ((self.current_capital - self.initial_capital) / self.initial_capital * 100),
            'is_bankrupt': self.is_bankrupt
        }


# ============================================================================
# TESTING & EXAMPLES
# ============================================================================

if __name__ == "__main__":
    print("\n" + "="*80)
    print("🧪 TESTING POSITION SETTLEMENT SYSTEM")
    print("="*80 + "\n")
    
    # Example 0: Test Real OHLC Data Fetching
    print("\n📡 Example 0: Test Real OHLC Data Fetching")
    print("-" * 80)
    
    test_symbol = "RELIANCE"
    test_date = "2024-09-13"  # Use a past Friday with data
    
    print(f"Fetching OHLC for {test_symbol} on {test_date} (should be trading day)...")
    ohlc_test = get_day_ohlc(test_symbol, test_date)
    
    if ohlc_test:
        print(f"✅ SUCCESS! Got OHLC data:")
        print(f"   Requested: {ohlc_test['date']}")
        print(f"   Actual:    {ohlc_test['actual_date']}")
        print(f"   Trading:   {ohlc_test['is_trading_day']}")
        print(f"   Open:      ₹{ohlc_test['open']:,.2f}")
        print(f"   High:      ₹{ohlc_test['high']:,.2f}")
        print(f"   Low:       ₹{ohlc_test['low']:,.2f}")
        print(f"   Close:     ₹{ohlc_test['close']:,.2f}")
        print(f"   Volume:    {ohlc_test['volume']:,}")
    else:
        print(f"❌ FAILED to fetch OHLC data")
    
    # Test weekend/holiday handling
    print("\n📅 Example 0.5: Test Non-Trading Day Handling")
    print("-" * 80)
    
    weekend_date = "2024-09-14"  # Saturday
    print(f"Testing {weekend_date} (Saturday - should NOT be trading day)...")
    
    ohlc_weekend = get_day_ohlc(test_symbol, weekend_date)
    
    if ohlc_weekend:
        print(f"✅ Handled correctly!")
        print(f"   Requested: {ohlc_weekend['date']} (weekend)")
        print(f"   Actual:    {ohlc_weekend['actual_date']} (previous trading day)")
        print(f"   Trading:   {ohlc_weekend['is_trading_day']}")
        print(f"   Close:     ₹{ohlc_weekend['close']:,.2f}")
    else:
        print(f"❌ Failed to handle non-trading day")
    
    # Example 1: BUY position that hits target
    print("\n📊 Example 1: BUY Position - Target Hit")
    print("-" * 80)
    
    position1 = {
        'symbol': 'RELIANCE',
        'direction': 'BUY',
        'entry_price': 2845.50,
        'quantity': 10,
        'target': 2900.00,
        'stop_loss': 2800.00,
        'opened_at': '2025-08-01'
    }
    
    # Simulate OHLC where high touches target
    ohlc1 = {
        'date': '2025-08-01',
        'open': 2845.50,
        'high': 2920.00,  # Touches target!
        'low': 2830.00,
        'close': 2895.00
    }
    
    exit_price, reason, hit_target, hit_stop = calculate_exit_price_and_reason(position1, ohlc1)
    print(f"Exit Price: ₹{exit_price:.2f}")
    print(f"Reason: {reason}")
    print(f"Hit Target: {hit_target}, Hit Stop: {hit_stop}")
    
    pnl1 = calculate_pnl('BUY', 2845.50, exit_price, 10)
    print(f"Net P&L: ₹{pnl1['net_pnl']:.2f} ({pnl1['pnl_pct']:+.2f}%)")
    
    # Example 2: SELL position that hits stop
    print("\n📊 Example 2: SELL Position - Stop Hit")
    print("-" * 80)
    
    position2 = {
        'symbol': 'TCS',
        'direction': 'SELL',
        'entry_price': 3500.00,
        'quantity': 5,
        'target': 3450.00,  # Lower is better for SELL
        'stop_loss': 3550.00,  # Higher is worse for SELL
        'opened_at': '2025-08-01'
    }
    
    # Simulate OHLC where high touches stop
    ohlc2 = {
        'date': '2025-08-01',
        'open': 3500.00,
        'high': 3560.00,  # Touches stop! Bad for SELL
        'low': 3480.00,
        'close': 3520.00
    }
    
    exit_price2, reason2, hit_target2, hit_stop2 = calculate_exit_price_and_reason(position2, ohlc2)
    print(f"Exit Price: ₹{exit_price2:.2f}")
    print(f"Reason: {reason2}")
    print(f"Hit Target: {hit_target2}, Hit Stop: {hit_stop2}")
    
    pnl2 = calculate_pnl('SELL', 3500.00, exit_price2, 5)
    print(f"Net P&L: ₹{pnl2['net_pnl']:.2f} ({pnl2['pnl_pct']:+.2f}%)")
    
    # Example 3: Capital Manager
    print("\n💰 Example 3: Capital Manager")
    print("-" * 80)
    
    capital_mgr = CapitalManager(initial_capital=100000, max_position_pct=25)
    
    # Try to take a valid trade
    valid, reason = capital_mgr.validate_trade(position_value=20000)
    print(f"\nTrade 1 (₹20,000): {reason}")
    
    if valid:
        capital_mgr.reserve_capital(20000)
    
    # Try to take too large trade
    valid2, reason2 = capital_mgr.validate_trade(position_value=30000)
    print(f"\nTrade 2 (₹30,000): {reason2}")
    
    # Close position with profit
    capital_mgr.release_capital(20000, pnl=1500)
    
    status = capital_mgr.get_status()
    print(f"\n💰 Final Status:")
    print(f"   Capital: ₹{status['current_capital']:,.2f}")
    print(f"   P&L: ₹{status['total_pnl']:,.2f} ({status['pnl_pct']:+.2f}%)")
    
    # Example 4: Complete Position Close with Real Data
    if ohlc_test:
        print("\n🔄 Example 4: Complete Position Close with Real Data")
        print("-" * 80)
        
        # Create a test position using real OHLC data
        test_position = {
            'symbol': test_symbol,
            'direction': 'BUY',
            'entry_price': ohlc_test['open'],
            'quantity': 10,
            'target': ohlc_test['open'] * 1.02,  # 2% above open
            'stop_loss': ohlc_test['open'] * 0.98,  # 2% below open
            'opened_at': test_date
        }
        
        print(f"Testing position close for {test_symbol} on {test_date}")
        print(f"Entry: ₹{test_position['entry_price']:.2f}")
        print(f"Target: ₹{test_position['target']:.2f}")
        print(f"Stop: ₹{test_position['stop_loss']:.2f}")
        
        closed_position = close_position(test_position, test_date)
        
        if closed_position:
            print(f"\n✅ Position closed successfully!")
            print(f"   Exit Price: ₹{closed_position['exit_price']:.2f}")
            print(f"   Exit Reason: {closed_position['exit_reason']}")
            print(f"   Net P&L: ₹{closed_position['net_pnl']:.2f}")
            print(f"   P&L %: {closed_position['pnl_pct']:+.2f}%")
            print(f"   Hit Target: {closed_position['hit_target']}")
            print(f"   Hit Stop: {closed_position['hit_stop']}")
        else:
            print(f"❌ Failed to close position")
    
    print("\n" + "="*80)
    print("✅ ALL TESTS COMPLETED")
    print("="*80 + "\n")