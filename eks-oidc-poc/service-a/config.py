"""Configuration module for Service A.

This module handles loading and validating configuration from environment variables.
"""

import os
from dataclasses import dataclass
from typing import Optional


@dataclass
class AppConfig:
    """Application configuration loaded from environment variables.
    
    Attributes:
        service_b_url: URL of Service B to call
        oidc_audience: Expected audience claim in OIDC tokens
        token_path: Path to the projected OIDC token file
        log_level: Logging level (DEBUG, INFO, WARNING, ERROR)
        token_refresh_threshold: Seconds before expiry to consider token stale
        http_timeout: HTTP request timeout in seconds
        port: Port for the Flask application to listen on
    """
    service_b_url: str
    oidc_audience: str
    token_path: str = "/var/run/secrets/tokens/oidc-token"
    log_level: str = "INFO"
    token_refresh_threshold: int = 300  # 5 minutes
    http_timeout: int = 10
    port: int = 8080

    def __post_init__(self):
        """Validate configuration after initialization."""
        # Validate log level
        valid_log_levels = ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]
        if self.log_level.upper() not in valid_log_levels:
            raise InvalidConfigError(
                f"Invalid LOG_LEVEL: {self.log_level}. "
                f"Must be one of {valid_log_levels}"
            )
        self.log_level = self.log_level.upper()
        
        # Validate numeric values
        if self.token_refresh_threshold < 0:
            raise InvalidConfigError(
                f"TOKEN_REFRESH_THRESHOLD must be non-negative, got {self.token_refresh_threshold}"
            )
        
        if self.http_timeout <= 0:
            raise InvalidConfigError(
                f"HTTP_TIMEOUT must be positive, got {self.http_timeout}"
            )
        
        if self.port <= 0 or self.port > 65535:
            raise InvalidConfigError(
                f"PORT must be between 1 and 65535, got {self.port}"
            )
        
        # Validate required string fields are not empty
        if not self.service_b_url.strip():
            raise InvalidConfigError("SERVICE_B_URL cannot be empty")
        
        if not self.oidc_audience.strip():
            raise InvalidConfigError("OIDC_AUDIENCE cannot be empty")
        
        if not self.token_path.strip():
            raise InvalidConfigError("TOKEN_PATH cannot be empty")


def load_config() -> AppConfig:
    """Load configuration from environment variables.
    
    Required environment variables:
        - SERVICE_B_URL: URL of Service B
        - OIDC_AUDIENCE: Expected audience for OIDC tokens
    
    Optional environment variables (with defaults):
        - TOKEN_PATH: Path to OIDC token file (default: /var/run/secrets/tokens/oidc-token)
        - LOG_LEVEL: Logging level (default: INFO)
        - TOKEN_REFRESH_THRESHOLD: Seconds before expiry to refresh (default: 300)
        - HTTP_TIMEOUT: HTTP request timeout in seconds (default: 10)
        - PORT: Application port (default: 8080)
    
    Returns:
        AppConfig: Validated configuration object
    
    Raises:
        MissingConfigError: If required environment variables are missing
        InvalidConfigError: If configuration values are invalid
    """
    # Check required environment variables
    service_b_url = os.getenv("SERVICE_B_URL")
    if not service_b_url:
        raise MissingConfigError(
            "SERVICE_B_URL environment variable is required"
        )
    
    oidc_audience = os.getenv("OIDC_AUDIENCE")
    if not oidc_audience:
        raise MissingConfigError(
            "OIDC_AUDIENCE environment variable is required"
        )
    
    # Load optional configuration with defaults
    token_path = os.getenv("TOKEN_PATH", "/var/run/secrets/tokens/oidc-token")
    log_level = os.getenv("LOG_LEVEL", "INFO")
    
    # Parse numeric values with error handling
    try:
        token_refresh_threshold = int(
            os.getenv("TOKEN_REFRESH_THRESHOLD", "300")
        )
    except ValueError as e:
        raise InvalidConfigError(
            f"TOKEN_REFRESH_THRESHOLD must be an integer: {e}"
        )
    
    try:
        http_timeout = int(os.getenv("HTTP_TIMEOUT", "10"))
    except ValueError as e:
        raise InvalidConfigError(f"HTTP_TIMEOUT must be an integer: {e}")
    
    try:
        port = int(os.getenv("PORT", "8080"))
    except ValueError as e:
        raise InvalidConfigError(f"PORT must be an integer: {e}")
    
    # Create and return config (validation happens in __post_init__)
    return AppConfig(
        service_b_url=service_b_url,
        oidc_audience=oidc_audience,
        token_path=token_path,
        log_level=log_level,
        token_refresh_threshold=token_refresh_threshold,
        http_timeout=http_timeout,
        port=port,
    )


# Import exceptions at the end to avoid circular imports
from exceptions import MissingConfigError, InvalidConfigError
