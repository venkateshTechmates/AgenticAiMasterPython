"""Agents package — registry of all specialist agents."""
from __future__ import annotations

from typing import Dict

from agents.analytics_agent import AnalyticsAgent
from agents.catalog_agent import CatalogAgent
from agents.fraud_agent import FraudAgent
from agents.order_agent import OrderAgent
from agents.pricing_agent import PricingAgent
from agents.recommendation_agent import RecommendationAgent
from agents.search_agent import SearchAgent
from agents.support_agent import SupportAgent
from core.models import AgentName

# Registry maps AgentName enum → agent instance (singletons)
AGENT_REGISTRY: Dict[AgentName, object] = {
    AgentName.SEARCH: SearchAgent(),
    AgentName.CATALOG: CatalogAgent(),
    AgentName.RECOMMENDATION: RecommendationAgent(),
    AgentName.ORDER: OrderAgent(),
    AgentName.SUPPORT: SupportAgent(),
    AgentName.PRICING: PricingAgent(),
    AgentName.FRAUD: FraudAgent(),
    AgentName.ANALYTICS: AnalyticsAgent(),
}


def get_agent(name: AgentName):
    return AGENT_REGISTRY.get(name)
