"""
Configuration Management

This module provides configuration classes for different environments
(development, testing, production) using a class-based approach.
"""

import os
from pathlib import Path
from typing import Optional


class Config:
    """Base configuration class with default settings."""

    # Base paths
    BASE_DIR: Path = Path(__file__).parent.parent
    DATA_DIR: Path = BASE_DIR / 'data'

    # Flask settings
    SECRET_KEY: str = os.getenv('SECRET_KEY', 'dev-secret-key-change-in-production')
    DEBUG: bool = False
    TESTING: bool = False

    # Database settings
    DATABASE_PATH: str = str(DATA_DIR / 'isp_network.db')
    SQLALCHEMY_TRACK_MODIFICATIONS: bool = False

    # API settings
    API_PREFIX: str = '/api'
    JSON_SORT_KEYS: bool = False
    JSONIFY_PRETTYPRINT_REGULAR: bool = True

    # Logging settings
    LOG_LEVEL: str = os.getenv('LOG_LEVEL', 'INFO')
    LOG_FILE: Optional[str] = os.getenv('LOG_FILE')

    # Simulation settings
    DEFAULT_SIMULATION_TIMEOUT_SECONDS: int = 30
    MAX_CASCADE_DEPTH: int = 10

    # Revenue calculation settings
    HOURS_PER_MONTH: float = 730.0  # Average hours in a month
    SLA_PENALTY_MULTIPLIER: float = 1.5  # Penalty multiplier for SLA breaches

    # ETTR (Estimated Time to Restore) base values in hours
    ETTR_BASE_VALUES: dict = {
        'core': 4.0,
        'aggregation': 2.0,
        'access': 1.0
    }

    # Failure severity multipliers for ETTR
    FAILURE_SEVERITY_MULTIPLIERS: dict = {
        'minor': 0.5,
        'moderate': 1.0,
        'major': 1.5,
        'critical': 2.0,
        'catastrophic': 3.0
    }

    # Time-of-day multipliers for ETTR (off-hours have longer restoration)
    TIME_OF_DAY_MULTIPLIERS: dict = {
        'business_hours': 1.0,  # 9 AM - 6 PM
        'evening': 1.25,         # 6 PM - 10 PM
        'night': 1.5,            # 10 PM - 6 AM
        'weekend': 1.35          # Weekends
    }


class DevelopmentConfig(Config):
    """Development environment configuration."""

    DEBUG: bool = True
    LOG_LEVEL: str = 'DEBUG'


class TestingConfig(Config):
    """Testing environment configuration."""

    TESTING: bool = True
    DEBUG: bool = True
    DATABASE_PATH: str = ':memory:'
    LOG_LEVEL: str = 'WARNING'


class ProductionConfig(Config):
    """Production environment configuration."""

    DEBUG: bool = False
    LOG_LEVEL: str = 'WARNING'

    # In production, require a strong secret key
    SECRET_KEY: str = os.getenv('SECRET_KEY', '')

    @classmethod
    def validate(cls) -> None:
        """Validate production configuration."""
        if not cls.SECRET_KEY or cls.SECRET_KEY == 'dev-secret-key-change-in-production':
            raise ValueError("Production requires a secure SECRET_KEY")


# Configuration mapping for easy access
config_by_name: dict = {
    'development': DevelopmentConfig,
    'testing': TestingConfig,
    'production': ProductionConfig,
    'default': DevelopmentConfig
}


def get_config(env_name: Optional[str] = None) -> type:
    """
    Get configuration class based on environment name.

    Args:
        env_name: Environment name ('development', 'testing', 'production').
                  If None, reads from FLASK_ENV environment variable.

    Returns:
        Configuration class for the specified environment.
    """
    if env_name is None:
        env_name = os.getenv('FLASK_ENV', 'development')

    return config_by_name.get(env_name, DevelopmentConfig)
