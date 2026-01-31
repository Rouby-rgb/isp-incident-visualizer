"""
Service Layer for ISP Incident Impact Visualizer

This package contains the core business logic services that implement
the network failure simulation and impact analysis functionality.

Services:
- TopologyService: Load and manage network topology
- GraphTraversal: BFS/DFS algorithms for path analysis
- FailureSimulator: Simulate network failures
- ImpactAnalyzer: Analyze cascading failure impacts
- RevenueCalculator: Calculate revenue losses
- RestorationEstimator: Estimate time to restore
"""

from .topology_service import TopologyService
from .graph_traversal import GraphTraversal
from .failure_simulator import FailureSimulator
from .impact_analyzer import ImpactAnalyzer
from .revenue_calculator import RevenueCalculator
from .restoration_estimator import RestorationEstimator

__all__ = [
    'TopologyService',
    'GraphTraversal',
    'FailureSimulator',
    'ImpactAnalyzer',
    'RevenueCalculator',
    'RestorationEstimator',
]
