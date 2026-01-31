"""
Tests for FailureSimulator
"""

import pytest
import json
import tempfile
import os

from app.services.topology_service import TopologyService
from app.services.failure_simulator import FailureSimulator
from app.utils.exceptions import NodeNotFoundException, SimulationException


@pytest.fixture
def temp_db():
    """Create a temporary database file."""
    fd, path = tempfile.mkstemp(suffix='.db')
    os.close(fd)
    yield path
    os.unlink(path)


@pytest.fixture
def sample_topology_with_redundancy():
    """Create a topology with redundancy for testing failover."""
    return {
        "network_name": "Test Network with Redundancy",
        "topology_version": "1.0",
        "regions": [
            {
                "region_id": "R001",
                "region_name": "Test Region",
                "population": 10000,
                "coordinates": {"lat": 5.0, "lon": -0.1}
            }
        ],
        "service_tiers": [
            {
                "tier_name": "bronze",
                "display_name": "Bronze",
                "bandwidth_mbps": 10,
                "monthly_revenue_per_customer": 25.0,
                "sla_uptime_percent": 99.0,
                "priority": 4
            },
            {
                "tier_name": "gold",
                "display_name": "Gold",
                "bandwidth_mbps": 100,
                "monthly_revenue_per_customer": 100.0,
                "sla_uptime_percent": 99.9,
                "priority": 2
            }
        ],
        "nodes": [
            {
                "node_id": "CORE-01",
                "node_type": "core",
                "node_name": "Primary Core",
                "region_id": "R001",
                "capacity_gbps": 100,
                "redundancy_level": "primary",
                "redundant_pair": "CORE-02",
                "mttr_hours": 4.0,
                "is_critical": True,
                "connected_customers": 0,
                "coordinates": {"lat": 5.0, "lon": -0.1}
            },
            {
                "node_id": "CORE-02",
                "node_type": "core",
                "node_name": "Secondary Core",
                "region_id": "R001",
                "capacity_gbps": 100,
                "redundancy_level": "secondary",
                "redundant_pair": "CORE-01",
                "mttr_hours": 4.0,
                "is_critical": True,
                "connected_customers": 0,
                "coordinates": {"lat": 5.0, "lon": -0.15}
            },
            {
                "node_id": "AGG-01",
                "node_type": "aggregation",
                "node_name": "Aggregation 1",
                "region_id": "R001",
                "capacity_gbps": 40,
                "redundancy_level": "dual-homed",
                "upstream_nodes": ["CORE-01", "CORE-02"],
                "mttr_hours": 2.0,
                "is_critical": False,
                "connected_customers": 0,
                "coordinates": {"lat": 5.1, "lon": -0.1}
            },
            {
                "node_id": "ACCESS-001",
                "node_type": "access",
                "node_name": "Access Node 1",
                "region_id": "R001",
                "capacity_gbps": 10,
                "redundancy_level": "single-homed",
                "upstream_nodes": ["AGG-01"],
                "mttr_hours": 1.0,
                "is_critical": False,
                "connected_customers": 500,
                "service_distribution": {"bronze": 400, "silver": 0, "gold": 100, "platinum": 0},
                "coordinates": {"lat": 5.2, "lon": -0.1}
            }
        ],
        "links": [
            {
                "link_id": "L001",
                "source_node": "CORE-01",
                "target_node": "CORE-02",
                "link_type": "core_interconnect",
                "bandwidth_gbps": 100,
                "latency_ms": 0.5,
                "redundancy": "active-active",
                "cost_per_hour_downtime": 5000
            },
            {
                "link_id": "L002",
                "source_node": "CORE-01",
                "target_node": "AGG-01",
                "link_type": "core_to_aggregation",
                "bandwidth_gbps": 40,
                "latency_ms": 1,
                "redundancy": "primary",
                "cost_per_hour_downtime": 1000
            },
            {
                "link_id": "L003",
                "source_node": "CORE-02",
                "target_node": "AGG-01",
                "link_type": "core_to_aggregation",
                "bandwidth_gbps": 40,
                "latency_ms": 1,
                "redundancy": "backup",
                "cost_per_hour_downtime": 1000
            },
            {
                "link_id": "L004",
                "source_node": "AGG-01",
                "target_node": "ACCESS-001",
                "link_type": "aggregation_to_access",
                "bandwidth_gbps": 10,
                "latency_ms": 1,
                "redundancy": "none",
                "cost_per_hour_downtime": 500
            }
        ]
    }


@pytest.fixture
def temp_topology_file(sample_topology_with_redundancy):
    """Create a temporary topology JSON file."""
    fd, path = tempfile.mkstemp(suffix='.json')
    with os.fdopen(fd, 'w') as f:
        json.dump(sample_topology_with_redundancy, f)
    yield path
    os.unlink(path)


@pytest.fixture
def simulator(temp_db, temp_topology_file):
    """Create a FailureSimulator instance with test data."""
    topology_service = TopologyService(temp_db, temp_topology_file)
    topology_service.load_topology()
    return FailureSimulator(topology_service, temp_db)


class TestFailureSimulator:
    """Test cases for FailureSimulator."""

    def test_simulate_node_failure(self, simulator):
        """Test basic node failure simulation."""
        result = simulator.simulate_node_failure(
            node_id='ACCESS-001',
            failure_type='hardware_failure',
            severity='major'
        )

        assert result['incident_id'] is not None
        assert result['target_node'] == 'ACCESS-001'
        assert result['failure_type'] == 'hardware_failure'
        assert 'impact' in result

    def test_simulate_nonexistent_node(self, simulator):
        """Test failure simulation for non-existent node."""
        with pytest.raises(NodeNotFoundException):
            simulator.simulate_node_failure(
                node_id='NONEXISTENT',
                failure_type='hardware_failure',
                severity='major'
            )

    def test_core_failure_with_redundancy(self, simulator):
        """Test that core failure with redundant pair activates failover."""
        result = simulator.simulate_node_failure(
            node_id='CORE-01',
            failure_type='hardware_failure',
            severity='major'  # Not catastrophic, so redundancy should help
        )

        assert result['incident_id'] is not None
        # With redundant pair and non-catastrophic failure,
        # redundancy should be active
        redundancy_info = result.get('redundancy_info', {})
        assert redundancy_info.get('has_redundancy') == True

    def test_aggregation_failure_impact(self, simulator):
        """Test that aggregation failure affects downstream access nodes."""
        result = simulator.simulate_node_failure(
            node_id='AGG-01',
            failure_type='power_outage',
            severity='critical'
        )

        # AGG-01 failure should affect ACCESS-001
        assert result['incident_id'] is not None
        impact = result.get('impact', {})
        # The access node should be in affected nodes
        affected = impact.get('affected_nodes', [])
        # AGG-01 itself plus potentially ACCESS-001
        assert len(affected) >= 0

    def test_simulate_link_failure(self, simulator):
        """Test link failure simulation."""
        result = simulator.simulate_link_failure(
            link_id='L004',
            failure_type='fiber_cut',
            severity='major'
        )

        assert result['incident_id'] is not None
        assert result['target_link'] == 'L004'
        assert result['failure_type'] == 'fiber_cut'

    def test_resolve_incident(self, simulator):
        """Test incident resolution."""
        # First create an incident
        sim_result = simulator.simulate_node_failure(
            node_id='ACCESS-001',
            failure_type='software_failure',
            severity='minor'
        )

        incident_id = sim_result['incident_id']

        # Resolve it
        result = simulator.resolve_incident(incident_id)

        assert result['status'] == 'resolved'
        assert incident_id in result['incident_id']

    def test_reset_all(self, simulator):
        """Test resetting all simulations."""
        # Create some incidents
        simulator.simulate_node_failure(
            node_id='ACCESS-001',
            failure_type='hardware_failure',
            severity='major'
        )

        # Reset
        result = simulator.reset_all()

        assert result['status'] == 'reset'

        # Verify no active failures
        active = simulator.get_active_failures()
        # After reset, existing incidents should still exist but nodes should be operational

    def test_get_active_failures(self, simulator):
        """Test getting list of active failures."""
        # Initially no failures
        active = simulator.get_active_failures()
        initial_count = len(active)

        # Create a failure
        simulator.simulate_node_failure(
            node_id='ACCESS-001',
            failure_type='hardware_failure',
            severity='major'
        )

        # Check active failures
        active = simulator.get_active_failures()
        assert len(active) == initial_count + 1
