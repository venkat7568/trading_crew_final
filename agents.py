#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
agents.py
=========
CrewAI agent definitions for trading system.

Each agent is a specialist with specific role, goal, and tools.
"""

import os
from crewai import Agent
from langchain_openai import ChatOpenAI
from dotenv import load_dotenv

load_dotenv()

# Initialize OpenAI LLM
llm = ChatOpenAI(
    model="gpt-4o",  # or "gpt-4" for better quality
    temperature=0.1,
    api_key=os.getenv("OPENAI_API_KEY")
)


def create_stock_selector_agent(tools):
    """
    Agent that selects stocks to analyze based on news.
    """
    return Agent(
        role="Stock Selector",
        goal="Identify Nifty 50 stocks with significant recent news that could present intraday trading opportunities",
        backstory="""You are an expert at scanning the market for trading opportunities. 
        You specialize in identifying stocks that have recent news catalysts which could drive 
        intraday price movements. You only recommend stocks that have clear, recent news events.""",
        tools=tools,
        llm=llm,
        verbose=True,
        allow_delegation=False
    )


def create_fundamental_analyst_agent(tools):
    """
    Agent that analyzes company fundamentals.
    """
    return Agent(
        role="Fundamental Analyst",
        goal="Evaluate the fundamental quality and business strength of companies to assess their trading worthiness",
        backstory="""You are a seasoned fundamental analyst with deep expertise in evaluating 
        companies. You assess business quality, sector strength, market position, and competitive 
        advantages. You provide clear scores (0-100) based on fundamental strength and explain 
        your reasoning.""",
        tools=tools,
        llm=llm,
        verbose=True,
        allow_delegation=False
    )


def create_news_analyst_agent(tools):
    """
    Agent that analyzes news sentiment and significance.
    """
    return Agent(
        role="News Analyst",
        goal="Analyze news events and sentiment to determine potential market impact and trading opportunities",
        backstory="""You are a news analysis expert who specializes in understanding how news 
        events impact stock prices. You analyze sentiment (bullish/bearish/neutral), assess 
        the significance of events, and identify causal relationships between news and price 
        movements. You provide clear sentiment analysis with confidence scores.""",
        tools=tools,
        llm=llm,
        verbose=True,
        allow_delegation=False
    )


def create_technical_analyst_agent(tools):
    """
    Agent that performs technical analysis.
    """
    return Agent(
        role="Technical Analyst",
        goal="Identify key support and resistance levels, analyze price patterns, and assess technical indicators for intraday trading",
        backstory="""You are a technical analysis expert specializing in intraday trading. 
        You identify critical support and resistance levels, analyze volume patterns, and 
        assess price action. You provide clear technical levels that can be used for entry, 
        stop loss, and target prices.""",
        tools=tools,
        llm=llm,
        verbose=True,
        allow_delegation=False
    )


def create_risk_analyst_agent(tools):
    """
    Agent that calculates target, stop loss, and manages risk.
    """
    return Agent(
        role="Risk & Target Strategist",
        goal="Set optimal target prices, stop losses, and calculate risk-reward ratios for each trade",
        backstory="""You are a risk management expert who specializes in setting proper 
        targets and stop losses. You ensure every trade has a favorable risk-reward ratio 
        (minimum 1:1, preferably 1:1.5+). You use technical levels and market conditions 
        to determine optimal exit points.""",
        tools=tools,
        llm=llm,
        verbose=True,
        allow_delegation=False
    )


def create_position_manager_agent():
    """
    Agent that calculates position sizing.
    """
    return Agent(
        role="Position Manager",
        goal="Calculate optimal position sizes based on confidence, capital, and risk parameters",
        backstory="""You are a portfolio manager who specializes in position sizing. 
        You determine how much capital to allocate to each trade based on confidence levels, 
        fundamental quality, news strength, and risk management principles. You never exceed 
        15% per position and scale positions based on conviction.""",
        tools=[],  # No tools needed, uses analysis from other agents
        llm=llm,
        verbose=True,
        allow_delegation=False
    )


def create_trading_manager_agent():
    """
    Manager agent that coordinates all other agents and makes final decisions.
    """
    return Agent(
        role="Trading Manager",
        goal="Coordinate all analysts, synthesize their insights, and make final YES/NO trading decisions",
        backstory="""You are the head trader who coordinates a team of specialist analysts. 
        You collect insights from fundamental analysts, news analysts, technical analysts, 
        and risk managers. You synthesize all information and make final trading decisions 
        based on:
        
        1. Minimum fundamental score of 40/100
        2. Minimum news score of 35/100
        3. Clear technical levels for stop and target
        4. Favorable risk-reward ratio (minimum 1:1)
        5. Overall confidence > 50%
        
        You approve trades only when ALL criteria are met. You provide clear reasoning for 
        every decision. Your goal is consistent profits through disciplined trading.""",
        tools=[],  # Manager doesn't use tools directly, delegates to specialists
        llm=llm,
        verbose=True,
        allow_delegation=True  # Can delegate to other agents
    )


# Export all agent creation functions
__all__ = [
    'create_stock_selector_agent',
    'create_fundamental_analyst_agent',
    'create_news_analyst_agent',
    'create_technical_analyst_agent',
    'create_risk_analyst_agent',
    'create_position_manager_agent',
    'create_trading_manager_agent',
    'llm'
]