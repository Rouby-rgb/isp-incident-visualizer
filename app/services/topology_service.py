"""
Topology Service

Handles loading, validating, and managing the network topology.
Builds in-memory graph representation for efficient traversal.
"""

import json
from pathlib import Path
from typing import Dict, Any, List, Optional, Set
import networkx as nx

from ..models import NetworkNode, NetworkLink, Region, ServiceTier
from ..repositories.node_repository import NodeRepository
from ..utils.validators import validate_topology_structure
from ..utils.exceptions import InvalidTopologyException
from ..utils.logger import get_logger

logger = get_logger('topology_service')


class TopologyService:
    """
    Service for managing the ISP network topology.

    Responsible for:
    - Loading topology from JSON files
    - Validating topology structure and integrity
    - Building NetworkX graph for traversal operations
    - Populating the database with topology data
    - Detecting redundancy paths and configurations
    """

    def __init__(self, db_path: str, topology_path: Optional[str] = None):
        """
        Initialize the topology service.

        Args:
            db_path: Path to the SQLite database.
            topology_path: Path to the topology JSON file.
        """
        self.db_path = db_path
        self.topology_path = topology_path
        self.node_repo = NodeRepository(db_path)

        # In-memory graph representation
        self._graph: Optional[nx.DiGraph] = None
        self._nodes: Dict[str, NetworkNode] = {}
        self._links: Dict[str, NetworkLink] = {}
        self._regions: Dict[str, Region] = {}
        self._service_tiers: Dict[str, ServiceTier] = {}

    @property
    def graph(self) -> nx.DiGraph:
        """Get the NetworkX graph, building it if necessary."""
        if self._graph is None:
            self._build_graph_from_db()
        return self._graph

    def load_topology(self) -> Dict[str, Any]:
        """
        Load topology from JSON file and populate the database.

        Returns:
            Summary of loaded topology.

        Raises:
            InvalidTopologyException: If topology is invalid.
            FileNotFoundError: If topology file doesn't exist.
        """
        if not self.topology_path:
            raise InvalidTopologyException("No topology file path specified")

        topology_file = Path(self.topology_path)
        if not topology_file.exists():
            raise FileNotFoundError(f"Topology file not found: {self.topology_path}")

        logger.info(f"Loading topology from {self.topology_path}")

        with open(topology_file, 'r') as f:
            topology_data = json.load(f)

        # Validate structure
        validate_topology_structure(topology_data)

        # Initialize schema if needed, then clear existing data
        self.node_repo.initialize_schema()
        self.node_repo.clear_all_data()

        # Load regions
        regions_loaded = self._load_regions(topology_data.get('regions', []))

        # Load service tiers
        tiers_loaded = self._load_service_tiers(topology_data.get('service_tiers', []))

        # Load nodes
        nodes_loaded = self._load_nodes(topology_data.get('nodes', []))

        # Load links
        links_loaded = self._load_links(topology_data.get('links', []))

        # Build the graph
        self._build_graph_from_db()

        summary = {
            'network_name': topology_data.get('network_name', 'Unknown'),
            'topology_version': topology_data.get('topology_version', '1.0'),
            'regions_loaded': regions_loaded,
            'service_tiers_loaded': tiers_loaded,
            'nodes_loaded': nodes_loaded,
            'links_loaded': links_loaded,
            'total_customers': self._calculate_total_customers()
        }

        logger.info(f"Topology loaded: {summary}")
        return summary

    def _load_regions(self, regions_data: List[Dict]) -> int:
        """Load regions into the database."""
        count = 0
        for region_data in regions_data:
            region = Region.from_dict(region_data)
            self.node_repo.save_region(region)
            self._regions[region.region_id] = region
            count += 1
        logger.info(f"Loaded {count} regions")
        return count

    def _load_service_tiers(self, tiers_data: List[Dict]) -> int:
        """Load service tiers into the database."""
        count = 0
        for tier_data in tiers_data:
            tier = ServiceTier.from_dict(tier_data)
            self.node_repo.save_service_tier(tier)
            self._service_tiers[tier.tier_name] = tier
            count += 1
        logger.info(f"Loaded {count} service tiers")
        return count

    def _load_nodes(self, nodes_data: List[Dict]) -> int:
        """Load nodes into the database."""
        count = 0
        for node_data in nodes_data:
            node = NetworkNode.from_dict(node_data)
            self.node_repo.save_node(node)
            self._nodes[node.node_id] = node
            count += 1
        logger.info(f"Loaded {count} nodes")
        return count

    def _load_links(self, links_data: List[Dict]) -> int:
        """Load links into the database."""
        count = 0
        for link_data in links_data:
            link = NetworkLink.from_dict(link_data)
            self.node_repo.save_link(link)
            self._links[link.link_id] = link
            count += 1
        logger.info(f"Loaded {count} links")
        return count

    def _calculate_total_customers(self) -> int:
        """Calculate total customers from access nodes."""
        total = 0
        for node in self._nodes.values():
            if node.is_access:
                total += node.total_customers
        return total

    def _build_graph_from_db(self) -> None:
        """Build NetworkX graph from database data."""
        self._graph = nx.DiGraph()

        # Load all nodes
        nodes = self.node_repo.get_all_nodes()
        for node in nodes:
            self._nodes[node.node_id] = node
            self._graph.add_node(
                node.node_id,
                node_type=node.node_type.value,
                region_id=node.region_id,
                is_critical=node.is_critical,
                customers=node.total_customers
            )

        # Load all links
        links = self.node_repo.get_all_links()
        for link in links:
            self._links[link.link_id] = link
            # Add bidirectional edges for the undirected nature of network links
            self._graph.add_edge(
                link.source_node,
                link.target_node,
                link_id=link.link_id,
                bandwidth=link.bandwidth_gbps,
                redundancy=link.redundancy.value
            )
            self._graph.add_edge(
                link.target_node,
                link.source_node,
                link_id=link.link_id,
                bandwidth=link.bandwidth_gbps,
                redundancy=link.redundancy.value
            )

        # Load regions and tiers
        for region in self.node_repo.get_all_regions():
            self._regions[region.region_id] = region
        for tier in self.node_repo.get_all_service_tiers():
            self._service_tiers[tier.tier_name] = tier

        logger.info(f"Graph built with {self._graph.number_of_nodes()} nodes and {self._graph.number_of_edges()} edges")

    def get_topology(self) -> Dict[str, Any]:
        """
        Get the complete network topology.

        Returns:
            Dictionary containing all topology data.
        """
        # Ensure graph is built
        _ = self.graph

        return {
            'nodes': [node.to_dict() for node in self._nodes.values()],
            'links': [link.to_dict() for link in self._links.values()],
            'regions': [region.to_dict() for region in self._regions.values()],
            'service_tiers': [tier.to_dict() for tier in self._service_tiers.values()],
            'summary': self.node_repo.get_topology_summary()
        }

    def get_node(self, node_id: str) -> Optional[NetworkNode]:
        """Get a node by ID."""
        if node_id in self._nodes:
            return self._nodes[node_id]
        return self.node_repo.get_node(node_id)

    def get_link(self, link_id: str) -> Optional[NetworkLink]:
        """Get a link by ID."""
        if link_id in self._links:
            return self._links[link_id]
        return self.node_repo.get_link(link_id)

    def get_region(self, region_id: str) -> Optional[Region]:
        """Get a region by ID."""
        return self._regions.get(region_id) or self.node_repo.get_region(region_id)

    def get_service_tier(self, tier_name: str) -> Optional[ServiceTier]:
        """Get a service tier by name."""
        return self._service_tiers.get(tier_name) or self.node_repo.get_service_tier(tier_name)

    def get_all_nodes(self) -> List[NetworkNode]:
        """Get all network nodes."""
        # Ensure nodes are loaded (triggers _build_graph_from_db if needed)
        if not self._nodes:
            _ = self.graph
        return list(self._nodes.values())

    def get_nodes_by_type(self, node_type: str) -> List[NetworkNode]:
        """Get nodes of a specific type."""
        # Ensure nodes are loaded (triggers _build_graph_from_db if needed)
        if not self._nodes:
            _ = self.graph
        return [n for n in self._nodes.values() if n.node_type.value == node_type]

    def get_all_links(self) -> List[NetworkLink]:
        """Get all network links."""
        if self._links:
            return list(self._links.values())
        return self.node_repo.get_all_links()

    def get_all_regions(self) -> List[Region]:
        """Get all regions."""
        if self._regions:
            return list(self._regions.values())
        return self.node_repo.get_all_regions()

    def get_all_service_tiers(self) -> List[ServiceTier]:
        """Get all service tiers."""
        if self._service_tiers:
            return list(self._service_tiers.values())
        return self.node_repo.get_all_service_tiers()

    def get_core_nodes(self) -> List[NetworkNode]:
        """Get all core nodes."""
        return self.get_nodes_by_type('core')

    def get_upstream_nodes(self, node_id: str) -> List[NetworkNode]:
        """Get upstream nodes for a given node."""
        node = self.get_node(node_id)
        if not node or not node.upstream_nodes:
            return []

        return [self.get_node(nid) for nid in node.upstream_nodes if self.get_node(nid)]

    def get_downstream_nodes(self, node_id: str) -> List[NetworkNode]:
        """Get nodes that have this node as an upstream."""
        downstream = []
        for node in self._nodes.values():
            if node_id in node.upstream_nodes:
                downstream.append(node)
        return downstream

    def detect_redundancy_for_node(self, node_id: str) -> Dict[str, Any]:
        """
        Detect redundancy configuration for a node.

        Returns:
            Dictionary with redundancy information.
        """
        node = self.get_node(node_id)
        if not node:
            return {'has_redundancy': False, 'reason': 'Node not found'}

        result = {
            'node_id': node_id,
            'has_redundancy': False,
            'redundancy_type': None,
            'redundant_pair': None,
            'backup_paths': [],
            'upstream_count': len(node.upstream_nodes)
        }

        # Check for redundant pair (core nodes)
        if node.redundant_pair:
            result['has_redundancy'] = True
            result['redundancy_type'] = 'active-standby pair'
            result['redundant_pair'] = node.redundant_pair

        # Check for dual-homed configuration
        if len(node.upstream_nodes) > 1:
            result['has_redundancy'] = True
            result['redundancy_type'] = 'dual-homed'
            result['backup_paths'] = node.upstream_nodes

        # Check link redundancy
        links = self.node_repo.get_links_for_node(node_id)
        primary_links = [l for l in links if l.is_primary]
        backup_links = [l for l in links if l.is_backup]

        if backup_links:
            result['has_redundancy'] = True
            result['redundancy_type'] = result.get('redundancy_type') or 'link redundancy'
            result['primary_links'] = [l.link_id for l in primary_links]
            result['backup_links'] = [l.link_id for l in backup_links]

        return result

    def find_path_to_core(self, node_id: str) -> List[List[str]]:
        """
        Find all paths from a node to any core node.

        Returns:
            List of paths, where each path is a list of node IDs.
        """
        core_nodes = self.get_core_nodes()
        if not core_nodes:
            return []

        all_paths = []
        for core in core_nodes:
            try:
                paths = list(nx.all_simple_paths(
                    self.graph,
                    node_id,
                    core.node_id,
                    cutoff=10
                ))
                all_paths.extend(paths)
            except nx.NetworkXNoPath:
                continue

        return all_paths

    def is_node_reachable_from_core(
        self,
        node_id: str,
        excluded_nodes: Optional[Set[str]] = None
    ) -> bool:
        """
        Check if a node is reachable from any core node,
        optionally excluding certain nodes from the path.

        Args:
            node_id: Target node to check reachability for.
            excluded_nodes: Set of node IDs to exclude from paths.

        Returns:
            True if node is reachable from at least one core node.
        """
        if excluded_nodes is None:
            excluded_nodes = set()

        # Create a view of the graph without excluded nodes
        nodes_to_include = [n for n in self.graph.nodes() if n not in excluded_nodes]
        subgraph = self.graph.subgraph(nodes_to_include)

        core_nodes = self.get_core_nodes()
        for core in core_nodes:
            if core.node_id in excluded_nodes:
                continue
            if node_id in excluded_nodes:
                return False
            if nx.has_path(subgraph, core.node_id, node_id):
                return True

        return False

    def reset_topology_status(self) -> None:
        """Reset all nodes and links to operational status."""
        self.node_repo.reset_node_statuses()
        for node in self._nodes.values():
            node.set_operational()
        for link in self._links.values():
            link.set_operational()
        logger.info("Topology status reset to operational")

    def refresh_from_db(self) -> None:
        """Refresh in-memory data from database."""
        self._nodes.clear()
        self._links.clear()
        self._regions.clear()
        self._service_tiers.clear()
        self._graph = None
        self._build_graph_from_db()
        logger.info("Topology refreshed from database")
