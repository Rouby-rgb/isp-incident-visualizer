"""
Revenue Calculator Service

Calculates revenue impact of network failures including
direct revenue loss, SLA penalties, and projected totals.
"""

from typing import Dict, Any, List, Optional
from decimal import Decimal, ROUND_HALF_UP

from ..models import ServiceTier, SeverityLevel
from ..repositories.node_repository import NodeRepository
from ..repositories.customer_repository import CustomerRepository
from .topology_service import TopologyService
from ..utils.logger import get_logger

logger = get_logger('revenue_calculator')


class RevenueCalculator:
    """
    Calculates financial impact of network failures.

    Provides:
    - Hourly revenue loss calculations
    - Revenue breakdown by service tier
    - SLA penalty estimates
    - Total projected loss over downtime period
    """

    # Hours per month for revenue calculations
    HOURS_PER_MONTH = 730.0

    # SLA penalty multipliers by tier
    SLA_PENALTY_MULTIPLIERS = {
        'platinum': 3.0,  # Enterprise customers get higher penalties
        'gold': 2.0,
        'silver': 1.5,
        'bronze': 1.0
    }

    # Severity impact on revenue (for insurance/reputation costs)
    SEVERITY_MULTIPLIERS = {
        'minor': 1.0,
        'moderate': 1.1,
        'major': 1.25,
        'critical': 1.5,
        'catastrophic': 2.0
    }

    def __init__(self, topology_service: TopologyService, db_path: str):
        """
        Initialize the revenue calculator.

        Args:
            topology_service: Service for topology operations.
            db_path: Path to the SQLite database.
        """
        self.topology = topology_service
        self.node_repo = NodeRepository(db_path)
        self.customer_repo = CustomerRepository(db_path)

    def calculate_hourly_revenue_loss(
        self,
        affected_access_nodes: List[str]
    ) -> Dict[str, Any]:
        """
        Calculate hourly revenue loss for affected access nodes.

        Args:
            affected_access_nodes: List of affected access node IDs.

        Returns:
            Dictionary with breakdown by tier and total.
        """
        if not affected_access_nodes:
            return {
                'by_tier': {},
                'total_hourly_loss': 0.0,
                'affected_customers': 0
            }

        # Get service tier information
        tiers = {t.tier_name: t for t in self.topology.get_all_service_tiers()}

        # Aggregate customer counts by tier
        tier_counts = {
            'bronze': 0,
            'silver': 0,
            'gold': 0,
            'platinum': 0
        }

        for node_id in affected_access_nodes:
            node = self.topology.get_node(node_id)
            if not node or not node.is_access:
                continue

            dist = node.service_distribution
            if dist:
                tier_counts['bronze'] += dist.bronze
                tier_counts['silver'] += dist.silver
                tier_counts['gold'] += dist.gold
                tier_counts['platinum'] += dist.platinum

        # Calculate revenue by tier
        by_tier = {}
        total_hourly = 0.0
        total_customers = 0

        for tier_name, count in tier_counts.items():
            if count == 0:
                continue

            tier = tiers.get(tier_name)
            if not tier:
                continue

            hourly_revenue = tier.hourly_revenue * count
            by_tier[tier_name] = {
                'customers': count,
                'monthly_rate': tier.monthly_revenue,
                'hourly_revenue_loss': round(hourly_revenue, 2)
            }
            total_hourly += hourly_revenue
            total_customers += count

        return {
            'by_tier': by_tier,
            'total_hourly_loss': round(total_hourly, 2),
            'affected_customers': total_customers
        }

    def calculate_sla_penalties(
        self,
        affected_access_nodes: List[str],
        downtime_hours: float
    ) -> Dict[str, Any]:
        """
        Calculate potential SLA penalty exposure.

        Args:
            affected_access_nodes: List of affected access node IDs.
            downtime_hours: Estimated or actual downtime in hours.

        Returns:
            Dictionary with SLA penalty breakdown.
        """
        tiers = {t.tier_name: t for t in self.topology.get_all_service_tiers()}

        penalties = {}
        total_penalty = 0.0

        for node_id in affected_access_nodes:
            node = self.topology.get_node(node_id)
            if not node or not node.is_access:
                continue

            dist = node.service_distribution
            if not dist:
                continue

            for tier_name, count in [
                ('bronze', dist.bronze),
                ('silver', dist.silver),
                ('gold', dist.gold),
                ('platinum', dist.platinum)
            ]:
                if count == 0:
                    continue

                tier = tiers.get(tier_name)
                if not tier:
                    continue

                # Calculate if SLA is breached
                penalty = tier.calculate_sla_penalty(
                    downtime_hours,
                    self.SLA_PENALTY_MULTIPLIERS.get(tier_name, 1.0)
                )

                if penalty > 0:
                    if tier_name not in penalties:
                        penalties[tier_name] = {
                            'customers': 0,
                            'breach_threshold_hours': tier.sla_breach_threshold_hours,
                            'penalty_per_customer': 0,
                            'total_penalty': 0
                        }

                    penalties[tier_name]['customers'] += count
                    penalties[tier_name]['penalty_per_customer'] = round(penalty / count, 2) if count > 0 else 0
                    penalties[tier_name]['total_penalty'] += penalty
                    total_penalty += penalty

        return {
            'by_tier': penalties,
            'total_penalty_exposure': round(total_penalty, 2),
            'downtime_hours': downtime_hours,
            'sla_breaches': list(penalties.keys())
        }

    def calculate_total_impact(
        self,
        affected_access_nodes: List[str],
        severity: str = 'major',
        estimated_downtime_hours: Optional[float] = None
    ) -> Dict[str, Any]:
        """
        Calculate total financial impact including all factors.

        Args:
            affected_access_nodes: List of affected access node IDs.
            severity: Incident severity level.
            estimated_downtime_hours: Estimated downtime (optional).

        Returns:
            Comprehensive financial impact analysis.
        """
        # Calculate base hourly loss
        hourly_loss = self.calculate_hourly_revenue_loss(affected_access_nodes)

        # Apply severity multiplier for indirect costs
        severity_mult = self.SEVERITY_MULTIPLIERS.get(severity.lower(), 1.0)
        adjusted_hourly = hourly_loss['total_hourly_loss'] * severity_mult

        result = {
            'hourly_loss': round(adjusted_hourly, 2),
            'hourly_loss_breakdown': hourly_loss['by_tier'],
            'affected_customers': hourly_loss['affected_customers'],
            'severity_multiplier': severity_mult
        }

        # Add SLA penalties if downtime is known
        if estimated_downtime_hours:
            sla_penalties = self.calculate_sla_penalties(
                affected_access_nodes,
                estimated_downtime_hours
            )

            total_projected = (
                adjusted_hourly * estimated_downtime_hours +
                sla_penalties['total_penalty_exposure']
            )

            result.update({
                'estimated_downtime_hours': estimated_downtime_hours,
                'projected_revenue_loss': round(
                    adjusted_hourly * estimated_downtime_hours, 2
                ),
                'sla_penalty_exposure': sla_penalties['total_penalty_exposure'],
                'sla_details': sla_penalties,
                'total_projected_impact': round(total_projected, 2)
            })

        return result

    def calculate_revenue_at_risk(
        self,
        node_id: str
    ) -> Dict[str, Any]:
        """
        Calculate revenue at risk if a specific node fails.

        Useful for risk assessment and redundancy planning.

        Args:
            node_id: ID of node to analyze.

        Returns:
            Revenue risk analysis.
        """
        node = self.topology.get_node(node_id)
        if not node:
            return {'error': f'Node {node_id} not found'}

        # Get all downstream access nodes
        from .graph_traversal import GraphTraversal

        graph_traversal = GraphTraversal(
            self.topology.graph,
            {n.node_id: n for n in self.topology.get_all_nodes()}
        )

        core_nodes = {n.node_id for n in self.topology.get_core_nodes()}
        impact = graph_traversal.calculate_impact_scope({node_id}, core_nodes)

        affected_access = [
            n for n in impact.get('unreachable_nodes', [])
            if self.topology.get_node(n) and self.topology.get_node(n).is_access
        ]

        hourly_loss = self.calculate_hourly_revenue_loss(affected_access)

        # Calculate monthly revenue at risk
        monthly_at_risk = hourly_loss['total_hourly_loss'] * self.HOURS_PER_MONTH

        return {
            'node_id': node_id,
            'node_type': node.node_type.value,
            'affected_access_nodes': len(affected_access),
            'affected_customers': hourly_loss['affected_customers'],
            'hourly_revenue_at_risk': hourly_loss['total_hourly_loss'],
            'monthly_revenue_at_risk': round(monthly_at_risk, 2),
            'breakdown_by_tier': hourly_loss['by_tier']
        }

    def get_revenue_summary(self) -> Dict[str, Any]:
        """
        Get overall revenue summary for the network.

        Returns:
            Network-wide revenue statistics.
        """
        tiers = self.topology.get_all_service_tiers()
        tier_map = {t.tier_name: t for t in tiers}

        # Aggregate across all access nodes
        total_customers = 0
        total_monthly = 0.0
        by_tier = {}

        for node in self.topology.get_all_nodes():
            if not node.is_access:
                continue

            dist = node.service_distribution
            if not dist:
                continue

            for tier_name, count in [
                ('bronze', dist.bronze),
                ('silver', dist.silver),
                ('gold', dist.gold),
                ('platinum', dist.platinum)
            ]:
                if count == 0:
                    continue

                tier = tier_map.get(tier_name)
                if not tier:
                    continue

                if tier_name not in by_tier:
                    by_tier[tier_name] = {
                        'customers': 0,
                        'monthly_revenue': 0.0
                    }

                by_tier[tier_name]['customers'] += count
                by_tier[tier_name]['monthly_revenue'] += count * tier.monthly_revenue
                total_customers += count
                total_monthly += count * tier.monthly_revenue

        return {
            'total_customers': total_customers,
            'total_monthly_revenue': round(total_monthly, 2),
            'total_hourly_revenue': round(total_monthly / self.HOURS_PER_MONTH, 2),
            'by_tier': by_tier,
            'average_revenue_per_customer': round(
                total_monthly / total_customers if total_customers > 0 else 0, 2
            )
        }
