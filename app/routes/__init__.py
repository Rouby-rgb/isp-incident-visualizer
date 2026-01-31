"""
API Routes for ISP Incident Impact Visualizer

This package contains Flask blueprints that define the API endpoints
for topology management, failure simulation, impact analysis, and
dashboard functionality.
"""

from .topology_routes import topology_bp
from .simulation_routes import simulation_bp
from .impact_routes import impact_bp
from .dashboard_routes import dashboard_bp

__all__ = [
    'topology_bp',
    'simulation_bp',
    'impact_bp',
    'dashboard_bp',
]
