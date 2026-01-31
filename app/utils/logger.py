"""
Logging Configuration

This module provides centralized logging setup and custom loggers
for different components of the application.
"""

import logging
import sys
from pathlib import Path
from typing import Optional
from datetime import datetime


class ISPVisualizerLogger:
    """
    Custom logger class for the ISP Incident Impact Visualizer.

    Provides component-specific loggers with consistent formatting
    and optional file output.
    """

    _loggers: dict = {}
    _initialized: bool = False
    _log_dir: Optional[Path] = None

    @classmethod
    def initialize(cls, log_dir: Optional[Path] = None, log_level: str = 'DEBUG') -> None:
        """
        Initialize the logging system.

        Args:
            log_dir: Directory for log files. If None, logs only to console.
            log_level: Minimum log level (DEBUG, INFO, WARNING, ERROR, CRITICAL).
        """
        if cls._initialized:
            return

        cls._log_dir = log_dir
        if log_dir:
            log_dir.mkdir(parents=True, exist_ok=True)

        # Configure root logger
        root_logger = logging.getLogger()
        root_logger.setLevel(getattr(logging, log_level.upper()))

        # Remove existing handlers
        root_logger.handlers.clear()

        # Console handler with colored output
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(logging.DEBUG)
        console_formatter = ColoredFormatter(
            '%(asctime)s │ %(levelname)-8s │ %(name)-20s │ %(message)s',
            datefmt='%H:%M:%S'
        )
        console_handler.setFormatter(console_formatter)
        root_logger.addHandler(console_handler)

        # File handler if log directory specified
        if log_dir:
            log_file = log_dir / f"app_{datetime.now().strftime('%Y%m%d')}.log"
            file_handler = logging.FileHandler(log_file)
            file_handler.setLevel(logging.DEBUG)
            file_formatter = logging.Formatter(
                '%(asctime)s | %(levelname)-8s | %(name)-25s | %(funcName)-20s | %(message)s',
                datefmt='%Y-%m-%d %H:%M:%S'
            )
            file_handler.setFormatter(file_formatter)
            root_logger.addHandler(file_handler)

        cls._initialized = True

    @classmethod
    def get_logger(cls, name: str) -> logging.Logger:
        """
        Get or create a logger for a specific component.

        Args:
            name: Name of the component (e.g., 'topology_service', 'impact_analyzer').

        Returns:
            Configured logger instance.
        """
        if name not in cls._loggers:
            logger = logging.getLogger(f"isp_visualizer.{name}")
            cls._loggers[name] = logger

        return cls._loggers[name]


class ColoredFormatter(logging.Formatter):
    """Custom formatter with ANSI color codes for terminal output."""

    # ANSI color codes
    COLORS = {
        'DEBUG': '\033[36m',     # Cyan
        'INFO': '\033[32m',      # Green
        'WARNING': '\033[33m',   # Yellow
        'ERROR': '\033[31m',     # Red
        'CRITICAL': '\033[35m',  # Magenta
    }
    RESET = '\033[0m'

    def format(self, record: logging.LogRecord) -> str:
        """Format the log record with colors."""
        # Add color to the level name
        color = self.COLORS.get(record.levelname, '')
        record.levelname = f"{color}{record.levelname}{self.RESET}"

        return super().format(record)


# Convenience function to get loggers
def get_logger(name: str) -> logging.Logger:
    """
    Get a logger for the specified component.

    Args:
        name: Component name.

    Returns:
        Configured logger instance.
    """
    return ISPVisualizerLogger.get_logger(name)


# Pre-configured loggers for common components
topology_logger = get_logger('topology')
simulation_logger = get_logger('simulation')
impact_logger = get_logger('impact')
revenue_logger = get_logger('revenue')
api_logger = get_logger('api')
db_logger = get_logger('database')
