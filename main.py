#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
main.py - COMPLETE ENTRY POINT
================================
Entry point for AI-powered intraday trading system.

KEY FEATURES:
✅ Opening price for entry
✅ Closing price for exit (or target/stop)
✅ Automatic non-trading day detection
✅ Multi-stage hybrid architecture
✅ Complete EOD settlement with OHLC
✅ Proper P&L calculation
✅ Capital protection

USAGE:
    # Live trading (paper mode)
    python main.py --mode live

    # Backtest
    python main.py --mode backtest --start 2024-08-01 --end 2024-08-31
    
    # Backtest with custom capital
    python main.py --mode backtest --start 2024-08-01 --end 2024-08-31 --capital 50000
"""

import argparse
import sys
import json
from datetime import datetime, timedelta
from trading_crew import TradingCrew
from backtesting import BacktestEngine


def main():
    """Main entry point."""
    
    parser = argparse.ArgumentParser(
        description='AI-Powered Intraday Trading System',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Live trading today
  python main.py --mode live
  
  # Backtest 1 week
  python main.py --mode backtest --start 2024-09-09 --end 2024-09-15
  
  # Backtest 1 month
  python main.py --mode backtest --start 2024-08-01 --end 2024-08-31
  
  # Backtest with custom capital
  python main.py --mode backtest --start 2024-08-01 --end 2024-08-31 --capital 50000

Features:
  • Automatic weekend/holiday detection
  • OHLC-based position settlement
  • Target/Stop detection from intraday data
  • Proper P&L calculation with brokerage
  • Capital validation and bankruptcy protection
  • Comprehensive daily activity logs

Architecture:
  Stage 1: Stock Selection (5-8 stocks)
  Stage 2: Fast Filter (parallel validation)
  Stage 3: Deep Analysis (AI with freedom)
  Stage 4: Smart Execution (capital validation)
  Stage 5: EOD Settlement (OHLC-based P&L)

Entry/Exit:
  Entry: Opening price
  Exit: Target/Stop (if hit) or Closing price (EOD)
  Brokerage: ₹30 per trade (₹60 round trip)
        """
    )
    
    parser.add_argument(
        '--mode',
        type=str,
        required=True,
        choices=['live', 'backtest'],
        help='Trading mode: live or backtest'
    )
    
    parser.add_argument(
        '--start',
        type=str,
        help='Backtest start date (YYYY-MM-DD)'
    )
    
    parser.add_argument(
        '--end',
        type=str,
        help='Backtest end date (YYYY-MM-DD)'
    )
    
    parser.add_argument(
        '--capital',
        type=float,
        default=100000.0,
        help='Trading capital in INR (default: 100000)'
    )
    
    parser.add_argument(
        '--output',
        type=str,
        help='Output file for backtest results'
    )
    
    parser.add_argument(
        '--verbose',
        action='store_true',
        help='Enable verbose output'
    )
    
    args = parser.parse_args()
    
    # Validate
    if args.mode == 'backtest':
        if not args.start or not args.end:
            print("❌ Error: --start and --end required for backtest")
            parser.print_help()
            sys.exit(1)
    
    # Print banner
    print_banner()
    print_architecture_info()
    
    # Run
    if args.mode == 'live':
        run_live_mode(args.capital, args.verbose)
    else:
        run_backtest_mode(
            args.start,
            args.end,
            args.capital,
            args.output,
            args.verbose
        )


def print_banner():
    """Print banner."""
    banner = """
╔═══════════════════════════════════════════════════════════════════════════════╗
║                                                                               ║
║                   🤖 AI-POWERED INTRADAY TRADING SYSTEM 🤖                    ║
║                                                                               ║
║                     Complete System v4.0 with Settlement                      ║
║                      OHLC-Based • Target/Stop Detection                       ║
║                                                                               ║
╚═══════════════════════════════════════════════════════════════════════════════╝
    """
    print(banner)


def print_architecture_info():
    """Print architecture info."""
    print(f"\n{'='*80}")
    print("🏗️  SYSTEM ARCHITECTURE")
    print(f"{'='*80}")
    print("""
📋 STAGE 1: Stock Selection
   • Select 5-8 stocks from Nifty 50
   • Recent news (≤7 days)
   • Both BUY & SELL opportunities
   
⚡ STAGE 2: Fast Filter (Parallel)
   • Quick validation
   • Basic checks only
   
🔬 STAGE 3: Deep Analysis (AI Freedom)
   • Technical analysis (35%)
   • News analysis (30%)
   • Story/narrative (20%)
   • Fundamental quality (15%)
   • Composite score ≥50% for approval
   • AI can override with reasoning
   
🎯 STAGE 4: Smart Execution
   • Capital validation
   • Max 25% per position
   • Bankruptcy protection
   • Execute top 5 trades
   
🔚 STAGE 5: EOD Settlement
   • Fetch OHLC data
   • Check if high ≥ target (BUY) or low ≤ target (SELL)
   • Check if low ≤ stop (BUY) or high ≥ stop (SELL)
   • Otherwise close at closing price
   • Calculate P&L with ₹60 brokerage
   • Update capital

🔑 KEY FEATURES:
   ✓ Entry: Opening price
   ✓ Exit: Target/Stop/Close (EOD)
   ✓ Auto-skip weekends/holidays
   ✓ Real OHLC data for settlement
   ✓ Proper P&L calculation
   ✓ Capital protection (stops at ₹0)
   ✓ Comprehensive logging
    """)
    print(f"{'='*80}\n")


def run_live_mode(capital: float, verbose: bool = False):
    """Run live trading."""
    print(f"\n{'='*80}")
    print("🟢 LIVE TRADING MODE")
    print(f"{'='*80}")
    print(f"📅 Date: {datetime.now().date()}")
    print(f"💰 Capital: ₹{capital:,.2f}")
    print(f"🔄 Mode: PAPER TRADING")
    print(f"🔑 Entry: Opening price")
    print(f"🔑 Exit: Target/Stop/Close")
    print(f"{'='*80}\n")
    
    # Check if today is trading day
    from position_settlement import is_trading_day
    today_str = datetime.now().date().isoformat()
    
    if not is_trading_day(today_str):
        day_name = datetime.now().strftime('%A')
        print(f"⚠️  Today is {day_name} - Not a trading day!")
        print(f"💤 Market is closed (weekend/holiday)")
        print(f"\n❌ Cannot run live trading on non-trading day\n")
        sys.exit(0)
    
    # Confirm
    try:
        response = input("⚠️  Ready to start? (yes/no): ").strip().lower()
        if response not in ['yes', 'y']:
            print("\n❌ Cancelled.")
            sys.exit(0)
    except KeyboardInterrupt:
        print("\n\n❌ Cancelled.")
        sys.exit(0)
    
    try:
        print("\n🚀 Starting trading cycle...\n")
        
        # Run with today=None for live mode
        crew = TradingCrew(capital=capital, today=None)
        result = crew.run_daily_cycle()
        
        # Print summary
        print(f"\n\n{'='*80}")
        print("📊 FINAL SUMMARY")
        print(f"{'='*80}")
        
        print(f"\n💰 CAPITAL:")
        print(f"  Starting: ₹{result.get('initial_capital', 0):,.2f}")
        print(f"  Ending:   ₹{result.get('final_capital', 0):,.2f}")
        print(f"  P&L:      ₹{result.get('total_pnl', 0):,.2f}")
        
        print(f"\n📊 TRADES:")
        print(f"  Executed: {result.get('trades_executed', 0)}")
        print(f"  Rejected: {result.get('trades_rejected', 0)}")
        print(f"  Win Rate: {result.get('win_rate', 0):.1f}%")
        
        if verbose:
            print(f"\n📋 FULL RESULT:")
            print(json.dumps(result, indent=2, ensure_ascii=False))
        
        print(f"\n{'='*80}\n")
        
        # Save
        filename = f"live_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(result, f, indent=2, ensure_ascii=False)
        
        print(f"💾 Saved: {filename}\n")
        print("✅ Completed!\n")
        
    except KeyboardInterrupt:
        print("\n\n⚠️  Interrupted.")
        sys.exit(0)
    except Exception as e:
        print(f"\n\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


def run_backtest_mode(
    start_date: str,
    end_date: str,
    capital: float,
    output_file: str = None,
    verbose: bool = False
):
    """Run backtest."""
    print(f"\n{'='*80}")
    print("🔵 BACKTEST MODE")
    print(f"{'='*80}")
    print(f"📅 Period: {start_date} to {end_date}")
    print(f"💰 Capital: ₹{capital:,.2f}")
    print(f"🔑 Entry: Opening prices")
    print(f"🔑 Exit: Target/Stop/Close")
    print(f"📅 Non-trading days: Auto-skipped")
    print(f"{'='*80}\n")
    
    # Validate dates
    try:
        start_dt = datetime.fromisoformat(start_date)
        end_dt = datetime.fromisoformat(end_date)
        
        if start_dt >= end_dt:
            print("❌ Error: Start must be before end")
            sys.exit(1)
        
        # Check future
        now = datetime.now()
        if start_dt > now:
            print(f"❌ Error: Start {start_date} is in future!")
            print(f"   Today: {now.date()}")
            sys.exit(1)
        
        if end_dt > now:
            print(f"⚠️  Warning: End is future. Adjusting to today.")
            end_date = now.strftime('%Y-%m-%d')
            end_dt = now
        
        duration = (end_dt - start_dt).days
        print(f"📊 Duration: {duration} days")
        print(f"⏱️  Estimated: ~{duration * 0.5:.0f} minutes\n")
        
        # Confirm
        try:
            response = input("Continue? (yes/no): ").strip().lower()
            if response not in ['yes', 'y']:
                print("\n❌ Cancelled.")
                sys.exit(0)
        except KeyboardInterrupt:
            print("\n\n❌ Cancelled.")
            sys.exit(0)
        
        print("\n🚀 Starting backtest...\n")
        
    except ValueError:
        print(f"❌ Error: Invalid date format. Use YYYY-MM-DD")
        sys.exit(1)
    
    # Run backtest
    try:
        backtest = BacktestEngine(
            start_date=start_date,
            end_date=end_date,
            capital=capital
        )
        
        results = backtest.run()
        
        # Save
        if output_file is None:
            output_file = f"backtest_{start_date}_to_{end_date}.json"
        
        backtest.save_results(output_file)
        
        # Summary
        perf = results.get('performance', {})
        config = results.get('config', {})
        
        print(f"\n{'🎉'*40}")
        print("BACKTEST COMPLETED!")
        print(f"{'🎉'*40}\n")
        
        print("📊 QUICK SUMMARY:")
        print(f"  Total Return:  {perf.get('total_return_pct', 0):+.2f}%")
        print(f"  Total P&L:     ₹{perf.get('total_pnl', 0):,.2f}")
        print(f"  Win Rate:      {perf.get('win_rate', 0):.1f}%")
        print(f"  Max Drawdown:  {perf.get('max_drawdown', 0):.2f}%")
        print(f"  Sharpe Ratio:  {perf.get('sharpe_ratio', 0):.2f}")
        print(f"  Total Trades:  {perf.get('total_trades', 0)}")
        print(f"  Calendar Days: {config.get('total_calendar_days', 0)}")
        print(f"  Trading Days:  {config.get('trading_days', 0)}")
        print(f"  Skipped Days:  {config.get('skipped_days', 0)}")
        
        print(f"\n💾 Results: {output_file}")
        print("\n✅ Backtest completed!\n")
        
    except KeyboardInterrupt:
        print("\n\n⚠️  Interrupted.")
        sys.exit(0)
    except Exception as e:
        print(f"\n\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()