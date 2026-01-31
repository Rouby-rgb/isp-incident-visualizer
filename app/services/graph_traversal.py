"""
Graph Traversal Service

Implements BFS and DFS algorithms for network path analysis,
including finding affected nodes, redundancy paths, and
connectivity analysis.
"""

from typing import List, Set, Dict, Any, Optional, Callable
from collections import deque
import networkx as nx

from ..models import NetworkNode
from ..utils.logger import get_logger

logger = get_logger('graph_traversal')


class GraphTraversal:
    """
    Graph traversal algorithms for network analysis.

    Provides BFS and DFS implementations optimized for ISP network
    topology analysis, including:
    - Finding all affected downstream nodes
    - Detecting disconnected components
    - Finding alternative paths
    - Analyzing redundancy coverage
    """

    def __init__(self, graph: nx.DiGraph, nodes: Dict[str, NetworkNode]):
        """
        Initialize the traversal service.

        Args:
            graph: NetworkX directed graph representing the topology.
            nodes: Dictionary mapping node IDs to NetworkNode objects.
        """
        self.graph = graph
        self.nodes = nodes

    def bfs_affected_nodes(
        self,
        failed_nodes: Set[str],
        core_nodes: Set[str]
    ) -> Dict[str, Any]:
        """
        Use BFS to find all nodes affected by failure(s).

        Starting from core nodes, traverse the network and identify
        nodes that become unreachable when failed nodes are removed.

        Args:
            failed_nodes: Set of failed node IDs.
            core_nodes: Set of core node IDs (sources of connectivity).

        Returns:
            Dictionary with:
            - reachable: Set of nodes still reachable
            - unreachable: Set of nodes that lost connectivity
            - degraded: Set of nodes with reduced redundancy
        """
        # Create subgraph excluding failed nodes
        active_nodes = set(self.graph.nodes()) - failed_nodes
        subgraph = self.graph.subgraph(active_nodes)

        # Find all nodes reachable from any core node
        reachable = set()
        for core in core_nodes:
            if core not in failed_nodes:
                reachable.update(nx.descendants(subgraph, core))
                reachable.add(core)

        # Nodes that exist but are not reachable
        all_nodes = set(self.nodes.keys())
        unreachable = all_nodes - reachable - failed_nodes

        # Find degraded nodes (still reachable but with reduced paths)
        degraded = self._find_degraded_nodes(failed_nodes, reachable, core_nodes)

        logger.debug(f"BFS analysis: {len(reachable)} reachable, {len(unreachable)} unreachable, {len(degraded)} degraded")

        return {
            'reachable': reachable,
            'unreachable': unreachable,
            'degraded': degraded,
            'failed': failed_nodes
        }

    def _find_degraded_nodes(
        self,
        failed_nodes: Set[str],
        reachable_nodes: Set[str],
        core_nodes: Set[str]
    ) -> Set[str]:
        """
        Find nodes that are still reachable but have lost redundancy.

        A node is degraded if:
        - It was dual-homed and lost one upstream path
        - Its redundant pair failed
        - It lost backup link connectivity
        """
        degraded = set()

        for node_id in reachable_nodes:
            if node_id in core_nodes:
                continue

            node = self.nodes.get(node_id)
            if not node:
                continue

            # Check if any upstream nodes failed
            if node.upstream_nodes:
                failed_upstreams = set(node.upstream_nodes) & failed_nodes
                if failed_upstreams and len(node.upstream_nodes) > 1:
                    # Had multiple upstreams, lost some but not all
                    degraded.add(node_id)

            # Check if redundant pair failed
            if node.redundant_pair and node.redundant_pair in failed_nodes:
                degraded.add(node_id)

        return degraded

    def dfs_downstream_impact(
        self,
        start_node: str,
        failed_nodes: Set[str]
    ) -> List[str]:
        """
        Use DFS to find all downstream nodes affected by a failure.

        Traverses the network hierarchy from the failed node downward
        to identify all dependent nodes.

        Args:
            start_node: Starting node ID for traversal.
            failed_nodes: Set of failed node IDs to exclude from paths.

        Returns:
            List of affected downstream node IDs in DFS order.
        """
        affected = []
        visited = set()
        stack = [start_node]

        while stack:
            node_id = stack.pop()

            if node_id in visited:
                continue
            visited.add(node_id)

            # Find nodes that have this node as upstream
            for other_id, other_node in self.nodes.items():
                if other_id in visited or other_id in failed_nodes:
                    continue

                if node_id in other_node.upstream_nodes:
                    # Check if node has alternative path
                    alternative_upstreams = set(other_node.upstream_nodes) - failed_nodes - {node_id}
                    if not alternative_upstreams:
                        affected.append(other_id)
                        stack.append(other_id)

        return affected

    def find_all_paths(
        self,
        source: str,
        target: str,
        max_depth: int = 10
    ) -> List[List[str]]:
        """
        Find all simple paths between two nodes.

        Args:
            source: Source node ID.
            target: Target node ID.
            max_depth: Maximum path length to consider.

        Returns:
            List of paths, where each path is a list of node IDs.
        """
        try:
            paths = list(nx.all_simple_paths(
                self.graph,
                source,
                target,
                cutoff=max_depth
            ))
            return paths
        except nx.NetworkXNoPath:
            return []
        except nx.NodeNotFound:
            return []

    def find_alternative_paths(
        self,
        source: str,
        target: str,
        excluded_nodes: Set[str],
        max_depth: int = 10
    ) -> List[List[str]]:
        """
        Find paths between nodes avoiding certain nodes.

        Args:
            source: Source node ID.
            target: Target node ID.
            excluded_nodes: Nodes to avoid in paths.
            max_depth: Maximum path length.

        Returns:
            List of alternative paths.
        """
        # Create subgraph without excluded nodes
        nodes_to_include = [n for n in self.graph.nodes() if n not in excluded_nodes]
        subgraph = self.graph.subgraph(nodes_to_include)

        try:
            paths = list(nx.all_simple_paths(
                subgraph,
                source,
                target,
                cutoff=max_depth
            ))
            return paths
        except (nx.NetworkXNoPath, nx.NodeNotFound):
            return []

    def get_connected_components(
        self,
        excluded_nodes: Optional[Set[str]] = None
    ) -> List[Set[str]]:
        """
        Get connected components in the network.

        Args:
            excluded_nodes: Nodes to exclude from analysis.

        Returns:
            List of sets, each containing node IDs in a component.
        """
        if excluded_nodes:
            nodes_to_include = [n for n in self.graph.nodes() if n not in excluded_nodes]
            subgraph = self.graph.subgraph(nodes_to_include).to_undirected()
        else:
            subgraph = self.graph.to_undirected()

        components = list(nx.connected_components(subgraph))
        return components

    def get_articulation_points(self) -> Set[str]:
        """
        Find articulation points (cut vertices) in the network.

        An articulation point is a node whose removal would
        disconnect the network.

        Returns:
            Set of node IDs that are articulation points.
        """
        undirected = self.graph.to_undirected()
        return set(nx.articulation_points(undirected))

    def get_bridges(self) -> List[tuple]:
        """
        Find bridge edges in the network.

        A bridge is an edge whose removal would disconnect the network.

        Returns:
            List of (source, target) tuples representing bridges.
        """
        undirected = self.graph.to_undirected()
        return list(nx.bridges(undirected))

    def analyze_redundancy_coverage(
        self,
        core_nodes: Set[str]
    ) -> Dict[str, Any]:
        """
        Analyze redundancy coverage across the network.

        For each node, determine:
        - Number of distinct paths to core
        - Whether it has N+1 redundancy
        - Single points of failure in its path

        Args:
            core_nodes: Set of core node IDs.

        Returns:
            Dictionary with redundancy analysis per node.
        """
        analysis = {}

        for node_id, node in self.nodes.items():
            if node_id in core_nodes:
                analysis[node_id] = {
                    'redundancy_level': 'core',
                    'paths_to_core': float('inf'),
                    'single_points_of_failure': [],
                    'is_protected': True
                }
                continue

            # Find all paths to any core
            all_paths = []
            for core in core_nodes:
                paths = self.find_all_paths(node_id, core, max_depth=10)
                all_paths.extend(paths)

            # Find unique intermediate nodes
            intermediate_nodes = set()
            for path in all_paths:
                intermediate_nodes.update(path[1:-1])  # Exclude source and target

            # Find single points of failure
            spof = []
            for intermediate in intermediate_nodes:
                # Check if removing this node disconnects the node from all cores
                can_reach_core = False
                for core in core_nodes:
                    alt_paths = self.find_alternative_paths(
                        node_id, core, {intermediate}, max_depth=10
                    )
                    if alt_paths:
                        can_reach_core = True
                        break

                if not can_reach_core:
                    spof.append(intermediate)

            analysis[node_id] = {
                'redundancy_level': node.redundancy_level.value,
                'paths_to_core': len(all_paths),
                'single_points_of_failure': spof,
                'is_protected': len(spof) == 0 and len(all_paths) > 1
            }

        return analysis

    def find_affected_access_nodes(
        self,
        failed_nodes: Set[str],
        core_nodes: Set[str]
    ) -> List[str]:
        """
        Find all access nodes that lose connectivity due to failures.

        Args:
            failed_nodes: Set of failed node IDs.
            core_nodes: Set of core node IDs.

        Returns:
            List of affected access node IDs.
        """
        result = self.bfs_affected_nodes(failed_nodes, core_nodes)

        access_nodes = []
        for node_id in result['unreachable']:
            node = self.nodes.get(node_id)
            if node and node.is_access:
                access_nodes.append(node_id)

        return access_nodes

    def calculate_impact_scope(
        self,
        failed_nodes: Set[str],
        core_nodes: Set[str]
    ) -> Dict[str, Any]:
        """
        Calculate the full scope of impact from node failures.

        Args:
            failed_nodes: Set of failed node IDs.
            core_nodes: Set of core node IDs.

        Returns:
            Comprehensive impact scope analysis.
        """
        bfs_result = self.bfs_affected_nodes(failed_nodes, core_nodes)

        # Count customers affected
        total_customers = 0
        affected_by_type = {'core': 0, 'aggregation': 0, 'access': 0}

        # First, count customers on the failed nodes themselves
        for node_id in failed_nodes:
            node = self.nodes.get(node_id)
            if node:
                affected_by_type[node.node_type.value] += 1
                if node.is_access:
                    total_customers += node.total_customers

        # Then count customers on unreachable nodes (downstream cascade)
        for node_id in bfs_result['unreachable']:
            node = self.nodes.get(node_id)
            if node:
                affected_by_type[node.node_type.value] += 1
                if node.is_access:
                    total_customers += node.total_customers

        # Also count customers on degraded nodes (partial impact)
        degraded_customers = 0
        for node_id in bfs_result['degraded']:
            node = self.nodes.get(node_id)
            if node and node.is_access:
                degraded_customers += node.total_customers

        # Get affected regions (include failed, unreachable, and degraded nodes)
        affected_regions = set()
        for node_id in failed_nodes | bfs_result['unreachable'] | bfs_result['degraded']:
            node = self.nodes.get(node_id)
            if node:
                affected_regions.add(node.region_id)

        return {
            'failed_nodes': list(failed_nodes),
            'unreachable_nodes': list(bfs_result['unreachable']),
            'degraded_nodes': list(bfs_result['degraded']),
            'affected_by_type': affected_by_type,
            'total_customers_offline': total_customers,
            'customers_on_degraded': degraded_customers,
            'affected_regions': list(affected_regions),
            'network_partitioned': len(self.get_connected_components(failed_nodes)) > 1
        }
