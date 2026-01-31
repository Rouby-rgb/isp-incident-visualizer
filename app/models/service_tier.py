"""
Service Tier Model

Represents customer service levels with their associated
bandwidth, pricing, and SLA commitments.
"""

from dataclasses import dataclass
from typing import Dict, Any, Optional
from datetime import datetime


@dataclass
class ServiceTier:
    """
    Represents a service tier/plan offered to customers.

    Service tiers define the levels of service customers can subscribe to,
    each with different bandwidth allowances, pricing, SLA commitments,
    and priority levels for traffic handling.

    Common tiers in ISP environments:
    - Bronze: Basic residential service
    - Silver: Standard residential/small business
    - Gold: Premium residential/business
    - Platinum: Enterprise/critical infrastructure

    Attributes:
        tier_name: Internal name identifier (e.g., 'bronze', 'silver')
        display_name: Human-readable display name
        bandwidth_mbps: Advertised bandwidth in Mbps
        monthly_revenue: Monthly subscription revenue per customer
        sla_uptime_percent: Committed uptime percentage (e.g., 99.9)
        priority: Traffic priority level (1 = highest, 4 = lowest)
        description: Optional description of the tier
        features: Optional list of included features
        created_at: Creation timestamp
    """

    tier_name: str
    display_name: str
    bandwidth_mbps: float
    monthly_revenue: float
    sla_uptime_percent: float
    priority: int = 4
    description: Optional[str] = None
    features: Optional[list] = None
    created_at: Optional[datetime] = None

    def __post_init__(self):
        """Post-initialization processing."""
        if self.created_at is None:
            self.created_at = datetime.utcnow()

        # Ensure priority is within valid range
        self.priority = max(1, min(4, self.priority))

        # Ensure SLA is percentage
        if self.sla_uptime_percent > 1 and self.sla_uptime_percent <= 100:
            pass  # Already a percentage
        elif self.sla_uptime_percent <= 1:
            # Convert from decimal to percentage
            self.sla_uptime_percent *= 100

    @property
    def hourly_revenue(self) -> float:
        """Calculate hourly revenue per customer."""
        hours_per_month = 730  # Average hours in a month
        return self.monthly_revenue / hours_per_month

    @property
    def allowed_downtime_minutes_per_month(self) -> float:
        """Calculate allowed downtime based on SLA."""
        minutes_per_month = 30 * 24 * 60  # ~43,200 minutes
        allowed_downtime_percent = 100 - self.sla_uptime_percent
        return minutes_per_month * (allowed_downtime_percent / 100)

    @property
    def sla_breach_threshold_hours(self) -> float:
        """Hours of downtime before SLA breach."""
        return self.allowed_downtime_minutes_per_month / 60

    @property
    def priority_label(self) -> str:
        """Get human-readable priority label."""
        labels = {
            1: "Critical",
            2: "High",
            3: "Standard",
            4: "Best Effort"
        }
        return labels.get(self.priority, "Unknown")

    def calculate_sla_penalty(self, downtime_hours: float, penalty_multiplier: float = 1.5) -> float:
        """
        Calculate SLA penalty based on downtime.

        Args:
            downtime_hours: Actual downtime in hours
            penalty_multiplier: Multiplier for penalty calculation

        Returns:
            Penalty amount in currency units
        """
        if downtime_hours <= self.sla_breach_threshold_hours:
            return 0.0

        excess_downtime = downtime_hours - self.sla_breach_threshold_hours
        base_penalty = excess_downtime * self.hourly_revenue
        return base_penalty * penalty_multiplier

    def to_dict(self) -> Dict[str, Any]:
        """
        Convert tier to dictionary representation.

        Returns:
            Dictionary containing all tier attributes.
        """
        return {
            "tier_name": self.tier_name,
            "display_name": self.display_name,
            "bandwidth_mbps": self.bandwidth_mbps,
            "monthly_revenue": self.monthly_revenue,
            "hourly_revenue": self.hourly_revenue,
            "sla_uptime_percent": self.sla_uptime_percent,
            "sla_breach_threshold_hours": self.sla_breach_threshold_hours,
            "priority": self.priority,
            "priority_label": self.priority_label,
            "description": self.description,
            "features": self.features,
            "created_at": self.created_at.isoformat() if self.created_at else None
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'ServiceTier':
        """
        Create a ServiceTier from dictionary data.

        Args:
            data: Dictionary containing tier attributes.

        Returns:
            ServiceTier instance.
        """
        return cls(
            tier_name=data['tier_name'],
            display_name=data.get('display_name', data['tier_name'].title()),
            bandwidth_mbps=data.get('bandwidth_mbps', 10),
            monthly_revenue=data.get('monthly_revenue_per_customer', data.get('monthly_revenue', 25.0)),
            sla_uptime_percent=data.get('sla_uptime_percent', data.get('sla_uptime', 99.0)),
            priority=data.get('priority', 4),
            description=data.get('description'),
            features=data.get('features')
        )

    def __repr__(self) -> str:
        """String representation."""
        return f"ServiceTier({self.tier_name}, ${self.monthly_revenue}/mo, {self.bandwidth_mbps}Mbps)"

    def __hash__(self) -> int:
        """Hash based on tier_name."""
        return hash(self.tier_name)

    def __eq__(self, other: object) -> bool:
        """Equality based on tier_name."""
        if not isinstance(other, ServiceTier):
            return False
        return self.tier_name == other.tier_name


# Default service tier configurations
DEFAULT_SERVICE_TIERS = [
    ServiceTier(
        tier_name="bronze",
        display_name="Bronze (Basic)",
        bandwidth_mbps=10,
        monthly_revenue=25.00,
        sla_uptime_percent=99.0,
        priority=4,
        description="Basic residential internet service"
    ),
    ServiceTier(
        tier_name="silver",
        display_name="Silver (Standard)",
        bandwidth_mbps=50,
        monthly_revenue=50.00,
        sla_uptime_percent=99.5,
        priority=3,
        description="Standard residential and small business service"
    ),
    ServiceTier(
        tier_name="gold",
        display_name="Gold (Premium)",
        bandwidth_mbps=100,
        monthly_revenue=100.00,
        sla_uptime_percent=99.9,
        priority=2,
        description="Premium service with enhanced SLA"
    ),
    ServiceTier(
        tier_name="platinum",
        display_name="Platinum (Enterprise)",
        bandwidth_mbps=1000,
        monthly_revenue=500.00,
        sla_uptime_percent=99.99,
        priority=1,
        description="Enterprise-grade service with critical SLA"
    )
]
