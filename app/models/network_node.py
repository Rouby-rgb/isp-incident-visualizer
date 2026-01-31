"""
Network Node Model

Represents network infrastructure nodes in the ISP topology including
core routers, aggregation switches, and access layer equipment.
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional, List, Dict, Any
from datetime import datetime


class NodeType(Enum):
    """Types of network nodes in the ISP hierarchy."""
    CORE = "core"
    AGGREGATION = "aggregation"
    ACCESS = "access"

    @classmethod
    def from_string(cls, value: str) -> 'NodeType':
        """Create NodeType from string value."""
        try:
            return cls(value.lower())
        except ValueError:
            raise ValueError(f"Invalid node type: {value}. Must be one of: {[e.value for e in cls]}")


class RedundancyLevel(Enum):
    """Redundancy configuration levels for nodes."""
    PRIMARY = "primary"
    SECONDARY = "secondary"
    DUAL_HOMED = "dual-homed"
    SINGLE_HOMED = "single-homed"

    @classmethod
    def from_string(cls, value: str) -> 'RedundancyLevel':
        """Create RedundancyLevel from string value."""
        try:
            return cls(value.lower())
        except ValueError:
            # Handle variations
            normalized = value.lower().replace('_', '-')
            return cls(normalized)


class NodeStatus(Enum):
    """Operational status of a network node."""
    OPERATIONAL = "operational"
    DEGRADED = "degraded"
    FAILED = "failed"
    AFFECTED = "affected"
    MAINTENANCE = "maintenance"


@dataclass
class Coordinates:
    """Geographic coordinates for node placement."""
    lat: float
    lon: float

    def to_dict(self) -> Dict[str, float]:
        """Convert to dictionary representation."""
        return {"lat": self.lat, "lon": self.lon}

    @classmethod
    def from_dict(cls, data: Dict[str, float]) -> 'Coordinates':
        """Create from dictionary."""
        return cls(lat=data.get('lat', 0.0), lon=data.get('lon', 0.0))


@dataclass
class ServiceDistribution:
    """Distribution of customers by service tier at an access node."""
    bronze: int = 0
    silver: int = 0
    gold: int = 0
    platinum: int = 0

    @property
    def total(self) -> int:
        """Total customers across all tiers."""
        return self.bronze + self.silver + self.gold + self.platinum

    def to_dict(self) -> Dict[str, int]:
        """Convert to dictionary representation."""
        return {
            "bronze": self.bronze,
            "silver": self.silver,
            "gold": self.gold,
            "platinum": self.platinum
        }

    @classmethod
    def from_dict(cls, data: Optional[Dict[str, int]]) -> 'ServiceDistribution':
        """Create from dictionary."""
        if not data:
            return cls()
        return cls(
            bronze=data.get('bronze', 0),
            silver=data.get('silver', 0),
            gold=data.get('gold', 0),
            platinum=data.get('platinum', 0)
        )


@dataclass
class NetworkNode:
    """
    Represents a network infrastructure node in the ISP topology.

    Network nodes are organized in a hierarchical structure:
    - Core nodes: Central backbone routers with highest capacity
    - Aggregation nodes: Mid-tier switches connecting core to access
    - Access nodes: Last-mile equipment connecting to customers

    Attributes:
        node_id: Unique identifier for the node (e.g., CORE-01, AGG-01, ACCESS-001)
        node_type: Type of node (core, aggregation, access)
        node_name: Human-readable name/description
        region_id: Reference to the geographic region
        capacity_gbps: Maximum throughput capacity in Gbps
        redundancy_level: Redundancy configuration level
        redundant_pair: ID of redundant peer node (for core/agg nodes)
        upstream_nodes: List of upstream node IDs this node connects to
        mttr_hours: Mean Time To Repair in hours
        is_critical: Whether failure causes significant impact
        connected_customers: Number of directly connected customers (access nodes)
        service_distribution: Customer breakdown by service tier
        coordinates: Geographic location
        status: Current operational status
        created_at: Timestamp of node creation in system
        updated_at: Last update timestamp
    """

    node_id: str
    node_type: NodeType
    node_name: str
    region_id: str
    capacity_gbps: float = 0.0
    redundancy_level: RedundancyLevel = RedundancyLevel.SINGLE_HOMED
    redundant_pair: Optional[str] = None
    upstream_nodes: List[str] = field(default_factory=list)
    mttr_hours: float = 2.0
    is_critical: bool = False
    connected_customers: int = 0
    service_distribution: ServiceDistribution = field(default_factory=ServiceDistribution)
    coordinates: Optional[Coordinates] = None
    status: NodeStatus = NodeStatus.OPERATIONAL
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    def __post_init__(self):
        """Post-initialization processing."""
        # Convert string enums if needed
        if isinstance(self.node_type, str):
            self.node_type = NodeType.from_string(self.node_type)
        if isinstance(self.redundancy_level, str):
            self.redundancy_level = RedundancyLevel.from_string(self.redundancy_level)
        if isinstance(self.status, str):
            self.status = NodeStatus(self.status.lower())

        # Set timestamps
        if self.created_at is None:
            self.created_at = datetime.utcnow()
        if self.updated_at is None:
            self.updated_at = datetime.utcnow()

    @property
    def is_core(self) -> bool:
        """Check if this is a core node."""
        return self.node_type == NodeType.CORE

    @property
    def is_aggregation(self) -> bool:
        """Check if this is an aggregation node."""
        return self.node_type == NodeType.AGGREGATION

    @property
    def is_access(self) -> bool:
        """Check if this is an access node."""
        return self.node_type == NodeType.ACCESS

    @property
    def has_redundancy(self) -> bool:
        """Check if this node has redundancy configured."""
        return (
            self.redundancy_level in (RedundancyLevel.PRIMARY, RedundancyLevel.SECONDARY, RedundancyLevel.DUAL_HOMED)
            or self.redundant_pair is not None
            or len(self.upstream_nodes) > 1
        )

    @property
    def total_customers(self) -> int:
        """Get total customer count (from service distribution or connected_customers)."""
        if self.service_distribution and self.service_distribution.total > 0:
            return self.service_distribution.total
        return self.connected_customers

    def set_failed(self) -> None:
        """Mark node as failed."""
        self.status = NodeStatus.FAILED
        self.updated_at = datetime.utcnow()

    def set_operational(self) -> None:
        """Mark node as operational."""
        self.status = NodeStatus.OPERATIONAL
        self.updated_at = datetime.utcnow()

    def set_degraded(self) -> None:
        """Mark node as degraded (redundancy active)."""
        self.status = NodeStatus.DEGRADED
        self.updated_at = datetime.utcnow()

    def set_affected(self) -> None:
        """Mark node as affected by upstream failure."""
        self.status = NodeStatus.AFFECTED
        self.updated_at = datetime.utcnow()

    def to_dict(self) -> Dict[str, Any]:
        """
        Convert node to dictionary representation.

        Returns:
            Dictionary containing all node attributes.
        """
        return {
            "node_id": self.node_id,
            "node_type": self.node_type.value,
            "node_name": self.node_name,
            "region_id": self.region_id,
            "capacity_gbps": self.capacity_gbps,
            "redundancy_level": self.redundancy_level.value,
            "redundant_pair": self.redundant_pair,
            "upstream_nodes": self.upstream_nodes,
            "mttr_hours": self.mttr_hours,
            "is_critical": self.is_critical,
            "connected_customers": self.connected_customers,
            "service_distribution": self.service_distribution.to_dict() if self.service_distribution else None,
            "coordinates": self.coordinates.to_dict() if self.coordinates else None,
            "status": self.status.value,
            "has_redundancy": self.has_redundancy,
            "total_customers": self.total_customers,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'NetworkNode':
        """
        Create a NetworkNode from dictionary data.

        Args:
            data: Dictionary containing node attributes.

        Returns:
            NetworkNode instance.
        """
        # Handle coordinates
        coords = None
        if 'coordinates' in data and data['coordinates']:
            coords = Coordinates.from_dict(data['coordinates'])

        # Handle service distribution
        service_dist = ServiceDistribution.from_dict(data.get('service_distribution'))

        return cls(
            node_id=data['node_id'],
            node_type=data.get('node_type', 'access'),
            node_name=data.get('node_name', data['node_id']),
            region_id=data.get('region_id', ''),
            capacity_gbps=data.get('capacity_gbps', 0.0),
            redundancy_level=data.get('redundancy_level', 'single-homed'),
            redundant_pair=data.get('redundant_pair'),
            upstream_nodes=data.get('upstream_nodes', []),
            mttr_hours=data.get('mttr_hours', 2.0),
            is_critical=data.get('is_critical', False),
            connected_customers=data.get('connected_customers', 0),
            service_distribution=service_dist,
            coordinates=coords,
            status=data.get('status', 'operational')
        )

    def __repr__(self) -> str:
        """String representation."""
        return f"NetworkNode(id={self.node_id}, type={self.node_type.value}, status={self.status.value})"

    def __hash__(self) -> int:
        """Hash based on node_id for use in sets and dicts."""
        return hash(self.node_id)

    def __eq__(self, other: object) -> bool:
        """Equality based on node_id."""
        if not isinstance(other, NetworkNode):
            return False
        return self.node_id == other.node_id
