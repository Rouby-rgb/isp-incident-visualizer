"""
Dashboard Routes

Serves the web dashboard and provides aggregated data endpoints
for the visualization interface.
"""

from flask import Blueprint, render_template, jsonify, current_app
from pathlib import Path

from ..services.topology_service import TopologyService
from ..services.impact_analyzer import ImpactAnalyzer
from ..services.revenue_calculator import RevenueCalculator
from ..repositories.node_repository import NodeRepository
from ..repositories.incident_repository import IncidentRepository
from ..utils.logger import get_logger

logger = get_logger('dashboard_routes')

dashboard_bp = Blueprint('dashboard', __name__)


def get_services():
    """Get service instances."""
    db_path = current_app.config.get('DATABASE_PATH')
    topology_path = Path(current_app.root_path).parent / 'data' / 'topology.json'

    topology_service = TopologyService(db_path, str(topology_path))
    node_repo = NodeRepository(db_path)
    incident_repo = IncidentRepository(db_path)
    impact_analyzer = ImpactAnalyzer(topology_service, db_path)
    revenue_calc = RevenueCalculator(topology_service, db_path)

    return {
        'topology': topology_service,
        'node_repo': node_repo,
        'incident_repo': incident_repo,
        'analyzer': impact_analyzer,
        'revenue': revenue_calc
    }


@dashboard_bp.route('/')
def index():
    """Serve the main dashboard page."""
    return render_template('dashboard.html')


@dashboard_bp.route('/simulation')
def simulation_page():
    """Serve the simulation page."""
    return render_template('simulation.html')


@dashboard_bp.route('/api/dashboard/overview', methods=['GET'])
def get_dashboard_overview():
    """
    Get overview data for the dashboard.

    Returns:
        Aggregated statistics for the network.
    """
    try:
        services = get_services()

        # Get topology summary
        topology_summary = services['node_repo'].get_topology_summary()

        # Get incident statistics
        incident_stats = services['incident_repo'].get_incident_statistics()

        # Get revenue summary
        revenue_summary = services['revenue'].get_revenue_summary()

        # Get active incidents
        active_incidents = services['incident_repo'].get_active_incidents()

        # Get node status counts
        nodes = services['topology'].get_all_nodes()
        status_counts = {
            'operational': len([n for n in nodes if n.status.value == 'operational']),
            'degraded': len([n for n in nodes if n.status.value == 'degraded']),
            'failed': len([n for n in nodes if n.status.value == 'failed']),
            'affected': len([n for n in nodes if n.status.value == 'affected'])
        }

        return jsonify({
            'success': True,
            'data': {
                'topology': topology_summary,
                'incidents': {
                    'total': incident_stats['total_incidents'],
                    'active': incident_stats['active_incidents'],
                    'resolved': incident_stats['resolved_incidents'],
                    'by_severity': incident_stats['by_severity']
                },
                'revenue': {
                    'total_customers': revenue_summary['total_customers'],
                    'total_monthly_revenue': revenue_summary['total_monthly_revenue'],
                    'total_hourly_revenue': revenue_summary['total_hourly_revenue'],
                    'total_revenue_impact': incident_stats['total_revenue_impact']
                },
                'node_status': status_counts,
                'active_incidents': [i.to_dict() for i in active_incidents[:5]]
            }
        })
    except Exception as e:
        logger.error(f"Error getting dashboard overview: {e}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@dashboard_bp.route('/api/dashboard/network-status', methods=['GET'])
def get_network_status():
    """
    Get current network status for real-time display.

    Returns:
        Node and link statuses with customer impact.
    """
    try:
        services = get_services()

        nodes = services['topology'].get_all_nodes()
        links = services['topology'].get_all_links()

        # Build status summary
        node_data = []
        for node in nodes:
            node_data.append({
                'node_id': node.node_id,
                'node_type': node.node_type.value,
                'node_name': node.node_name,
                'region_id': node.region_id,
                'status': node.status.value,
                'customers': node.total_customers,
                'coordinates': node.coordinates.to_dict() if node.coordinates else None,
                'has_redundancy': node.has_redundancy
            })

        link_data = []
        for link in links:
            link_data.append({
                'link_id': link.link_id,
                'source': link.source_node,
                'target': link.target_node,
                'status': link.status.value,
                'bandwidth': link.bandwidth_gbps,
                'redundancy': link.redundancy.value
            })

        # Calculate totals
        failed_nodes = [n for n in nodes if n.status.value == 'failed']
        affected_customers = sum(
            n.total_customers for n in nodes
            if n.status.value in ('failed', 'affected') and n.is_access
        )

        return jsonify({
            'success': True,
            'data': {
                'nodes': node_data,
                'links': link_data,
                'summary': {
                    'total_nodes': len(nodes),
                    'failed_nodes': len(failed_nodes),
                    'affected_customers': affected_customers,
                    'network_health': (
                        'critical' if len(failed_nodes) > 2 else
                        'degraded' if len(failed_nodes) > 0 else
                        'healthy'
                    )
                }
            }
        })
    except Exception as e:
        logger.error(f"Error getting network status: {e}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@dashboard_bp.route('/api/dashboard/topology-graph', methods=['GET'])
def get_topology_graph():
    """
    Get topology data formatted for graph visualization.

    Returns:
        Nodes and edges in a format suitable for D3.js/Cytoscape.
    """
    try:
        services = get_services()

        nodes = services['topology'].get_all_nodes()
        links = services['topology'].get_all_links()
        regions = services['topology'].get_all_regions()

        # Format nodes for visualization
        graph_nodes = []
        for node in nodes:
            graph_nodes.append({
                'id': node.node_id,
                'label': node.node_name,
                'type': node.node_type.value,
                'region': node.region_id,
                'status': node.status.value,
                'customers': node.total_customers,
                'critical': node.is_critical,
                'x': node.coordinates.lon * 1000 if node.coordinates else 0,
                'y': node.coordinates.lat * -1000 if node.coordinates else 0,
                'size': {
                    'core': 40,
                    'aggregation': 30,
                    'access': 20
                }.get(node.node_type.value, 20)
            })

        # Format links for visualization
        graph_edges = []
        for link in links:
            graph_edges.append({
                'id': link.link_id,
                'source': link.source_node,
                'target': link.target_node,
                'type': link.link_type.value,
                'status': link.status.value,
                'bandwidth': link.bandwidth_gbps,
                'redundancy': link.redundancy.value,
                'style': 'dashed' if link.is_backup else 'solid'
            })

        # Format regions
        graph_regions = []
        for region in regions:
            graph_regions.append({
                'id': region.region_id,
                'name': region.region_name,
                'x': region.lon * 1000,
                'y': region.lat * -1000
            })

        return jsonify({
            'success': True,
            'data': {
                'nodes': graph_nodes,
                'edges': graph_edges,
                'regions': graph_regions
            }
        })
    except Exception as e:
        logger.error(f"Error getting topology graph: {e}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@dashboard_bp.route('/api/dashboard/impact-summary', methods=['GET'])
def get_current_impact_summary():
    """
    Get current impact summary for active incidents.

    Returns:
        Aggregated impact across all active incidents.
    """
    try:
        services = get_services()

        active_incidents = services['incident_repo'].get_active_incidents()

        if not active_incidents:
            return jsonify({
                'success': True,
                'data': {
                    'has_active_incidents': False,
                    'total_affected_customers': 0,
                    'total_revenue_impact': 0,
                    'affected_regions': [],
                    'incidents': []
                }
            })

        total_customers = 0
        total_revenue = 0
        affected_regions = set()
        incident_summaries = []

        for incident in active_incidents:
            # Get impact analysis
            analysis = services['incident_repo'].get_impact_analysis_by_incident(
                incident.incident_id
            )

            if analysis:
                total_customers += analysis.affected_customers_count
                total_revenue += analysis.revenue_loss_per_hour
                affected_regions.update(analysis.affected_regions)

                incident_summaries.append({
                    'incident_id': incident.incident_id,
                    'severity': incident.severity.value,
                    'affected_customers': analysis.affected_customers_count,
                    'revenue_loss_per_hour': analysis.revenue_loss_per_hour,
                    'ettr_hours': analysis.ettr_hours
                })

        return jsonify({
            'success': True,
            'data': {
                'has_active_incidents': True,
                'total_affected_customers': total_customers,
                'total_revenue_impact_per_hour': total_revenue,
                'affected_regions': list(affected_regions),
                'incidents': incident_summaries
            }
        })
    except Exception as e:
        logger.error(f"Error getting impact summary: {e}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500
