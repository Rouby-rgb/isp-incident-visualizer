"""
Network Link Model

Represents physical and logical connections between network nodes
in the ISP topology.
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional, Dict, Any
from datetime import datetime


class LinkType(Enum):
    """Types of network links in the ISP topology."""
    CORE_INTERCONNECT = "core_interconnect"
    CORE_TO_AGGREGATION = "core_to_aggregation"
    AGGREGATION_INTERCONNECT = "aggregation_interconnect"
    AGGREGATION_TO_ACCESS = "aggregation_to_access"
    PEERING = "peering"
    TRANSIT = "transit"

    @classmethod
    def from_string(cls, value: str) -> 'LinkType':
        """Create LinkType from string value."""
        try:
            return cls(value.lower())
        except ValueError:
            # Try with underscores
            normalized = value.lower().replace(' ', '_').replace('-', '_')
            try:
                return cls(normalized)
            except ValueError:
                return cls.CORE_TO_AGGREGATION  # Default


class LinkRedundancy(Enum):
    """Redundancy configuration for links."""
    PRIMARY = "primary"
    BACKUP = "backup"
    ACTIVE_ACTIVE = "active-active"
    ACTIVE_STANDBY = "active-standby"
    NONE = "none"

    @classmethod
    def from_string(cls, value: str) -> 'LinkRedundancy':
        """Create LinkRedundancy from string value."""
        try:
            normalized = value.lower().replace('_', '-')
            return cls(normalized)
        except ValueError:
            return cls.NONE


class LinkStatus(Enum):
    """Operational status of a network link."""
    OPERATIONAL = "operational"
    DEGRADED = "degraded"
    FAILED = "failed"
    MAINTENANCE = "maintenance"


@dataclass
class NetworkLink:
    """
    Represents a connection between two network nodes.

    Links define the physical or logical paths through which traffic
    flows in the ISP network. They have bandwidth capacity, latency
    characteristics, and redundancy configurations.

    Attributes:
        link_id: Unique identifier (e.g., L001, L002)
        source_node: ID of the source network node
        target_node: ID of the target network node
        link_type: Type of link (core interconnect, core-to-agg, etc.)
        bandwidth_gbps: Maximum bandwidth capacity in Gbps
        latency_ms: Typical latency in milliseconds
        redundancy: Redundancy role of this link
        cost_per_hour_downtime: Revenue impact per hour when link is down
        status: Current operational status
        utilization_percent: Current bandwidth utilization (0-100)
        created_at: Timestamp of link creation
        updated_at: Last update timestamp
    """

    link_id: str
    source_node: str
    target_node: str
    link_type: LinkType = LinkType.CORE_TO_AGGREGATION
    bandwidth_gbps: float = 10.0
    latency_ms: float = 1.0
    redundancy: LinkRedundancy = LinkRedundancy.NONE
    cost_per_hour_downtime: float = 0.0
    status: LinkStatus = LinkStatus.OPERATIONAL
    utilization_percent: float = 0.0
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    def __post_init__(self):
        """Post-initialization processing."""
        # Convert string enums if needed
        if isinstance(self.link_type, str):
            self.link_type = LinkType.from_string(self.link_type)
        if isinstance(self.redundancy, str):
            self.redundancy = LinkRedundancy.from_string(self.redundancy)
        if isinstance(self.status, str):
            self.status = LinkStatus(self.status.lower())

        # Set timestamps
        if self.created_at is None:
            self.created_at = datetime.utcnow()
        if self.updated_at is None:
            self.updated_at = datetime.utcnow()

    @property
    def is_primary(self) -> bool:
        """Check if this is a primary link."""
        return self.redundancy in (LinkRedundancy.PRIMARY, LinkRedundancy.ACTIVE_ACTIVE)

    @property
    def is_backup(self) -> bool:
        """Check if this is a backup/standby link."""
        return self.redundancy in (LinkRedundancy.BACKUP, LinkRedundancy.ACTIVE_STANDBY)

    @property
    def is_operational(self) -> bool:
        """Check if link is currently operational."""
        return self.status == LinkStatus.OPERATIONAL

    @property
    def available_bandwidth_gbps(self) -> float:
        """Calculate available bandwidth based on current utilization."""
        return self.bandwidth_gbps * (1 - self.utilization_percent / 100)

    def set_failed(self) -> None:
        """Mark link as failed."""
        self.status = LinkStatus.FAILED
        self.updated_at = datetime.utcnow()

    def set_operational(self) -> None:
        """Mark link as operational."""
        self.status = LinkStatus.OPERATIONAL
        self.updated_at = datetime.utcnow()

    def set_degraded(self) -> None:
        """Mark link as degraded."""
        self.status = LinkStatus.DEGRADED
        self.updated_at = datetime.utcnow()

    def connects_nodes(self, node_id_1: str, node_id_2: str) -> bool:
        """
        Check if this link connects two specified nodes (in either direction).

        Args:
            node_id_1: First node ID
            node_id_2: Second node ID

        Returns:
            True if link connects these nodes.
        """
        return (
            (self.source_node == node_id_1 and self.target_node == node_id_2) or
            (self.source_node == node_id_2 and self.target_node == node_id_1)
        )

    def to_dict(self) -> Dict[str, Any]:
        """
        Convert link to dictionary representation.

        Returns:
            Dictionary containing all link attributes.
        """
        return {
            "link_id": self.link_id,
            "source_node": self.source_node,
            "target_node": self.target_node,
            "link_type": self.link_type.value,
            "bandwidth_gbps": self.bandwidth_gbps,
            "latency_ms": self.latency_ms,
            "redundancy": self.redundancy.value,
            "cost_per_hour_downtime": self.cost_per_hour_downtime,
            "status": self.status.value,
            "utilization_percent": self.utilization_percent,
            "is_primary": self.is_primary,
            "is_backup": self.is_backup,
            "available_bandwidth_gbps": self.available_bandwidth_gbps,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'NetworkLink':
        """
        Create a NetworkLink from dictionary data.

        Args:
            data: Dictionary containing link attributes.

        Returns:
            NetworkLink instance.
        """
        return cls(
            link_id=data['link_id'],
            source_node=data['source_node'],
            target_node=data['target_node'],
            link_type=data.get('link_type', 'core_to_aggregation'),
            bandwidth_gbps=data.get('bandwidth_gbps', 10.0),
            latency_ms=data.get('latency_ms', 1.0),
            redundancy=data.get('redundancy', 'none'),
            cost_per_hour_downtime=data.get('cost_per_hour_downtime', 0.0),
            status=data.get('status', 'operational'),
            utilization_percent=data.get('utilization_percent', 0.0)
        )

    def __repr__(self) -> str:
        """String representation."""
        return f"NetworkLink(id={self.link_id}, {self.source_node} -> {self.target_node}, status={self.status.value})"

    def __hash__(self) -> int:
        """Hash based on link_id."""
        return hash(self.link_id)

    def __eq__(self, other: object) -> bool:
        """Equality based on link_id."""
        if not isinstance(other, NetworkLink):
            return False
        return self.link_id == other.link_id
