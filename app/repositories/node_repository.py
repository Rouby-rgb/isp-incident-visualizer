"""
Node Repository

Data access layer for network nodes, links, regions, and service tiers.
Implements the Repository pattern for clean separation of concerns.
"""

import sqlite3
import json
from typing import List, Optional, Dict, Any
from contextlib import contextmanager
from pathlib import Path

from ..models import NetworkNode, NetworkLink, Region, ServiceTier
from ..utils.exceptions import NodeNotFoundException, LinkNotFoundException, DatabaseException
from ..utils.logger import get_logger

logger = get_logger('node_repository')


class NodeRepository:
    """
    Repository for managing network topology data in SQLite.

    Provides CRUD operations for nodes, links, regions, and service tiers
    with proper transaction management and error handling.
    """

    def __init__(self, db_path: str):
        """
        Initialize the repository.

        Args:
            db_path: Path to the SQLite database file.
        """
        self.db_path = db_path
        self._ensure_db_directory()

    def _ensure_db_directory(self) -> None:
        """Ensure the database directory exists."""
        db_dir = Path(self.db_path).parent
        db_dir.mkdir(parents=True, exist_ok=True)

    @contextmanager
    def _get_connection(self):
        """Context manager for database connections."""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        except Exception as e:
            conn.rollback()
            logger.error(f"Database error: {e}")
            raise DatabaseException(str(e))
        finally:
            conn.close()

    def initialize_schema(self) -> None:
        """Create database tables if they don't exist."""
        schema = """
        -- Regions table
        CREATE TABLE IF NOT EXISTS regions (
            region_id TEXT PRIMARY KEY,
            region_name TEXT NOT NULL,
            population INTEGER DEFAULT 0,
            lat REAL DEFAULT 0.0,
            lon REAL DEFAULT 0.0,
            description TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        -- Service tiers table
        CREATE TABLE IF NOT EXISTS service_tiers (
            tier_name TEXT PRIMARY KEY,
            display_name TEXT NOT NULL,
            bandwidth_mbps REAL DEFAULT 10,
            monthly_revenue REAL DEFAULT 25.0,
            sla_uptime_percent REAL DEFAULT 99.0,
            priority INTEGER DEFAULT 4,
            description TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        -- Network nodes table
        CREATE TABLE IF NOT EXISTS nodes (
            node_id TEXT PRIMARY KEY,
            node_type TEXT NOT NULL CHECK(node_type IN ('core', 'aggregation', 'access')),
            node_name TEXT NOT NULL,
            region_id TEXT REFERENCES regions(region_id),
            capacity_gbps REAL DEFAULT 0.0,
            redundancy_level TEXT DEFAULT 'single-homed',
            redundant_pair TEXT,
            upstream_nodes TEXT,  -- JSON array
            mttr_hours REAL DEFAULT 2.0,
            is_critical INTEGER DEFAULT 0,
            connected_customers INTEGER DEFAULT 0,
            service_distribution TEXT,  -- JSON object
            lat REAL DEFAULT 0.0,
            lon REAL DEFAULT 0.0,
            status TEXT DEFAULT 'operational',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        -- Network links table
        CREATE TABLE IF NOT EXISTS links (
            link_id TEXT PRIMARY KEY,
            source_node TEXT NOT NULL REFERENCES nodes(node_id),
            target_node TEXT NOT NULL REFERENCES nodes(node_id),
            link_type TEXT DEFAULT 'core_to_aggregation',
            bandwidth_gbps REAL DEFAULT 10.0,
            latency_ms REAL DEFAULT 1.0,
            redundancy TEXT DEFAULT 'none',
            cost_per_hour_downtime REAL DEFAULT 0.0,
            status TEXT DEFAULT 'operational',
            utilization_percent REAL DEFAULT 0.0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        -- Customers table
        CREATE TABLE IF NOT EXISTS customers (
            customer_id TEXT PRIMARY KEY,
            access_node_id TEXT NOT NULL REFERENCES nodes(node_id),
            service_tier TEXT NOT NULL REFERENCES service_tiers(tier_name),
            monthly_revenue REAL DEFAULT 0.0,
            status TEXT DEFAULT 'active',
            region_id TEXT REFERENCES regions(region_id),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        -- Incidents table
        CREATE TABLE IF NOT EXISTS incidents (
            incident_id TEXT PRIMARY KEY,
            failed_node_id TEXT NOT NULL,
            target_type TEXT DEFAULT 'node',
            failure_type TEXT NOT NULL,
            severity TEXT DEFAULT 'major',
            status TEXT DEFAULT 'active',
            start_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            end_time TIMESTAMP,
            root_cause TEXT,
            affected_nodes TEXT,  -- JSON array
            affected_links TEXT,  -- JSON array
            affected_regions TEXT,  -- JSON array
            notes TEXT,  -- JSON array
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        -- Impact analysis table
        CREATE TABLE IF NOT EXISTS impact_analysis (
            analysis_id TEXT PRIMARY KEY,
            incident_id TEXT NOT NULL REFERENCES incidents(incident_id),
            affected_customers_count INTEGER DEFAULT 0,
            affected_regions TEXT,  -- JSON array
            revenue_loss_per_hour REAL DEFAULT 0.0,
            total_projected_loss REAL DEFAULT 0.0,
            ettr_hours REAL DEFAULT 0.0,
            redundancy_available INTEGER DEFAULT 0,
            impact_details TEXT,  -- JSON object
            recommendations TEXT,  -- JSON array
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        -- Create indexes for common queries
        CREATE INDEX IF NOT EXISTS idx_nodes_type ON nodes(node_type);
        CREATE INDEX IF NOT EXISTS idx_nodes_region ON nodes(region_id);
        CREATE INDEX IF NOT EXISTS idx_nodes_status ON nodes(status);
        CREATE INDEX IF NOT EXISTS idx_links_source ON links(source_node);
        CREATE INDEX IF NOT EXISTS idx_links_target ON links(target_node);
        CREATE INDEX IF NOT EXISTS idx_customers_node ON customers(access_node_id);
        CREATE INDEX IF NOT EXISTS idx_customers_tier ON customers(service_tier);
        CREATE INDEX IF NOT EXISTS idx_incidents_status ON incidents(status);
        CREATE INDEX IF NOT EXISTS idx_incidents_node ON incidents(failed_node_id);
        """

        with self._get_connection() as conn:
            conn.executescript(schema)
            logger.info("Database schema initialized")

    # ==================== Region Operations ====================

    def save_region(self, region: Region) -> None:
        """Save or update a region."""
        with self._get_connection() as conn:
            conn.execute("""
                INSERT OR REPLACE INTO regions
                (region_id, region_name, population, lat, lon, description)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (
                region.region_id,
                region.region_name,
                region.population,
                region.lat,
                region.lon,
                region.description
            ))

    def get_region(self, region_id: str) -> Optional[Region]:
        """Get a region by ID."""
        with self._get_connection() as conn:
            row = conn.execute(
                "SELECT * FROM regions WHERE region_id = ?",
                (region_id,)
            ).fetchone()

            if row:
                return Region.from_dict(dict(row))
            return None

    def get_all_regions(self) -> List[Region]:
        """Get all regions."""
        with self._get_connection() as conn:
            rows = conn.execute("SELECT * FROM regions").fetchall()
            return [Region.from_dict(dict(row)) for row in rows]

    # ==================== Service Tier Operations ====================

    def save_service_tier(self, tier: ServiceTier) -> None:
        """Save or update a service tier."""
        with self._get_connection() as conn:
            conn.execute("""
                INSERT OR REPLACE INTO service_tiers
                (tier_name, display_name, bandwidth_mbps, monthly_revenue,
                 sla_uptime_percent, priority, description)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                tier.tier_name,
                tier.display_name,
                tier.bandwidth_mbps,
                tier.monthly_revenue,
                tier.sla_uptime_percent,
                tier.priority,
                tier.description
            ))

    def get_service_tier(self, tier_name: str) -> Optional[ServiceTier]:
        """Get a service tier by name."""
        with self._get_connection() as conn:
            row = conn.execute(
                "SELECT * FROM service_tiers WHERE tier_name = ?",
                (tier_name,)
            ).fetchone()

            if row:
                return ServiceTier.from_dict(dict(row))
            return None

    def get_all_service_tiers(self) -> List[ServiceTier]:
        """Get all service tiers."""
        with self._get_connection() as conn:
            rows = conn.execute(
                "SELECT * FROM service_tiers ORDER BY priority"
            ).fetchall()
            return [ServiceTier.from_dict(dict(row)) for row in rows]

    # ==================== Node Operations ====================

    def save_node(self, node: NetworkNode) -> None:
        """Save or update a network node."""
        with self._get_connection() as conn:
            upstream_json = json.dumps(node.upstream_nodes) if node.upstream_nodes else None
            service_dist_json = json.dumps(node.service_distribution.to_dict()) if node.service_distribution else None

            conn.execute("""
                INSERT OR REPLACE INTO nodes
                (node_id, node_type, node_name, region_id, capacity_gbps,
                 redundancy_level, redundant_pair, upstream_nodes, mttr_hours,
                 is_critical, connected_customers, service_distribution,
                 lat, lon, status)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                node.node_id,
                node.node_type.value,
                node.node_name,
                node.region_id,
                node.capacity_gbps,
                node.redundancy_level.value,
                node.redundant_pair,
                upstream_json,
                node.mttr_hours,
                1 if node.is_critical else 0,
                node.connected_customers,
                service_dist_json,
                node.coordinates.lat if node.coordinates else 0.0,
                node.coordinates.lon if node.coordinates else 0.0,
                node.status.value
            ))

    def get_node(self, node_id: str) -> Optional[NetworkNode]:
        """Get a node by ID."""
        with self._get_connection() as conn:
            row = conn.execute(
                "SELECT * FROM nodes WHERE node_id = ?",
                (node_id,)
            ).fetchone()

            if row:
                return self._row_to_node(dict(row))
            return None

    def get_node_or_raise(self, node_id: str) -> NetworkNode:
        """Get a node by ID or raise exception if not found."""
        node = self.get_node(node_id)
        if not node:
            raise NodeNotFoundException(node_id)
        return node

    def get_all_nodes(self) -> List[NetworkNode]:
        """Get all nodes."""
        with self._get_connection() as conn:
            rows = conn.execute("SELECT * FROM nodes").fetchall()
            return [self._row_to_node(dict(row)) for row in rows]

    def get_nodes_by_type(self, node_type: str) -> List[NetworkNode]:
        """Get all nodes of a specific type."""
        with self._get_connection() as conn:
            rows = conn.execute(
                "SELECT * FROM nodes WHERE node_type = ?",
                (node_type.lower(),)
            ).fetchall()
            return [self._row_to_node(dict(row)) for row in rows]

    def get_nodes_by_region(self, region_id: str) -> List[NetworkNode]:
        """Get all nodes in a specific region."""
        with self._get_connection() as conn:
            rows = conn.execute(
                "SELECT * FROM nodes WHERE region_id = ?",
                (region_id,)
            ).fetchall()
            return [self._row_to_node(dict(row)) for row in rows]

    def get_downstream_nodes(self, node_id: str) -> List[NetworkNode]:
        """Get nodes that have this node as an upstream."""
        with self._get_connection() as conn:
            rows = conn.execute(
                "SELECT * FROM nodes WHERE upstream_nodes LIKE ?",
                (f'%"{node_id}"%',)
            ).fetchall()
            return [self._row_to_node(dict(row)) for row in rows]

    def update_node_status(self, node_id: str, status: str) -> None:
        """Update a node's status."""
        with self._get_connection() as conn:
            conn.execute(
                "UPDATE nodes SET status = ?, updated_at = CURRENT_TIMESTAMP WHERE node_id = ?",
                (status, node_id)
            )

    def _row_to_node(self, row: Dict[str, Any]) -> NetworkNode:
        """Convert a database row to a NetworkNode."""
        # Parse JSON fields
        upstream_nodes = []
        if row.get('upstream_nodes'):
            upstream_nodes = json.loads(row['upstream_nodes'])

        service_dist = None
        if row.get('service_distribution'):
            service_dist = json.loads(row['service_distribution'])

        return NetworkNode.from_dict({
            'node_id': row['node_id'],
            'node_type': row['node_type'],
            'node_name': row['node_name'],
            'region_id': row['region_id'],
            'capacity_gbps': row['capacity_gbps'],
            'redundancy_level': row['redundancy_level'],
            'redundant_pair': row['redundant_pair'],
            'upstream_nodes': upstream_nodes,
            'mttr_hours': row['mttr_hours'],
            'is_critical': bool(row['is_critical']),
            'connected_customers': row['connected_customers'],
            'service_distribution': service_dist,
            'coordinates': {'lat': row['lat'], 'lon': row['lon']},
            'status': row['status']
        })

    # ==================== Link Operations ====================

    def save_link(self, link: NetworkLink) -> None:
        """Save or update a network link."""
        with self._get_connection() as conn:
            conn.execute("""
                INSERT OR REPLACE INTO links
                (link_id, source_node, target_node, link_type, bandwidth_gbps,
                 latency_ms, redundancy, cost_per_hour_downtime, status)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                link.link_id,
                link.source_node,
                link.target_node,
                link.link_type.value,
                link.bandwidth_gbps,
                link.latency_ms,
                link.redundancy.value,
                link.cost_per_hour_downtime,
                link.status.value
            ))

    def get_link(self, link_id: str) -> Optional[NetworkLink]:
        """Get a link by ID."""
        with self._get_connection() as conn:
            row = conn.execute(
                "SELECT * FROM links WHERE link_id = ?",
                (link_id,)
            ).fetchone()

            if row:
                return NetworkLink.from_dict(dict(row))
            return None

    def get_link_or_raise(self, link_id: str) -> NetworkLink:
        """Get a link by ID or raise exception if not found."""
        link = self.get_link(link_id)
        if not link:
            raise LinkNotFoundException(link_id)
        return link

    def get_all_links(self) -> List[NetworkLink]:
        """Get all links."""
        with self._get_connection() as conn:
            rows = conn.execute("SELECT * FROM links").fetchall()
            return [NetworkLink.from_dict(dict(row)) for row in rows]

    def get_links_for_node(self, node_id: str) -> List[NetworkLink]:
        """Get all links connected to a node."""
        with self._get_connection() as conn:
            rows = conn.execute(
                "SELECT * FROM links WHERE source_node = ? OR target_node = ?",
                (node_id, node_id)
            ).fetchall()
            return [NetworkLink.from_dict(dict(row)) for row in rows]

    def get_links_between_nodes(self, node_id_1: str, node_id_2: str) -> List[NetworkLink]:
        """Get all links between two nodes."""
        with self._get_connection() as conn:
            rows = conn.execute("""
                SELECT * FROM links
                WHERE (source_node = ? AND target_node = ?)
                   OR (source_node = ? AND target_node = ?)
            """, (node_id_1, node_id_2, node_id_2, node_id_1)).fetchall()
            return [NetworkLink.from_dict(dict(row)) for row in rows]

    def update_link_status(self, link_id: str, status: str) -> None:
        """Update a link's status."""
        with self._get_connection() as conn:
            conn.execute(
                "UPDATE links SET status = ?, updated_at = CURRENT_TIMESTAMP WHERE link_id = ?",
                (status, link_id)
            )

    # ==================== Utility Methods ====================

    def get_topology_summary(self) -> Dict[str, Any]:
        """Get a summary of the network topology."""
        with self._get_connection() as conn:
            summary = {
                'regions': conn.execute("SELECT COUNT(*) FROM regions").fetchone()[0],
                'nodes': {
                    'total': conn.execute("SELECT COUNT(*) FROM nodes").fetchone()[0],
                    'core': conn.execute("SELECT COUNT(*) FROM nodes WHERE node_type = 'core'").fetchone()[0],
                    'aggregation': conn.execute("SELECT COUNT(*) FROM nodes WHERE node_type = 'aggregation'").fetchone()[0],
                    'access': conn.execute("SELECT COUNT(*) FROM nodes WHERE node_type = 'access'").fetchone()[0]
                },
                'links': conn.execute("SELECT COUNT(*) FROM links").fetchone()[0],
                'service_tiers': conn.execute("SELECT COUNT(*) FROM service_tiers").fetchone()[0],
                'total_customers': conn.execute(
                    "SELECT COALESCE(SUM(connected_customers), 0) FROM nodes WHERE node_type = 'access'"
                ).fetchone()[0]
            }
            return summary

    def clear_all_data(self) -> None:
        """Clear all data from the database (use with caution!)."""
        with self._get_connection() as conn:
            conn.execute("DELETE FROM impact_analysis")
            conn.execute("DELETE FROM incidents")
            conn.execute("DELETE FROM customers")
            conn.execute("DELETE FROM links")
            conn.execute("DELETE FROM nodes")
            conn.execute("DELETE FROM service_tiers")
            conn.execute("DELETE FROM regions")
            logger.warning("All database data cleared")

    def reset_node_statuses(self) -> None:
        """Reset all nodes and links to operational status."""
        with self._get_connection() as conn:
            conn.execute("UPDATE nodes SET status = 'operational'")
            conn.execute("UPDATE links SET status = 'operational'")
            logger.info("All node and link statuses reset to operational")
