"""
Failure Simulator Service

Simulates network node and link failures, determining the scope
of impact based on redundancy configurations and network topology.
"""

from typing import Dict, Any, List, Set, Optional
from datetime import datetime

from ..models import (
    NetworkNode, NetworkLink, Incident, FailureType, SeverityLevel
)
from ..repositories.node_repository import NodeRepository
from ..repositories.incident_repository import IncidentRepository
from .topology_service import TopologyService
from .graph_traversal import GraphTraversal
from ..utils.exceptions import NodeNotFoundException, SimulationException
from ..utils.logger import get_logger

logger = get_logger('failure_simulator')


class FailureSimulator:
    """
    Simulates network failures and calculates cascading impacts.

    This service is responsible for:
    - Simulating node failures (hardware, software, power, etc.)
    - Simulating link failures (fiber cuts, congestion, etc.)
    - Determining if redundancy can mitigate the failure
    - Identifying cascading failures through the network hierarchy
    - Creating incident records for tracking
    """

    def __init__(
        self,
        topology_service: TopologyService,
        db_path: str
    ):
        """
        Initialize the failure simulator.

        Args:
            topology_service: Service for topology operations.
            db_path: Path to the SQLite database.
        """
        self.topology = topology_service
        self.node_repo = NodeRepository(db_path)
        self.incident_repo = IncidentRepository(db_path)
        self._graph_traversal: Optional[GraphTraversal] = None

    @property
    def graph_traversal(self) -> GraphTraversal:
        """Get graph traversal service, creating if needed."""
        if self._graph_traversal is None:
            self._graph_traversal = GraphTraversal(
                self.topology.graph,
                {n.node_id: n for n in self.topology.get_all_nodes()}
            )
        return self._graph_traversal

    def simulate_node_failure(
        self,
        node_id: str,
        failure_type: str = 'hardware_failure',
        severity: str = 'major'
    ) -> Dict[str, Any]:
        """
        Simulate a network node failure.

        This method:
        1. Validates the target node exists
        2. Checks for redundancy/failover capabilities
        3. Determines which nodes lose connectivity
        4. Calculates cascading failures
        5. Creates an incident record

        Args:
            node_id: ID of the node to fail.
            failure_type: Type of failure (hardware_failure, power_outage, etc.)
            severity: Severity level (minor, moderate, major, critical, catastrophic)

        Returns:
            Simulation results including affected nodes and redundancy status.

        Raises:
            NodeNotFoundException: If the node doesn't exist.
            SimulationException: If simulation fails.
        """
        logger.info(f"Simulating failure of node {node_id}, type={failure_type}, severity={severity}")

        # Validate node exists
        node = self.topology.get_node(node_id)
        if not node:
            raise NodeNotFoundException(node_id)

        # Create incident
        incident = Incident(
            failed_node_id=node_id,
            target_type='node',
            failure_type=FailureType.from_string(failure_type),
            severity=SeverityLevel.from_string(severity)
        )

        # Check for redundancy
        redundancy_info = self._check_node_redundancy(node)

        # Determine failed node set (might include redundant pair for catastrophic failures)
        failed_nodes = {node_id}
        if severity == 'catastrophic' and node.redundant_pair:
            # Catastrophic failures might take out redundant pair too
            logger.warning(f"Catastrophic failure - including redundant pair {node.redundant_pair}")
            failed_nodes.add(node.redundant_pair)

        # Get core nodes for connectivity analysis
        core_nodes = {n.node_id for n in self.topology.get_core_nodes()}

        # Calculate impact scope
        impact_scope = self.graph_traversal.calculate_impact_scope(failed_nodes, core_nodes)

        # Determine if redundancy mitigates the failure
        redundancy_active = False
        if redundancy_info['has_redundancy'] and severity != 'catastrophic':
            # Check if alternative paths exist
            if node.is_core and node.redundant_pair:
                redundant_node = self.topology.get_node(node.redundant_pair)
                if redundant_node and redundant_node.status.value == 'operational':
                    redundancy_active = True
                    logger.info(f"Redundancy active via {node.redundant_pair}")

        # If redundancy is active, reduce impact
        actual_impact = self._calculate_actual_impact(
            impact_scope,
            redundancy_active,
            failed_nodes,
            core_nodes
        )

        # Update incident with affected data
        incident.affected_nodes = actual_impact['affected_nodes']
        incident.affected_regions = actual_impact['affected_regions']

        # Save incident
        self.incident_repo.save_incident(incident)

        # Update node statuses in database
        self._update_node_statuses(failed_nodes, actual_impact)

        result = {
            'incident_id': incident.incident_id,
            'target_node': node_id,
            'target_type': 'node',
            'failure_type': failure_type,
            'severity': severity,
            'redundancy_info': redundancy_info,
            'redundancy_active': redundancy_active,
            'failed_nodes': list(failed_nodes),
            'impact': actual_impact,
            'timestamp': datetime.utcnow().isoformat()
        }

        logger.info(f"Simulation complete: {actual_impact['total_customers_affected']} customers affected")
        return result

    def simulate_link_failure(
        self,
        link_id: str,
        failure_type: str = 'fiber_cut',
        severity: str = 'major'
    ) -> Dict[str, Any]:
        """
        Simulate a network link failure.

        Args:
            link_id: ID of the link to fail.
            failure_type: Type of failure.
            severity: Severity level.

        Returns:
            Simulation results.
        """
        logger.info(f"Simulating failure of link {link_id}")

        link = self.topology.get_link(link_id)
        if not link:
            raise SimulationException(f"Link {link_id} not found")

        # Create incident
        incident = Incident(
            failed_node_id=link_id,
            target_type='link',
            failure_type=FailureType.from_string(failure_type),
            severity=SeverityLevel.from_string(severity)
        )

        # Check for link redundancy
        redundant_links = self._find_redundant_links(link)
        redundancy_active = len(redundant_links) > 0

        # Get core nodes
        core_nodes = {n.node_id for n in self.topology.get_core_nodes()}

        # If no redundancy, simulate impact as if target node lost one upstream
        affected_nodes = []
        affected_regions = set()

        if not redundancy_active:
            # Check if target node becomes disconnected
            target_node = self.topology.get_node(link.target_node)
            if target_node:
                # Check if target has other paths to core
                other_upstreams = set(target_node.upstream_nodes) - {link.source_node}
                if not other_upstreams:
                    # Target node loses connectivity
                    affected = self.graph_traversal.dfs_downstream_impact(
                        link.target_node,
                        {link.source_node}
                    )
                    affected_nodes = [link.target_node] + affected

                    for node_id in affected_nodes:
                        node = self.topology.get_node(node_id)
                        if node:
                            affected_regions.add(node.region_id)

        # Calculate customer impact
        total_customers = 0
        for node_id in affected_nodes:
            node = self.topology.get_node(node_id)
            if node and node.is_access:
                total_customers += node.total_customers

        # Update incident
        incident.affected_nodes = affected_nodes
        incident.affected_links = [link_id]
        incident.affected_regions = list(affected_regions)

        self.incident_repo.save_incident(incident)

        result = {
            'incident_id': incident.incident_id,
            'target_link': link_id,
            'target_type': 'link',
            'failure_type': failure_type,
            'severity': severity,
            'source_node': link.source_node,
            'target_node': link.target_node,
            'redundancy_active': redundancy_active,
            'redundant_links': [l.link_id for l in redundant_links],
            'impact': {
                'affected_nodes': affected_nodes,
                'affected_regions': list(affected_regions),
                'total_customers_affected': total_customers
            },
            'timestamp': datetime.utcnow().isoformat()
        }

        return result

    def _check_node_redundancy(self, node: NetworkNode) -> Dict[str, Any]:
        """Check redundancy configuration for a node."""
        return self.topology.detect_redundancy_for_node(node.node_id)

    def _find_redundant_links(self, link: NetworkLink) -> List[NetworkLink]:
        """Find redundant links for the given link."""
        # Get all links between the same nodes
        all_links = self.node_repo.get_links_between_nodes(
            link.source_node,
            link.target_node
        )

        # Return links that are not the failed link
        return [l for l in all_links if l.link_id != link.link_id and l.is_operational]

    def _calculate_actual_impact(
        self,
        impact_scope: Dict[str, Any],
        redundancy_active: bool,
        failed_nodes: Set[str],
        core_nodes: Set[str]
    ) -> Dict[str, Any]:
        """
        Calculate actual impact considering redundancy.

        If redundancy is active, the impact is reduced.
        """
        if redundancy_active:
            # Redundancy active - only degraded nodes, no full outage
            # Failed nodes are still affected but redundancy prevents cascade
            affected_nodes = list(failed_nodes) + list(impact_scope.get('degraded_nodes', []))
            total_customers = impact_scope.get('customers_on_degraded', 0)
            # Add customers from failed access nodes
            for node_id in failed_nodes:
                node = self.topology.get_node(node_id)
                if node and node.is_access:
                    total_customers += node.total_customers
            impact_type = 'degraded'
        else:
            # No redundancy - full impact includes failed nodes and all downstream
            affected_nodes = (
                list(failed_nodes) +
                list(impact_scope.get('unreachable_nodes', [])) +
                list(impact_scope.get('degraded_nodes', []))
            )
            total_customers = (
                impact_scope.get('total_customers_offline', 0) +
                impact_scope.get('customers_on_degraded', 0)
            )
            impact_type = 'outage'

        # Get affected regions (include failed nodes)
        affected_regions = set()
        for node_id in set(affected_nodes) | failed_nodes:
            node = self.topology.get_node(node_id)
            if node:
                affected_regions.add(node.region_id)

        # Count by node type (include failed nodes)
        by_type = {'core': 0, 'aggregation': 0, 'access': 0}
        for node_id in set(affected_nodes) | failed_nodes:
            node = self.topology.get_node(node_id)
            if node:
                by_type[node.node_type.value] += 1

        return {
            'impact_type': impact_type,
            'affected_nodes': list(set(affected_nodes)),  # Remove duplicates
            'affected_regions': list(affected_regions),
            'nodes_by_type': by_type,
            'total_customers_affected': total_customers,
            'redundancy_mitigated': redundancy_active
        }

    def _update_node_statuses(
        self,
        failed_nodes: Set[str],
        impact: Dict[str, Any]
    ) -> None:
        """Update node statuses in the database based on simulation results."""
        # Mark failed nodes
        for node_id in failed_nodes:
            self.node_repo.update_node_status(node_id, 'failed')

        # Mark affected nodes
        for node_id in impact['affected_nodes']:
            if node_id not in failed_nodes:
                if impact['redundancy_mitigated']:
                    self.node_repo.update_node_status(node_id, 'degraded')
                else:
                    self.node_repo.update_node_status(node_id, 'affected')

    def resolve_incident(self, incident_id: str) -> Dict[str, Any]:
        """
        Resolve an incident and restore affected nodes.

        Args:
            incident_id: ID of the incident to resolve.

        Returns:
            Resolution details.
        """
        incident = self.incident_repo.get_incident(incident_id)
        if not incident:
            raise SimulationException(f"Incident {incident_id} not found")

        # Restore node statuses
        if incident.target_type == 'node':
            self.node_repo.update_node_status(incident.failed_node_id, 'operational')

        for node_id in incident.affected_nodes:
            self.node_repo.update_node_status(node_id, 'operational')

        # Mark incident as resolved
        self.incident_repo.resolve_incident(incident_id, "Manual resolution")

        # Refresh topology service
        self.topology.refresh_from_db()
        self._graph_traversal = None

        return {
            'incident_id': incident_id,
            'status': 'resolved',
            'restored_nodes': [incident.failed_node_id] + incident.affected_nodes,
            'timestamp': datetime.utcnow().isoformat()
        }

    def get_active_failures(self) -> List[Dict[str, Any]]:
        """Get list of currently active failures/incidents."""
        incidents = self.incident_repo.get_active_incidents()
        return [incident.to_dict() for incident in incidents]

    def reset_all(self) -> Dict[str, Any]:
        """Reset all simulations and restore operational status."""
        # Reset all node/link statuses
        self.topology.reset_topology_status()

        # Clear graph traversal cache
        self._graph_traversal = None

        return {
            'status': 'reset',
            'message': 'All simulations cleared and topology restored',
            'timestamp': datetime.utcnow().isoformat()
        }
