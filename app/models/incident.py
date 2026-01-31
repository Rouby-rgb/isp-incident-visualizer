"""
Incident Model

Represents network failure incidents with their status,
severity, and metadata.
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional, List, Dict, Any
from datetime import datetime
import uuid


class IncidentStatus(Enum):
    """Status of an incident through its lifecycle."""
    ACTIVE = "active"
    INVESTIGATING = "investigating"
    IDENTIFIED = "identified"
    MONITORING = "monitoring"
    RESOLVED = "resolved"
    CLOSED = "closed"


class FailureType(Enum):
    """Types of failures that can occur in the network."""
    HARDWARE_FAILURE = "hardware_failure"
    SOFTWARE_FAILURE = "software_failure"
    POWER_OUTAGE = "power_outage"
    FIBER_CUT = "fiber_cut"
    CONFIGURATION_ERROR = "configuration_error"
    CAPACITY_EXCEEDED = "capacity_exceeded"
    SECURITY_INCIDENT = "security_incident"
    NATURAL_DISASTER = "natural_disaster"

    @classmethod
    def from_string(cls, value: str) -> 'FailureType':
        """Create FailureType from string."""
        try:
            return cls(value.lower())
        except ValueError:
            return cls.HARDWARE_FAILURE


class SeverityLevel(Enum):
    """Severity classification of incidents."""
    MINOR = "minor"
    MODERATE = "moderate"
    MAJOR = "major"
    CRITICAL = "critical"
    CATASTROPHIC = "catastrophic"

    @classmethod
    def from_string(cls, value: str) -> 'SeverityLevel':
        """Create SeverityLevel from string."""
        try:
            return cls(value.lower())
        except ValueError:
            return cls.MAJOR

    @property
    def impact_multiplier(self) -> float:
        """Get impact multiplier for revenue calculations."""
        multipliers = {
            SeverityLevel.MINOR: 0.25,
            SeverityLevel.MODERATE: 0.5,
            SeverityLevel.MAJOR: 1.0,
            SeverityLevel.CRITICAL: 1.5,
            SeverityLevel.CATASTROPHIC: 2.0
        }
        return multipliers.get(self, 1.0)


def generate_incident_id() -> str:
    """Generate a unique incident ID."""
    timestamp = datetime.utcnow().strftime('%Y%m%d')
    unique_part = uuid.uuid4().hex[:6].upper()
    return f"INC-{timestamp}-{unique_part}"


@dataclass
class Incident:
    """
    Represents a network failure incident.

    An incident tracks the full lifecycle of a network failure from
    detection through resolution, including affected components,
    timeline, and root cause analysis.

    Attributes:
        incident_id: Unique incident identifier
        failed_node_id: ID of the primary failed node (or link)
        target_type: Type of failed target ('node' or 'link')
        failure_type: Category of failure
        severity: Severity classification
        status: Current incident status
        start_time: When the incident began
        end_time: When the incident was resolved (None if ongoing)
        root_cause: Description of root cause (filled after investigation)
        affected_nodes: List of all affected node IDs
        affected_links: List of all affected link IDs
        affected_regions: List of affected region IDs
        notes: Incident notes and updates
        created_at: Record creation timestamp
        updated_at: Last update timestamp
    """

    failed_node_id: str
    target_type: str = "node"
    failure_type: FailureType = FailureType.HARDWARE_FAILURE
    severity: SeverityLevel = SeverityLevel.MAJOR
    status: IncidentStatus = IncidentStatus.ACTIVE
    incident_id: str = field(default_factory=generate_incident_id)
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    root_cause: Optional[str] = None
    affected_nodes: List[str] = field(default_factory=list)
    affected_links: List[str] = field(default_factory=list)
    affected_regions: List[str] = field(default_factory=list)
    notes: List[Dict[str, str]] = field(default_factory=list)
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    def __post_init__(self):
        """Post-initialization processing."""
        # Convert string enums if needed
        if isinstance(self.failure_type, str):
            self.failure_type = FailureType.from_string(self.failure_type)
        if isinstance(self.severity, str):
            self.severity = SeverityLevel.from_string(self.severity)
        if isinstance(self.status, str):
            self.status = IncidentStatus(self.status.lower())

        # Set timestamps
        now = datetime.utcnow()
        if self.start_time is None:
            self.start_time = now
        if self.created_at is None:
            self.created_at = now
        if self.updated_at is None:
            self.updated_at = now

    @property
    def is_active(self) -> bool:
        """Check if incident is still active."""
        return self.status in (IncidentStatus.ACTIVE, IncidentStatus.INVESTIGATING, IncidentStatus.IDENTIFIED)

    @property
    def is_resolved(self) -> bool:
        """Check if incident is resolved."""
        return self.status in (IncidentStatus.RESOLVED, IncidentStatus.CLOSED)

    @property
    def duration_hours(self) -> Optional[float]:
        """Calculate incident duration in hours."""
        if self.start_time is None:
            return None

        end = self.end_time if self.end_time else datetime.utcnow()
        delta = end - self.start_time
        return delta.total_seconds() / 3600

    @property
    def severity_label(self) -> str:
        """Get human-readable severity label."""
        labels = {
            SeverityLevel.MINOR: "P4 - Minor",
            SeverityLevel.MODERATE: "P3 - Moderate",
            SeverityLevel.MAJOR: "P2 - Major",
            SeverityLevel.CRITICAL: "P1 - Critical",
            SeverityLevel.CATASTROPHIC: "P0 - Catastrophic"
        }
        return labels.get(self.severity, "Unknown")

    def add_note(self, note: str, author: str = "System") -> None:
        """
        Add a note to the incident timeline.

        Args:
            note: Note content
            author: Who added the note
        """
        self.notes.append({
            "timestamp": datetime.utcnow().isoformat(),
            "author": author,
            "note": note
        })
        self.updated_at = datetime.utcnow()

    def resolve(self, root_cause: Optional[str] = None) -> None:
        """
        Mark incident as resolved.

        Args:
            root_cause: Optional root cause description
        """
        self.status = IncidentStatus.RESOLVED
        self.end_time = datetime.utcnow()
        self.updated_at = datetime.utcnow()

        if root_cause:
            self.root_cause = root_cause

        self.add_note("Incident resolved", "System")

    def escalate(self) -> None:
        """Escalate incident severity by one level."""
        severity_order = [
            SeverityLevel.MINOR,
            SeverityLevel.MODERATE,
            SeverityLevel.MAJOR,
            SeverityLevel.CRITICAL,
            SeverityLevel.CATASTROPHIC
        ]

        current_index = severity_order.index(self.severity)
        if current_index < len(severity_order) - 1:
            self.severity = severity_order[current_index + 1]
            self.add_note(f"Severity escalated to {self.severity.value}")

    def to_dict(self) -> Dict[str, Any]:
        """
        Convert incident to dictionary representation.

        Returns:
            Dictionary containing all incident attributes.
        """
        return {
            "incident_id": self.incident_id,
            "failed_node_id": self.failed_node_id,
            "target_type": self.target_type,
            "failure_type": self.failure_type.value,
            "severity": self.severity.value,
            "severity_label": self.severity_label,
            "status": self.status.value,
            "start_time": self.start_time.isoformat() if self.start_time else None,
            "end_time": self.end_time.isoformat() if self.end_time else None,
            "duration_hours": self.duration_hours,
            "root_cause": self.root_cause,
            "affected_nodes": self.affected_nodes,
            "affected_links": self.affected_links,
            "affected_regions": self.affected_regions,
            "notes": self.notes,
            "is_active": self.is_active,
            "is_resolved": self.is_resolved,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Incident':
        """
        Create an Incident from dictionary data.

        Args:
            data: Dictionary containing incident attributes.

        Returns:
            Incident instance.
        """
        # Parse datetime fields
        start_time = None
        if data.get('start_time'):
            start_time = datetime.fromisoformat(data['start_time'].replace('Z', '+00:00'))

        end_time = None
        if data.get('end_time'):
            end_time = datetime.fromisoformat(data['end_time'].replace('Z', '+00:00'))

        return cls(
            incident_id=data.get('incident_id', generate_incident_id()),
            failed_node_id=data['failed_node_id'],
            target_type=data.get('target_type', 'node'),
            failure_type=data.get('failure_type', 'hardware_failure'),
            severity=data.get('severity', 'major'),
            status=data.get('status', 'active'),
            start_time=start_time,
            end_time=end_time,
            root_cause=data.get('root_cause'),
            affected_nodes=data.get('affected_nodes', []),
            affected_links=data.get('affected_links', []),
            affected_regions=data.get('affected_regions', []),
            notes=data.get('notes', [])
        )

    def __repr__(self) -> str:
        """String representation."""
        return f"Incident({self.incident_id}, node={self.failed_node_id}, severity={self.severity.value}, status={self.status.value})"

    def __hash__(self) -> int:
        """Hash based on incident_id."""
        return hash(self.incident_id)

    def __eq__(self, other: object) -> bool:
        """Equality based on incident_id."""
        if not isinstance(other, Incident):
            return False
        return self.incident_id == other.incident_id
