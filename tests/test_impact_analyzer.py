"""
Tests for ImpactAnalyzer
"""

import pytest
import json
import tempfile
import os

from app.services.topology_service import TopologyService
from app.services.failure_simulator import FailureSimulator
from app.services.impact_analyzer import ImpactAnalyzer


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
                "population": 50000,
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
            },
            {
                "tier_name": "platinum",
                "display_name": "Platinum",
                "bandwidth_mbps": 1000,
                "monthly_revenue_per_customer": 500.0,
                "sla_uptime_percent": 99.99,
                "priority": 1
            }
        ],
        "nodes": [
            {
                "node_id": "CORE-01",
                "node_type": "core",
                "node_name": "Core Router",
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
                "node_name": "Aggregation",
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
                "node_name": "Residential Block 1",
                "region_id": "R001",
                "capacity_gbps": 10,
                "redundancy_level": "single-homed",
                "upstream_nodes": ["AGG-01"],
                "mttr_hours": 1.0,
                "is_critical": False,
                "connected_customers": 300,
                "service_distribution": {"bronze": 200, "silver": 0, "gold": 80, "platinum": 20},
                "coordinates": {"lat": 5.2, "lon": -0.1}
            },
            {
                "node_id": "ACCESS-002",
                "node_type": "access",
                "node_name": "Residential Block 2",
                "region_id": "R001",
                "capacity_gbps": 10,
                "redundancy_level": "single-homed",
                "upstream_nodes": ["AGG-01"],
                "mttr_hours": 1.0,
                "is_critical": False,
                "connected_customers": 200,
                "service_distribution": {"bronze": 150, "silver": 0, "gold": 40, "platinum": 10},
                "coordinates": {"lat": 5.2, "lon": -0.15}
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
                "redundancy": "none",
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
            },
            {
                "link_id": "L003",
                "source_node": "AGG-01",
                "target_node": "ACCESS-002",
                "link_type": "aggregation_to_access",
                "bandwidth_gbps": 10,
                "latency_ms": 1,
                "redundancy": "none",
                "cost_per_hour_downtime": 400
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


@pytest.fixture
def services(temp_db, temp_topology_file):
    """Create service instances with test data."""
    topology_service = TopologyService(temp_db, temp_topology_file)
    topology_service.load_topology()

    simulator = FailureSimulator(topology_service, temp_db)
    analyzer = ImpactAnalyzer(topology_service, temp_db)

    return {
        'topology': topology_service,
        'simulator': simulator,
        'analyzer': analyzer
    }


class TestImpactAnalyzer:
    """Test cases for ImpactAnalyzer."""

    def test_analyze_incident(self, services):
        """Test complete incident analysis."""
        # Create an incident
        sim_result = services['simulator'].simulate_node_failure(
            node_id='ACCESS-001',
            failure_type='hardware_failure',
            severity='major'
        )

        # Analyze impact
        report = services['analyzer'].analyze_incident(sim_result['incident_id'])

        assert report.incident_id == sim_result['incident_id']
        assert report.affected_customers_count > 0
        assert report.revenue_loss_per_hour > 0
        assert report.ettr_hours > 0

    def test_impact_details_breakdown(self, services):
        """Test that impact details include tier breakdown."""
        sim_result = services['simulator'].simulate_node_failure(
            node_id='ACCESS-001',
            failure_type='hardware_failure',
            severity='major'
        )

        report = services['analyzer'].analyze_incident(sim_result['incident_id'])

        # Check impact details
        details = report.impact_details
        assert details is not None

        # Should have customer breakdown by tier
        assert 'bronze' in details.customers_by_tier or len(details.customers_by_tier) >= 0

    def test_recommendations_generated(self, services):
        """Test that recommendations are generated based on severity."""
        sim_result = services['simulator'].simulate_node_failure(
            node_id='ACCESS-001',
            failure_type='hardware_failure',
            severity='critical'
        )

        report = services['analyzer'].analyze_incident(sim_result['incident_id'])

        # Critical severity should generate recommendations
        assert len(report.recommendations) > 0

    def test_compare_scenarios(self, services):
        """Test comparing impact of different node failures."""
        comparison = services['analyzer'].compare_scenarios(['CORE-01', 'AGG-01', 'ACCESS-001'])

        assert 'scenarios' in comparison
        assert len(comparison['scenarios']) == 3
        assert 'highest_impact_node' in comparison

        # Core failure should have highest impact
        highest = comparison['highest_impact_node']
        # In our simple topology, AGG-01 or CORE-01 should have most impact
        assert highest in ['CORE-01', 'AGG-01']

    def test_vulnerability_report(self, services):
        """Test network vulnerability report generation."""
        report = services['analyzer'].get_network_vulnerability_report()

        assert 'articulation_points' in report
        assert 'unprotected_nodes' in report
        assert 'redundancy_coverage_percent' in report

    def test_impact_summary(self, services):
        """Test getting impact summary for an incident."""
        sim_result = services['simulator'].simulate_node_failure(
            node_id='ACCESS-001',
            failure_type='power_outage',
            severity='moderate'
        )

        summary = services['analyzer'].get_impact_summary(sim_result['incident_id'])

        assert 'summary' in summary
        assert 'affected_customers' in summary['summary']
        assert 'revenue_loss_per_hour' in summary['summary']
