"""
Restoration Estimator Service

Estimates Time to Restore (ETTR) based on failure type,
severity, node characteristics, and operational factors.
"""

from typing import Dict, Any, Optional
from datetime import datetime, time

from ..models import NetworkNode
from .topology_service import TopologyService
from ..utils.logger import get_logger

logger = get_logger('restoration_estimator')


class RestorationEstimator:
    """
    Estimates time to restore service after network failures.

    Factors considered:
    - Node type (core/aggregation/access)
    - Failure type (hardware, fiber cut, power, etc.)
    - Severity level
    - Time of day (business hours vs nights/weekends)
    - Redundancy availability
    - Historical patterns
    """

    # Base MTTR by node type (hours)
    BASE_MTTR = {
        'core': 4.0,
        'aggregation': 2.0,
        'access': 1.0
    }

    # Failure type multipliers
    FAILURE_TYPE_MULTIPLIERS = {
        'hardware_failure': 1.0,
        'software_failure': 0.5,    # Usually faster to resolve
        'power_outage': 0.75,       # Depends on utility
        'fiber_cut': 2.0,           # Requires field work
        'configuration_error': 0.25, # Fast if detected
        'capacity_exceeded': 0.5,
        'security_incident': 1.5,    # Requires investigation
        'natural_disaster': 3.0      # Extended restoration
    }

    # Severity multipliers
    SEVERITY_MULTIPLIERS = {
        'minor': 0.5,
        'moderate': 1.0,
        'major': 1.5,
        'critical': 2.0,
        'catastrophic': 3.0
    }

    # Time of day multipliers
    TIME_MULTIPLIERS = {
        'business_hours': 1.0,  # 9 AM - 6 PM weekdays
        'evening': 1.25,         # 6 PM - 10 PM
        'night': 1.5,            # 10 PM - 6 AM
        'weekend': 1.35
    }

    def __init__(self, topology_service: TopologyService):
        """
        Initialize the restoration estimator.

        Args:
            topology_service: Service for topology operations.
        """
        self.topology = topology_service

    def estimate_restoration_time(
        self,
        failed_node_id: str,
        failure_type: str = 'hardware_failure',
        severity: str = 'major',
        current_time: Optional[datetime] = None
    ) -> Dict[str, Any]:
        """
        Estimate time to restore service for a failed node.

        Args:
            failed_node_id: ID of the failed node.
            failure_type: Type of failure.
            severity: Severity level.
            current_time: Current time for TOD calculation (default: now).

        Returns:
            Restoration estimate with breakdown of factors.
        """
        node = self.topology.get_node(failed_node_id)
        if not node:
            # Default to aggregation if node not found
            base_mttr = self.BASE_MTTR['aggregation']
            node_type = 'unknown'
        else:
            base_mttr = self.BASE_MTTR.get(node.node_type.value, 2.0)
            # Use node's specific MTTR if available
            if node.mttr_hours > 0:
                base_mttr = node.mttr_hours
            node_type = node.node_type.value

        # Get multipliers
        failure_mult = self.FAILURE_TYPE_MULTIPLIERS.get(
            failure_type.lower(), 1.0
        )
        severity_mult = self.SEVERITY_MULTIPLIERS.get(
            severity.lower(), 1.0
        )

        # Time of day multiplier
        if current_time is None:
            current_time = datetime.now()
        tod_period = self._get_time_period(current_time)
        tod_mult = self.TIME_MULTIPLIERS.get(tod_period, 1.0)

        # Calculate base estimate
        estimated_hours = base_mttr * failure_mult * severity_mult * tod_mult

        # Redundancy adjustment
        redundancy_adjustment = 0.0
        if node:
            redundancy = self.topology.detect_redundancy_for_node(failed_node_id)
            if redundancy.get('has_redundancy'):
                # Redundancy can reduce actual restoration urgency
                # but doesn't change repair time
                redundancy_adjustment = -0.5  # 30 min faster response with redundancy

        final_estimate = max(0.5, estimated_hours + redundancy_adjustment)

        # Generate timeline
        timeline = self._generate_restoration_timeline(
            final_estimate,
            failure_type,
            current_time
        )

        return {
            'estimated_hours': round(final_estimate, 2),
            'base_mttr': base_mttr,
            'node_type': node_type,
            'factors': {
                'failure_type_multiplier': failure_mult,
                'severity_multiplier': severity_mult,
                'time_of_day_multiplier': tod_mult,
                'time_period': tod_period,
                'redundancy_adjustment': redundancy_adjustment
            },
            'timeline': timeline,
            'confidence_range': {
                'optimistic': round(final_estimate * 0.7, 2),
                'pessimistic': round(final_estimate * 1.5, 2)
            }
        }

    def _get_time_period(self, dt: datetime) -> str:
        """Determine time period for TOD multiplier."""
        # Check weekend
        if dt.weekday() >= 5:  # Saturday = 5, Sunday = 6
            return 'weekend'

        hour = dt.hour

        # Business hours: 9 AM - 6 PM
        if 9 <= hour < 18:
            return 'business_hours'
        # Evening: 6 PM - 10 PM
        elif 18 <= hour < 22:
            return 'evening'
        # Night: 10 PM - 9 AM
        else:
            return 'night'

    def _generate_restoration_timeline(
        self,
        total_hours: float,
        failure_type: str,
        start_time: datetime
    ) -> list:
        """Generate a restoration timeline with milestones."""
        timeline = []

        # Detection/Alert (immediate)
        timeline.append({
            'phase': 'Detection & Alert',
            'duration_hours': 0,
            'cumulative_hours': 0,
            'description': 'Automated monitoring detects failure and alerts NOC'
        })

        # Initial assessment
        assessment_hours = min(0.25, total_hours * 0.1)
        timeline.append({
            'phase': 'Initial Assessment',
            'duration_hours': round(assessment_hours, 2),
            'cumulative_hours': round(assessment_hours, 2),
            'description': 'NOC assesses scope and impact of failure'
        })

        # Diagnosis
        diagnosis_hours = total_hours * 0.2
        timeline.append({
            'phase': 'Diagnosis',
            'duration_hours': round(diagnosis_hours, 2),
            'cumulative_hours': round(assessment_hours + diagnosis_hours, 2),
            'description': 'Identify root cause and determine repair approach'
        })

        # Repair/Resolution
        if failure_type in ('fiber_cut', 'hardware_failure'):
            repair_description = 'Physical repair or hardware replacement'
        elif failure_type == 'software_failure':
            repair_description = 'Software patch or configuration rollback'
        elif failure_type == 'power_outage':
            repair_description = 'Power restoration or failover to backup'
        else:
            repair_description = 'Execute repair procedure'

        repair_hours = total_hours * 0.5
        timeline.append({
            'phase': 'Repair/Resolution',
            'duration_hours': round(repair_hours, 2),
            'cumulative_hours': round(assessment_hours + diagnosis_hours + repair_hours, 2),
            'description': repair_description
        })

        # Verification
        verification_hours = total_hours * 0.15
        timeline.append({
            'phase': 'Verification',
            'duration_hours': round(verification_hours, 2),
            'cumulative_hours': round(total_hours - total_hours * 0.05, 2),
            'description': 'Verify service restoration and run diagnostics'
        })

        # Closure
        closure_hours = total_hours * 0.05
        timeline.append({
            'phase': 'Closure',
            'duration_hours': round(closure_hours, 2),
            'cumulative_hours': round(total_hours, 2),
            'description': 'Document incident and close ticket'
        })

        return timeline

    def estimate_for_link(
        self,
        link_id: str,
        failure_type: str = 'fiber_cut',
        severity: str = 'major'
    ) -> Dict[str, Any]:
        """
        Estimate restoration time for a link failure.

        Args:
            link_id: ID of the failed link.
            failure_type: Type of failure.
            severity: Severity level.

        Returns:
            Restoration estimate.
        """
        link = self.topology.get_link(link_id)
        if not link:
            return {
                'estimated_hours': 2.0,
                'error': f'Link {link_id} not found'
            }

        # Link restoration typically based on failure type
        base_hours = 1.5  # Base for link restoration

        failure_mult = self.FAILURE_TYPE_MULTIPLIERS.get(
            failure_type.lower(), 1.0
        )
        severity_mult = self.SEVERITY_MULTIPLIERS.get(
            severity.lower(), 1.0
        )

        # Fiber cuts take longer
        if failure_type == 'fiber_cut':
            # Add distance factor (simulated)
            base_hours = 3.0

        estimated = base_hours * failure_mult * severity_mult

        return {
            'estimated_hours': round(estimated, 2),
            'link_id': link_id,
            'link_type': link.link_type.value,
            'failure_type': failure_type,
            'factors': {
                'failure_type_multiplier': failure_mult,
                'severity_multiplier': severity_mult
            }
        }

    def get_mttr_summary(self) -> Dict[str, Any]:
        """
        Get MTTR summary statistics for the network.

        Returns:
            Summary of MTTR by node type and failure type.
        """
        return {
            'by_node_type': self.BASE_MTTR,
            'failure_type_adjustments': self.FAILURE_TYPE_MULTIPLIERS,
            'severity_adjustments': self.SEVERITY_MULTIPLIERS,
            'time_of_day_adjustments': self.TIME_MULTIPLIERS,
            'notes': [
                'MTTR = Base MTTR × Failure Type × Severity × Time of Day',
                'Redundancy can reduce impact but not repair time',
                'Estimates include detection, diagnosis, repair, and verification'
            ]
        }
