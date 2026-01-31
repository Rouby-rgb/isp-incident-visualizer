"""
Input Validation Utilities

This module provides validation functions for ensuring data integrity
and correctness throughout the application.
"""

import re
from typing import Any, Optional
from .exceptions import ValidationException, InvalidTopologyException


# Valid node types in the ISP network hierarchy
VALID_NODE_TYPES = {'core', 'aggregation', 'access'}

# Valid redundancy levels
VALID_REDUNDANCY_LEVELS = {'primary', 'secondary', 'dual-homed', 'single-homed', 'active-active'}

# Valid failure types for simulation
VALID_FAILURE_TYPES = {
    'hardware_failure',
    'software_failure',
    'power_outage',
    'fiber_cut',
    'configuration_error',
    'capacity_exceeded',
    'security_incident',
    'natural_disaster'
}

# Valid severity levels
VALID_SEVERITY_LEVELS = {'minor', 'moderate', 'major', 'critical', 'catastrophic'}

# Valid target types for simulation
VALID_TARGET_TYPES = {'node', 'link'}

# Regex patterns
NODE_ID_PATTERN = re.compile(r'^[A-Z]+-\d+$')
LINK_ID_PATTERN = re.compile(r'^L\d+$')
REGION_ID_PATTERN = re.compile(r'^R\d+$')


def validate_node_id(node_id: Any, raise_exception: bool = True) -> bool:
    """
    Validate a network node ID format.

    Expected formats:
    - CORE-01, CORE-02 (core nodes)
    - AGG-01, AGG-02 (aggregation nodes)
    - ACCESS-001, ACCESS-002 (access nodes)

    Args:
        node_id: The node ID to validate.
        raise_exception: If True, raises ValidationException on failure.

    Returns:
        True if valid, False otherwise (if raise_exception is False).

    Raises:
        ValidationException: If validation fails and raise_exception is True.
    """
    if not isinstance(node_id, str):
        if raise_exception:
            raise ValidationException(
                f"Node ID must be a string, got {type(node_id).__name__}",
                field='node_id',
                value=node_id
            )
        return False

    if not node_id or len(node_id) > 50:
        if raise_exception:
            raise ValidationException(
                "Node ID must be between 1 and 50 characters",
                field='node_id',
                value=node_id
            )
        return False

    if not NODE_ID_PATTERN.match(node_id):
        if raise_exception:
            raise ValidationException(
                f"Invalid node ID format: '{node_id}'. Expected format: PREFIX-NUMBER (e.g., CORE-01, AGG-01, ACCESS-001)",
                field='node_id',
                value=node_id
            )
        return False

    return True


def validate_link_id(link_id: Any, raise_exception: bool = True) -> bool:
    """
    Validate a network link ID format.

    Expected format: L001, L002, etc.

    Args:
        link_id: The link ID to validate.
        raise_exception: If True, raises ValidationException on failure.

    Returns:
        True if valid, False otherwise.
    """
    if not isinstance(link_id, str):
        if raise_exception:
            raise ValidationException(
                f"Link ID must be a string, got {type(link_id).__name__}",
                field='link_id',
                value=link_id
            )
        return False

    if not LINK_ID_PATTERN.match(link_id):
        if raise_exception:
            raise ValidationException(
                f"Invalid link ID format: '{link_id}'. Expected format: LNNN (e.g., L001)",
                field='link_id',
                value=link_id
            )
        return False

    return True


def validate_simulation_request(request_data: dict) -> dict:
    """
    Validate a failure simulation request payload.

    Args:
        request_data: The request body containing simulation parameters.

    Returns:
        Validated and normalized request data.

    Raises:
        ValidationException: If any validation fails.
    """
    if not isinstance(request_data, dict):
        raise ValidationException("Request body must be a JSON object")

    # Validate required fields
    required_fields = ['target_id', 'target_type', 'failure_type']
    for field in required_fields:
        if field not in request_data:
            raise ValidationException(f"Missing required field: {field}", field=field)

    # Validate target_type
    target_type = request_data.get('target_type', '').lower()
    if target_type not in VALID_TARGET_TYPES:
        raise ValidationException(
            f"Invalid target_type: '{target_type}'. Must be one of: {', '.join(VALID_TARGET_TYPES)}",
            field='target_type',
            value=target_type
        )

    # Validate target_id based on target_type
    target_id = request_data.get('target_id')
    if target_type == 'node':
        validate_node_id(target_id)
    elif target_type == 'link':
        validate_link_id(target_id)

    # Validate failure_type
    failure_type = request_data.get('failure_type', '').lower()
    if failure_type not in VALID_FAILURE_TYPES:
        raise ValidationException(
            f"Invalid failure_type: '{failure_type}'. Must be one of: {', '.join(VALID_FAILURE_TYPES)}",
            field='failure_type',
            value=failure_type
        )

    # Validate severity (optional, defaults to 'major')
    severity = request_data.get('severity', 'major').lower()
    if severity not in VALID_SEVERITY_LEVELS:
        raise ValidationException(
            f"Invalid severity: '{severity}'. Must be one of: {', '.join(VALID_SEVERITY_LEVELS)}",
            field='severity',
            value=severity
        )

    # Return normalized data
    return {
        'target_id': target_id,
        'target_type': target_type,
        'failure_type': failure_type,
        'severity': severity
    }


def validate_topology_structure(topology: dict) -> list:
    """
    Validate the structure and integrity of a network topology definition.

    Args:
        topology: The topology dictionary to validate.

    Returns:
        List of validation errors (empty if valid).

    Raises:
        InvalidTopologyException: If critical validation errors are found.
    """
    errors = []

    # Check required top-level keys
    required_keys = ['network_name', 'nodes', 'links', 'regions', 'service_tiers']
    for key in required_keys:
        if key not in topology:
            errors.append(f"Missing required key: '{key}'")

    if errors:
        raise InvalidTopologyException(
            "Topology missing required sections",
            validation_errors=errors
        )

    # Validate regions
    region_ids = set()
    for region in topology.get('regions', []):
        if 'region_id' not in region:
            errors.append("Region missing 'region_id'")
        else:
            region_ids.add(region['region_id'])

    # Validate nodes
    node_ids = set()
    for node in topology.get('nodes', []):
        node_errors = _validate_node(node, region_ids)
        errors.extend(node_errors)
        if 'node_id' in node:
            if node['node_id'] in node_ids:
                errors.append(f"Duplicate node_id: '{node['node_id']}'")
            node_ids.add(node['node_id'])

    # Validate links
    for link in topology.get('links', []):
        link_errors = _validate_link(link, node_ids)
        errors.extend(link_errors)

    # Validate service tiers
    tier_names = set()
    for tier in topology.get('service_tiers', []):
        if 'tier_name' not in tier:
            errors.append("Service tier missing 'tier_name'")
        else:
            if tier['tier_name'] in tier_names:
                errors.append(f"Duplicate tier_name: '{tier['tier_name']}'")
            tier_names.add(tier['tier_name'])

    if errors:
        raise InvalidTopologyException(
            f"Topology validation failed with {len(errors)} error(s)",
            validation_errors=errors
        )

    return errors


def _validate_node(node: dict, valid_region_ids: set) -> list:
    """Validate a single node definition."""
    errors = []
    node_id = node.get('node_id', 'unknown')

    required_fields = ['node_id', 'node_type', 'node_name', 'region_id']
    for field in required_fields:
        if field not in node:
            errors.append(f"Node '{node_id}' missing required field: '{field}'")

    # Validate node_type
    node_type = node.get('node_type', '')
    if node_type and node_type not in VALID_NODE_TYPES:
        errors.append(f"Node '{node_id}' has invalid node_type: '{node_type}'")

    # Validate region reference
    region_id = node.get('region_id', '')
    if region_id and region_id not in valid_region_ids:
        errors.append(f"Node '{node_id}' references non-existent region: '{region_id}'")

    # Validate capacity
    capacity = node.get('capacity_gbps')
    if capacity is not None and (not isinstance(capacity, (int, float)) or capacity <= 0):
        errors.append(f"Node '{node_id}' has invalid capacity_gbps: {capacity}")

    return errors


def _validate_link(link: dict, valid_node_ids: set) -> list:
    """Validate a single link definition."""
    errors = []
    link_id = link.get('link_id', 'unknown')

    required_fields = ['link_id', 'source_node', 'target_node']
    for field in required_fields:
        if field not in link:
            errors.append(f"Link '{link_id}' missing required field: '{field}'")

    # Validate node references
    source = link.get('source_node', '')
    target = link.get('target_node', '')

    if source and source not in valid_node_ids:
        errors.append(f"Link '{link_id}' references non-existent source_node: '{source}'")
    if target and target not in valid_node_ids:
        errors.append(f"Link '{link_id}' references non-existent target_node: '{target}'")

    # Validate bandwidth
    bandwidth = link.get('bandwidth_gbps')
    if bandwidth is not None and (not isinstance(bandwidth, (int, float)) or bandwidth <= 0):
        errors.append(f"Link '{link_id}' has invalid bandwidth_gbps: {bandwidth}")

    return errors


def validate_coordinates(lat: Any, lon: Any) -> tuple:
    """
    Validate geographic coordinates.

    Args:
        lat: Latitude value.
        lon: Longitude value.

    Returns:
        Tuple of (lat, lon) as floats.

    Raises:
        ValidationException: If coordinates are invalid.
    """
    try:
        lat_float = float(lat)
        lon_float = float(lon)
    except (TypeError, ValueError):
        raise ValidationException(
            f"Invalid coordinates: lat={lat}, lon={lon}. Must be numeric values."
        )

    if not -90 <= lat_float <= 90:
        raise ValidationException(
            f"Invalid latitude: {lat_float}. Must be between -90 and 90."
        )

    if not -180 <= lon_float <= 180:
        raise ValidationException(
            f"Invalid longitude: {lon_float}. Must be between -180 and 180."
        )

    return (lat_float, lon_float)
