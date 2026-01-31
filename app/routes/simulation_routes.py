"""
Simulation API Routes

Endpoints for simulating network failures and managing simulations.
"""

from flask import Blueprint, jsonify, request, current_app
from pathlib import Path

from ..services.topology_service import TopologyService
from ..services.failure_simulator import FailureSimulator
from ..services.impact_analyzer import ImpactAnalyzer
from ..services.revenue_calculator import RevenueCalculator
from ..services.restoration_estimator import RestorationEstimator
from ..utils.validators import validate_simulation_request
from ..utils.exceptions import (
    NodeNotFoundException,
    SimulationException,
    ValidationException
)
from ..utils.logger import get_logger

logger = get_logger('simulation_routes')

simulation_bp = Blueprint('simulation', __name__)


def get_services():
    """Get service instances."""
    db_path = current_app.config.get('DATABASE_PATH')
    topology_path = Path(current_app.root_path).parent / 'data' / 'topology.json'

    topology_service = TopologyService(db_path, str(topology_path))
    failure_simulator = FailureSimulator(topology_service, db_path)
    impact_analyzer = ImpactAnalyzer(topology_service, db_path)
    revenue_calc = RevenueCalculator(topology_service, db_path)
    restoration_est = RestorationEstimator(topology_service)

    return {
        'topology': topology_service,
        'simulator': failure_simulator,
        'analyzer': impact_analyzer,
        'revenue': revenue_calc,
        'restoration': restoration_est
    }


@simulation_bp.route('/simulate-failure', methods=['POST'])
def simulate_failure():
    """
    Simulate a network failure.

    Request Body:
        {
            "target_id": "CORE-01",
            "target_type": "node",
            "failure_type": "hardware_failure",
            "severity": "critical"
        }

    Returns:
        {
            "incident_id": "INC-20260130-ABC123",
            "affected_customers": 15000,
            "affected_regions": ["R001", "R002"],
            "revenue_loss_per_hour": 5000.00,
            "estimated_restoration_hours": 4.0,
            "total_projected_loss": 20000.00,
            "redundancy_available": false,
            "impact_details": { ... }
        }
    """
    try:
        # Validate request
        data = request.get_json()
        if not data:
            raise ValidationException("Request body is required")

        validated = validate_simulation_request(data)

        services = get_services()

        # Simulate the failure
        if validated['target_type'] == 'node':
            simulation_result = services['simulator'].simulate_node_failure(
                node_id=validated['target_id'],
                failure_type=validated['failure_type'],
                severity=validated['severity']
            )
        else:
            simulation_result = services['simulator'].simulate_link_failure(
                link_id=validated['target_id'],
                failure_type=validated['failure_type'],
                severity=validated['severity']
            )

        # Analyze impact
        impact_report = services['analyzer'].analyze_incident(
            simulation_result['incident_id']
        )

        # Build response
        response = {
            'incident_id': simulation_result['incident_id'],
            'affected_customers': impact_report.affected_customers_count,
            'affected_regions': impact_report.affected_regions,
            'revenue_loss_per_hour': impact_report.revenue_loss_per_hour,
            'estimated_restoration_hours': impact_report.ettr_hours,
            'total_projected_loss': impact_report.total_projected_loss,
            'redundancy_available': simulation_result.get('redundancy_active', False),
            'impact_details': impact_report.impact_details.to_dict() if impact_report.impact_details else None,
            'recommendations': impact_report.recommendations,
            'simulation_details': {
                'target_id': validated['target_id'],
                'target_type': validated['target_type'],
                'failure_type': validated['failure_type'],
                'severity': validated['severity'],
                'failed_nodes': simulation_result.get('failed_nodes', []),
                'redundancy_info': simulation_result.get('redundancy_info', {})
            }
        }

        logger.info(f"Simulation complete: {response['incident_id']} - {response['affected_customers']} customers affected")

        return jsonify({
            'success': True,
            'data': response
        })

    except ValidationException as e:
        return jsonify({
            'success': False,
            'error': str(e),
            'code': 'VALIDATION_ERROR'
        }), 400
    except NodeNotFoundException as e:
        return jsonify({
            'success': False,
            'error': str(e),
            'code': 'NODE_NOT_FOUND'
        }), 404
    except SimulationException as e:
        return jsonify({
            'success': False,
            'error': str(e),
            'code': 'SIMULATION_ERROR'
        }), 500
    except Exception as e:
        logger.error(f"Simulation error: {e}", exc_info=True)
        return jsonify({
            'success': False,
            'error': str(e),
            'code': 'INTERNAL_ERROR'
        }), 500


@simulation_bp.route('/simulate-failure/preview', methods=['POST'])
def preview_failure():
    """
    Preview the impact of a failure without creating an incident.

    Same request body as simulate-failure, but doesn't persist anything.

    Returns:
        Preview of potential impact.
    """
    try:
        data = request.get_json()
        if not data:
            raise ValidationException("Request body is required")

        validated = validate_simulation_request(data)
        services = get_services()

        # Use revenue calculator for preview
        if validated['target_type'] == 'node':
            revenue_at_risk = services['revenue'].calculate_revenue_at_risk(
                validated['target_id']
            )

            # Get restoration estimate
            ettr = services['restoration'].estimate_restoration_time(
                failed_node_id=validated['target_id'],
                failure_type=validated['failure_type'],
                severity=validated['severity']
            )

            response = {
                'target_id': validated['target_id'],
                'target_type': 'node',
                'preview': True,
                'potential_impact': {
                    'affected_customers': revenue_at_risk.get('affected_customers', 0),
                    'affected_access_nodes': revenue_at_risk.get('affected_access_nodes', 0),
                    'hourly_revenue_at_risk': revenue_at_risk.get('hourly_revenue_at_risk', 0),
                    'estimated_restoration_hours': ettr.get('estimated_hours', 0),
                    'projected_loss': (
                        revenue_at_risk.get('hourly_revenue_at_risk', 0) *
                        ettr.get('estimated_hours', 0)
                    )
                },
                'restoration_timeline': ettr.get('timeline', []),
                'breakdown_by_tier': revenue_at_risk.get('breakdown_by_tier', {})
            }
        else:
            # Link preview
            ettr = services['restoration'].estimate_for_link(
                link_id=validated['target_id'],
                failure_type=validated['failure_type'],
                severity=validated['severity']
            )

            response = {
                'target_id': validated['target_id'],
                'target_type': 'link',
                'preview': True,
                'estimated_restoration_hours': ettr.get('estimated_hours', 0),
                'link_type': ettr.get('link_type', 'unknown')
            }

        return jsonify({
            'success': True,
            'data': response
        })

    except ValidationException as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 400
    except NodeNotFoundException as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 404
    except Exception as e:
        logger.error(f"Preview error: {e}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@simulation_bp.route('/simulate-failure/resolve/<incident_id>', methods=['POST'])
def resolve_failure(incident_id: str):
    """
    Resolve a simulated failure and restore affected nodes.

    Args:
        incident_id: The incident ID to resolve.

    Returns:
        Resolution details.
    """
    try:
        services = get_services()
        result = services['simulator'].resolve_incident(incident_id)

        return jsonify({
            'success': True,
            'message': f'Incident {incident_id} resolved',
            'data': result
        })
    except SimulationException as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 404
    except Exception as e:
        logger.error(f"Error resolving incident {incident_id}: {e}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@simulation_bp.route('/simulate-failure/reset', methods=['POST'])
def reset_simulations():
    """
    Reset all simulations and restore network to operational state.

    Returns:
        Reset confirmation.
    """
    try:
        services = get_services()
        result = services['simulator'].reset_all()

        return jsonify({
            'success': True,
            'message': 'All simulations reset',
            'data': result
        })
    except Exception as e:
        logger.error(f"Error resetting simulations: {e}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@simulation_bp.route('/simulate-failure/active', methods=['GET'])
def get_active_failures():
    """
    Get list of currently active failures/incidents.

    Returns:
        List of active incidents.
    """
    try:
        services = get_services()
        failures = services['simulator'].get_active_failures()

        return jsonify({
            'success': True,
            'count': len(failures),
            'data': failures
        })
    except Exception as e:
        logger.error(f"Error getting active failures: {e}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@simulation_bp.route('/simulate-failure/compare', methods=['POST'])
def compare_failures():
    """
    Compare impact of failing different nodes.

    Request Body:
        {
            "node_ids": ["CORE-01", "AGG-01", "AGG-02"]
        }

    Returns:
        Comparison of impact across specified nodes.
    """
    try:
        data = request.get_json()
        if not data or 'node_ids' not in data:
            raise ValidationException("node_ids array is required")

        node_ids = data['node_ids']
        if not isinstance(node_ids, list) or len(node_ids) == 0:
            raise ValidationException("node_ids must be a non-empty array")

        services = get_services()
        comparison = services['analyzer'].compare_scenarios(node_ids)

        return jsonify({
            'success': True,
            'data': comparison
        })
    except ValidationException as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 400
    except Exception as e:
        logger.error(f"Error comparing failures: {e}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500
