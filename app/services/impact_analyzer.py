"""
Impact Analyzer Service

Analyzes the business and operational impact of network failures,
generating comprehensive impact reports with customer counts,
revenue estimates, and regional breakdowns.
"""

from typing import Dict, Any, List, Set, Optional
from datetime import datetime

from ..models import (
    NetworkNode, Incident, ImpactReport, ImpactDetails,
    TierImpact, RegionImpact
)
from ..repositories.node_repository import NodeRepository
from ..repositories.customer_repository import CustomerRepository
from ..repositories.incident_repository import IncidentRepository
from .topology_service import TopologyService
from .graph_traversal import GraphTraversal
from .revenue_calculator import RevenueCalculator
from .restoration_estimator import RestorationEstimator
from ..utils.logger import get_logger

logger = get_logger('impact_analyzer')


class ImpactAnalyzer:
    """
    Analyzes and reports on the impact of network failures.

    This service provides:
    - Customer impact analysis by service tier
    - Regional impact breakdown
    - Revenue loss calculations
    - SLA risk assessment
    - Redundancy effectiveness evaluation
    - Comprehensive impact reports
    """

    def __init__(
        self,
        topology_service: TopologyService,
        db_path: str
    ):
        """
        Initialize the impact analyzer.

        Args:
            topology_service: Service for topology operations.
            db_path: Path to the SQLite database.
        """
        self.topology = topology_service
        self.db_path = db_path
        self.node_repo = NodeRepository(db_path)
        self.customer_repo = CustomerRepository(db_path)
        self.incident_repo = IncidentRepository(db_path)
        self.revenue_calc = RevenueCalculator(topology_service, db_path)
        self.restoration_est = RestorationEstimator(topology_service)
        self._graph_traversal: Optional[GraphTraversal] = None

    @property
    def graph_traversal(self) -> GraphTraversal:
        """Get graph traversal service."""
        if self._graph_traversal is None:
            self._graph_traversal = GraphTraversal(
                self.topology.graph,
                {n.node_id: n for n in self.topology.get_all_nodes()}
            )
        return self._graph_traversal

    def analyze_incident(self, incident_id: str) -> ImpactReport:
        """
        Perform comprehensive impact analysis for an incident.

        Args:
            incident_id: ID of the incident to analyze.

        Returns:
            Complete ImpactReport with all analysis results.
        """
        logger.info(f"Analyzing impact for incident {incident_id}")

        incident = self.incident_repo.get_incident(incident_id)
        if not incident:
            raise ValueError(f"Incident {incident_id} not found")

        # Determine affected nodes
        if incident.target_type == 'node':
            affected_nodes = self._get_affected_nodes_for_node_failure(incident)
        else:
            affected_nodes = self._get_affected_nodes_for_link_failure(incident)

        # Build impact details
        impact_details = self._build_impact_details(incident, affected_nodes)

        # Calculate revenue impact
        revenue_impact = self.revenue_calc.calculate_total_impact(
            affected_access_nodes=[n for n in affected_nodes if self.topology.get_node(n) and self.topology.get_node(n).is_access],
            severity=incident.severity.value
        )

        # Estimate restoration time
        ettr = self.restoration_est.estimate_restoration_time(
            failed_node_id=incident.failed_node_id,
            failure_type=incident.failure_type.value,
            severity=incident.severity.value
        )

        # Check redundancy status
        redundancy_available = self._check_redundancy_for_incident(incident)

        # Generate recommendations
        recommendations = self._generate_recommendations(
            incident,
            impact_details,
            redundancy_available
        )

        # Create the report
        report = ImpactReport(
            incident_id=incident_id,
            affected_customers_count=impact_details.total_affected_customers,
            affected_regions=impact_details.affected_regions,
            revenue_loss_per_hour=revenue_impact['hourly_loss'],
            total_projected_loss=revenue_impact['hourly_loss'] * ettr['estimated_hours'],
            ettr_hours=ettr['estimated_hours'],
            redundancy_available=redundancy_available,
            impact_details=impact_details,
            recommendations=recommendations
        )

        # Save the report
        self.incident_repo.save_impact_analysis(report)

        logger.info(f"Impact analysis complete: {report.affected_customers_count} customers, ${report.revenue_loss_per_hour:.2f}/hr")

        return report

    def _get_affected_nodes_for_node_failure(self, incident: Incident) -> Set[str]:
        """Get all affected nodes for a node failure."""
        failed_node = incident.failed_node_id
        core_nodes = {n.node_id for n in self.topology.get_core_nodes()}

        # Include already-identified affected nodes
        affected = set(incident.affected_nodes)
        affected.add(failed_node)

        # If not already calculated, perform graph analysis
        if len(affected) <= 1:
            impact_scope = self.graph_traversal.calculate_impact_scope(
                {failed_node},
                core_nodes
            )
            affected.update(impact_scope.get('unreachable_nodes', []))
            affected.update(impact_scope.get('degraded_nodes', []))

        return affected

    def _get_affected_nodes_for_link_failure(self, incident: Incident) -> Set[str]:
        """Get all affected nodes for a link failure."""
        return set(incident.affected_nodes)

    def _build_impact_details(
        self,
        incident: Incident,
        affected_nodes: Set[str]
    ) -> ImpactDetails:
        """Build detailed impact breakdown."""
        details = ImpactDetails()

        # Categorize affected nodes
        for node_id in affected_nodes:
            node = self.topology.get_node(node_id)
            if not node:
                continue

            if node_id == incident.failed_node_id:
                details.failed_nodes.append(node_id)
            elif node.status.value == 'degraded':
                details.degraded_nodes.append(node_id)

            if node.is_access:
                details.affected_access_nodes.append(node_id)

        # Calculate customer impact by tier
        service_tiers = self.topology.get_all_service_tiers()
        tier_map = {t.tier_name: t for t in service_tiers}

        for node_id in details.affected_access_nodes:
            node = self.topology.get_node(node_id)
            if not node or not node.service_distribution:
                continue

            dist = node.service_distribution
            for tier_name, count in [
                ('bronze', dist.bronze),
                ('silver', dist.silver),
                ('gold', dist.gold),
                ('platinum', dist.platinum)
            ]:
                if count > 0:
                    details.customers_by_tier[tier_name] = (
                        details.customers_by_tier.get(tier_name, 0) + count
                    )
                    details.total_affected_customers += count

        # Build tier impacts
        for tier_name, count in details.customers_by_tier.items():
            tier = tier_map.get(tier_name)
            if tier:
                tier_impact = TierImpact(
                    tier_name=tier_name,
                    affected_customers=count,
                    hourly_revenue_loss=count * tier.hourly_revenue,
                    sla_at_risk=count > 0 and tier.priority <= 2
                )
                details.tier_impacts.append(tier_impact)

        # Get affected regions
        regions_seen = set()
        for node_id in affected_nodes:
            node = self.topology.get_node(node_id)
            if node and node.region_id not in regions_seen:
                regions_seen.add(node.region_id)
                details.affected_regions.append(node.region_id)

                # Build region impact
                region = self.topology.get_region(node.region_id)
                if region:
                    region_nodes = [
                        n for n in affected_nodes
                        if self.topology.get_node(n) and
                        self.topology.get_node(n).region_id == node.region_id
                    ]
                    region_customers = sum(
                        self.topology.get_node(n).total_customers
                        for n in region_nodes
                        if self.topology.get_node(n) and self.topology.get_node(n).is_access
                    )

                    region_impact = RegionImpact(
                        region_id=region.region_id,
                        region_name=region.region_name,
                        affected_customers=region_customers,
                        affected_nodes=len(region_nodes),
                        population_affected_percent=(
                            region_customers / region.population * 100
                            if region.population > 0 else 0
                        )
                    )
                    details.region_impacts.append(region_impact)

        # Check redundancy
        redundancy = self.topology.detect_redundancy_for_node(incident.failed_node_id)
        details.redundancy_available = redundancy.get('has_redundancy', False)
        details.backup_paths = redundancy.get('backup_paths', [])

        return details

    def _check_redundancy_for_incident(self, incident: Incident) -> bool:
        """Check if redundancy is available for the incident."""
        if incident.target_type == 'node':
            node = self.topology.get_node(incident.failed_node_id)
            if not node:
                return False

            # Check redundant pair
            if node.redundant_pair:
                pair = self.topology.get_node(node.redundant_pair)
                if pair and pair.status.value == 'operational':
                    return True

            # Check dual-homed
            if len(node.upstream_nodes) > 1:
                operational_upstreams = [
                    uid for uid in node.upstream_nodes
                    if self.topology.get_node(uid) and
                    self.topology.get_node(uid).status.value == 'operational'
                ]
                if operational_upstreams:
                    return True

        return False

    def _generate_recommendations(
        self,
        incident: Incident,
        details: ImpactDetails,
        redundancy_available: bool
    ) -> List[str]:
        """Generate actionable recommendations based on impact analysis."""
        recommendations = []

        # Severity-based recommendations
        if incident.severity.value in ('critical', 'catastrophic'):
            recommendations.append(
                "IMMEDIATE: Escalate to senior network operations team"
            )
            recommendations.append(
                "Activate disaster recovery procedures"
            )

        # Customer impact recommendations
        if details.total_affected_customers > 5000:
            recommendations.append(
                f"Notify customer service: {details.total_affected_customers:,} customers affected"
            )
            recommendations.append(
                "Consider proactive customer communication"
            )

        # SLA recommendations
        sla_at_risk_tiers = [t for t in details.tier_impacts if t.sla_at_risk]
        if sla_at_risk_tiers:
            tier_names = ', '.join([t.tier_name.title() for t in sla_at_risk_tiers])
            recommendations.append(
                f"SLA risk for {tier_names} tier customers - prioritize restoration"
            )

        # Redundancy recommendations
        if not redundancy_available:
            recommendations.append(
                "No redundancy available - consider emergency backup procedures"
            )
        elif details.redundancy_available:
            recommendations.append(
                "Verify failover is functioning correctly"
            )

        # Regional recommendations
        high_impact_regions = [
            r for r in details.region_impacts
            if r.population_affected_percent > 10
        ]
        if high_impact_regions:
            region_names = ', '.join([r.region_name for r in high_impact_regions])
            recommendations.append(
                f"High regional impact in: {region_names}"
            )

        # Failure type specific recommendations
        if incident.failure_type.value == 'fiber_cut':
            recommendations.append(
                "Dispatch field technician to verify physical infrastructure"
            )
        elif incident.failure_type.value == 'power_outage':
            recommendations.append(
                "Verify backup power systems and coordinate with utilities"
            )
        elif incident.failure_type.value == 'hardware_failure':
            recommendations.append(
                "Prepare replacement hardware and coordinate RMA process"
            )

        return recommendations

    def get_impact_summary(self, incident_id: str) -> Dict[str, Any]:
        """
        Get a summary of impact for an incident.

        Args:
            incident_id: Incident ID.

        Returns:
            Summary dictionary suitable for API responses.
        """
        report = self.incident_repo.get_impact_analysis_by_incident(incident_id)
        if not report:
            # Generate analysis if not exists
            report = self.analyze_incident(incident_id)

        return report.to_dict()

    def compare_scenarios(
        self,
        node_ids: List[str]
    ) -> Dict[str, Any]:
        """
        Compare impact of failing different nodes.

        Useful for understanding network vulnerability and
        prioritizing redundancy investments.

        Args:
            node_ids: List of node IDs to compare.

        Returns:
            Comparison of impact across nodes.
        """
        results = []
        core_nodes = {n.node_id for n in self.topology.get_core_nodes()}

        for node_id in node_ids:
            impact_scope = self.graph_traversal.calculate_impact_scope(
                {node_id},
                core_nodes
            )

            affected_access = [
                n for n in impact_scope.get('unreachable_nodes', [])
                if self.topology.get_node(n) and self.topology.get_node(n).is_access
            ]

            results.append({
                'node_id': node_id,
                'node_type': self.topology.get_node(node_id).node_type.value if self.topology.get_node(node_id) else 'unknown',
                'affected_nodes': len(impact_scope.get('unreachable_nodes', [])),
                'affected_customers': impact_scope.get('total_customers_offline', 0),
                'affected_regions': len(impact_scope.get('affected_regions', [])),
                'has_redundancy': self.topology.detect_redundancy_for_node(node_id).get('has_redundancy', False)
            })

        # Sort by impact
        results.sort(key=lambda x: x['affected_customers'], reverse=True)

        return {
            'scenarios': results,
            'highest_impact_node': results[0]['node_id'] if results else None,
            'total_nodes_analyzed': len(results)
        }

    def get_network_vulnerability_report(self) -> Dict[str, Any]:
        """
        Generate a network vulnerability report.

        Identifies single points of failure and critical nodes.
        """
        articulation_points = self.graph_traversal.get_articulation_points()
        bridges = self.graph_traversal.get_bridges()
        core_nodes = {n.node_id for n in self.topology.get_core_nodes()}

        # Analyze redundancy coverage
        redundancy_analysis = self.graph_traversal.analyze_redundancy_coverage(core_nodes)

        unprotected_nodes = [
            node_id for node_id, analysis in redundancy_analysis.items()
            if not analysis.get('is_protected', False)
        ]

        return {
            'articulation_points': list(articulation_points),
            'bridge_links': bridges,
            'unprotected_nodes': unprotected_nodes,
            'redundancy_coverage_percent': (
                (len(redundancy_analysis) - len(unprotected_nodes)) /
                len(redundancy_analysis) * 100
                if redundancy_analysis else 0
            ),
            'critical_nodes': [
                node_id for node_id in articulation_points
                if self.topology.get_node(node_id) and
                self.topology.get_node(node_id).is_critical
            ]
        }
