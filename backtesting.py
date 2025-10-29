#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
backtesting.py - COMPLETE BACKTEST ENGINE
==========================================
Backtest engine with automatic trading day detection.

KEY FEATURES:
✅ Automatically skips weekends and holidays
✅ Only trades on actual trading days
✅ Proper capital tracking across days
✅ Comprehensive performance metrics
✅ No future data leakage

USAGE:
    backtest = BacktestEngine(
        start_date="2024-08-01",
        end_date="2024-08-31",
        capital=100000
    )
    results = backtest.run()
"""

import json
from datetime import datetime, timedelta
from typing import List, Dict

from trading_crew import TradingCrew


class BacktestEngine:
    """
    Backtest trading system on historical data.
    
    Automatically detects and skips non-trading days.
    """
    
    def __init__(
        self,
        start_date: str,
        end_date: str,
        capital: float = 100000.0,
        skip_weekends: bool = True  # Keep for compatibility but not used
    ):
        """
        Initialize backtest engine.
        
        Args:
            start_date: Start date (YYYY-MM-DD)
            end_date: End date (YYYY-MM-DD)
            capital: Starting capital
            skip_weekends: Deprecated - kept for compatibility
        
        Note: Non-trading days are automatically detected and skipped.
        """
        # Parse dates
        try:
            start_dt = datetime.fromisoformat(start_date)
            end_dt = datetime.fromisoformat(end_date)
        except ValueError as e:
            raise ValueError(f"Invalid date format. Use YYYY-MM-DD. Error: {e}")
        
        # Validate dates
        now = datetime.now()
        
        if start_dt > now:
            raise ValueError(
                f"❌ Start date {start_date} is in FUTURE!\n"
                f"   Today: {now.date()}\n"
                f"   Use past dates for backtesting."
            )
        
        if end_dt > now:
            print(f"\n⚠️  End date {end_date} is in future!")
            print(f"   Adjusting to today: {now.date()}\n")
            end_date = now.strftime('%Y-%m-%d')
            end_dt = now
        
        if start_dt >= end_dt:
            raise ValueError(f"Start {start_date} must be before end {end_date}")
        
        self.start_date = start_date
        self.end_date = end_date
        self.initial_capital = capital
        self.current_capital = capital
        
        self.daily_summaries = []
        self.skipped_days = []
        
        print(f"\n{'='*80}")
        print("🔬 BACKTEST ENGINE INITIALIZED")
        print(f"{'='*80}")
        print(f"📅 Period: {self.start_date} to {self.end_date}")
        print(f"💰 Capital: ₹{capital:,.2f}")
        print(f"🔑 Entry: Opening prices")
        print(f"🔑 Exit: Closing prices (or target/stop)")
        print(f"📅 Non-trading days: Automatically skipped")
        print(f"{'='*80}\n")
    
    def run(self) -> Dict:
        """
        Run complete backtest.
        
        Returns:
            Backtest results and performance metrics
        """
        print(f"\n{'🚀'*40}")
        print("STARTING BACKTEST")
        print(f"{'🚀'*40}\n")
        
        # Generate all calendar days
        all_days = self._get_all_days()
        total_calendar_days = len(all_days)
        
        print(f"📊 Total calendar days: {total_calendar_days}\n")
        
        if total_calendar_days == 0:
            return self._empty_result()
        
        # Loop through each day
        trading_days_count = 0
        
        for i, date_str in enumerate(all_days, 1):
            print(f"\n{'='*80}")
            print(f"📅 DAY {i}/{total_calendar_days}: {date_str}")
            
            # Get day name
            date_obj = datetime.fromisoformat(date_str)
            day_name = date_obj.strftime('%A')
            print(f"   {day_name}")
            print(f"{'='*80}")
            
            # Run trading crew for this date
            # It will automatically skip if non-trading day
            try:
                crew = TradingCrew(capital=self.current_capital, today=date_str)
                day_result = crew.run_daily_cycle()
                
                # Check if day was skipped
                if day_result.get('skipped'):
                    self.skipped_days.append({
                        'date': date_str,
                        'day_name': day_name,
                        'reason': day_result.get('reason', 'Non-trading day')
                    })
                    print(f"💤 Skipped - {day_result.get('reason')}")
                else:
                    # Trading day - update metrics
                    trading_days_count += 1
                    
                    day_pnl = day_result.get('total_pnl', 0)
                    self.current_capital = day_result.get('final_capital', self.current_capital)
                    
                    # Store result
                    day_summary = {
                        'date': date_str,
                        'day_name': day_name,
                        'capital': self.current_capital,
                        'pnl': day_pnl,
                        'trades': day_result.get('trades_executed', 0),
                        'result': day_result
                    }
                    
                    self.daily_summaries.append(day_summary)
                    
                    print(f"\n💰 EOD Capital: ₹{self.current_capital:,.2f}")
                    print(f"📊 Day P&L: ₹{day_pnl:,.2f}")
                
            except Exception as e:
                print(f"❌ Error on {date_str}: {e}")
                import traceback
                traceback.print_exc()
                
                # Mark as skipped due to error
                self.skipped_days.append({
                    'date': date_str,
                    'day_name': day_name,
                    'reason': f'Error: {str(e)}'
                })
                continue
        
        # Calculate performance
        performance = self._calculate_performance()
        
        # Print results
        self._print_results(performance, trading_days_count, total_calendar_days)
        
        return {
            'config': {
                'start_date': self.start_date,
                'end_date': self.end_date,
                'initial_capital': self.initial_capital,
                'final_capital': self.current_capital,
                'total_calendar_days': total_calendar_days,
                'trading_days': trading_days_count,
                'skipped_days': len(self.skipped_days)
            },
            'performance': performance,
            'daily_summaries': self.daily_summaries,
            'skipped_days': self.skipped_days
        }
    
    def _get_all_days(self) -> List[str]:
        """
        Generate list of ALL calendar days (including weekends/holidays).
        The trading crew will determine which are trading days.
        
        Returns:
            List of date strings (YYYY-MM-DD)
        """
        days = []
        current = datetime.fromisoformat(self.start_date)
        end = datetime.fromisoformat(self.end_date)
        
        while current <= end:
            days.append(current.strftime('%Y-%m-%d'))
            current += timedelta(days=1)
        
        return days
    
    def _calculate_performance(self) -> Dict:
        """Calculate performance metrics."""
        if not self.daily_summaries:
            return self._empty_performance()
        
        # Extract metrics
        pnls = [day['pnl'] for day in self.daily_summaries]
        capitals = [day['capital'] for day in self.daily_summaries]
        
        # Basic metrics
        total_pnl = self.current_capital - self.initial_capital
        total_return_pct = (total_pnl / self.initial_capital) * 100
        
        # Win/Loss metrics
        winning_days = [p for p in pnls if p > 0]
        losing_days = [p for p in pnls if p < 0]
        
        win_rate = (len(winning_days) / len(pnls) * 100) if pnls else 0
        avg_win = sum(winning_days) / len(winning_days) if winning_days else 0
        avg_loss = sum(losing_days) / len(losing_days) if losing_days else 0
        
        # Max drawdown
        peak = self.initial_capital
        max_dd = 0
        for capital in capitals:
            if capital > peak:
                peak = capital
            dd = ((peak - capital) / peak) * 100
            if dd > max_dd:
                max_dd = dd
        
        # Sharpe ratio (annualized)
        if len(pnls) > 1:
            returns = [p / self.initial_capital for p in pnls]
            avg_return = sum(returns) / len(returns)
            std_return = (sum([(r - avg_return)**2 for r in returns]) / (len(returns) - 1)) ** 0.5
            sharpe = (avg_return / std_return) * (252 ** 0.5) if std_return > 0 else 0
        else:
            sharpe = 0
        
        # Total trades
        total_trades = sum(day.get('trades', 0) for day in self.daily_summaries)
        
        # Best/worst days
        best_day = max(self.daily_summaries, key=lambda x: x['pnl']) if self.daily_summaries else {}
        worst_day = min(self.daily_summaries, key=lambda x: x['pnl']) if self.daily_summaries else {}
        
        return {
            'initial_capital': self.initial_capital,
            'final_capital': self.current_capital,
            'total_pnl': total_pnl,
            'total_return_pct': total_return_pct,
            'trading_days': len(self.daily_summaries),
            'total_trades': total_trades,
            'winning_days': len(winning_days),
            'losing_days': len(losing_days),
            'win_rate': win_rate,
            'avg_win': avg_win,
            'avg_loss': avg_loss,
            'max_drawdown': max_dd,
            'sharpe_ratio': sharpe,
            'best_day': {
                'date': best_day.get('date', ''),
                'day_name': best_day.get('day_name', ''),
                'pnl': best_day.get('pnl', 0),
                'trades': best_day.get('trades', 0)
            },
            'worst_day': {
                'date': worst_day.get('date', ''),
                'day_name': worst_day.get('day_name', ''),
                'pnl': worst_day.get('pnl', 0),
                'trades': worst_day.get('trades', 0)
            }
        }
    
    def _empty_result(self) -> Dict:
        """Return empty result."""
        return {
            'config': {
                'start_date': self.start_date,
                'end_date': self.end_date,
                'initial_capital': self.initial_capital,
                'total_calendar_days': 0,
                'trading_days': 0,
                'skipped_days': 0
            },
            'performance': self._empty_performance(),
            'daily_summaries': [],
            'skipped_days': []
        }
    
    def _empty_performance(self) -> Dict:
        """Return empty performance metrics."""
        return {
            'initial_capital': self.initial_capital,
            'final_capital': self.current_capital,
            'total_pnl': 0,
            'total_return_pct': 0,
            'trading_days': 0,
            'total_trades': 0,
            'winning_days': 0,
            'losing_days': 0,
            'win_rate': 0,
            'avg_win': 0,
            'avg_loss': 0,
            'max_drawdown': 0,
            'sharpe_ratio': 0,
            'best_day': {},
            'worst_day': {}
        }
    
    def _print_results(self, performance: Dict, trading_days: int, calendar_days: int):
        """Print backtest results."""
        print(f"\n\n{'🎯'*40}")
        print("BACKTEST RESULTS")
        print(f"{'🎯'*40}\n")
        
        print(f"{'='*80}")
        print("📊 PERFORMANCE SUMMARY")
        print(f"{'='*80}")
        print(f"Initial Capital:    ₹{performance['initial_capital']:>15,.2f}")
        print(f"Final Capital:      ₹{performance['final_capital']:>15,.2f}")
        print(f"Total P&L:          ₹{performance['total_pnl']:>15,.2f}")
        print(f"Return:             {performance['total_return_pct']:>15.2f}%")
        print(f"{'-'*80}")
        print(f"Calendar Days:      {calendar_days:>15}")
        print(f"Trading Days:       {trading_days:>15}")
        print(f"Skipped Days:       {len(self.skipped_days):>15} (weekends/holidays)")
        print(f"Total Trades:       {performance['total_trades']:>15}")
        print(f"Winning Days:       {performance['winning_days']:>15}")
        print(f"Losing Days:        {performance['losing_days']:>15}")
        print(f"Win Rate:           {performance['win_rate']:>15.2f}%")
        print(f"{'-'*80}")
        print(f"Avg Win:            ₹{performance['avg_win']:>15,.2f}")
        print(f"Avg Loss:           ₹{performance['avg_loss']:>15,.2f}")
        print(f"Max Drawdown:       {performance['max_drawdown']:>15.2f}%")
        print(f"Sharpe Ratio:       {performance['sharpe_ratio']:>15.2f}")
        print(f"{'='*80}\n")
        
        # Best and worst days
        if performance['best_day'].get('date'):
            print("🏆 BEST TRADING DAY:")
            print(f"  Date: {performance['best_day']['date']} ({performance['best_day']['day_name']})")
            print(f"  P&L: ₹{performance['best_day']['pnl']:,.2f}")
            print(f"  Trades: {performance['best_day']['trades']}")
            
            print("\n📉 WORST TRADING DAY:")
            print(f"  Date: {performance['worst_day']['date']} ({performance['worst_day']['day_name']})")
            print(f"  P&L: ₹{performance['worst_day']['pnl']:,.2f}")
            print(f"  Trades: {performance['worst_day']['trades']}")
        
        # Show some skipped days
        if self.skipped_days:
            print(f"\n📅 SKIPPED DAYS (Sample):")
            for skip in self.skipped_days[:5]:  # Show first 5
                print(f"  • {skip['date']} ({skip['day_name']}): {skip['reason']}")
            if len(self.skipped_days) > 5:
                print(f"  ... and {len(self.skipped_days) - 5} more")
        
        print(f"\n{'='*80}")
    
    def save_results(self, filename: str = "backtest_results.json"):
        """Save backtest results to file."""
        results = {
            'config': {
                'start_date': self.start_date,
                'end_date': self.end_date,
                'initial_capital': self.initial_capital,
                'final_capital': self.current_capital,
                'entry_price': 'Opening',
                'exit_price': 'Closing (or target/stop)'
            },
            'performance': self._calculate_performance(),
            'daily_summaries': self.daily_summaries,
            'skipped_days': self.skipped_days
        }
        
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(results, f, indent=2, ensure_ascii=False)
        
        print(f"\n💾 Results saved to: {filename}")


if __name__ == "__main__":
    print("\n🧪 Testing BacktestEngine\n")
    
    # Test with a week that includes weekend
    try:
        backtest = BacktestEngine(
            start_date="2024-09-09",  # Monday
            end_date="2024-09-15",    # Sunday (includes weekend)
            capital=100000
        )
        
        results = backtest.run()
        backtest.save_results("test_backtest_with_weekends.json")
        
        print("\n✅ Test completed!")
        print(f"   Trading days: {results['config']['trading_days']}")
        print(f"   Skipped days: {results['config']['skipped_days']}")
        
    except Exception as e:
        print(f"\n❌ Test failed: {e}")
        import traceback
        traceback.print_exc()