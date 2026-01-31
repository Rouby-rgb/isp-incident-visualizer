"""
Incident Repository

Data access layer for incidents and impact analysis records.
"""

import sqlite3
import json
from typing import List, Optional, Dict, Any
from datetime import datetime
from contextlib import contextmanager

from ..models import Incident, ImpactReport
from ..utils.exceptions import DatabaseException
from ..utils.logger import get_logger

logger = get_logger('incident_repository')


class IncidentRepository:
    """
    Repository for managing incident and impact analysis data.

    Provides CRUD operations for incidents and their associated
    impact analysis reports.
    """

    def __init__(self, db_path: str):
        """
        Initialize the repository.

        Args:
            db_path: Path to the SQLite database file.
        """
        self.db_path = db_path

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

    # ==================== Incident Operations ====================

    def save_incident(self, incident: Incident) -> None:
        """Save or update an incident."""
        with self._get_connection() as conn:
            conn.execute("""
                INSERT OR REPLACE INTO incidents
                (incident_id, failed_node_id, target_type, failure_type, severity,
                 status, start_time, end_time, root_cause, affected_nodes,
                 affected_links, affected_regions, notes)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                incident.incident_id,
                incident.failed_node_id,
                incident.target_type,
                incident.failure_type.value,
                incident.severity.value,
                incident.status.value,
                incident.start_time.isoformat() if incident.start_time else None,
                incident.end_time.isoformat() if incident.end_time else None,
                incident.root_cause,
                json.dumps(incident.affected_nodes),
                json.dumps(incident.affected_links),
                json.dumps(incident.affected_regions),
                json.dumps(incident.notes)
            ))
            logger.info(f"Saved incident: {incident.incident_id}")

    def get_incident(self, incident_id: str) -> Optional[Incident]:
        """Get an incident by ID."""
        with self._get_connection() as conn:
            row = conn.execute(
                "SELECT * FROM incidents WHERE incident_id = ?",
                (incident_id,)
            ).fetchone()

            if row:
                return self._row_to_incident(dict(row))
            return None

    def get_all_incidents(self, limit: int = 100) -> List[Incident]:
        """Get all incidents, ordered by start time descending."""
        with self._get_connection() as conn:
            rows = conn.execute(
                "SELECT * FROM incidents ORDER BY start_time DESC LIMIT ?",
                (limit,)
            ).fetchall()
            return [self._row_to_incident(dict(row)) for row in rows]

    def get_active_incidents(self) -> List[Incident]:
        """Get all currently active incidents."""
        with self._get_connection() as conn:
            rows = conn.execute("""
                SELECT * FROM incidents
                WHERE status IN ('active', 'investigating', 'identified')
                ORDER BY start_time DESC
            """).fetchall()
            return [self._row_to_incident(dict(row)) for row in rows]

    def get_incidents_by_status(self, status: str) -> List[Incident]:
        """Get incidents with a specific status."""
        with self._get_connection() as conn:
            rows = conn.execute(
                "SELECT * FROM incidents WHERE status = ? ORDER BY start_time DESC",
                (status,)
            ).fetchall()
            return [self._row_to_incident(dict(row)) for row in rows]

    def get_incidents_by_node(self, node_id: str) -> List[Incident]:
        """Get all incidents affecting a specific node."""
        with self._get_connection() as conn:
            rows = conn.execute("""
                SELECT * FROM incidents
                WHERE failed_node_id = ? OR affected_nodes LIKE ?
                ORDER BY start_time DESC
            """, (node_id, f'%"{node_id}"%')).fetchall()
            return [self._row_to_incident(dict(row)) for row in rows]

    def get_incidents_in_date_range(
        self,
        start_date: datetime,
        end_date: datetime
    ) -> List[Incident]:
        """Get incidents within a date range."""
        with self._get_connection() as conn:
            rows = conn.execute("""
                SELECT * FROM incidents
                WHERE start_time BETWEEN ? AND ?
                ORDER BY start_time DESC
            """, (start_date.isoformat(), end_date.isoformat())).fetchall()
            return [self._row_to_incident(dict(row)) for row in rows]

    def update_incident_status(self, incident_id: str, status: str) -> None:
        """Update an incident's status."""
        with self._get_connection() as conn:
            conn.execute("""
                UPDATE incidents
                SET status = ?, updated_at = CURRENT_TIMESTAMP
                WHERE incident_id = ?
            """, (status, incident_id))
            logger.info(f"Updated incident {incident_id} status to {status}")

    def resolve_incident(
        self,
        incident_id: str,
        root_cause: Optional[str] = None
    ) -> None:
        """Mark an incident as resolved."""
        with self._get_connection() as conn:
            conn.execute("""
                UPDATE incidents
                SET status = 'resolved',
                    end_time = ?,
                    root_cause = COALESCE(?, root_cause),
                    updated_at = CURRENT_TIMESTAMP
                WHERE incident_id = ?
            """, (datetime.utcnow().isoformat(), root_cause, incident_id))
            logger.info(f"Resolved incident: {incident_id}")

    def _row_to_incident(self, row: Dict[str, Any]) -> Incident:
        """Convert a database row to an Incident."""
        return Incident.from_dict({
            'incident_id': row['incident_id'],
            'failed_node_id': row['failed_node_id'],
            'target_type': row['target_type'],
            'failure_type': row['failure_type'],
            'severity': row['severity'],
            'status': row['status'],
            'start_time': row['start_time'],
            'end_time': row['end_time'],
            'root_cause': row['root_cause'],
            'affected_nodes': json.loads(row['affected_nodes']) if row['affected_nodes'] else [],
            'affected_links': json.loads(row['affected_links']) if row['affected_links'] else [],
            'affected_regions': json.loads(row['affected_regions']) if row['affected_regions'] else [],
            'notes': json.loads(row['notes']) if row['notes'] else []
        })

    # ==================== Impact Analysis Operations ====================

    def save_impact_analysis(self, report: ImpactReport) -> None:
        """Save an impact analysis report."""
        with self._get_connection() as conn:
            conn.execute("""
                INSERT OR REPLACE INTO impact_analysis
                (analysis_id, incident_id, affected_customers_count, affected_regions,
                 revenue_loss_per_hour, total_projected_loss, ettr_hours,
                 redundancy_available, impact_details, recommendations)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                report.analysis_id,
                report.incident_id,
                report.affected_customers_count,
                json.dumps(report.affected_regions),
                report.revenue_loss_per_hour,
                report.total_projected_loss,
                report.ettr_hours,
                1 if report.redundancy_available else 0,
                json.dumps(report.impact_details.to_dict()) if report.impact_details else None,
                json.dumps(report.recommendations)
            ))
            logger.info(f"Saved impact analysis: {report.analysis_id}")

    def get_impact_analysis(self, analysis_id: str) -> Optional[ImpactReport]:
        """Get an impact analysis by ID."""
        with self._get_connection() as conn:
            row = conn.execute(
                "SELECT * FROM impact_analysis WHERE analysis_id = ?",
                (analysis_id,)
            ).fetchone()

            if row:
                return self._row_to_impact_report(dict(row))
            return None

    def get_impact_analysis_by_incident(self, incident_id: str) -> Optional[ImpactReport]:
        """Get impact analysis for a specific incident."""
        with self._get_connection() as conn:
            row = conn.execute(
                "SELECT * FROM impact_analysis WHERE incident_id = ? ORDER BY created_at DESC LIMIT 1",
                (incident_id,)
            ).fetchone()

            if row:
                return self._row_to_impact_report(dict(row))
            return None

    def get_all_impact_analyses(self, limit: int = 100) -> List[ImpactReport]:
        """Get all impact analyses, ordered by creation time."""
        with self._get_connection() as conn:
            rows = conn.execute(
                "SELECT * FROM impact_analysis ORDER BY created_at DESC LIMIT ?",
                (limit,)
            ).fetchall()
            return [self._row_to_impact_report(dict(row)) for row in rows]

    def _row_to_impact_report(self, row: Dict[str, Any]) -> ImpactReport:
        """Convert a database row to an ImpactReport."""
        return ImpactReport(
            analysis_id=row['analysis_id'],
            incident_id=row['incident_id'],
            affected_customers_count=row['affected_customers_count'],
            affected_regions=json.loads(row['affected_regions']) if row['affected_regions'] else [],
            revenue_loss_per_hour=row['revenue_loss_per_hour'],
            total_projected_loss=row['total_projected_loss'],
            ettr_hours=row['ettr_hours'],
            redundancy_available=bool(row['redundancy_available']),
            recommendations=json.loads(row['recommendations']) if row['recommendations'] else []
        )

    # ==================== Statistics ====================

    def get_incident_statistics(self) -> Dict[str, Any]:
        """Get overall incident statistics."""
        with self._get_connection() as conn:
            stats = {
                'total_incidents': conn.execute("SELECT COUNT(*) FROM incidents").fetchone()[0],
                'active_incidents': conn.execute(
                    "SELECT COUNT(*) FROM incidents WHERE status IN ('active', 'investigating', 'identified')"
                ).fetchone()[0],
                'resolved_incidents': conn.execute(
                    "SELECT COUNT(*) FROM incidents WHERE status IN ('resolved', 'closed')"
                ).fetchone()[0],
                'by_severity': {},
                'by_failure_type': {},
                'total_revenue_impact': conn.execute(
                    "SELECT COALESCE(SUM(total_projected_loss), 0) FROM impact_analysis"
                ).fetchone()[0],
                'avg_ettr_hours': conn.execute(
                    "SELECT COALESCE(AVG(ettr_hours), 0) FROM impact_analysis"
                ).fetchone()[0]
            }

            # By severity
            severity_rows = conn.execute("""
                SELECT severity, COUNT(*) as count
                FROM incidents GROUP BY severity
            """).fetchall()
            for row in severity_rows:
                stats['by_severity'][row['severity']] = row['count']

            # By failure type
            type_rows = conn.execute("""
                SELECT failure_type, COUNT(*) as count
                FROM incidents GROUP BY failure_type
            """).fetchall()
            for row in type_rows:
                stats['by_failure_type'][row['failure_type']] = row['count']

            return stats

    def delete_incident(self, incident_id: str) -> bool:
        """Delete an incident and its associated impact analysis."""
        with self._get_connection() as conn:
            # Delete impact analysis first
            conn.execute(
                "DELETE FROM impact_analysis WHERE incident_id = ?",
                (incident_id,)
            )
            # Delete incident
            result = conn.execute(
                "DELETE FROM incidents WHERE incident_id = ?",
                (incident_id,)
            )
            deleted = result.rowcount > 0
            if deleted:
                logger.info(f"Deleted incident: {incident_id}")
            return deleted
