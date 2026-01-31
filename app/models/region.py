"""
Region Model

Represents geographic regions served by the ISP with
population and coordinate data.
"""

from dataclasses import dataclass
from typing import Dict, Any, Optional
from datetime import datetime


@dataclass
class Region:
    """
    Represents a geographic region served by the ISP.

    Regions are used to aggregate impact analysis and provide
    geographic context for network failures.

    Attributes:
        region_id: Unique region identifier (e.g., R001, R002)
        region_name: Human-readable region name
        population: Estimated population served
        lat: Latitude of region center
        lon: Longitude of region center
        description: Optional region description
        created_at: Record creation timestamp
    """

    region_id: str
    region_name: str
    population: int = 0
    lat: float = 0.0
    lon: float = 0.0
    description: Optional[str] = None
    created_at: Optional[datetime] = None

    def __post_init__(self):
        """Post-initialization processing."""
        if self.created_at is None:
            self.created_at = datetime.utcnow()

    @property
    def coordinates(self) -> Dict[str, float]:
        """Get coordinates as dictionary."""
        return {"lat": self.lat, "lon": self.lon}

    def to_dict(self) -> Dict[str, Any]:
        """
        Convert region to dictionary representation.

        Returns:
            Dictionary containing all region attributes.
        """
        return {
            "region_id": self.region_id,
            "region_name": self.region_name,
            "population": self.population,
            "coordinates": self.coordinates,
            "description": self.description,
            "created_at": self.created_at.isoformat() if self.created_at else None
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Region':
        """
        Create a Region from dictionary data.

        Args:
            data: Dictionary containing region attributes.

        Returns:
            Region instance.
        """
        coords = data.get('coordinates', {})
        return cls(
            region_id=data['region_id'],
            region_name=data.get('region_name', data['region_id']),
            population=data.get('population', 0),
            lat=coords.get('lat', data.get('lat', 0.0)),
            lon=coords.get('lon', data.get('lon', 0.0)),
            description=data.get('description')
        )

    def __repr__(self) -> str:
        """String representation."""
        return f"Region({self.region_id}, {self.region_name}, pop={self.population:,})"

    def __hash__(self) -> int:
        """Hash based on region_id."""
        return hash(self.region_id)

    def __eq__(self, other: object) -> bool:
        """Equality based on region_id."""
        if not isinstance(other, Region):
            return False
        return self.region_id == other.region_id
