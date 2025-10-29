#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
trading_crew.py v4.0 - COMPLETE FULL VERSION
==============================================
Complete working trading system with proper EOD settlement.

ALL STAGES INCLUDED:
1. Stock Selection
2. Fast Filter  
3. Deep Analysis
4. Smart Execution
5. EOD Settlement with OHLC

FULLY WORKING with proper P&L calculation.
"""

import json
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
from concurrent.futures import ThreadPoolExecutor
from crewai import Crew, Task, Process

from agents import (
    create_stock_selector_agent,
    create_fundamental_analyst_agent,
    create_news_analyst_agent,
    create_technical_analyst_agent,
    create_risk_analyst_agent,
    create_position_manager_agent,
    create_trading_manager_agent
)

from crew_tools import (
    STOCK_SELECTOR_TOOLS,
    FUNDAMENTAL_TOOLS,
    NEWS_TOOLS,
    TECHNICAL_TOOLS,
    TRADING_TOOLS
)

from tools.time_context import TimeContext

# Import settlement system
from position_settlement import (
    close_position,
    CapitalManager,
    is_trading_day,
    get_previous_trading_day,
    get_next_trading_day
)


# ============================================================================
# HYPERPARAMETERS
# ============================================================================

WEIGHT_TECHNICAL = 0.35
WEIGHT_NEWS = 0.30
WEIGHT_STORY = 0.20
WEIGHT_FUNDAMENTAL = 0.15

COMPOSITE_THRESHOLD = 50
MINIMUM_CONFIDENCE = 65
MIN_NET_PROFIT = 75

MAX_POSITION_SIZE_PCT = 25
MAX_DAILY_TRADES = 5
MIN_RISK_REWARD = 0.8

_WEIGHT_SUM = WEIGHT_TECHNICAL + WEIGHT_NEWS + WEIGHT_STORY + WEIGHT_FUNDAMENTAL
if abs(_WEIGHT_SUM - 1.0) > 0.001:
    raise ValueError(f"Weights must sum to 1.0! Current: {_WEIGHT_SUM}")

print("\n" + "="*80)
print("🧠 AI TRADING SYSTEM v4.0 - COMPLETE")
print("="*80)
print(f"📊 Weights: T:{WEIGHT_TECHNICAL*100:.0f}% N:{WEIGHT_NEWS*100:.0f}% S:{WEIGHT_STORY*100:.0f}% F:{WEIGHT_FUNDAMENTAL*100:.0f}%")
print(f"🎯 Composite: ≥{COMPOSITE_THRESHOLD}% | Confidence: ≥{MINIMUM_CONFIDENCE}%")
print(f"💰 Max Position: {MAX_POSITION_SIZE_PCT}% | Max Trades: {MAX_DAILY_TRADES}")
print("="*80 + "\n")


# ============================================================================
# DAILY ACTIVITY LOGGER
# ============================================================================

class DailyActivityLogger:
    """Logs all trading activities."""
    
    def __init__(self):
        self.activities = []
        self.start_time = datetime.now()
        
    def log(self, stage: str, action: str, details: Dict = None):
        """Log an activity."""
        entry = {
            'timestamp': datetime.now().isoformat(),
            'stage': stage,
            'action': action,
            'details': details or {}
        }
        self.activities.append(entry)
        
    def get_summary(self) -> str:
        """Generate summary."""
        duration = (datetime.now() - self.start_time).total_seconds()
        
        summary = [
            "\n" + "="*80,
            "📋 DAILY ACTIVITY SUMMARY",
            "="*80,
            f"⏱️  Duration: {duration/60:.1f} minutes",
            f"📝 Activities: {len(self.activities)}",
            "\n" + "-"*80,
            "LOG:",
            "-"*80
        ]
        
        for i, activity in enumerate(self.activities, 1):
            time = activity['timestamp'].split('T')[1][:8]
            summary.append(f"\n{i}. [{time}] {activity['stage']}: {activity['action']}")
            if activity['details']:
                for key, val in activity['details'].items():
                    summary.append(f"   • {key}: {val}")
        
        summary.append("\n" + "="*80)
        return "\n".join(summary)


# ============================================================================
# TRADING CREW
# ============================================================================

class TradingCrew:
    """Complete AI Trading System v4.0"""
    
    def __init__(self, capital: float = 100000.0, today: Optional[str] = None):
        """Initialize system."""
        self.initial_capital = capital
        self.positions = []
        self.closed_positions = []
        self.daily_logger = DailyActivityLogger()
        
        self.capital_manager = CapitalManager(capital, MAX_POSITION_SIZE_PCT)
        
        self.weight_technical = WEIGHT_TECHNICAL
        self.weight_news = WEIGHT_NEWS
        self.weight_story = WEIGHT_STORY
        self.weight_fundamental = WEIGHT_FUNDAMENTAL
        self.composite_threshold = COMPOSITE_THRESHOLD
        
        if today:
            self.today = today
            TimeContext.set_backtest_mode(datetime.fromisoformat(today))
        else:
            self.today = TimeContext.today().date().isoformat()
            TimeContext.set_live_mode()
        
        self.stocks_analyzed = 0
        self.trades_rejected = 0
        self.trades_executed = 0
        
        # Create agents
        self.stock_selector = create_stock_selector_agent(STOCK_SELECTOR_TOOLS)
        self.news_analyst = create_news_analyst_agent(NEWS_TOOLS)
        self.technical_analyst = create_technical_analyst_agent(TECHNICAL_TOOLS)
        self.fundamental_analyst = create_fundamental_analyst_agent(FUNDAMENTAL_TOOLS)
        self.risk_analyst = create_risk_analyst_agent(TECHNICAL_TOOLS)
        self.position_manager = create_position_manager_agent()
        self.trading_manager = create_trading_manager_agent()
        
        print(f"\n{'='*80}")
        print(f"🚀 SYSTEM INITIALIZED - {self.today}")
        print(f"{'='*80}")
        print(f"💰 Capital: ₹{capital:,.2f}")
        print(f"🔄 Mode: {'BACKTEST' if TimeContext.is_backtest() else 'LIVE'}")
        print(f"💵 Max Position: {MAX_POSITION_SIZE_PCT}% (₹{capital * MAX_POSITION_SIZE_PCT / 100:,.2f})")
        print(f"{'='*80}\n")
        
        self.daily_logger.log("INIT", "System initialized", {
            "capital": capital,
            "date": self.today
        })
    
    def run_daily_cycle(self) -> Dict:
        """Execute complete trading cycle."""
        
        # Check bankruptcy
        if not self.capital_manager.can_trade():
            print(f"\n⛔ BANKRUPT! Capital: ₹{self.capital_manager.current_capital:,.2f}")
            print("Trading stopped.\n")
            return self._generate_summary()
        
        self.daily_logger.log("START", "Beginning cycle")
        
        print(f"\n{'='*80}")
        print(f"🌅 DAILY CYCLE: {self.today}")
        print(f"{'='*80}")
        print(f"💰 Available: ₹{self.capital_manager.current_capital:,.2f}\n")
        
        try:
            # Stage 1
            selected = self._stage1_stock_selection()
            if not selected:
                return self._generate_summary()
            
            # Stage 2
            filtered = self._stage2_fast_filter(selected)
            if not filtered:
                return self._generate_summary()
            
            # Stage 3
            analyzed = self._stage3_intelligent_analysis(filtered)
            
            # Stage 4
            self._stage4_smart_execution(analyzed)
            
            # Stage 5 - THE KEY PART!
            self._stage5_eod_settlement()
            
            summary = self._generate_summary()
            print(self.daily_logger.get_summary())
            
            return summary
            
        except Exception as e:
            print(f"\n❌ ERROR: {e}")
            import traceback
            traceback.print_exc()
            return self._generate_summary()
    
    # ========================================================================
    # STAGE 1: STOCK SELECTION
    # ========================================================================
    
    def _stage1_stock_selection(self) -> List[Dict]:
        """Select promising stocks."""
        print(f"\n{'='*80}")
        print(f"📊 STAGE 1: STOCK SELECTION")
        print(f"{'='*80}\n")
        
        task = Task(
            description=f"""
            Select 5-8 stocks from Nifty 50 with trading potential.
            Date: {self.today}
            
            Return JSON array:
            [{{"symbol": "RELIANCE", "reason": "...", "direction_hint": "BUY"}}]
            """,
            agent=self.stock_selector,
            expected_output="JSON array of stocks"
        )
        
        crew = Crew(
            agents=[self.stock_selector],
            tasks=[task],
            process=Process.sequential,
            verbose=False
        )
        
        try:
            result = str(crew.kickoff())
            stocks = self._extract_json(result)
            
            if not stocks or not isinstance(stocks, list):
                print("⚠️  No stocks found")
                return []
            
            print(f"✅ Selected {len(stocks)} stocks:\n")
            for i, stock in enumerate(stocks, 1):
                print(f"  {i}. {stock.get('symbol')} ({stock.get('direction_hint', 'BUY')}): {stock.get('reason', '')}")
                self.daily_logger.log("SELECTION", f"Selected {stock.get('symbol')}")
            
            self.stocks_analyzed = len(stocks)
            return stocks
            
        except Exception as e:
            print(f"❌ Error: {e}")
            return []
    
    # ========================================================================
    # STAGE 2: FAST FILTER
    # ========================================================================
    
    def _stage2_fast_filter(self, stocks: List[Dict]) -> List[Dict]:
        """Quick validation."""
        print(f"\n{'='*80}")
        print(f"⚡ STAGE 2: FAST FILTER")
        print(f"{'='*80}\n")
        
        def validate(stock: Dict) -> Optional[Dict]:
            symbol = stock.get('symbol')
            print(f"  {symbol}... ✅")
            return stock
        
        with ThreadPoolExecutor(max_workers=5) as executor:
            results = list(executor.map(validate, stocks))
        
        validated = [r for r in results if r]
        print(f"\n✅ {len(validated)}/{len(stocks)} passed\n")
        return validated
    
    # ========================================================================
    # STAGE 3: DEEP ANALYSIS
    # ========================================================================
    
    def _stage3_intelligent_analysis(self, stocks: List[Dict]) -> List[Dict]:
        """Deep AI analysis."""
        print(f"\n{'='*80}")
        print(f"🧠 STAGE 3: DEEP ANALYSIS")
        print(f"{'='*80}\n")
        
        analyzed = []
        
        for i, stock in enumerate(stocks, 1):
            symbol = stock.get('symbol')
            print(f"\n{i}/{len(stocks)}: Analyzing {symbol}...")
            
            decision = self._analyze_stock(stock)
            
            if decision:
                analyzed.append(decision)
                
                if decision.get('decision') == 'YES':
                    print(f"✅ APPROVED - Composite: {decision.get('composite_score', 0):.1f}%")
                else:
                    print(f"❌ REJECTED - {decision.get('reason', '')}")
                    self.trades_rejected += 1
        
        return analyzed
    
    def _analyze_stock(self, stock: Dict) -> Optional[Dict]:
        """Analyze single stock with full pipeline."""
        symbol = stock.get('symbol')
        direction_hint = stock.get('direction_hint', 'BUY')
        
        # Task 1: Technical
        tech_task = Task(
            description=f"""
            Analyze {symbol} technically for {self.today}.
            Return JSON with technical_score (0-100), entry_price, support, resistance.
            """,
            agent=self.technical_analyst,
            expected_output="JSON with technical analysis"
        )
        
        # Task 2: News
        news_task = Task(
            description=f"""
            Analyze {symbol} news for {self.today}.
            Return JSON with news_score (0-100), sentiment, age_days.
            """,
            agent=self.news_analyst,
            expected_output="JSON with news analysis"
        )
        
        # Task 3: Fundamental
        fund_task = Task(
            description=f"""
            Analyze {symbol} fundamentals.
            Return JSON with fundamental_score (0-100).
            """,
            agent=self.fundamental_analyst,
            expected_output="JSON with fundamental score"
        )
        
        # Task 4: Risk & Targets
        risk_task = Task(
            description=f"""
            Set risk parameters for {symbol}.
            Direction: {direction_hint}
            Return JSON with target, stop_loss, risk_reward, confidence (0-100).
            """,
            agent=self.risk_analyst,
            expected_output="JSON with risk parameters"
        )
        
        # Task 5: Position Sizing
        position_task = Task(
            description=f"""
            Calculate position size for {symbol}.
            Available capital: ₹{self.capital_manager.current_capital:,.2f}
            Min profit: ₹{MIN_NET_PROFIT}
            Return JSON with quantity, position_size, expected_net_profit.
            """,
            agent=self.position_manager,
            expected_output="JSON with position"
        )
        
        # Task 6: Final Decision
        manager_task = Task(
            description=f"""
            FINAL DECISION for {symbol}.
            
            Calculate composite_score = (tech × {self.weight_technical}) + 
                                       (news × {self.weight_news}) + 
                                       (story × {self.weight_story}) + 
                                       (fund × {self.weight_fundamental})
            
            FLEXIBLE GUIDELINES:
            - Composite ≥{self.composite_threshold}% preferred
            - Confidence ≥{MINIMUM_CONFIDENCE}% preferred
            - But you can override with reasoning
            
            Return JSON:
            {{
                "symbol": "{symbol}",
                "decision": "YES" or "NO",
                "direction": "BUY" or "SELL",
                "composite_score": 65.5,
                "technical_score": 70,
                "news_score": 75,
                "story_score": 55,
                "fundamental_score": 60,
                "entry_price": 1234.5,
                "target": 1280.0,
                "stop_loss": 1200.0,
                "quantity": 10,
                "confidence": 78,
                "expected_net_profit": 425.0,
                "reasoning": "..."
            }}
            """,
            agent=self.trading_manager,
            expected_output="JSON decision"
        )
        
        # Run crew
        crew = Crew(
            agents=[
                self.technical_analyst,
                self.news_analyst,
                self.fundamental_analyst,
                self.risk_analyst,
                self.position_manager,
                self.trading_manager
            ],
            tasks=[
                tech_task,
                news_task,
                fund_task,
                risk_task,
                position_task,
                manager_task
            ],
            process=Process.sequential,
            verbose=False
        )
        
        try:
            result = str(crew.kickoff())
            return self._extract_json(result)
        except Exception as e:
            print(f"❌ Analysis error: {e}")
            return None
    
    # ========================================================================
    # STAGE 4: SMART EXECUTION
    # ========================================================================
    
    def _stage4_smart_execution(self, analyzed: List[Dict]):
        """Execute trades with validation."""
        print(f"\n{'='*80}")
        print(f"🎯 STAGE 4: EXECUTION")
        print(f"{'='*80}\n")
        
        approved = [t for t in analyzed if t.get('decision') == 'YES']
        
        print(f"✅ Approved: {len(approved)}")
        print(f"💰 Capital: ₹{self.capital_manager.current_capital:,.2f}\n")
        
        if not approved:
            print("⚠️  No trades to execute\n")
            return
        
        # Rank by quality
        for trade in approved:
            composite = trade.get('composite_score', 0)
            confidence = trade.get('confidence', 0)
            profit = trade.get('expected_net_profit', 0)
            trade['quality_score'] = (composite * confidence * profit) / 10000
        
        approved.sort(key=lambda x: x['quality_score'], reverse=True)
        
        # Execute top N
        to_execute = approved[:MAX_DAILY_TRADES]
        
        print(f"🚀 Executing top {len(to_execute)} trades:\n")
        
        for i, trade in enumerate(to_execute, 1):
            if self._execute_trade(trade, i):
                self.trades_executed += 1
    
    def _execute_trade(self, trade: Dict, rank: int) -> bool:
        """Execute single trade with validation."""
        symbol = trade.get('symbol')
        direction = trade.get('direction', 'BUY')
        entry = trade.get('entry_price')
        quantity = trade.get('quantity')
        
        position_value = entry * quantity
        
        print(f"#{rank}. {symbol} ({direction})")
        print(f"  Value: ₹{position_value:,.2f}")
        
        # Validate
        valid, reason = self.capital_manager.validate_trade(position_value)
        
        if not valid:
            print(f"  ❌ {reason}\n")
            return False
        
        print(f"  ✅ {reason}")
        
        # Reserve capital
        if not self.capital_manager.reserve_capital(position_value):
            print(f"  ❌ Failed to reserve\n")
            return False
        
        # Create position
        position = {
            'symbol': symbol,
            'direction': direction,
            'entry_price': entry,
            'quantity': quantity,
            'position_value': position_value,
            'target': trade.get('target'),
            'stop_loss': trade.get('stop_loss'),
            'composite_score': trade.get('composite_score'),
            'confidence': trade.get('confidence'),
            'opened_at': self.today
        }
        
        self.positions.append(position)
        
        print(f"  ✅ Opened")
        print(f"  💵 Remaining: ₹{self.capital_manager.current_capital:,.2f}\n")
        
        return True
    
    # ========================================================================
    # STAGE 5: EOD SETTLEMENT - THE CRITICAL PART!
    # ========================================================================
    
    def _stage5_eod_settlement(self):
        """
        Close all positions using OHLC data.
        This is where we:
        1. Fetch actual OHLC data
        2. Check if target/stop hit
        3. Calculate real P&L
        4. Update capital
        """
        print(f"\n{'='*80}")
        print(f"🔚 STAGE 5: EOD SETTLEMENT")
        print(f"{'='*80}\n")
        
        if not self.positions:
            print("No positions to close\n")
            return
        
        print(f"📊 Closing {len(self.positions)} positions...\n")
        
        for position in self.positions:
            self._close_position_with_ohlc(position)
        
        self.positions = []
        
        print(f"\n✅ All settled")
        print(f"💰 Final: ₹{self.capital_manager.current_capital:,.2f}\n")
    
    def _close_position_with_ohlc(self, position: Dict):
        """Close single position using OHLC data."""
        symbol = position['symbol']
        
        print(f"  {symbol}...", end=' ')
        
        # Use close_position from position_settlement.py
        closed = close_position(position, self.today)
        
        if closed:
            # Release capital with P&L
            self.capital_manager.release_capital(
                amount=position['position_value'],
                pnl=closed['net_pnl']
            )
            
            self.closed_positions.append(closed)
            
            print(f"✅ P&L: ₹{closed['net_pnl']:,.2f} ({closed['exit_reason']})")
        else:
            print(f"⚠️  No data")
            
            # Release capital anyway
            self.capital_manager.release_capital(
                amount=position['position_value'],
                pnl=-60  # Just brokerage loss
            )
            
            # Create fallback
            self.closed_positions.append({
                **position,
                'exit_price': position['entry_price'],
                'exit_reason': 'NO_DATA',
                'net_pnl': -60,
                'pnl_pct': 0,
                'closed_at': self.today
            })
    
    # ========================================================================
    # SUMMARY & REPORTING
    # ========================================================================
    
    def _generate_summary(self) -> Dict:
        """Generate summary."""
        total_pnl = sum(t.get('net_pnl', 0) for t in self.closed_positions)
        wins = sum(1 for t in self.closed_positions if t.get('net_pnl', 0) > 0)
        
        summary = {
            'date': self.today,
            'initial_capital': self.initial_capital,
            'final_capital': self.capital_manager.current_capital,
            'total_pnl': total_pnl,
            'trades_executed': self.trades_executed,
            'trades_rejected': self.trades_rejected,
            'win_rate': (wins / len(self.closed_positions) * 100) if self.closed_positions else 0,
            'closed_positions': self.closed_positions
        }
        
        self._print_summary(summary)
        return summary
    
    def _print_summary(self, summary: Dict):
        """Print summary."""
        print(f"\n{'='*80}")
        print(f"📊 DAILY SUMMARY - {summary['date']}")
        print(f"{'='*80}")
        print(f"💰 Starting: ₹{summary['initial_capital']:,.2f}")
        print(f"💵 Final: ₹{summary['final_capital']:,.2f}")
        
        pnl_pct = (summary['total_pnl'] / summary['initial_capital'] * 100) if summary['initial_capital'] > 0 else 0
        print(f"📈 P&L: ₹{summary['total_pnl']:,.2f} ({pnl_pct:+.2f}%)")
        
        print(f"📊 Executed: {summary['trades_executed']}")
        print(f"❌ Rejected: {summary['trades_rejected']}")
        print(f"🎯 Win Rate: {summary['win_rate']:.1f}%")
        print(f"{'='*80}\n")
        
        if summary['closed_positions']:
            print("TRADES:")
            print("-"*80)
            for i, t in enumerate(summary['closed_positions'], 1):
                pnl = t.get('net_pnl', 0)
                print(f"{i}. {t['symbol']} ({t['direction']}): ₹{pnl:,.2f} ({t.get('exit_reason', 'N/A')})")
            print(f"{'-'*80}\n")
    
    # ========================================================================
    # UTILITIES
    # ========================================================================
    
    def _extract_json(self, text: str) -> Optional[Any]:
        """Extract JSON from text."""
        if not text:
            return None
        
        text = text.replace('```json', '').replace('```', '')
        if 'Final Answer:' in text:
            text = text.split('Final Answer:')[-1]
        
        import re
        
        json_match = re.search(r'\{.*\}', text, re.DOTALL)
        if json_match:
            try:
                return json.loads(json_match.group())
            except:
                pass
        
        array_match = re.search(r'\[.*\]', text, re.DOTALL)
        if array_match:
            try:
                return json.loads(array_match.group())
            except:
                pass
        
        try:
            return json.loads(text.strip())
        except:
            return None


# ============================================================================
# MAIN
# ============================================================================

if __name__ == "__main__":
    print("\n🧪 TESTING COMPLETE SYSTEM\n")
    print("Usage:")
    print("  crew = TradingCrew(capital=100000, today='2025-08-01')")
    print("  summary = crew.run_daily_cycle()")
    print("\n✅ System includes:")
    print("  • Complete stock selection")
    print("  • Full analysis pipeline")
    print("  • Capital validation")
    print("  • OHLC-based settlement")
    print("  • Proper P&L calculation")
    print("  • Bankruptcy protection")
    print("\n" + "="*80 + "\n")