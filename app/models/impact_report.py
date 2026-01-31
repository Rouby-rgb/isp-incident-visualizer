"""
Impact Report Model

Represents the analysis results of a network failure including
affected customers, revenue impact, and restoration estimates.
"""

from dataclasses import dataclass, field
from typing import Dict, Any, List, Optional
from datetime import datetime
import uuid


def generate_analysis_id() -> str:
    """Generate a unique analysis ID."""
    return f"ANL-{uuid.uuid4().hex[:8].upper()}"


@dataclass
class TierImpact:
    """Impact breakdown for a specific service tier."""
    tier_name: str
    affected_customers: int = 0
    hourly_revenue_loss: float = 0.0
    sla_at_risk: bool = False

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "tier_name": self.tier_name,
            "affected_customers": self.affected_customers,
            "hourly_revenue_loss": self.hourly_revenue_loss,
            "sla_at_risk": self.sla_at_risk
        }


@dataclass
class RegionImpact:
    """Impact breakdown for a specific region."""
    region_id: str
    region_name: str
    affected_customers: int = 0
    affected_nodes: int = 0
    population_affected_percent: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "region_id": self.region_id,
            "region_name": self.region_name,
            "affected_customers": self.affected_customers,
            "affected_nodes": self.affected_nodes,
            "population_affected_percent": self.population_affected_percent
        }


@dataclass
class ImpactDetails:
    """
    Detailed breakdown of impact analysis.

    Contains granular information about how a failure affects
    different aspects of the network and customer base.
    """

    # Customer impact
    total_affected_customers: int = 0
    customers_by_tier: Dict[str, int] = field(default_factory=dict)
    tier_impacts: List[TierImpact] = field(default_factory=list)

    # Node impact
    failed_nodes: List[str] = field(default_factory=list)
    degraded_nodes: List[str] = field(default_factory=list)
    affected_access_nodes: List[str] = field(default_factory=list)

    # Link impact
    failed_links: List[str] = field(default_factory=list)
    affected_links: List[str] = field(default_factory=list)

    # Region impact
    affected_regions: List[str] = field(default_factory=list)
    region_impacts: List[RegionImpact] = field(default_factory=list)

    # Redundancy analysis
    redundancy_available: bool = False
    failover_activated: bool = False
    backup_paths: List[List[str]] = field(default_factory=list)

    # Path analysis
    disconnected_paths: List[Dict[str, str]] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary representation."""
        return {
            "customer_impact": {
                "total_affected": self.total_affected_customers,
                "by_tier": self.customers_by_tier,
                "tier_details": [t.to_dict() for t in self.tier_impacts]
            },
            "node_impact": {
                "failed_nodes": self.failed_nodes,
                "degraded_nodes": self.degraded_nodes,
                "affected_access_nodes": self.affected_access_nodes,
                "total_affected_nodes": len(self.failed_nodes) + len(self.degraded_nodes)
            },
            "link_impact": {
                "failed_links": self.failed_links,
                "affected_links": self.affected_links
            },
            "region_impact": {
                "affected_regions": self.affected_regions,
                "region_details": [r.to_dict() for r in self.region_impacts]
            },
            "redundancy": {
                "redundancy_available": self.redundancy_available,
                "failover_activated": self.failover_activated,
                "backup_paths_count": len(self.backup_paths)
            },
            "disconnected_paths": self.disconnected_paths
        }


@dataclass
class ImpactReport:
    """
    Complete impact analysis report for a network incident.

    This is the main output of the impact analysis system, providing
    a comprehensive view of how a network failure affects the ISP's
    operations, customers, and revenue.

    Attributes:
        analysis_id: Unique identifier for this analysis
        incident_id: Reference to the associated incident
        affected_customers_count: Total number of affected customers
        affected_regions: List of affected region IDs
        revenue_loss_per_hour: Hourly revenue impact
        total_projected_loss: Total projected loss over ETTR
        ettr_hours: Estimated Time To Restore in hours
        redundancy_available: Whether backup paths exist
        impact_details: Detailed breakdown of impacts
        recommendations: Suggested actions
        generated_at: When the report was generated
    """

    incident_id: str
    affected_customers_count: int = 0
    affected_regions: List[str] = field(default_factory=list)
    revenue_loss_per_hour: float = 0.0
    total_projected_loss: float = 0.0
    ettr_hours: float = 0.0
    redundancy_available: bool = False
    impact_details: ImpactDetails = field(default_factory=ImpactDetails)
    recommendations: List[str] = field(default_factory=list)
    analysis_id: str = field(default_factory=generate_analysis_id)
    generated_at: Optional[datetime] = None

    def __post_init__(self):
        """Post-initialization processing."""
        if self.generated_at is None:
            self.generated_at = datetime.utcnow()

        # Calculate total projected loss if not set
        if self.total_projected_loss == 0.0 and self.revenue_loss_per_hour > 0:
            self.total_projected_loss = self.revenue_loss_per_hour * self.ettr_hours

    @property
    def severity_score(self) -> float:
        """
        Calculate a severity score (0-100) based on impact metrics.

        Higher score = more severe impact.
        """
        # Weighted factors
        customer_weight = 0.4
        revenue_weight = 0.3
        region_weight = 0.2
        redundancy_weight = 0.1

        # Normalize factors (assuming max values)
        customer_score = min(self.affected_customers_count / 10000, 1.0) * 100
        revenue_score = min(self.revenue_loss_per_hour / 10000, 1.0) * 100
        region_score = min(len(self.affected_regions) / 5, 1.0) * 100
        redundancy_score = 0 if self.redundancy_available else 100

        return (
            customer_score * customer_weight +
            revenue_score * revenue_weight +
            region_score * region_weight +
            redundancy_score * redundancy_weight
        )

    @property
    def impact_level(self) -> str:
        """Get impact level based on severity score."""
        score = self.severity_score
        if score >= 80:
            return "Critical"
        elif score >= 60:
            return "High"
        elif score >= 40:
            return "Medium"
        elif score >= 20:
            return "Low"
        else:
            return "Minimal"

    def generate_summary(self) -> str:
        """Generate a human-readable summary of the impact."""
        lines = [
            f"Impact Analysis Report: {self.analysis_id}",
            f"Incident: {self.incident_id}",
            "-" * 50,
            f"Impact Level: {self.impact_level} (Score: {self.severity_score:.1f})",
            f"Affected Customers: {self.affected_customers_count:,}",
            f"Affected Regions: {len(self.affected_regions)}",
            f"Revenue Loss: ${self.revenue_loss_per_hour:,.2f}/hour",
            f"Estimated Restoration: {self.ettr_hours:.1f} hours",
            f"Total Projected Loss: ${self.total_projected_loss:,.2f}",
            f"Redundancy Available: {'Yes' if self.redundancy_available else 'No'}"
        ]

        if self.recommendations:
            lines.append("-" * 50)
            lines.append("Recommendations:")
            for i, rec in enumerate(self.recommendations, 1):
                lines.append(f"  {i}. {rec}")

        return "\n".join(lines)

    def to_dict(self) -> Dict[str, Any]:
        """
        Convert report to dictionary representation.

        Returns:
            Dictionary containing all report attributes.
        """
        return {
            "analysis_id": self.analysis_id,
            "incident_id": self.incident_id,
            "summary": {
                "affected_customers": self.affected_customers_count,
                "affected_regions": self.affected_regions,
                "revenue_loss_per_hour": self.revenue_loss_per_hour,
                "total_projected_loss": self.total_projected_loss,
                "estimated_restoration_hours": self.ettr_hours,
                "redundancy_available": self.redundancy_available,
                "impact_level": self.impact_level,
                "severity_score": self.severity_score
            },
            "impact_details": self.impact_details.to_dict() if self.impact_details else None,
            "recommendations": self.recommendations,
            "generated_at": self.generated_at.isoformat() if self.generated_at else None
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'ImpactReport':
        """
        Create an ImpactReport from dictionary data.

        Args:
            data: Dictionary containing report attributes.

        Returns:
            ImpactReport instance.
        """
        summary = data.get('summary', data)

        return cls(
            analysis_id=data.get('analysis_id', generate_analysis_id()),
            incident_id=data['incident_id'],
            affected_customers_count=summary.get('affected_customers', 0),
            affected_regions=summary.get('affected_regions', []),
            revenue_loss_per_hour=summary.get('revenue_loss_per_hour', 0.0),
            total_projected_loss=summary.get('total_projected_loss', 0.0),
            ettr_hours=summary.get('estimated_restoration_hours', 0.0),
            redundancy_available=summary.get('redundancy_available', False),
            recommendations=data.get('recommendations', [])
        )

    def __repr__(self) -> str:
        """String representation."""
        return f"ImpactReport({self.analysis_id}, incident={self.incident_id}, customers={self.affected_customers_count})"
