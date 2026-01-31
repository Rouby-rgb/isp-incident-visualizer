"""
Customer Repository

Data access layer for customer data and aggregated statistics.
"""

import sqlite3
from typing import List, Optional, Dict, Any
from contextlib import contextmanager

from ..models import Customer, CustomerSummary
from ..utils.exceptions import DatabaseException
from ..utils.logger import get_logger

logger = get_logger('customer_repository')


class CustomerRepository:
    """
    Repository for managing customer data in SQLite.

    Provides operations for customer CRUD and aggregated statistics
    used in impact analysis.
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

    def save_customer(self, customer: Customer) -> None:
        """Save or update a customer."""
        with self._get_connection() as conn:
            conn.execute("""
                INSERT OR REPLACE INTO customers
                (customer_id, access_node_id, service_tier, monthly_revenue, status, region_id)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (
                customer.customer_id,
                customer.access_node_id,
                customer.service_tier,
                customer.monthly_revenue,
                customer.status.value,
                customer.region_id
            ))

    def get_customer(self, customer_id: str) -> Optional[Customer]:
        """Get a customer by ID."""
        with self._get_connection() as conn:
            row = conn.execute(
                "SELECT * FROM customers WHERE customer_id = ?",
                (customer_id,)
            ).fetchone()

            if row:
                return Customer.from_dict(dict(row))
            return None

    def get_customers_by_node(self, node_id: str) -> List[Customer]:
        """Get all customers connected to a specific access node."""
        with self._get_connection() as conn:
            rows = conn.execute(
                "SELECT * FROM customers WHERE access_node_id = ? AND status = 'active'",
                (node_id,)
            ).fetchall()
            return [Customer.from_dict(dict(row)) for row in rows]

    def get_customers_by_tier(self, tier_name: str) -> List[Customer]:
        """Get all customers with a specific service tier."""
        with self._get_connection() as conn:
            rows = conn.execute(
                "SELECT * FROM customers WHERE service_tier = ? AND status = 'active'",
                (tier_name,)
            ).fetchall()
            return [Customer.from_dict(dict(row)) for row in rows]

    def get_customers_by_region(self, region_id: str) -> List[Customer]:
        """Get all customers in a specific region."""
        with self._get_connection() as conn:
            rows = conn.execute(
                "SELECT * FROM customers WHERE region_id = ? AND status = 'active'",
                (region_id,)
            ).fetchall()
            return [Customer.from_dict(dict(row)) for row in rows]

    def count_customers_by_node(self, node_id: str) -> int:
        """Count active customers on a specific node."""
        with self._get_connection() as conn:
            result = conn.execute(
                "SELECT COUNT(*) FROM customers WHERE access_node_id = ? AND status = 'active'",
                (node_id,)
            ).fetchone()
            return result[0] if result else 0

    def get_customer_summary_by_nodes(self, node_ids: List[str]) -> CustomerSummary:
        """
        Get aggregated customer statistics for a list of access nodes.

        This method uses the service_distribution from nodes for efficiency
        rather than querying individual customers.

        Args:
            node_ids: List of access node IDs to aggregate.

        Returns:
            CustomerSummary with aggregated statistics.
        """
        if not node_ids:
            return CustomerSummary()

        with self._get_connection() as conn:
            # Get service tier revenue information
            tier_revenue = {}
            tier_rows = conn.execute("SELECT tier_name, monthly_revenue FROM service_tiers").fetchall()
            for row in tier_rows:
                tier_revenue[row['tier_name']] = row['monthly_revenue']

            # Get customer counts from nodes' service_distribution
            import json
            summary = CustomerSummary()

            placeholders = ','.join('?' * len(node_ids))
            rows = conn.execute(f"""
                SELECT service_distribution, connected_customers
                FROM nodes
                WHERE node_id IN ({placeholders}) AND node_type = 'access'
            """, node_ids).fetchall()

            for row in rows:
                if row['service_distribution']:
                    dist = json.loads(row['service_distribution'])
                    for tier, count in dist.items():
                        if tier in tier_revenue:
                            summary.add_tier_count(tier, count, tier_revenue[tier])
                elif row['connected_customers']:
                    # If no distribution, assume bronze tier
                    summary.add_tier_count('bronze', row['connected_customers'], tier_revenue.get('bronze', 25.0))

            return summary

    def get_revenue_by_nodes(self, node_ids: List[str]) -> Dict[str, float]:
        """
        Calculate revenue breakdown by tier for affected nodes.

        Args:
            node_ids: List of access node IDs.

        Returns:
            Dictionary with tier names as keys and hourly revenue as values.
        """
        summary = self.get_customer_summary_by_nodes(node_ids)

        with self._get_connection() as conn:
            tier_rows = conn.execute("SELECT tier_name, monthly_revenue FROM service_tiers").fetchall()
            tier_revenue = {row['tier_name']: row['monthly_revenue'] for row in tier_rows}

        hours_per_month = 730
        revenue_by_tier = {
            'bronze': (summary.bronze_count * tier_revenue.get('bronze', 25.0)) / hours_per_month,
            'silver': (summary.silver_count * tier_revenue.get('silver', 50.0)) / hours_per_month,
            'gold': (summary.gold_count * tier_revenue.get('gold', 100.0)) / hours_per_month,
            'platinum': (summary.platinum_count * tier_revenue.get('platinum', 500.0)) / hours_per_month
        }

        return revenue_by_tier

    def get_total_customer_count(self) -> int:
        """Get total number of active customers."""
        with self._get_connection() as conn:
            result = conn.execute(
                "SELECT COUNT(*) FROM customers WHERE status = 'active'"
            ).fetchone()
            return result[0] if result else 0

    def get_customer_statistics(self) -> Dict[str, Any]:
        """Get overall customer statistics."""
        with self._get_connection() as conn:
            stats = {
                'total': conn.execute("SELECT COUNT(*) FROM customers").fetchone()[0],
                'active': conn.execute("SELECT COUNT(*) FROM customers WHERE status = 'active'").fetchone()[0],
                'by_tier': {},
                'by_region': {},
                'total_monthly_revenue': conn.execute(
                    "SELECT COALESCE(SUM(monthly_revenue), 0) FROM customers WHERE status = 'active'"
                ).fetchone()[0]
            }

            # By tier
            tier_rows = conn.execute("""
                SELECT service_tier, COUNT(*) as count
                FROM customers WHERE status = 'active'
                GROUP BY service_tier
            """).fetchall()
            for row in tier_rows:
                stats['by_tier'][row['service_tier']] = row['count']

            # By region
            region_rows = conn.execute("""
                SELECT region_id, COUNT(*) as count
                FROM customers WHERE status = 'active' AND region_id IS NOT NULL
                GROUP BY region_id
            """).fetchall()
            for row in region_rows:
                stats['by_region'][row['region_id']] = row['count']

            return stats

    def bulk_insert_customers(self, customers: List[Dict[str, Any]]) -> int:
        """
        Bulk insert customers for initial data loading.

        Args:
            customers: List of customer dictionaries.

        Returns:
            Number of customers inserted.
        """
        with self._get_connection() as conn:
            conn.executemany("""
                INSERT OR IGNORE INTO customers
                (customer_id, access_node_id, service_tier, monthly_revenue, status, region_id)
                VALUES (:customer_id, :access_node_id, :service_tier, :monthly_revenue, :status, :region_id)
            """, customers)

            return len(customers)
