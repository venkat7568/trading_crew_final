#project\tools\time_context.py
# -*- coding: utf-8 -*-
"""
time_context.py
===============
Global time context for backtesting.
Agent never knows if it's live or backtest.
"""

from datetime import datetime, timezone, timedelta
from typing import Optional

ASIA_KOLKATA = timezone(timedelta(hours=5, minutes=30))


class TimeContext:
    """
    Global time context.
    
    In live mode: Returns real time
    In backtest mode: Returns simulated time
    
    Agent code NEVER knows the difference!
    """
    
    _simulated_date: Optional[datetime] = None
    _is_backtest: bool = False
    
    @classmethod
    def set_live_mode(cls):
        """Switch to live trading mode."""
        cls._is_backtest = False
        cls._simulated_date = None
        print("🟢 TIME CONTEXT: LIVE MODE")
    
    @classmethod
    def set_backtest_mode(cls, date: datetime):
        """
        Switch to backtest mode with simulated date.
        
        Args:
            date: The date the agent thinks is "today"
        """
        cls._is_backtest = True
        cls._simulated_date = date
        print(f"🔵 TIME CONTEXT: BACKTEST MODE → {date.date()}")
    
    @classmethod
    def now(cls) -> datetime:
        """
        Get current time.
        
        Returns real time in live mode.
        Returns simulated time in backtest mode.
        """
        if cls._is_backtest and cls._simulated_date:
            return cls._simulated_date
        return datetime.now(ASIA_KOLKATA)
    
    @classmethod
    def today(cls) -> datetime:
        """Get today's date at 9:00 AM."""
        now = cls.now()
        return now.replace(hour=9, minute=0, second=0, microsecond=0)
    
    @classmethod
    def is_backtest(cls) -> bool:
        """Check if in backtest mode."""
        return cls._is_backtest
    
    @classmethod
    def get_cutoff_datetime(cls) -> str:
        """
        Get cutoff datetime for tool queries.
        
        Returns ISO format string for filtering.
        Agent should only see data before this time.
        """
        return cls.now().isoformat()
    
    @classmethod
    def get_cutoff_date(cls) -> str:
        """Get cutoff date (YYYY-MM-DD) for tool queries."""
        return cls.now().date().isoformat()


# Example usage
if __name__ == "__main__":
    print("\n=== Testing TimeContext ===\n")
    
    # Live mode
    TimeContext.set_live_mode()
    print(f"Live mode - Now: {TimeContext.now()}")
    print(f"Live mode - Today: {TimeContext.today()}")
    print(f"Live mode - Cutoff: {TimeContext.get_cutoff_date()}")
    
    # Backtest mode
    test_date = datetime(2024, 6, 15, 9, 0, 0, tzinfo=ASIA_KOLKATA)
    TimeContext.set_backtest_mode(test_date)
    print(f"\nBacktest mode - Now: {TimeContext.now()}")
    print(f"Backtest mode - Today: {TimeContext.today()}")
    print(f"Backtest mode - Cutoff: {TimeContext.get_cutoff_date()}")
    print(f"Backtest mode - Is backtest: {TimeContext.is_backtest()}")