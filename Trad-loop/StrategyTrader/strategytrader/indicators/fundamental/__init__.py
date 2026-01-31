"""Fundamental indicators module - API clients for market and on-chain data."""

from strategytrader.indicators.fundamental.models import (
    MarketData,
    GlobalMarketData,
    FearGreedIndex,
    TVLData,
    ProtocolData,
    OnChainMetrics,
    SocialMetrics,
)
from strategytrader.indicators.fundamental.base_client import BaseAPIClient
from strategytrader.indicators.fundamental.coingecko import CoinGeckoClient
from strategytrader.indicators.fundamental.defillama import DefiLlamaClient
from strategytrader.indicators.fundamental.alternative_me import FearGreedClient
from strategytrader.indicators.fundamental.glassnode import GlassnodeClient
from strategytrader.indicators.fundamental.santiment import SantimentClient

__all__ = [
    # Models
    "MarketData",
    "GlobalMarketData",
    "FearGreedIndex",
    "TVLData",
    "ProtocolData",
    "OnChainMetrics",
    "SocialMetrics",
    # Base
    "BaseAPIClient",
    # Clients
    "CoinGeckoClient",
    "DefiLlamaClient",
    "FearGreedClient",
    "GlassnodeClient",
    "SantimentClient",
]
