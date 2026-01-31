"""
ISP Incident Impact Visualizer - Flask Application Factory

This module contains the application factory function that creates and
configures the Flask application instance with all necessary extensions,
blueprints, and middleware.
"""

from flask import Flask
from flask_cors import CORS
import logging
import os
from pathlib import Path
from typing import Type

from .config import Config


def create_app(config_class: Type[Config] = Config) -> Flask:
    """
    Application factory function.

    Creates and configures the Flask application with:
    - Configuration from the provided config class
    - CORS support for API endpoints
    - Blueprint registration for modular routing
    - Database initialization
    - Logging setup

    Args:
        config_class: Configuration class to use for app settings.

    Returns:
        Configured Flask application instance.
    """
    app = Flask(
        __name__,
        template_folder='../templates',
        static_folder='static'
    )

    # Load configuration
    app.config.from_object(config_class)

    # Initialize extensions
    CORS(app, resources={r"/api/*": {"origins": "*"}})

    # Setup logging
    _configure_logging(app)

    # Ensure required directories exist
    _ensure_directories(app)

    # Register blueprints
    _register_blueprints(app)

    # Initialize database
    _init_database(app)

    # Register error handlers
    _register_error_handlers(app)

    app.logger.info("ISP Incident Impact Visualizer initialized successfully")

    return app


def _configure_logging(app: Flask) -> None:
    """Configure application logging."""
    log_level = getattr(logging, app.config.get('LOG_LEVEL', 'DEBUG'))

    # Configure root logger
    logging.basicConfig(
        level=log_level,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )

    # Set Flask app logger level
    app.logger.setLevel(log_level)


def _ensure_directories(app: Flask) -> None:
    """Ensure required directories exist."""
    base_path = Path(app.root_path).parent

    directories = [
        base_path / 'data',
        base_path / 'logs',
    ]

    for directory in directories:
        directory.mkdir(parents=True, exist_ok=True)


def _register_blueprints(app: Flask) -> None:
    """Register all application blueprints."""
    from .routes.topology_routes import topology_bp
    from .routes.simulation_routes import simulation_bp
    from .routes.impact_routes import impact_bp
    from .routes.dashboard_routes import dashboard_bp

    # API blueprints
    app.register_blueprint(topology_bp, url_prefix='/api')
    app.register_blueprint(simulation_bp, url_prefix='/api')
    app.register_blueprint(impact_bp, url_prefix='/api')
    app.register_blueprint(dashboard_bp)


def _init_database(app: Flask) -> None:
    """Initialize the database connection and create tables if needed."""
    from .services.topology_service import TopologyService
    from .repositories.node_repository import NodeRepository

    # Initialize database schema
    db_path = Path(app.root_path).parent / 'data' / 'isp_network.db'

    with app.app_context():
        app.config['DATABASE_PATH'] = str(db_path)

        # Create tables if they don't exist
        node_repo = NodeRepository(str(db_path))
        node_repo.initialize_schema()

        # Load topology if database is empty
        topology_path = Path(app.root_path).parent / 'data' / 'topology.json'
        if topology_path.exists():
            topology_service = TopologyService(str(db_path), str(topology_path))
            if not node_repo.get_all_nodes():
                app.logger.info("Loading network topology from JSON...")
                topology_service.load_topology()
                app.logger.info("Network topology loaded successfully")


def _register_error_handlers(app: Flask) -> None:
    """Register custom error handlers."""
    from .utils.exceptions import (
        NodeNotFoundException,
        InvalidTopologyException,
        SimulationException
    )

    @app.errorhandler(NodeNotFoundException)
    def handle_node_not_found(error):
        return {'error': str(error), 'code': 'NODE_NOT_FOUND'}, 404

    @app.errorhandler(InvalidTopologyException)
    def handle_invalid_topology(error):
        return {'error': str(error), 'code': 'INVALID_TOPOLOGY'}, 400

    @app.errorhandler(SimulationException)
    def handle_simulation_error(error):
        return {'error': str(error), 'code': 'SIMULATION_ERROR'}, 500

    @app.errorhandler(404)
    def handle_not_found(error):
        return {'error': 'Resource not found', 'code': 'NOT_FOUND'}, 404

    @app.errorhandler(500)
    def handle_internal_error(error):
        app.logger.error(f"Internal server error: {error}")
        return {'error': 'Internal server error', 'code': 'INTERNAL_ERROR'}, 500
