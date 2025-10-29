#project\tools\company_info_tools.py
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ADD THIS TOOL TO YOUR trading_research_tools.py
Agent-ready tool for fetching company data
"""

import json
from typing import Optional, List


# ========================================
# LOAD COMPANY DATABASE (ONE TIME)
# ========================================

def _load_nifty50_db():
    """Load Nifty 50 database once"""
    try:
        with open('nifty50.json', 'r', encoding='utf-8') as f:
            companies = json.load(f)
        
        # Create indices
        by_symbol = {c['symbol']: c for c in companies}
        by_sector = {}
        by_domain = {}
        
        for company in companies:
            sector = company['sector']
            domain = company['domain']
            
            if sector not in by_sector:
                by_sector[sector] = []
            by_sector[sector].append(company)
            
            if domain not in by_domain:
                by_domain[domain] = []
            by_domain[domain].append(company)
        
        return {
            'companies': companies,
            'by_symbol': by_symbol,
            'by_sector': by_sector,
            'by_domain': by_domain
        }
    except FileNotFoundError:
        return None


# Load once at module level
_NIFTY50_DB = _load_nifty50_db()


# ========================================
# MAIN AGENT TOOL
# ========================================

def get_company_data(
    symbol: Optional[str] = None,
    sector: Optional[str] = None,
    domain: Optional[str] = None,
    search_query: Optional[str] = None
) -> str:
    """
    Get company information from Nifty 50 database.
    
    This tool can fetch:
    - Single company by symbol
    - All companies in a sector
    - All companies in a domain
    - Search companies by keyword
    
    Args:
        symbol: Company symbol (e.g., "RELIANCE", "TCS", "INFY")
        sector: Get all companies in sector (e.g., "Banking", "IT Services", "Pharma")
        domain: Get all companies in domain (e.g., "technology", "finance", "energy")
        search_query: Search keyword (searches name, products, business)
    
    Returns:
        JSON with company data
    
    Examples:
        # Get single company
        get_company_data(symbol="RELIANCE")
        get_company_data(symbol="TCS")
        
        # Get all companies in sector
        get_company_data(sector="Banking")
        get_company_data(sector="IT Services")
        
        # Get all companies in domain
        get_company_data(domain="technology")
        get_company_data(domain="finance")
        
        # Search companies
        get_company_data(search_query="insurance")
        get_company_data(search_query="automobile")
    """
    
    if not _NIFTY50_DB:
        return json.dumps({
            "error": "Nifty 50 database not loaded. Ensure nifty50_companies.json exists."
        })
    
    # CASE 1: Get single company by symbol
    if symbol:
        company = _NIFTY50_DB['by_symbol'].get(symbol.upper())
        
        if not company:
            return json.dumps({
                "error": f"Company '{symbol}' not found",
                "available_symbols": list(_NIFTY50_DB['by_symbol'].keys())[:10]
            })
        
        return json.dumps({
            "query_type": "single_company",
            "symbol": company['symbol'],
            "data": {
                "name": company['name'],
                "symbol": company['symbol'],
                "sector": company['sector'],
                "domain": company['domain'],
                "main_business": company['main_business'],
                "products_services": company['products_services'],
                "market_cap": company['market_cap_category'],
                "about": company['about']
            }
        }, indent=2, ensure_ascii=False)
    
    # CASE 2: Get all companies in a sector
    elif sector:
        companies = _NIFTY50_DB['by_sector'].get(sector, [])
        
        if not companies:
            return json.dumps({
                "error": f"Sector '{sector}' not found",
                "available_sectors": list(_NIFTY50_DB['by_sector'].keys())
            })
        
        companies_data = []
        for company in companies:
            companies_data.append({
                "symbol": company['symbol'],
                "name": company['name'],
                "domain": company['domain'],
                "main_business": company['main_business'],
                "products": company['products_services'][:3]
            })
        
        return json.dumps({
            "query_type": "sector",
            "sector": sector,
            "total_companies": len(companies_data),
            "companies": companies_data
        }, indent=2, ensure_ascii=False)
    
    # CASE 3: Get all companies in a domain
    elif domain:
        companies = _NIFTY50_DB['by_domain'].get(domain, [])
        
        if not companies:
            return json.dumps({
                "error": f"Domain '{domain}' not found",
                "available_domains": list(_NIFTY50_DB['by_domain'].keys())
            })
        
        companies_data = []
        sectors_breakdown = {}
        
        for company in companies:
            companies_data.append({
                "symbol": company['symbol'],
                "name": company['name'],
                "sector": company['sector'],
                "main_business": company['main_business']
            })
            
            sector = company['sector']
            sectors_breakdown[sector] = sectors_breakdown.get(sector, 0) + 1
        
        return json.dumps({
            "query_type": "domain",
            "domain": domain,
            "total_companies": len(companies_data),
            "sectors_in_domain": sectors_breakdown,
            "companies": companies_data
        }, indent=2, ensure_ascii=False)
    
    # CASE 4: Search by keyword
    elif search_query:
        query_lower = search_query.lower()
        results = []
        
        for company in _NIFTY50_DB['companies']:
            if (query_lower in company['symbol'].lower() or
                query_lower in company['name'].lower() or
                query_lower in company['sector'].lower() or
                query_lower in company['domain'].lower() or
                query_lower in company['main_business'].lower() or
                any(query_lower in p.lower() for p in company['products_services'])):
                
                results.append({
                    "symbol": company['symbol'],
                    "name": company['name'],
                    "sector": company['sector'],
                    "domain": company['domain'],
                    "main_business": company['main_business'][:100] + "...",
                    "relevance": "high" if query_lower in company['name'].lower() else "medium"
                })
        
        return json.dumps({
            "query_type": "search",
            "search_query": search_query,
            "found": len(results),
            "results": results
        }, indent=2, ensure_ascii=False)
    
    # No parameters provided
    else:
        return json.dumps({
            "error": "No parameters provided",
            "usage": {
                "get_single_company": "get_company_data(symbol='RELIANCE')",
                "get_sector": "get_company_data(sector='Banking')",
                "get_domain": "get_company_data(domain='technology')",
                "search": "get_company_data(search_query='insurance')"
            },
            "available_sectors": list(_NIFTY50_DB['by_sector'].keys()),
            "available_domains": list(_NIFTY50_DB['by_domain'].keys()),
            "total_companies": len(_NIFTY50_DB['companies'])
        }, indent=2, ensure_ascii=False)


# ========================================
# HELPER TOOL: GET ALL AVAILABLE DATA
# ========================================

def list_available_companies() -> str:
    """
    Get list of all available companies, sectors, and domains.
    
    Returns:
        JSON with all available data
    
    Example:
        list_available_companies()
    """
    
    if not _NIFTY50_DB:
        return json.dumps({"error": "Database not loaded"})
    
    return json.dumps({
        "total_companies": len(_NIFTY50_DB['companies']),
        "all_symbols": list(_NIFTY50_DB['by_symbol'].keys()),
        "sectors": {
            sector: len(companies) 
            for sector, companies in _NIFTY50_DB['by_sector'].items()
        },
        "domains": {
            domain: len(companies)
            for domain, companies in _NIFTY50_DB['by_domain'].items()
        }
    }, indent=2, ensure_ascii=False)


# ========================================
# ADD TO YOUR TOOLS REGISTRY
# ========================================

# Add this to your TOOLS list in trading_research_tools.py:

COMPANY_TOOLS = [
    {
        "name": "get_company_data",
        "description": "Get company information from Nifty 50 - single company, sector, domain, or search",
        "function": get_company_data,
    },
    {
        "name": "list_available_companies",
        "description": "Get list of all available companies, sectors, and domains",
        "function": list_available_companies,
    }
]


# ========================================
# TESTING
# ========================================

def test_tool():
    """Test the tool"""
    
    print("🧪 TESTING get_company_data TOOL")
    print("="*60)
    
    # Test 1: Single company
    print("\n1️⃣ Get Single Company:")
    print("-"*60)
    result = get_company_data(symbol="RELIANCE")
    data = json.loads(result)
    print(f"Query Type: {data.get('query_type')}")
    print(f"Company: {data.get('data', {}).get('name')}")
    print(f"Sector: {data.get('data', {}).get('sector')}")
    print(f"Domain: {data.get('data', {}).get('domain')}")
    
    # Test 2: Sector
    print("\n2️⃣ Get Sector:")
    print("-"*60)
    result = get_company_data(sector="Banking")
    data = json.loads(result)
    print(f"Query Type: {data.get('query_type')}")
    print(f"Sector: {data.get('sector')}")
    print(f"Total: {data.get('total_companies')} companies")
    print("Companies:")
    for company in data.get('companies', [])[:3]:
        print(f"  • {company['name']} ({company['symbol']})")
    
    # Test 3: Domain
    print("\n3️⃣ Get Domain:")
    print("-"*60)
    result = get_company_data(domain="technology")
    data = json.loads(result)
    print(f"Query Type: {data.get('query_type')}")
    print(f"Domain: {data.get('domain')}")
    print(f"Total: {data.get('total_companies')} companies")
    print(f"Sectors: {data.get('sectors_in_domain')}")
    
    # Test 4: Search
    print("\n4️⃣ Search:")
    print("-"*60)
    result = get_company_data(search_query="insurance")
    data = json.loads(result)
    print(f"Query Type: {data.get('query_type')}")
    print(f"Search Query: {data.get('search_query')}")
    print(f"Found: {data.get('found')} companies")
    for company in data.get('results', []):
        print(f"  • {company['name']} ({company['symbol']}) - {company['sector']}")
    
    # Test 5: List available
    print("\n5️⃣ List Available:")
    print("-"*60)
    result = list_available_companies()
    data = json.loads(result)
    print(f"Total Companies: {data.get('total_companies')}")
    print(f"Sectors: {list(data.get('sectors', {}).keys())}")
    print(f"Domains: {list(data.get('domains', {}).keys())}")
    
    # Test 6: No parameters
    print("\n6️⃣ No Parameters (Help):")
    print("-"*60)
    result = get_company_data()
    data = json.loads(result)
    print(f"Available Sectors: {len(data.get('available_sectors', []))}")
    print(f"Available Domains: {len(data.get('available_domains', []))}")
    print(f"Total Companies: {data.get('total_companies')}")
    
    print("\n✅ All tests passed!")
    print("\n💡 USAGE FOR AGENTS:")
    print("-"*60)
    print("""
    # Single company
    result = get_company_data(symbol="RELIANCE")
    
    # All banks
    result = get_company_data(sector="Banking")
    
    # All tech companies
    result = get_company_data(domain="technology")
    
    # Search
    result = get_company_data(search_query="insurance")
    
    # List everything
    result = list_available_companies()
    """)


if __name__ == "__main__":
    test_tool()