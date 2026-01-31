"""
Tests for RevenueCalculator
"""

import pytest
import json
import tempfile
import os

from app.services.topology_service import TopologyService
from app.services.revenue_calculator import RevenueCalculator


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
        "network_name": "Revenue Test Network",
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
                "tier_name": "silver",
                "display_name": "Silver",
                "bandwidth_mbps": 50,
                "monthly_revenue_per_customer": 50.0,
                "sla_uptime_percent": 99.5,
                "priority": 3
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
                "node_name": "Core",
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
                "node_name": "Access 1",
                "region_id": "R001",
                "capacity_gbps": 10,
                "redundancy_level": "single-homed",
                "upstream_nodes": ["AGG-01"],
                "mttr_hours": 1.0,
                "is_critical": False,
                "connected_customers": 100,
                "service_distribution": {"bronze": 50, "silver": 30, "gold": 15, "platinum": 5},
                "coordinates": {"lat": 5.2, "lon": -0.1}
            },
            {
                "node_id": "ACCESS-002",
                "node_type": "access",
                "node_name": "Access 2",
                "region_id": "R001",
                "capacity_gbps": 10,
                "redundancy_level": "single-homed",
                "upstream_nodes": ["AGG-01"],
                "mttr_hours": 1.0,
                "is_critical": False,
                "connected_customers": 200,
                "service_distribution": {"bronze": 100, "silver": 60, "gold": 30, "platinum": 10},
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


@pytest.fixture
def calculator(temp_db, temp_topology_file):
    """Create a RevenueCalculator instance with test data."""
    topology_service = TopologyService(temp_db, temp_topology_file)
    topology_service.load_topology()
    return RevenueCalculator(topology_service, temp_db)


class TestRevenueCalculator:
    """Test cases for RevenueCalculator."""

    def test_calculate_hourly_revenue_loss(self, calculator):
        """Test hourly revenue loss calculation."""
        result = calculator.calculate_hourly_revenue_loss(['ACCESS-001'])

        assert result['total_hourly_loss'] > 0
        assert result['affected_customers'] == 100
        assert 'by_tier' in result

        # Verify tier breakdown exists
        by_tier = result['by_tier']
        assert 'bronze' in by_tier
        assert by_tier['bronze']['customers'] == 50

    def test_revenue_loss_multiple_nodes(self, calculator):
        """Test revenue loss for multiple access nodes."""
        result = calculator.calculate_hourly_revenue_loss(['ACCESS-001', 'ACCESS-002'])

        # Total customers should be 100 + 200 = 300
        assert result['affected_customers'] == 300
        assert result['total_hourly_loss'] > 0

    def test_sla_penalties(self, calculator):
        """Test SLA penalty calculation."""
        # 10 hours of downtime should breach some SLAs
        result = calculator.calculate_sla_penalties(['ACCESS-001'], downtime_hours=10.0)

        assert result['downtime_hours'] == 10.0
        # Platinum tier with 99.99% SLA should be breached
        # after just a few hours in a month

    def test_total_impact_calculation(self, calculator):
        """Test total financial impact calculation."""
        result = calculator.calculate_total_impact(
            affected_access_nodes=['ACCESS-001', 'ACCESS-002'],
            severity='critical',
            estimated_downtime_hours=4.0
        )

        assert 'hourly_loss' in result
        assert 'severity_multiplier' in result
        assert result['severity_multiplier'] == 1.5  # Critical

        # With downtime, should have projected loss
        assert 'projected_revenue_loss' in result
        assert 'total_projected_impact' in result

    def test_revenue_at_risk(self, calculator):
        """Test revenue at risk calculation for a node."""
        result = calculator.calculate_revenue_at_risk('AGG-01')

        assert result['node_id'] == 'AGG-01'
        assert result['node_type'] == 'aggregation'

        # AGG-01 failure affects both ACCESS-001 and ACCESS-002
        assert result['affected_customers'] == 300
        assert result['hourly_revenue_at_risk'] > 0

    def test_revenue_summary(self, calculator):
        """Test getting network-wide revenue summary."""
        result = calculator.get_revenue_summary()

        assert result['total_customers'] == 300
        assert result['total_monthly_revenue'] > 0
        assert result['total_hourly_revenue'] > 0
        assert 'by_tier' in result

    def test_empty_node_list(self, calculator):
        """Test calculation with empty node list."""
        result = calculator.calculate_hourly_revenue_loss([])

        assert result['total_hourly_loss'] == 0
        assert result['affected_customers'] == 0

    def test_severity_multipliers(self, calculator):
        """Test that different severities apply correct multipliers."""
        base_result = calculator.calculate_total_impact(
            affected_access_nodes=['ACCESS-001'],
            severity='minor'
        )

        critical_result = calculator.calculate_total_impact(
            affected_access_nodes=['ACCESS-001'],
            severity='critical'
        )

        # Critical should have higher loss due to multiplier
        assert critical_result['hourly_loss'] > base_result['hourly_loss']
