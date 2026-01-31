"""
Data Models for ISP Incident Impact Visualizer

This package contains domain model classes representing the core entities
in the ISP network simulation system.

Models:
- NetworkNode: Core, aggregation, and access network nodes
- NetworkLink: Physical/logical connections between nodes
- Customer: Subscriber data with service tier associations
- ServiceTier: Service level definitions (Bronze/Silver/Gold/Platinum)
- Incident: Failure incident records
- ImpactReport: Generated impact analysis reports
- Region: Geographic regions served by the ISP
"""

from .network_node import NetworkNode, NodeType, RedundancyLevel
from .network_link import NetworkLink, LinkType
from .customer import Customer, CustomerSummary
from .service_tier import ServiceTier
from .incident import Incident, IncidentStatus, FailureType, SeverityLevel
from .impact_report import ImpactReport, ImpactDetails, TierImpact, RegionImpact
from .region import Region

__all__ = [
    # Network topology models
    'NetworkNode',
    'NodeType',
    'RedundancyLevel',
    'NetworkLink',
    'LinkType',
    'Region',
    # Customer models
    'Customer',
    'CustomerSummary',
    'ServiceTier',
    # Incident models
    'Incident',
    'IncidentStatus',
    'FailureType',
    'SeverityLevel',
    # Impact analysis models
    'ImpactReport',
    'ImpactDetails',
    'TierImpact',
    'RegionImpact',
]
