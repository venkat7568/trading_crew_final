#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
news_tools.py - FIXED FOR BACKTESTING
======================================
All functions use 'today' parameter - NO TimeContext calls!

CRITICAL: Functions receive 'today' as parameter and treat it as current date.
          This enables seamless backtesting without the agent knowing!
"""

import json
from typing import Optional, List
from datetime import datetime, timedelta

# Import knowledge base
try:
    from graph_vectordb_toolkit import HybridKnowledgeBase
except ImportError:
    from tools.graph_vectordb_toolkit import HybridKnowledgeBase

# Initialize knowledge base
try:
    from config import GRAPH_DIR, VECTORDB_DIR, EMBEDDING_MODEL
    KB = HybridKnowledgeBase(
        graph_dir=str(GRAPH_DIR),
        vectordb_dir=str(VECTORDB_DIR),
        model_name=EMBEDDING_MODEL
    )
except ImportError:
    import os
    base_dir = os.path.dirname(os.path.abspath(__file__))
    project_root = os.path.dirname(base_dir)
    
    KB = HybridKnowledgeBase(
        graph_dir=os.path.join(project_root, "graph"),
        vectordb_dir=os.path.join(project_root, "vectordb_nomic"),
        model_name="nomic-ai/nomic-embed-text-v1.5"
    )


# ========================================
# HELPER FUNCTIONS
# ========================================


def _is_before_or_equal(event_date: str, today: str) -> bool:
    """Check if event_date is before or equal to today."""
    try:
        event_dt = datetime.fromisoformat(event_date.replace('Z', '+00:00'))
        today_dt = datetime.strptime(today, "%Y-%m-%d")
        return event_dt.date() <= today_dt.date()
    except:
        return False


def _parse_date(date_str: str):
    """Parse date string into datetime object."""
    try:
        return datetime.fromisoformat(date_str.replace('Z', '+00:00'))
    except:
        return None


def _calculate_age_days(news_date_str: str, today_str: str) -> int:
    """Calculate age in days from news date to today."""
    try:
        news_date = _parse_date(news_date_str)
        today_date = _parse_date(today_str)
        
        if not news_date or not today_date:
            return 0
        
        age_days = (today_date.date() - news_date.date()).days
        return max(0, age_days)
    except:
        return 0


# ========================================
# TOOL 1: SEARCH NEWS
# ========================================

def search_news(query: str, today: str, days_back: int = 30, limit: int = 10) -> str:
    """
    Find news articles about any topic from the last N days.
    
    CRITICAL: Uses 'today' parameter, NOT TimeContext.today()!
    
    Args:
        query: What to search for (company, topic, event)
        today: Today's date (YYYY-MM-DD) - this IS "current date"
        days_back: Look back N days from today (default: 30)
        limit: Number of results (default: 10)
    
    Returns:
        JSON with news headlines, dates, and links
    
    Example:
        search_news("Tesla", today="2024-09-15", days_back=7, limit=5)
    """
    # Parse today
    today_dt = datetime.strptime(today, "%Y-%m-%d")
    from_dt = today_dt - timedelta(days=days_back)
    
    # Search for news
    results = KB.vector_db.search(
        query=query,
        collection="micro",
        k=limit * 3,
        min_similarity=0.25
    )
    
    output = []
    seen_docs = set()
    
    for r in results:
        doc_id = r.get("doc_id")
        if doc_id in seen_docs:
            continue
        
        news_date_str = r.get("date_utc")
        if not news_date_str:
            continue
        
        # Parse news date
        news_date = _parse_date(news_date_str)
        if not news_date:
            continue
        
        # ✅ FILTER: Only include news within date range
        if news_date.date() < from_dt.date():
            continue  # Too old
        if news_date.date() > today_dt.date():
            continue  # Future (should not happen)
        
        seen_docs.add(doc_id)
        
        # Calculate age relative to 'today' parameter
        age_days = _calculate_age_days(news_date_str, today)
        
        output.append({
            "headline": r.get("headline"),
            "date": news_date_str,
            "age_days": age_days,
            "url": r.get("canonical_link"),
            "similarity": round(r.get("_similarity", 0), 2),
            "doc_id": doc_id
        })
        
        if len(output) >= limit:
            break
    
    return json.dumps({
        "query": query,
        "today": today,
        "date_range": {
            "from": str(from_dt.date()),
            "to": today,
            "days_back": days_back
        },
        "found": len(output),
        "articles": output
    }, indent=2, ensure_ascii=False)


# ========================================
# TOOL 2: SEARCH EVENTS
# ========================================

def search_events(
    today: str,
    actor: str,  # ✅ CHANGED: Now required (not Optional)
    domain: str,  # ✅ CHANGED: Now required (not Optional)
    country: str,  # ✅ CHANGED: Now required (not Optional)
    query: Optional[str] = None,
    days_back: Optional[int] = None,
    limit: int = 10
) -> str:
    """
    Find specific events by filters from the last N days.
    
    CRITICAL: Uses 'today' parameter, NOT TimeContext.today()!
    
    Args:
        today: Today's date (YYYY-MM-DD) - this IS "current date" (REQUIRED)
        actor: Person or company name (REQUIRED - use empty string "" if not filtering by actor)
        domain: Event domain - technology, politics, business, finance (REQUIRED - use empty string "" if not filtering)
        country: Country name e.g., "India" (REQUIRED - use empty string "" if not filtering)
        query: Semantic search (searches event summaries) (OPTIONAL)
        days_back: Look back N days from today (if None, searches all time up to today) (OPTIONAL)
        limit: Number of results (default: 10)
    
    Returns:
        JSON with events
    
    Examples:
        # Search with all filters
        search_events(today="2024-10-15", actor="Elon Musk", domain="technology", country="USA", days_back=7)
        
        # Search with only some filters (pass empty strings for others)
        search_events(today="2024-10-15", actor="HDFC Bank", domain="business", country="India", query="loans")
        
        # Search by query only
        search_events(today="2024-10-15", actor="", domain="", country="", query="HDFCBANK festive offers")
    """
    # Parse today
    today_dt = datetime.strptime(today, "%Y-%m-%d")
    
    # Calculate date range
    if days_back is not None:
        date_from = (today_dt - timedelta(days=days_back)).strftime("%Y-%m-%d")
        date_to = today
    else:
        date_from = None
        date_to = today  # Always cap at 'today' parameter
    
    # Convert empty strings to None for filtering logic
    actor = actor if actor else None
    domain = domain if domain else None
    country = country if country else None
    
    # If query provided, do semantic search first
    if query:
        # Assuming KB is your knowledge base object
        chunks = KB.vector_db.search(
            query=query,
            collection="micro",
            k=30,
            min_similarity=0.3
        )
        
        doc_ids = set(c.get("doc_id") for c in chunks if c.get("doc_id"))
        all_events = KB.graph_db._load_events()
        events = [e for e in all_events.values() if e.get("doc_id") in doc_ids]
    else:
        # Filter-based search
        location = {"country": country} if country else None
        time_range = (date_from, date_to) if date_from is not None else None
        
        events = KB.graph_db.search_events(
            domain=domain,
            actor_name=actor,
            location=location,
            time_range=time_range,
            limit=limit * 2
        )
    
    # ✅ FILTER: Only include events up to 'today' parameter
    filtered_events = []
    for event in events:
        event_date = event.get("time", {}).get("start")
        if not event_date:
            continue
        
        # Check if before or on today
        if not _is_before_or_equal(event_date, today):
            continue
        
        # If days_back specified, also check from_date
        if days_back is not None:
            event_dt = _parse_date(event_date)
            if event_dt and event_dt.date() < (today_dt - timedelta(days=days_back)).date():
                continue
        
        filtered_events.append(event)
    
    # Format output
    output = []
    for event in filtered_events[:limit]:
        output.append({
            "event_id": event.get("event_id"),
            "summary": event.get("summary"),
            "date": event.get("time", {}).get("start"),
            "actors": [a.get("canonical_name") for a in event.get("actors", [])],
            "type": event.get("type"),
            "domain": event.get("domain")
        })
    
    return json.dumps({
        "today": today,
        "date_range": {
            "from": date_from,
            "to": date_to,
            "days_back": days_back
        },
        "found": len(output),
        "events": output
    }, indent=2, ensure_ascii=False)




# ========================================
# TOOL 3: GET COMPLETE STORY
# ========================================

def get_complete_story(
    query: str,
    today: str,
    days_back: int = 90,
    depth: int = 1,
    strict_filtering: bool = True,
    relation_filter: str = "quality"
) -> str:
    """
    Get the complete story about any topic from the last N days.
    Finds news + events + connections + writes narrative + rates significance.
    
    THIS IS THE MOST POWERFUL TOOL - use this for research!
    
    CRITICAL: Uses 'today' parameter, NOT TimeContext.today()!
    
    Args:
        query: What you want to research
        today: Today's date (YYYY-MM-DD) - this IS "current date"
        days_back: Look back N days from today (default: 90)
        depth: How deep to trace connections (1=direct, 2=deeper)
        strict_filtering: If True, filters out irrelevant events (recommended)
        relation_filter: Type of relationships to follow:
            - "quality" (default): causal, temporal, thematic, sequential
            - "causal": Only cause-effect relationships (best for trading)
            - "temporal": Events happening around same time
            - "thematic": Same topic/theme connections
            - "same_story": Events from same narrative arc
            - "all": Everything including coincidence and unrelated
    
    Returns:
        Complete story with narrative, data, and rating
    
    Example:
        get_complete_story("Adani investigation", today="2024-09-15", days_back=7, relation_filter="causal")
    """
    # Parse today
    today_dt = datetime.strptime(today, "%Y-%m-%d")
    from_dt = today_dt - timedelta(days=days_back)
    
    # Define relationship type filters
    relation_filters = {
        "quality": ["causal", "temporal", "thematic", "sequential"],
        "causal": ["causal"],
        "temporal": ["temporal", "sequential"],
        "thematic": ["thematic", "same_story"],
        "same_story": ["same_story", "sequential"],
        "coincidence": ["coincidence", "co_occurrence"],
        "all": None
    }
    
    allowed_relations = relation_filters.get(relation_filter, relation_filters["quality"])
    
    # Step 1: Find relevant news (with date filtering)
    news = KB.vector_db.search(
        query=query,
        collection="micro",
        k=50,
        min_similarity=0.25
    )
    
    # ✅ FILTER: Only news within date range
    filtered_news = []
    for n in news:
        news_date_str = n.get("date_utc")
        news_date = _parse_date(news_date_str)
        if news_date and from_dt.date() <= news_date.date() <= today_dt.date():
            filtered_news.append(n)
    
    news = filtered_news[:15]
    
    # Step 2: Get events from those news articles
    doc_ids = set(n.get("doc_id") for n in news if n.get("doc_id"))
    all_events = KB.graph_db._load_events()
    
    candidate_events = []
    for event_id, event in all_events.items():
        if event.get("doc_id") in doc_ids:
            # ✅ FILTER: Only events within date range
            event_date = event.get("time", {}).get("start")
            event_dt = _parse_date(event_date)
            if event_dt and from_dt.date() <= event_dt.date() <= today_dt.date():
                candidate_events.append(event)
    
    # Step 2.5: Filter events by semantic relevance
    if strict_filtering:
        query_embedding = KB.vector_db.model.encode([query], normalize_embeddings=True, convert_to_numpy=True)[0]
        
        filtered_events = []
        for event in candidate_events:
            summary = event.get("summary", "")
            if not summary:
                continue
            
            summary_embedding = KB.vector_db.model.encode([summary], normalize_embeddings=True, convert_to_numpy=True)[0]
            similarity = float(query_embedding @ summary_embedding.T)
            
            event_domain = event.get("domain", "")
            query_lower = query.lower()
            
            domain_match = (
                (event_domain == "technology" and any(kw in query_lower for kw in ["tech", "chip", "semiconductor", "ai", "software", "digital"])) or
                (event_domain == "business" and any(kw in query_lower for kw in ["business", "company", "revenue", "profit", "earnings", "stock"])) or
                (event_domain == "politics" and any(kw in query_lower for kw in ["politics", "government", "policy", "election", "minister"]))
            )
            
            if similarity >= 0.25 or domain_match:
                filtered_events.append(event)
        
        main_events = filtered_events[:5]
    else:
        main_events = candidate_events[:5]
    
    # Step 3: Trace connections
    story_events = []
    all_connected = {}
    connection_map = {}
    
    for event in main_events:
        event_id = event.get("event_id")
        
        min_score = 0.35 if strict_filtering else 0.3
        if relation_filter == "causal":
            min_score = 0.45
        
        connected = KB.graph_db.get_related_events(
            event_id=event_id,
            max_hops=depth,
            min_score=min_score
        )
        
        # Filter by relation type
        if allowed_relations is not None:
            connected = [
                c for c in connected 
                if c.get("_relationship", {}).get("relation") in allowed_relations
            ]
        
        # ✅ FILTER: Only connected events within date range
        filtered_connected = []
        for conn in connected:
            conn_date = conn.get("time", {}).get("start")
            conn_dt = _parse_date(conn_date)
            if conn_dt and from_dt.date() <= conn_dt.date() <= today_dt.date():
                filtered_connected.append(conn)
        
        story_events.append({
            "event_id": event_id,
            "summary": event.get("summary"),
            "date": event.get("time", {}).get("start"),
            "actors": [a.get("canonical_name") for a in event.get("actors", [])],
            "type": event.get("type"),
            "domain": event.get("domain"),
            "connections": len(filtered_connected)
        })
        
        # Store connections
        connection_map[event_id] = []
        for conn in filtered_connected[:5]:
            conn_id = conn.get("event_id")
            rel_info = conn.get("_relationship", {})
            
            if conn_id not in all_connected:
                all_connected[conn_id] = {
                    "summary": conn.get("summary"),
                    "date": conn.get("time", {}).get("start"),
                    "relation": rel_info.get("relation"),
                    "score": round(rel_info.get("score", 0), 2)
                }
            
            connection_map[event_id].append({
                "to": conn.get("summary"),
                "relation": rel_info.get("relation"),
                "score": round(rel_info.get("score", 0), 2)
            })
    
    # Step 4: Format news articles
    articles = []
    seen = set()
    for n in news[:5]:
        doc_id = n.get("doc_id")
        if doc_id not in seen:
            seen.add(doc_id)
            articles.append({
                "headline": n.get("headline"),
                "date": n.get("date_utc"),
                "url": n.get("canonical_link"),
                "similarity": round(n.get("_similarity", 0), 2)
            })
    
    # Step 5: Generate narrative
    narrative = _generate_narrative(query, story_events, all_connected, connection_map, articles, strict_filtering, relation_filter, from_dt, today_dt)
    
    # Step 6: Rate the story
    rating = _rate_story(story_events, all_connected, connection_map, news)
    
    return json.dumps({
        "query": query,
        "today": today,
        "date_range": {
            "from": str(from_dt.date()),
            "to": today,
            "days_back": days_back
        },
        "narrative": narrative,
        "rating": rating,
        "filtering": {
            "strict_mode": strict_filtering,
            "relation_filter": relation_filter,
            "allowed_relations": allowed_relations if allowed_relations else "all",
            "events_filtered": len(candidate_events) - len(main_events) if strict_filtering else 0,
        },
        "summary": {
            "news_articles": len(articles),
            "main_events": len(story_events),
            "connected_events": len(all_connected)
        },
        "news_articles": articles,
        "main_events": story_events,
        "connected_events": list(all_connected.values())[:10]
    }, indent=2, ensure_ascii=False)


def _generate_narrative(query, main_events, connected_events, connection_map, articles, strict_filtering, relation_filter, from_date, to_date):
    """Generate a readable narrative from the data."""
    
    narrative_parts = []
    
    # Opening
    narrative_parts.append(f"STORY: {query.upper()}")
    narrative_parts.append(f"PERIOD: {from_date.date()} to {to_date.date()}")
    narrative_parts.append("=" * 60)
    
    filter_desc = {
        "quality": "Quality connections (causal, temporal, thematic)",
        "causal": "CAUSAL CHAIN - What led to what",
        "temporal": "TIMELINE - What happened when",
        "thematic": "THEME - Related topics",
        "same_story": "NARRATIVE - Same story arc",
        "coincidence": "COINCIDENCE - Shared actors/locations",
        "all": "ALL connections (including noise)"
    }
    
    narrative_parts.append(f"🔍 Relation Filter: {filter_desc.get(relation_filter, relation_filter)}")
    if strict_filtering:
        narrative_parts.append("✨ Smart Filtering: ON")
    narrative_parts.append("")
    
    # Timeline
    if main_events:
        dates = [e.get("date") for e in main_events if e.get("date")]
        if dates:
            dates.sort()
            narrative_parts.append(f"Timeline: {dates[0]} to {dates[-1]}")
            narrative_parts.append("")
    
    # Main events
    narrative_parts.append("KEY EVENTS:")
    narrative_parts.append("-" * 60)
    
    for i, event in enumerate(main_events, 1):
        date = event.get("date", "Unknown date")
        summary = event.get("summary", "No summary")
        actors = event.get("actors", [])
        domain = event.get("domain", "")
        
        narrative_parts.append(f"\n{i}. {summary}")
        narrative_parts.append(f"   Date: {date}")
        
        if domain:
            narrative_parts.append(f"   Domain: {domain}")
        
        if actors:
            narrative_parts.append(f"   Actors: {', '.join(actors)}")
        
        # Connections
        event_id = event.get("event_id")
        if event_id in connection_map and connection_map[event_id]:
            narrative_parts.append(f"   Connections:")
            for conn in connection_map[event_id][:3]:
                relation = conn.get("relation", "related to")
                score = conn.get("score", 0)
                to_event = conn.get("to", "")[:60]
                narrative_parts.append(f"      → {relation.upper()} (score: {score}): {to_event}...")
    
    # Connected events by type
    if connected_events:
        by_relation = {}
        for conn_id, conn in connected_events.items():
            rel_type = conn.get("relation", "unknown")
            if rel_type not in by_relation:
                by_relation[rel_type] = []
            by_relation[rel_type].append(conn)
        
        narrative_parts.append("\n\nRELATED EVENTS BY TYPE:")
        narrative_parts.append("-" * 60)
        
        priority_order = ["causal", "temporal", "thematic", "same_story", "sequential"]
        shown = 0
        
        for rel_type in priority_order:
            if rel_type in by_relation and shown < 10:
                events_of_type = by_relation[rel_type]
                narrative_parts.append(f"\n[{rel_type.upper()}] Connections:")
                for conn in events_of_type[:3]:
                    summary = conn.get("summary", "")[:70]
                    date = conn.get("date", "")
                    score = conn.get("score", 0)
                    narrative_parts.append(f"  • {summary}... (score: {score})")
                    if date:
                        narrative_parts.append(f"    Date: {date}")
                    shown += 1
    
    # Sources
    if articles:
        narrative_parts.append("\n\nNEWS SOURCES:")
        narrative_parts.append("-" * 60)
        for i, article in enumerate(articles[:3], 1):
            narrative_parts.append(f"{i}. {article.get('headline', 'No headline')}")
            narrative_parts.append(f"   {article.get('date', '')} - Relevance: {article.get('similarity', 0)}")
    
    return "\n".join(narrative_parts)


def _rate_story(main_events, connected_events, connection_map, news):
    """Rate the story's significance."""
    
    total_events = len(main_events) + len(connected_events)
    total_connections = sum(len(conns) for conns in connection_map.values())
    avg_news_similarity = sum(n.get("_similarity", 0) for n in news[:5]) / max(len(news[:5]), 1)
    
    has_causal = any(
        conn.get("relation") == "causal" 
        for conns in connection_map.values() 
        for conn in conns
    )
    
    coverage_score = min(100, (len(main_events) / 5) * 100)
    connection_score = min(100, (total_connections / 10) * 100)
    relevance_score = avg_news_similarity * 100
    depth_score = 100 if has_causal else 50
    
    overall = (coverage_score + connection_score + relevance_score + depth_score) / 4
    
    if overall >= 80:
        significance = "HIGH - Major story with strong connections"
    elif overall >= 60:
        significance = "MEDIUM - Important story with some connections"
    elif overall >= 40:
        significance = "LOW - Limited story with few connections"
    else:
        significance = "MINIMAL - Sparse information available"
    
    if has_causal and total_connections > 5:
        impact = "High trading relevance - Multiple causal connections suggest market impact"
    elif total_connections > 3:
        impact = "Medium trading relevance - Some connections to watch"
    else:
        impact = "Low trading relevance - Limited direct connections"
    
    return {
        "overall_score": round(overall, 1),
        "significance": significance,
        "trading_impact": impact,
        "metrics": {
            "coverage": round(coverage_score, 1),
            "connections": round(connection_score, 1),
            "relevance": round(relevance_score, 1),
            "depth": round(depth_score, 1)
        },
        "details": {
            "total_events": total_events,
            "total_connections": total_connections,
            "has_causal_chain": has_causal,
            "news_sources": len(news)
        }
    }


# ========================================
# TOOL 4: GET EVENT DETAILS
# ========================================

def get_event_details(event_id: str, today: str) -> str:
    """
    Get full details about a specific event including source article.
    Only returns if event is before or on 'today' parameter.
    
    CRITICAL: Uses 'today' parameter, NOT TimeContext.today()!
    
    Args:
        event_id: Event ID (e.g., "ev_32e4787ff6")
        today: Today's date (YYYY-MM-DD) - this IS "current date"
    
    Returns:
        Complete event details with source news
    
    Example:
        get_event_details("ev_32e4787ff6", today="2024-09-15")
    """
    # Parse today
    today_dt = datetime.strptime(today, "%Y-%m-%d")
    
    event = KB.graph_db.get_event_by_id(event_id)
    if not event:
        return json.dumps({"error": f"Event {event_id} not found"})
    
    # ✅ FILTER: Check if event is before today
    event_date = event.get("time", {}).get("start")
    if not _is_before_or_equal(event_date, today):
        return json.dumps({
            "error": f"Event {event_id} is after current date",
            "event_date": event_date,
            "current_date": today
        })
    
    # Get connections (filtered)
    connected = KB.graph_db.get_related_events(
        event_id=event_id,
        max_hops=1,
        min_score=0.3
    )
    
    # ✅ FILTER: Only connections before today
    filtered_connected = []
    for conn in connected:
        conn_date = conn.get("time", {}).get("start")
        if _is_before_or_equal(conn_date, today):
            filtered_connected.append(conn)
    
    # Get source article
    doc_id = event.get("doc_id")
    article_chunks = []
    
    if doc_id:
        for collection in ["micro", "primary"]:
            if collection in KB.vector_db.metadata:
                for meta in KB.vector_db.metadata[collection].values():
                    if meta.get("doc_id") == doc_id:
                        article_chunks.append({
                            "text_type": collection,
                            "headline": meta.get("headline")
                        })
                        break
    
    return json.dumps({
        "today": today,
        "event": {
            "event_id": event.get("event_id"),
            "summary": event.get("summary"),
            "date": event.get("time", {}).get("start"),
            "type": event.get("type"),
            "domain": event.get("domain"),
            "actors": [
                {"name": a.get("canonical_name"), "role": a.get("role")} 
                for a in event.get("actors", [])
            ],
            "location": event.get("place"),
            "source_url": event.get("canonical_link")
        },
        "source_article": {
            "available": len(article_chunks) > 0,
            "chunks_count": len(article_chunks)
        },
        "connections": [
            {
                "event_id": c.get("event_id"),
                "summary": c.get("summary"),
                "relation": c.get("_relationship", {}).get("relation"),
                "score": round(c.get("_relationship", {}).get("score", 0), 2)
            }
            for c in filtered_connected[:5]
        ]
    }, indent=2, ensure_ascii=False)


# ========================================
# HELPER: PRINT STORY
# ========================================

def print_story(result_json: str):
    """Pretty print a story result."""
    data = json.loads(result_json)
    
    print("\n" + data['narrative'])
    
    print("\n\nSTORY RATING:")
    print("=" * 60)
    rating = data['rating']
    print(f"📊 Overall Score: {rating['overall_score']}/100")
    print(f"⭐ Significance: {rating['significance']}")
    print(f"💰 Trading Impact: {rating['trading_impact']}")
    print(f"\n📈 Detailed Metrics:")
    print(f"   Coverage: {rating['metrics']['coverage']}/100")
    print(f"   Connections: {rating['metrics']['connections']}/100")
    print(f"   Relevance: {rating['metrics']['relevance']}/100")
    print(f"   Depth: {rating['metrics']['depth']}/100")
    print(f"\n📋 Story Stats:")
    print(f"   Total events: {rating['details']['total_events']}")
    print(f"   Connections found: {rating['details']['total_connections']}")
    print(f"   Has causal chain: {rating['details']['has_causal_chain']}")
    print(f"   News sources: {rating['details']['news_sources']}")
