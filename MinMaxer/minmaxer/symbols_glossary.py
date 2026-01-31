"""
Yahoo Finance symbols glossary module.

This module provides a comprehensive catalog of Yahoo Finance symbol formats
and examples across different asset categories.
"""

from typing import List, Dict, Any, Optional


GLOSSARY: Dict[str, Dict[str, Any]] = {
    "stocks_us": {
        "description": "US Stocks",
        "examples": ["AAPL", "MSFT", "GOOGL", "AMZN", "TSLA", "META", "NVDA", "JPM", "V", "JNJ"],
        "format": "TICKER",
        "notes": "Standard US ticker symbols"
    },
    "stocks_international": {
        "description": "International Stocks",
        "examples": {
            "Spain (.MC)": ["SAN.MC", "BBVA.MC", "ITX.MC", "TEF.MC", "IBE.MC"],
            "UK (.L)": ["HSBA.L", "BP.L", "VOD.L", "SHEL.L", "AZN.L"],
            "Germany (.DE)": ["BMW.DE", "SAP.DE", "SIE.DE", "BAS.DE", "ALV.DE"],
            "France (.PA)": ["MC.PA", "OR.PA", "SAN.PA", "AI.PA", "BNP.PA"],
            "Japan (.T)": ["7203.T", "9984.T", "6758.T", "6861.T", "7267.T"],
            "Hong Kong (.HK)": ["0700.HK", "9988.HK", "1299.HK", "0005.HK"],
            "Australia (.AX)": ["BHP.AX", "CBA.AX", "CSL.AX", "NAB.AX"],
            "Canada (.TO)": ["RY.TO", "TD.TO", "ENB.TO", "CNR.TO", "BMO.TO"]
        },
        "format": "TICKER.EXCHANGE",
        "notes": "Add exchange suffix for international stocks"
    },
    "indices": {
        "description": "Market Indices",
        "examples": [
            "^GSPC",    # S&P 500
            "^DJI",     # Dow Jones
            "^IXIC",    # NASDAQ Composite
            "^RUT",     # Russell 2000
            "^VIX",     # Volatility Index
            "^FTSE",    # FTSE 100
            "^N225",    # Nikkei 225
            "^GDAXI",   # DAX
            "^FCHI",    # CAC 40
            "^IBEX",    # IBEX 35
            "^HSI"      # Hang Seng
        ],
        "format": "^SYMBOL",
        "notes": "Prefix with ^ for indices"
    },
    "etfs": {
        "description": "Exchange Traded Funds",
        "examples": [
            "SPY",      # S&P 500
            "QQQ",      # NASDAQ 100
            "IWM",      # Russell 2000
            "EEM",      # Emerging Markets
            "GLD",      # Gold
            "SLV",      # Silver
            "TLT",      # 20+ Year Treasury
            "VTI",      # Total Stock Market
            "VOO",      # Vanguard S&P 500
            "ARKK",     # ARK Innovation
            "XLF",      # Financial Select
            "XLE"       # Energy Select
        ],
        "format": "TICKER",
        "notes": "ETF tickers like regular stocks"
    },
    "crypto": {
        "description": "Cryptocurrencies",
        "examples": [
            "BTC-USD",  # Bitcoin
            "ETH-USD",  # Ethereum
            "SOL-USD",  # Solana
            "BNB-USD",  # Binance Coin
            "XRP-USD",  # Ripple
            "ADA-USD",  # Cardano
            "DOGE-USD", # Dogecoin
            "DOT-USD",  # Polkadot
            "AVAX-USD", # Avalanche
            "MATIC-USD" # Polygon
        ],
        "format": "CRYPTO-USD",
        "notes": "Cryptocurrency pairs against USD"
    },
    "forex": {
        "description": "Currency Pairs",
        "examples": [
            "EURUSD=X",   # Euro/Dollar
            "GBPUSD=X",   # Pound/Dollar
            "USDJPY=X",   # Dollar/Yen
            "AUDUSD=X",   # Australian/Dollar
            "USDCAD=X",   # Dollar/Canadian
            "USDCHF=X",   # Dollar/Swiss Franc
            "NZDUSD=X",   # New Zealand/Dollar
            "EURGBP=X",   # Euro/Pound
            "EURJPY=X"    # Euro/Yen
        ],
        "format": "PAIR=X",
        "notes": "Currency pairs with =X suffix"
    },
    "commodities": {
        "description": "Commodities & Futures",
        "examples": [
            "GC=F",     # Gold Futures
            "SI=F",     # Silver Futures
            "CL=F",     # Crude Oil
            "NG=F",     # Natural Gas
            "ZC=F",     # Corn
            "ZS=F",     # Soybeans
            "ZW=F",     # Wheat
            "HG=F",     # Copper
            "PL=F",     # Platinum
            "KC=F"      # Coffee
        ],
        "format": "SYMBOL=F",
        "notes": "Futures contracts with =F suffix"
    },
    "bonds": {
        "description": "Treasury Yields",
        "examples": [
            "^TNX",     # 10-Year Treasury Yield
            "^TYX",     # 30-Year Treasury Yield
            "^FVX",     # 5-Year Treasury Yield
            "^IRX"      # 13-Week Treasury Bill
        ],
        "format": "^SYMBOL",
        "notes": "Treasury yield indices"
    }
}


POPULAR_SYMBOLS = {
    "tech_giants": ["AAPL", "MSFT", "GOOGL", "AMZN", "META", "NVDA", "TSLA"],
    "sp500_sectors": ["XLF", "XLK", "XLE", "XLV", "XLI", "XLP", "XLU", "XLB", "XLY", "XLRE"],
    "major_indices": ["^GSPC", "^DJI", "^IXIC", "^RUT"],
    "top_crypto": ["BTC-USD", "ETH-USD", "SOL-USD", "BNB-USD", "XRP-USD"],
    "major_forex": ["EURUSD=X", "GBPUSD=X", "USDJPY=X", "AUDUSD=X"],
    "commodities": ["GC=F", "SI=F", "CL=F", "NG=F"]
}


def search_symbol(query: str) -> List[Dict[str, Any]]:
    """
    Search for symbols matching a query.

    Args:
        query: Search term (case-insensitive)

    Returns:
        List of matching results with category and symbol info
    """
    results = []
    query = query.upper()

    for category, data in GLOSSARY.items():
        examples = data.get("examples", [])

        if isinstance(examples, list):
            for symbol in examples:
                if query in symbol.upper():
                    results.append({
                        "category": category,
                        "symbol": symbol,
                        "format": data.get("format", ""),
                        "description": data.get("description", "")
                    })
        elif isinstance(examples, dict):
            for region, symbols in examples.items():
                for symbol in symbols:
                    if query in symbol.upper() or query in region.upper():
                        results.append({
                            "category": category,
                            "region": region,
                            "symbol": symbol,
                            "format": data.get("format", ""),
                            "description": data.get("description", "")
                        })

    return results


def get_category_symbols(category: str) -> List[str]:
    """
    Get all example symbols from a category.

    Args:
        category: Category name (e.g., "stocks_us", "crypto", "forex")

    Returns:
        List of symbol strings
    """
    if category not in GLOSSARY:
        available = list(GLOSSARY.keys())
        raise ValueError(f"Unknown category '{category}'. Available: {available}")

    examples = GLOSSARY[category].get("examples", [])

    if isinstance(examples, list):
        return examples
    elif isinstance(examples, dict):
        all_symbols = []
        for symbols in examples.values():
            all_symbols.extend(symbols)
        return all_symbols

    return []


def get_available_categories() -> List[str]:
    """
    Get list of available symbol categories.

    Returns:
        List of category names
    """
    return list(GLOSSARY.keys())


def get_category_info(category: str) -> Optional[Dict[str, Any]]:
    """
    Get detailed information about a category.

    Args:
        category: Category name

    Returns:
        Category information dictionary or None
    """
    return GLOSSARY.get(category)


def get_popular_symbols(group: Optional[str] = None) -> Dict[str, List[str]]:
    """
    Get popular/commonly used symbols.

    Args:
        group: Specific group name, or None for all groups

    Returns:
        Dictionary of symbol groups or single group list
    """
    if group:
        if group not in POPULAR_SYMBOLS:
            available = list(POPULAR_SYMBOLS.keys())
            raise ValueError(f"Unknown group '{group}'. Available: {available}")
        return {group: POPULAR_SYMBOLS[group]}
    return POPULAR_SYMBOLS.copy()


def print_glossary():
    """Print the complete glossary in formatted output."""
    print("=" * 60)
    print("YAHOO FINANCE SYMBOLS GLOSSARY")
    print("=" * 60)

    for category, data in GLOSSARY.items():
        print(f"\n{category.upper()}")
        print("-" * 40)
        print(f"Description: {data.get('description', 'N/A')}")
        print(f"Format: {data.get('format', 'N/A')}")
        print(f"Notes: {data.get('notes', 'N/A')}")

        examples = data.get("examples", [])
        if isinstance(examples, list):
            print(f"Examples: {', '.join(examples[:5])}")
            if len(examples) > 5:
                print(f"          ... and {len(examples) - 5} more")
        elif isinstance(examples, dict):
            print("Examples by region:")
            for region, symbols in examples.items():
                print(f"  {region}: {', '.join(symbols[:3])}")

    print("\n" + "=" * 60)


def format_symbol_help(symbol_type: str) -> str:
    """
    Get help text for a specific symbol type.

    Args:
        symbol_type: Type of symbol (e.g., "crypto", "forex")

    Returns:
        Formatted help string
    """
    if symbol_type not in GLOSSARY:
        return f"Unknown symbol type: {symbol_type}"

    data = GLOSSARY[symbol_type]
    lines = [
        f"Symbol Type: {data.get('description', symbol_type)}",
        f"Format: {data.get('format', 'N/A')}",
        f"Notes: {data.get('notes', 'N/A')}",
        "",
        "Examples:"
    ]

    examples = data.get("examples", [])
    if isinstance(examples, list):
        for ex in examples[:10]:
            lines.append(f"  - {ex}")
    elif isinstance(examples, dict):
        for region, symbols in examples.items():
            lines.append(f"  {region}:")
            for sym in symbols[:3]:
                lines.append(f"    - {sym}")

    return "\n".join(lines)
