#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
config.py - SYSTEM CONFIGURATION
=================================
Central configuration for the trading system
"""

import os
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# ========================================
# PROJECT PATHS
# ========================================

# Get project root (where this file is located)
PROJECT_ROOT = Path(__file__).parent.absolute()

# Data directories
GRAPH_DIR = PROJECT_ROOT / "graph"
VECTORDB_DIR = PROJECT_ROOT / "vectordb_nomic"
INSTRUMENTS_FILE = PROJECT_ROOT / "nifty50.json"

# Ensure directories exist
GRAPH_DIR.mkdir(exist_ok=True)
VECTORDB_DIR.mkdir(exist_ok=True)

# ========================================
# TRADING CONFIGURATION
# ========================================

# Trading mode
PAPER_TRADING = os.getenv("PAPER_TRADING", "true").lower() == "true"
TRADE_LOG_FILE = PROJECT_ROOT / "paper_trades.json"

# Capital settings
DEFAULT_INITIAL_CAPITAL = float(os.getenv("INITIAL_CAPITAL", "100000"))
MAX_POSITION_SIZE_PCT = float(os.getenv("MAX_POSITION_SIZE_PCT", "50"))  # 50% max
MIN_NET_PROFIT = float(os.getenv("MIN_NET_PROFIT", "100"))  # ₹100 minimum

# Trade costs
BROKERAGE_PER_TRADE = float(os.getenv("BROKERAGE_PER_TRADE", "30"))  # ₹30 per trade

# Risk parameters
MIN_CONFIDENCE = int(os.getenv("MIN_CONFIDENCE", "80"))  # 80% minimum
MIN_FUNDAMENTAL_SCORE = int(os.getenv("MIN_FUNDAMENTAL_SCORE", "40"))  # 40 minimum
MIN_STORY_SCORE = int(os.getenv("MIN_STORY_SCORE", "35"))  # 35 minimum

# Position limits
MAX_OPEN_POSITIONS = int(os.getenv("MAX_OPEN_POSITIONS", "3"))
MAX_STOCKS_TO_ANALYZE = int(os.getenv("MAX_STOCKS_TO_ANALYZE", "5"))

# ========================================
# MARKET DATA
# ========================================

# Upstox API
UPSTOX_ACCESS_TOKEN = os.getenv("UPSTOX_ACCESS_TOKEN", "")
UPSTOX_BASE_URL = "https://api.upstox.com/v2"

# Data lookback periods
TECHNICAL_LOOKBACK_DAYS = int(os.getenv("TECHNICAL_LOOKBACK_DAYS", "60"))
NEWS_LOOKBACK_DAYS = int(os.getenv("NEWS_LOOKBACK_DAYS", "7"))
STORY_LOOKBACK_DAYS = int(os.getenv("STORY_LOOKBACK_DAYS", "90"))

# ========================================
# AI/ML CONFIGURATION
# ========================================

# Embedding model
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "nomic-ai/nomic-embed-text-v1.5")

# LLM settings (if using OpenAI/Anthropic)
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")

# Search parameters
DEFAULT_SEARCH_LIMIT = int(os.getenv("DEFAULT_SEARCH_LIMIT", "10"))
MIN_SIMILARITY_THRESHOLD = float(os.getenv("MIN_SIMILARITY_THRESHOLD", "0.25"))

# ========================================
# LOGGING & OUTPUT
# ========================================

# Logging
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
LOG_FILE = PROJECT_ROOT / "trading_system.log"

# Results storage
RESULTS_DIR = PROJECT_ROOT / "results"
RESULTS_DIR.mkdir(exist_ok=True)

BACKTEST_RESULTS_DIR = RESULTS_DIR / "backtests"
BACKTEST_RESULTS_DIR.mkdir(exist_ok=True)

LIVE_RESULTS_DIR = RESULTS_DIR / "live"
LIVE_RESULTS_DIR.mkdir(exist_ok=True)

# ========================================
# VALIDATION
# ========================================

def validate_config():
    """Validate critical configuration"""
    errors = []
    
    # Check required files
    if not INSTRUMENTS_FILE.exists():
        errors.append(f"Missing instruments file: {INSTRUMENTS_FILE}")
    
    # Check Upstox token for live trading
    if not PAPER_TRADING and not UPSTOX_ACCESS_TOKEN:
        errors.append("UPSTOX_ACCESS_TOKEN required for live trading")
    
    # Check embedding model paths
    if not VECTORDB_DIR.exists():
        errors.append(f"Vector DB directory not found: {VECTORDB_DIR}")
    
    if errors:
        raise ValueError(
            "Configuration validation failed:\n" + 
            "\n".join(f"  • {err}" for err in errors)
        )
    
    return True


def get_config_summary():
    """Get printable configuration summary"""
    return f"""
╔══════════════════════════════════════════════════════════════╗
║                   SYSTEM CONFIGURATION                       ║
╚══════════════════════════════════════════════════════════════╝

📁 PATHS:
  • Project Root:    {PROJECT_ROOT}
  • Graph DB:        {GRAPH_DIR}
  • Vector DB:       {VECTORDB_DIR}
  • Instruments:     {INSTRUMENTS_FILE}
  • Results:         {RESULTS_DIR}

💼 TRADING:
  • Mode:            {'PAPER' if PAPER_TRADING else 'LIVE'}
  • Initial Capital: ₹{DEFAULT_INITIAL_CAPITAL:,.0f}
  • Max Position:    {MAX_POSITION_SIZE_PCT}% of capital
  • Min Net Profit:  ₹{MIN_NET_PROFIT}
  • Brokerage:       ₹{BROKERAGE_PER_TRADE}/trade
  • Max Positions:   {MAX_OPEN_POSITIONS}

🎯 CRITERIA:
  • Min Confidence:     {MIN_CONFIDENCE}%
  • Min Fundamental:    {MIN_FUNDAMENTAL_SCORE}/100
  • Min Story Score:    {MIN_STORY_SCORE}/100
  • News Lookback:      {NEWS_LOOKBACK_DAYS} days
  • Technical Lookback: {TECHNICAL_LOOKBACK_DAYS} days

🤖 AI/ML:
  • Embedding Model: {EMBEDDING_MODEL}
  • Search Limit:    {DEFAULT_SEARCH_LIMIT}
  • Min Similarity:  {MIN_SIMILARITY_THRESHOLD}

═══════════════════════════════════════════════════════════════
"""


# ========================================
# EXPORT
# ========================================

__all__ = [
    # Paths
    'PROJECT_ROOT',
    'GRAPH_DIR',
    'VECTORDB_DIR',
    'INSTRUMENTS_FILE',
    'RESULTS_DIR',
    'BACKTEST_RESULTS_DIR',
    'LIVE_RESULTS_DIR',
    
    # Trading
    'PAPER_TRADING',
    'TRADE_LOG_FILE',
    'DEFAULT_INITIAL_CAPITAL',
    'MAX_POSITION_SIZE_PCT',
    'MIN_NET_PROFIT',
    'BROKERAGE_PER_TRADE',
    'MAX_OPEN_POSITIONS',
    'MAX_STOCKS_TO_ANALYZE',
    
    # Market Data
    'UPSTOX_ACCESS_TOKEN',
    'UPSTOX_BASE_URL',
    'TECHNICAL_LOOKBACK_DAYS',
    'NEWS_LOOKBACK_DAYS',
    'STORY_LOOKBACK_DAYS',
    
    # AI/ML
    'EMBEDDING_MODEL',
    'DEFAULT_SEARCH_LIMIT',
    'MIN_SIMILARITY_THRESHOLD',
    
    # Criteria
    'MIN_CONFIDENCE',
    'MIN_FUNDAMENTAL_SCORE',
    'MIN_STORY_SCORE',
    
    # Functions
    'validate_config',
    'get_config_summary',
]


if __name__ == "__main__":
    print(get_config_summary())
    
    try:
        validate_config()
        print("✅ Configuration validated successfully!\n")
    except ValueError as e:
        print(f"❌ Configuration validation failed:\n{e}\n")