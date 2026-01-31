"""
Impact Analysis API Routes

Endpoints for retrieving incident and impact analysis data.
"""

from flask import Blueprint, jsonify, request, current_app
from pathlib import Path
from datetime import datetime, timedelta

from ..services.topology_service import TopologyService
from ..services.impact_analyzer import ImpactAnalyzer
from ..services.revenue_calculator import RevenueCalculator
from ..repositories.incident_repository import IncidentRepository
from ..utils.logger import get_logger

logger = get_logger('impact_routes')

impact_bp = Blueprint('impact', __name__)


def get_services():
    """Get service instances."""
    db_path = current_app.config.get('DATABASE_PATH')
    topology_path = Path(current_app.root_path).parent / 'data' / 'topology.json'

    topology_service = TopologyService(db_path, str(topology_path))
    impact_analyzer = ImpactAnalyzer(topology_service, db_path)
    revenue_calc = RevenueCalculator(topology_service, db_path)
    incident_repo = IncidentRepository(db_path)

    return {
        'topology': topology_service,
        'analyzer': impact_analyzer,
        'revenue': revenue_calc,
        'incident_repo': incident_repo
    }


@impact_bp.route('/incidents', methods=['GET'])
def get_incidents():
    """
    Get list of incidents.

    Query Parameters:
        status: Filter by status (active, investigating, resolved, etc.)
        limit: Maximum number of results (default: 100)
        start_date: Filter incidents after this date (ISO format)
        end_date: Filter incidents before this date (ISO format)

    Returns:
        List of incidents matching filters.
    """
    try:
        services = get_services()

        # Get query parameters
        status = request.args.get('status')
        limit = request.args.get('limit', 100, type=int)
        start_date = request.args.get('start_date')
        end_date = request.args.get('end_date')

        # Get incidents
        if status:
            incidents = services['incident_repo'].get_incidents_by_status(status)
        elif start_date and end_date:
            start = datetime.fromisoformat(start_date)
            end = datetime.fromisoformat(end_date)
            incidents = services['incident_repo'].get_incidents_in_date_range(start, end)
        else:
            incidents = services['incident_repo'].get_all_incidents(limit)

        return jsonify({
            'success': True,
            'count': len(incidents),
            'data': [i.to_dict() for i in incidents]
        })
    except Exception as e:
        logger.error(f"Error getting incidents: {e}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@impact_bp.route('/incidents/<incident_id>', methods=['GET'])
def get_incident(incident_id: str):
    """
    Get details of a specific incident.

    Args:
        incident_id: The incident ID to retrieve.

    Returns:
        Incident details.
    """
    try:
        services = get_services()
        incident = services['incident_repo'].get_incident(incident_id)

        if not incident:
            return jsonify({
                'success': False,
                'error': f'Incident {incident_id} not found'
            }), 404

        return jsonify({
            'success': True,
            'data': incident.to_dict()
        })
    except Exception as e:
        logger.error(f"Error getting incident {incident_id}: {e}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@impact_bp.route('/incidents/<incident_id>/impact', methods=['GET'])
def get_incident_impact(incident_id: str):
    """
    Get detailed impact analysis for an incident.

    Args:
        incident_id: The incident ID to analyze.

    Returns:
        Comprehensive impact analysis report.
    """
    try:
        services = get_services()

        # Check if incident exists
        incident = services['incident_repo'].get_incident(incident_id)
        if not incident:
            return jsonify({
                'success': False,
                'error': f'Incident {incident_id} not found'
            }), 404

        # Get or generate impact analysis
        report = services['analyzer'].get_impact_summary(incident_id)

        return jsonify({
            'success': True,
            'data': report
        })
    except Exception as e:
        logger.error(f"Error getting impact for {incident_id}: {e}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@impact_bp.route('/incidents/statistics', methods=['GET'])
def get_incident_statistics():
    """
    Get overall incident statistics.

    Returns:
        Aggregate statistics about incidents.
    """
    try:
        services = get_services()
        stats = services['incident_repo'].get_incident_statistics()

        return jsonify({
            'success': True,
            'data': stats
        })
    except Exception as e:
        logger.error(f"Error getting incident statistics: {e}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@impact_bp.route('/revenue/summary', methods=['GET'])
def get_revenue_summary():
    """
    Get network-wide revenue summary.

    Returns:
        Revenue statistics across all customers.
    """
    try:
        services = get_services()
        summary = services['revenue'].get_revenue_summary()

        return jsonify({
            'success': True,
            'data': summary
        })
    except Exception as e:
        logger.error(f"Error getting revenue summary: {e}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@impact_bp.route('/revenue/at-risk/<node_id>', methods=['GET'])
def get_revenue_at_risk(node_id: str):
    """
    Get revenue at risk if a specific node fails.

    Args:
        node_id: The node ID to analyze.

    Returns:
        Revenue risk analysis for the node.
    """
    try:
        services = get_services()
        risk = services['revenue'].calculate_revenue_at_risk(node_id)

        if 'error' in risk:
            return jsonify({
                'success': False,
                'error': risk['error']
            }), 404

        return jsonify({
            'success': True,
            'data': risk
        })
    except Exception as e:
        logger.error(f"Error calculating revenue at risk for {node_id}: {e}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@impact_bp.route('/vulnerability-report', methods=['GET'])
def get_vulnerability_report():
    """
    Get network vulnerability analysis.

    Returns:
        Analysis of single points of failure and critical nodes.
    """
    try:
        services = get_services()
        report = services['analyzer'].get_network_vulnerability_report()

        return jsonify({
            'success': True,
            'data': report
        })
    except Exception as e:
        logger.error(f"Error generating vulnerability report: {e}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@impact_bp.route('/impact-analyses', methods=['GET'])
def get_impact_analyses():
    """
    Get list of all impact analyses.

    Query Parameters:
        limit: Maximum number of results (default: 100)

    Returns:
        List of impact analysis reports.
    """
    try:
        services = get_services()
        limit = request.args.get('limit', 100, type=int)

        analyses = services['incident_repo'].get_all_impact_analyses(limit)

        return jsonify({
            'success': True,
            'count': len(analyses),
            'data': [a.to_dict() for a in analyses]
        })
    except Exception as e:
        logger.error(f"Error getting impact analyses: {e}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500
