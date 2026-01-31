#!/usr/bin/env python3
"""
ISP Incident Impact Visualizer - Application Entry Point

This module serves as the main entry point for the Flask application.
It initializes the app, loads configuration, and starts the development server.
"""

import os
import sys
from pathlib import Path

# Add the project root to the path
sys.path.insert(0, str(Path(__file__).parent))

from app import create_app
from app.config import Config


def main() -> None:
    """Initialize and run the Flask application."""
    app = create_app(Config)

    # Get configuration from environment
    host = os.getenv('FLASK_HOST', '127.0.0.1')
    port = int(os.getenv('FLASK_PORT', 5000))
    debug = os.getenv('FLASK_DEBUG', '1') == '1'

    print(f"""
╔═══════════════════════════════════════════════════════════════════╗
║          ISP Incident Impact Visualizer                           ║
║          Network Failure Simulation & Analysis Platform           ║
╠═══════════════════════════════════════════════════════════════════╣
║  Server:  http://{host}:{port}                                    ║
║  Debug:   {debug}                                                     ║
║  API:     http://{host}:{port}/api                                ║
╚═══════════════════════════════════════════════════════════════════╝
    """)

    app.run(host=host, port=port, debug=debug)


if __name__ == '__main__':
    main()
