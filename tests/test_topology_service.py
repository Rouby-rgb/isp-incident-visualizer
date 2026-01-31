"""
Tests for TopologyService
"""

import pytest
import json
import tempfile
import os
from pathlib import Path

from app.services.topology_service import TopologyService
from app.models import NetworkNode, NetworkLink, Region, ServiceTier
from app.utils.exceptions import InvalidTopologyException


@pytest.fixture
def temp_db():
    """Create a temporary database file."""
    fd, path = tempfile.mkstemp(suffix='.db')
    os.close(fd)
    yield path
    os.unlink(path)


@pytest.fixture
def sample_topology():
    """Create a sample topology for testing."""
    return {
        "network_name": "Test Network",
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
            }
        ],
        "nodes": [
            {
                "node_id": "CORE-01",
                "node_type": "core",
                "node_name": "Test Core",
                "region_id": "R001",
                "capacity_gbps": 100,
                "redundancy_level": "primary",
                "mttr_hours": 4.0,
                "is_critical": True,
                "connected_customers": 0,
                "coordinates": {"lat": 5.0, "lon": -0.1}
            },
            {
                "node_id": "AGG-01",
                "node_type": "aggregation",
                "node_name": "Test Aggregation",
                "region_id": "R001",
                "capacity_gbps": 40,
                "redundancy_level": "single-homed",
                "upstream_nodes": ["CORE-01"],
                "mttr_hours": 2.0,
                "is_critical": False,
                "connected_customers": 0,
                "coordinates": {"lat": 5.1, "lon": -0.1}
            },
            {
                "node_id": "ACCESS-001",
                "node_type": "access",
                "node_name": "Test Access",
                "region_id": "R001",
                "capacity_gbps": 10,
                "redundancy_level": "single-homed",
                "upstream_nodes": ["AGG-01"],
                "mttr_hours": 1.0,
                "is_critical": False,
                "connected_customers": 100,
                "service_distribution": {"bronze": 100, "silver": 0, "gold": 0, "platinum": 0},
                "coordinates": {"lat": 5.2, "lon": -0.1}
            }
        ],
        "links": [
            {
                "link_id": "L001",
                "source_node": "CORE-01",
                "target_node": "AGG-01",
                "link_type": "core_to_aggregation",
                "bandwidth_gbps": 40,
                "latency_ms": 1,
                "redundancy": "primary",
                "cost_per_hour_downtime": 1000
            },
            {
                "link_id": "L002",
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
def temp_topology_file(sample_topology):
    """Create a temporary topology JSON file."""
    fd, path = tempfile.mkstemp(suffix='.json')
    with os.fdopen(fd, 'w') as f:
        json.dump(sample_topology, f)
    yield path
    os.unlink(path)


class TestTopologyService:
    """Test cases for TopologyService."""

    def test_load_topology(self, temp_db, temp_topology_file):
        """Test loading topology from JSON file."""
        service = TopologyService(temp_db, temp_topology_file)
        summary = service.load_topology()

        assert summary['network_name'] == 'Test Network'
        assert summary['regions_loaded'] == 1
        assert summary['nodes_loaded'] == 3
        assert summary['links_loaded'] == 2

    def test_get_topology(self, temp_db, temp_topology_file):
        """Test getting complete topology."""
        service = TopologyService(temp_db, temp_topology_file)
        service.load_topology()

        topology = service.get_topology()

        assert len(topology['nodes']) == 3
        assert len(topology['links']) == 2
        assert len(topology['regions']) == 1
        assert len(topology['service_tiers']) == 1

    def test_get_node(self, temp_db, temp_topology_file):
        """Test getting a specific node."""
        service = TopologyService(temp_db, temp_topology_file)
        service.load_topology()

        node = service.get_node('CORE-01')

        assert node is not None
        assert node.node_id == 'CORE-01'
        assert node.node_type.value == 'core'
        assert node.is_critical == True

    def test_get_nonexistent_node(self, temp_db, temp_topology_file):
        """Test getting a node that doesn't exist."""
        service = TopologyService(temp_db, temp_topology_file)
        service.load_topology()

        node = service.get_node('NONEXISTENT')

        assert node is None

    def test_get_nodes_by_type(self, temp_db, temp_topology_file):
        """Test filtering nodes by type."""
        service = TopologyService(temp_db, temp_topology_file)
        service.load_topology()

        core_nodes = service.get_nodes_by_type('core')
        access_nodes = service.get_nodes_by_type('access')

        assert len(core_nodes) == 1
        assert len(access_nodes) == 1

    def test_detect_redundancy(self, temp_db, temp_topology_file):
        """Test redundancy detection for a node."""
        service = TopologyService(temp_db, temp_topology_file)
        service.load_topology()

        redundancy = service.detect_redundancy_for_node('ACCESS-001')

        assert redundancy['node_id'] == 'ACCESS-001'
        assert redundancy['has_redundancy'] == False  # Single-homed
        assert redundancy['upstream_count'] == 1

    def test_get_upstream_nodes(self, temp_db, temp_topology_file):
        """Test getting upstream nodes."""
        service = TopologyService(temp_db, temp_topology_file)
        service.load_topology()

        upstream = service.get_upstream_nodes('ACCESS-001')

        assert len(upstream) == 1
        assert upstream[0].node_id == 'AGG-01'

    def test_get_downstream_nodes(self, temp_db, temp_topology_file):
        """Test getting downstream nodes."""
        service = TopologyService(temp_db, temp_topology_file)
        service.load_topology()

        downstream = service.get_downstream_nodes('CORE-01')

        assert len(downstream) == 1
        assert downstream[0].node_id == 'AGG-01'

    def test_invalid_topology_missing_fields(self, temp_db):
        """Test validation of invalid topology."""
        invalid_topology = {"network_name": "Invalid"}

        fd, path = tempfile.mkstemp(suffix='.json')
        with os.fdopen(fd, 'w') as f:
            json.dump(invalid_topology, f)

        try:
            service = TopologyService(temp_db, path)
            with pytest.raises(InvalidTopologyException):
                service.load_topology()
        finally:
            os.unlink(path)

    def test_reset_topology_status(self, temp_db, temp_topology_file):
        """Test resetting all node statuses."""
        service = TopologyService(temp_db, temp_topology_file)
        service.load_topology()

        # Manually set a node to failed
        node = service.get_node('CORE-01')
        node.set_failed()

        # Reset
        service.reset_topology_status()

        # Check status is reset
        node = service.get_node('CORE-01')
        assert node.status.value == 'operational'
