"""
Customer Model

Represents subscriber/customer data for the ISP with
service tier associations and connection information.
"""

from dataclasses import dataclass
from enum import Enum
from typing import Optional, Dict, Any
from datetime import datetime


class CustomerStatus(Enum):
    """Status of a customer account."""
    ACTIVE = "active"
    SUSPENDED = "suspended"
    DISCONNECTED = "disconnected"
    PENDING = "pending"


@dataclass
class Customer:
    """
    Represents an ISP customer/subscriber.

    Customers are connected to access nodes and subscribe to a service tier.
    This model is used to calculate impact metrics when network failures occur.

    Attributes:
        customer_id: Unique customer identifier
        access_node_id: ID of the access node this customer connects to
        service_tier: Name of the subscribed service tier
        monthly_revenue: Monthly subscription amount
        status: Account status
        region_id: Geographic region of the customer
        created_at: Account creation date
        updated_at: Last update timestamp
    """

    customer_id: str
    access_node_id: str
    service_tier: str
    monthly_revenue: float = 0.0
    status: CustomerStatus = CustomerStatus.ACTIVE
    region_id: Optional[str] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    def __post_init__(self):
        """Post-initialization processing."""
        if isinstance(self.status, str):
            self.status = CustomerStatus(self.status.lower())

        if self.created_at is None:
            self.created_at = datetime.utcnow()
        if self.updated_at is None:
            self.updated_at = datetime.utcnow()

    @property
    def is_active(self) -> bool:
        """Check if customer is currently active."""
        return self.status == CustomerStatus.ACTIVE

    @property
    def hourly_revenue(self) -> float:
        """Calculate hourly revenue for this customer."""
        hours_per_month = 730
        return self.monthly_revenue / hours_per_month

    def to_dict(self) -> Dict[str, Any]:
        """
        Convert customer to dictionary representation.

        Returns:
            Dictionary containing all customer attributes.
        """
        return {
            "customer_id": self.customer_id,
            "access_node_id": self.access_node_id,
            "service_tier": self.service_tier,
            "monthly_revenue": self.monthly_revenue,
            "hourly_revenue": self.hourly_revenue,
            "status": self.status.value,
            "region_id": self.region_id,
            "is_active": self.is_active,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Customer':
        """
        Create a Customer from dictionary data.

        Args:
            data: Dictionary containing customer attributes.

        Returns:
            Customer instance.
        """
        return cls(
            customer_id=data['customer_id'],
            access_node_id=data['access_node_id'],
            service_tier=data.get('service_tier', 'bronze'),
            monthly_revenue=data.get('monthly_revenue', 0.0),
            status=data.get('status', 'active'),
            region_id=data.get('region_id')
        )

    def __repr__(self) -> str:
        """String representation."""
        return f"Customer({self.customer_id}, tier={self.service_tier}, node={self.access_node_id})"

    def __hash__(self) -> int:
        """Hash based on customer_id."""
        return hash(self.customer_id)

    def __eq__(self, other: object) -> bool:
        """Equality based on customer_id."""
        if not isinstance(other, Customer):
            return False
        return self.customer_id == other.customer_id


@dataclass
class CustomerSummary:
    """
    Aggregated customer statistics for reporting.

    Used to summarize customer impact without enumerating
    individual customer records.
    """

    total_count: int = 0
    active_count: int = 0
    bronze_count: int = 0
    silver_count: int = 0
    gold_count: int = 0
    platinum_count: int = 0
    total_monthly_revenue: float = 0.0

    @property
    def total_hourly_revenue(self) -> float:
        """Calculate total hourly revenue."""
        hours_per_month = 730
        return self.total_monthly_revenue / hours_per_month

    def add_tier_count(self, tier_name: str, count: int, tier_monthly_revenue: float) -> None:
        """
        Add customer counts for a specific tier.

        Args:
            tier_name: Service tier name
            count: Number of customers
            tier_monthly_revenue: Monthly revenue per customer for this tier
        """
        tier_name = tier_name.lower()
        if tier_name == 'bronze':
            self.bronze_count += count
        elif tier_name == 'silver':
            self.silver_count += count
        elif tier_name == 'gold':
            self.gold_count += count
        elif tier_name == 'platinum':
            self.platinum_count += count

        self.total_count += count
        self.active_count += count
        self.total_monthly_revenue += count * tier_monthly_revenue

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary representation."""
        return {
            "total_count": self.total_count,
            "active_count": self.active_count,
            "by_tier": {
                "bronze": self.bronze_count,
                "silver": self.silver_count,
                "gold": self.gold_count,
                "platinum": self.platinum_count
            },
            "total_monthly_revenue": self.total_monthly_revenue,
            "total_hourly_revenue": self.total_hourly_revenue
        }
