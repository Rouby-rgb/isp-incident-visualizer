"""
Data Formatting Utilities

This module provides formatting functions for consistent data presentation
across the application, including currency, percentages, and durations.
"""

from typing import Union
from decimal import Decimal, ROUND_HALF_UP


def format_currency(
    amount: Union[int, float, Decimal],
    currency_symbol: str = '$',
    decimal_places: int = 2
) -> str:
    """
    Format a numeric value as currency.

    Args:
        amount: The monetary amount to format.
        currency_symbol: Currency symbol to prepend.
        decimal_places: Number of decimal places to show.

    Returns:
        Formatted currency string (e.g., "$1,234.56").
    """
    if amount is None:
        return f"{currency_symbol}0.00"

    try:
        # Convert to Decimal for precise formatting
        decimal_amount = Decimal(str(amount))
        quantize_str = '0.' + '0' * decimal_places
        rounded = decimal_amount.quantize(Decimal(quantize_str), rounding=ROUND_HALF_UP)

        # Format with thousands separator
        formatted = f"{rounded:,.{decimal_places}f}"
        return f"{currency_symbol}{formatted}"
    except (ValueError, TypeError):
        return f"{currency_symbol}0.00"


def format_percentage(
    value: Union[int, float],
    decimal_places: int = 2,
    include_sign: bool = False
) -> str:
    """
    Format a numeric value as a percentage.

    Args:
        value: The percentage value (e.g., 99.5 for 99.5%).
        decimal_places: Number of decimal places to show.
        include_sign: Whether to include + sign for positive values.

    Returns:
        Formatted percentage string (e.g., "99.50%").
    """
    if value is None:
        return "0.00%"

    try:
        formatted = f"{float(value):.{decimal_places}f}%"
        if include_sign and value > 0:
            formatted = f"+{formatted}"
        return formatted
    except (ValueError, TypeError):
        return "0.00%"


def format_duration(
    hours: Union[int, float],
    include_minutes: bool = True,
    verbose: bool = False
) -> str:
    """
    Format a duration in hours to a human-readable string.

    Args:
        hours: Duration in hours (can be fractional).
        include_minutes: Whether to break down into hours and minutes.
        verbose: Use verbose format (e.g., "4 hours 30 minutes" vs "4h 30m").

    Returns:
        Formatted duration string.
    """
    if hours is None or hours < 0:
        return "0h" if not verbose else "0 hours"

    try:
        hours_float = float(hours)

        if not include_minutes:
            if verbose:
                return f"{hours_float:.1f} hours"
            return f"{hours_float:.1f}h"

        whole_hours = int(hours_float)
        minutes = int((hours_float - whole_hours) * 60)

        if verbose:
            if whole_hours == 0:
                return f"{minutes} minutes" if minutes != 1 else "1 minute"
            elif minutes == 0:
                return f"{whole_hours} hours" if whole_hours != 1 else "1 hour"
            else:
                hour_word = "hour" if whole_hours == 1 else "hours"
                min_word = "minute" if minutes == 1 else "minutes"
                return f"{whole_hours} {hour_word} {minutes} {min_word}"
        else:
            if whole_hours == 0:
                return f"{minutes}m"
            elif minutes == 0:
                return f"{whole_hours}h"
            else:
                return f"{whole_hours}h {minutes}m"

    except (ValueError, TypeError):
        return "0h" if not verbose else "0 hours"


def format_customer_count(count: Union[int, float], abbreviated: bool = True) -> str:
    """
    Format a customer count with appropriate abbreviations.

    Args:
        count: Number of customers.
        abbreviated: Whether to use K/M abbreviations for large numbers.

    Returns:
        Formatted customer count string.
    """
    if count is None:
        return "0"

    try:
        count_int = int(count)

        if not abbreviated:
            return f"{count_int:,}"

        if count_int >= 1_000_000:
            return f"{count_int / 1_000_000:.1f}M"
        elif count_int >= 1_000:
            return f"{count_int / 1_000:.1f}K"
        else:
            return str(count_int)

    except (ValueError, TypeError):
        return "0"


def format_bandwidth(gbps: Union[int, float]) -> str:
    """
    Format bandwidth capacity to appropriate units.

    Args:
        gbps: Bandwidth in Gbps.

    Returns:
        Formatted bandwidth string with appropriate unit.
    """
    if gbps is None or gbps <= 0:
        return "0 Gbps"

    try:
        gbps_float = float(gbps)

        if gbps_float >= 1000:
            return f"{gbps_float / 1000:.1f} Tbps"
        elif gbps_float < 1:
            return f"{gbps_float * 1000:.0f} Mbps"
        else:
            return f"{gbps_float:.1f} Gbps"

    except (ValueError, TypeError):
        return "0 Gbps"


def format_timestamp(timestamp: str, format_style: str = 'short') -> str:
    """
    Format an ISO timestamp to a display-friendly format.

    Args:
        timestamp: ISO format timestamp string.
        format_style: 'short', 'medium', or 'long'.

    Returns:
        Formatted timestamp string.
    """
    from datetime import datetime

    if not timestamp:
        return "N/A"

    try:
        dt = datetime.fromisoformat(timestamp.replace('Z', '+00:00'))

        if format_style == 'short':
            return dt.strftime('%Y-%m-%d %H:%M')
        elif format_style == 'medium':
            return dt.strftime('%b %d, %Y %H:%M:%S')
        else:  # long
            return dt.strftime('%B %d, %Y at %H:%M:%S %Z')

    except (ValueError, AttributeError):
        return str(timestamp)


def format_node_status(status: str) -> dict:
    """
    Format node status to include display properties.

    Args:
        status: Status code ('operational', 'degraded', 'failed', 'affected').

    Returns:
        Dictionary with display properties (label, color, icon).
    """
    status_map = {
        'operational': {
            'label': 'Operational',
            'color': '#28a745',
            'icon': 'check-circle',
            'severity': 0
        },
        'degraded': {
            'label': 'Degraded',
            'color': '#ffc107',
            'icon': 'exclamation-triangle',
            'severity': 1
        },
        'affected': {
            'label': 'Affected',
            'color': '#fd7e14',
            'icon': 'exclamation-circle',
            'severity': 2
        },
        'failed': {
            'label': 'Failed',
            'color': '#dc3545',
            'icon': 'times-circle',
            'severity': 3
        }
    }

    return status_map.get(status.lower(), status_map['operational'])


def format_impact_summary(impact_data: dict) -> str:
    """
    Format impact analysis data into a human-readable summary.

    Args:
        impact_data: Dictionary containing impact analysis results.

    Returns:
        Formatted summary string.
    """
    lines = []

    if 'affected_customers' in impact_data:
        lines.append(f"Affected Customers: {format_customer_count(impact_data['affected_customers'])}")

    if 'revenue_loss_per_hour' in impact_data:
        lines.append(f"Revenue Impact: {format_currency(impact_data['revenue_loss_per_hour'])}/hour")

    if 'estimated_restoration_hours' in impact_data:
        lines.append(f"Est. Restoration: {format_duration(impact_data['estimated_restoration_hours'], verbose=True)}")

    if 'affected_regions' in impact_data:
        regions = impact_data['affected_regions']
        if isinstance(regions, list):
            lines.append(f"Affected Regions: {len(regions)}")

    return '\n'.join(lines) if lines else "No impact data available"
