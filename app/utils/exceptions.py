"""
Custom Exceptions for ISP Incident Impact Visualizer

This module defines domain-specific exceptions that provide meaningful
error handling throughout the application.
"""

from typing import Optional, Any


class ISPVisualizerException(Exception):
    """
    Base exception class for all ISP Visualizer exceptions.

    All custom exceptions inherit from this class to allow for
    catch-all exception handling when needed.
    """

    def __init__(self, message: str, code: Optional[str] = None, details: Optional[Any] = None):
        """
        Initialize the exception.

        Args:
            message: Human-readable error message.
            code: Machine-readable error code for API responses.
            details: Additional context about the error.
        """
        super().__init__(message)
        self.message = message
        self.code = code or 'ISP_VISUALIZER_ERROR'
        self.details = details

    def to_dict(self) -> dict:
        """Convert exception to dictionary for JSON serialization."""
        result = {
            'error': self.message,
            'code': self.code
        }
        if self.details:
            result['details'] = self.details
        return result


class NodeNotFoundException(ISPVisualizerException):
    """Raised when a requested network node cannot be found."""

    def __init__(self, node_id: str, message: Optional[str] = None):
        """
        Initialize the exception.

        Args:
            node_id: The ID of the node that was not found.
            message: Optional custom error message.
        """
        self.node_id = node_id
        default_message = f"Network node '{node_id}' not found in topology"
        super().__init__(
            message=message or default_message,
            code='NODE_NOT_FOUND',
            details={'node_id': node_id}
        )


class LinkNotFoundException(ISPVisualizerException):
    """Raised when a requested network link cannot be found."""

    def __init__(self, link_id: str, message: Optional[str] = None):
        """
        Initialize the exception.

        Args:
            link_id: The ID of the link that was not found.
            message: Optional custom error message.
        """
        self.link_id = link_id
        default_message = f"Network link '{link_id}' not found in topology"
        super().__init__(
            message=message or default_message,
            code='LINK_NOT_FOUND',
            details={'link_id': link_id}
        )


class InvalidTopologyException(ISPVisualizerException):
    """Raised when the network topology data is invalid or malformed."""

    def __init__(self, message: str, validation_errors: Optional[list] = None):
        """
        Initialize the exception.

        Args:
            message: Description of the topology validation failure.
            validation_errors: List of specific validation error messages.
        """
        self.validation_errors = validation_errors or []
        super().__init__(
            message=message,
            code='INVALID_TOPOLOGY',
            details={'validation_errors': self.validation_errors}
        )


class SimulationException(ISPVisualizerException):
    """Raised when a failure simulation cannot be completed."""

    def __init__(self, message: str, simulation_params: Optional[dict] = None):
        """
        Initialize the exception.

        Args:
            message: Description of what went wrong in the simulation.
            simulation_params: The parameters that were used in the failed simulation.
        """
        self.simulation_params = simulation_params
        super().__init__(
            message=message,
            code='SIMULATION_ERROR',
            details={'simulation_params': simulation_params}
        )


class ValidationException(ISPVisualizerException):
    """Raised when input validation fails."""

    def __init__(self, message: str, field: Optional[str] = None, value: Optional[Any] = None):
        """
        Initialize the exception.

        Args:
            message: Description of the validation failure.
            field: The field that failed validation.
            value: The invalid value that was provided.
        """
        self.field = field
        self.value = value
        details = {}
        if field:
            details['field'] = field
        if value is not None:
            details['value'] = str(value)

        super().__init__(
            message=message,
            code='VALIDATION_ERROR',
            details=details if details else None
        )


class RedundancyAnalysisException(ISPVisualizerException):
    """Raised when redundancy path analysis fails."""

    def __init__(self, message: str, source_node: Optional[str] = None, target_node: Optional[str] = None):
        """
        Initialize the exception.

        Args:
            message: Description of the analysis failure.
            source_node: The source node in the path analysis.
            target_node: The target node in the path analysis.
        """
        super().__init__(
            message=message,
            code='REDUNDANCY_ANALYSIS_ERROR',
            details={
                'source_node': source_node,
                'target_node': target_node
            }
        )


class DatabaseException(ISPVisualizerException):
    """Raised when database operations fail."""

    def __init__(self, message: str, operation: Optional[str] = None):
        """
        Initialize the exception.

        Args:
            message: Description of the database error.
            operation: The database operation that failed.
        """
        super().__init__(
            message=message,
            code='DATABASE_ERROR',
            details={'operation': operation}
        )
