"""
Topology API Routes

Endpoints for retrieving and managing network topology data.
"""

from flask import Blueprint, jsonify, request, current_app
from pathlib import Path

from ..services.topology_service import TopologyService
from ..repositories.node_repository import NodeRepository
from ..utils.exceptions import NodeNotFoundException, InvalidTopologyException
from ..utils.logger import get_logger

logger = get_logger('topology_routes')

topology_bp = Blueprint('topology', __name__)


def get_topology_service() -> TopologyService:
    """Get or create topology service instance."""
    db_path = current_app.config.get('DATABASE_PATH')
    topology_path = Path(current_app.root_path).parent / 'data' / 'topology.json'
    return TopologyService(db_path, str(topology_path))


@topology_bp.route('/topology', methods=['GET'])
def get_topology():
    """
    Get the complete network topology.

    Returns:
        JSON object containing:
        - nodes: List of all network nodes
        - links: List of all network links
        - regions: List of geographic regions
        - service_tiers: List of service tier definitions
        - summary: Topology statistics
    """
    try:
        service = get_topology_service()
        topology = service.get_topology()

        return jsonify({
            'success': True,
            'data': topology
        })
    except Exception as e:
        logger.error(f"Error getting topology: {e}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@topology_bp.route('/topology/reload', methods=['POST'])
def reload_topology():
    """
    Reload topology from the JSON file.

    This clears existing data and reloads from topology.json.

    Returns:
        Summary of loaded topology.
    """
    try:
        service = get_topology_service()
        summary = service.load_topology()

        return jsonify({
            'success': True,
            'message': 'Topology reloaded successfully',
            'data': summary
        })
    except InvalidTopologyException as e:
        return jsonify({
            'success': False,
            'error': str(e),
            'validation_errors': e.validation_errors
        }), 400
    except FileNotFoundError as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 404
    except Exception as e:
        logger.error(f"Error reloading topology: {e}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@topology_bp.route('/topology/summary', methods=['GET'])
def get_topology_summary():
    """
    Get topology summary statistics.

    Returns:
        Summary counts for nodes, links, regions, etc.
    """
    try:
        db_path = current_app.config.get('DATABASE_PATH')
        repo = NodeRepository(db_path)
        summary = repo.get_topology_summary()

        return jsonify({
            'success': True,
            'data': summary
        })
    except Exception as e:
        logger.error(f"Error getting topology summary: {e}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@topology_bp.route('/nodes', methods=['GET'])
def get_nodes():
    """
    Get all network nodes.

    Query Parameters:
        type: Filter by node type (core, aggregation, access)
        region: Filter by region ID
        status: Filter by status (operational, degraded, failed, affected)

    Returns:
        List of network nodes matching filters.
    """
    try:
        service = get_topology_service()

        # Get filter parameters
        node_type = request.args.get('type')
        region_id = request.args.get('region')
        status = request.args.get('status')

        # Get all nodes
        nodes = service.get_all_nodes()

        # Apply filters
        if node_type:
            nodes = [n for n in nodes if n.node_type.value == node_type.lower()]
        if region_id:
            nodes = [n for n in nodes if n.region_id == region_id]
        if status:
            nodes = [n for n in nodes if n.status.value == status.lower()]

        return jsonify({
            'success': True,
            'count': len(nodes),
            'data': [n.to_dict() for n in nodes]
        })
    except Exception as e:
        logger.error(f"Error getting nodes: {e}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@topology_bp.route('/nodes/<node_id>', methods=['GET'])
def get_node(node_id: str):
    """
    Get a specific network node by ID.

    Args:
        node_id: The node ID to retrieve.

    Returns:
        Node details including redundancy information.
    """
    try:
        service = get_topology_service()
        node = service.get_node(node_id)

        if not node:
            raise NodeNotFoundException(node_id)

        # Get additional information
        redundancy = service.detect_redundancy_for_node(node_id)
        upstream = [n.to_dict() for n in service.get_upstream_nodes(node_id)]
        downstream = [n.to_dict() for n in service.get_downstream_nodes(node_id)]

        data = node.to_dict()
        data['redundancy_info'] = redundancy
        data['upstream_nodes_details'] = upstream
        data['downstream_nodes_details'] = downstream

        return jsonify({
            'success': True,
            'data': data
        })
    except NodeNotFoundException as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 404
    except Exception as e:
        logger.error(f"Error getting node {node_id}: {e}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@topology_bp.route('/nodes/<node_id>/redundancy', methods=['GET'])
def get_node_redundancy(node_id: str):
    """
    Get redundancy information for a specific node.

    Args:
        node_id: The node ID to check.

    Returns:
        Redundancy configuration and backup path information.
    """
    try:
        service = get_topology_service()

        if not service.get_node(node_id):
            raise NodeNotFoundException(node_id)

        redundancy = service.detect_redundancy_for_node(node_id)
        paths_to_core = service.find_path_to_core(node_id)

        return jsonify({
            'success': True,
            'data': {
                'node_id': node_id,
                'redundancy': redundancy,
                'paths_to_core': paths_to_core[:5],  # Limit to first 5 paths
                'path_count': len(paths_to_core)
            }
        })
    except NodeNotFoundException as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 404
    except Exception as e:
        logger.error(f"Error getting redundancy for {node_id}: {e}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@topology_bp.route('/links', methods=['GET'])
def get_links():
    """
    Get all network links.

    Query Parameters:
        node: Filter links connected to a specific node
        type: Filter by link type
        status: Filter by status

    Returns:
        List of network links matching filters.
    """
    try:
        service = get_topology_service()
        links = service.get_all_links()

        # Apply filters
        node_filter = request.args.get('node')
        type_filter = request.args.get('type')
        status_filter = request.args.get('status')

        if node_filter:
            links = [l for l in links if l.source_node == node_filter or l.target_node == node_filter]
        if type_filter:
            links = [l for l in links if l.link_type.value == type_filter.lower()]
        if status_filter:
            links = [l for l in links if l.status.value == status_filter.lower()]

        return jsonify({
            'success': True,
            'count': len(links),
            'data': [l.to_dict() for l in links]
        })
    except Exception as e:
        logger.error(f"Error getting links: {e}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@topology_bp.route('/links/<link_id>', methods=['GET'])
def get_link(link_id: str):
    """
    Get a specific network link by ID.

    Args:
        link_id: The link ID to retrieve.

    Returns:
        Link details.
    """
    try:
        service = get_topology_service()
        link = service.get_link(link_id)

        if not link:
            return jsonify({
                'success': False,
                'error': f'Link {link_id} not found'
            }), 404

        return jsonify({
            'success': True,
            'data': link.to_dict()
        })
    except Exception as e:
        logger.error(f"Error getting link {link_id}: {e}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@topology_bp.route('/regions', methods=['GET'])
def get_regions():
    """
    Get all geographic regions.

    Returns:
        List of regions with node and customer counts.
    """
    try:
        service = get_topology_service()
        regions = service.get_all_regions()

        # Enrich with node counts
        region_data = []
        for region in regions:
            nodes = [n for n in service.get_all_nodes() if n.region_id == region.region_id]
            customers = sum(n.total_customers for n in nodes if n.is_access)

            data = region.to_dict()
            data['node_count'] = len(nodes)
            data['customer_count'] = customers
            region_data.append(data)

        return jsonify({
            'success': True,
            'count': len(region_data),
            'data': region_data
        })
    except Exception as e:
        logger.error(f"Error getting regions: {e}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@topology_bp.route('/service-tiers', methods=['GET'])
def get_service_tiers():
    """
    Get all service tier definitions.

    Returns:
        List of service tiers with pricing and SLA information.
    """
    try:
        service = get_topology_service()
        tiers = service.get_all_service_tiers()

        return jsonify({
            'success': True,
            'count': len(tiers),
            'data': [t.to_dict() for t in tiers]
        })
    except Exception as e:
        logger.error(f"Error getting service tiers: {e}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500
