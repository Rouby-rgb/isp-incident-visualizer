"""
Utility modules for the ISP Incident Impact Visualizer.

This package contains helper utilities including:
- Custom exceptions for domain-specific error handling
- Input validation functions
- Data formatting utilities
- Logging configuration
"""

from .exceptions import (
    ISPVisualizerException,
    NodeNotFoundException,
    LinkNotFoundException,
    InvalidTopologyException,
    SimulationException,
    ValidationException
)

from .validators import (
    validate_node_id,
    validate_topology_structure,
    validate_simulation_request
)

from .formatters import (
    format_currency,
    format_percentage,
    format_duration,
    format_customer_count
)

__all__ = [
    # Exceptions
    'ISPVisualizerException',
    'NodeNotFoundException',
    'LinkNotFoundException',
    'InvalidTopologyException',
    'SimulationException',
    'ValidationException',
    # Validators
    'validate_node_id',
    'validate_topology_structure',
    'validate_simulation_request',
    # Formatters
    'format_currency',
    'format_percentage',
    'format_duration',
    'format_customer_count',
]
