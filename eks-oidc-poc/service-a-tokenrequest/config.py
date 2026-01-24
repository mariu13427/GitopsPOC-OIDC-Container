"""Configuration module for Service A with TokenRequest API.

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
        oidc_service_account_name: ServiceAccount to request tokens for
        namespace: Namespace where ServiceAccount exists
        log_level: Logging level (DEBUG, INFO, WARNING, ERROR)
        token_expiration_seconds: Token lifetime in seconds
        token_refresh_threshold: Seconds before expiry to consider token stale
        http_timeout: HTTP request timeout in seconds
        port: Port for the Flask application to listen on
    """
    service_b_url: str
    oidc_audience: str
    oidc_service_account_name: str = "service-a-oidc-sa"
    namespace: str = "servicea"
    log_level: str = "INFO"
    token_expiration_seconds: int = 600  # 10 minutes
    token_refresh_threshold: int = 120  # 2 minutes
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
        if self.token_expiration_seconds <= 0:
            raise InvalidConfigError(
                f"TOKEN_EXPIRATION_SECONDS must be positive, got {self.token_expiration_seconds}"
            )
        
        if self.token_refresh_threshold < 0:
            raise InvalidConfigError(
                f"TOKEN_REFRESH_THRESHOLD must be non-negative, got {self.token_refresh_threshold}"
            )
        
        if self.token_refresh_threshold >= self.token_expiration_seconds:
            raise InvalidConfigError(
                f"TOKEN_REFRESH_THRESHOLD ({self.token_refresh_threshold}s) must be less than "
                f"TOKEN_EXPIRATION_SECONDS ({self.token_expiration_seconds}s)"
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
        
        if not self.oidc_service_account_name.strip():
            raise InvalidConfigError("OIDC_SERVICE_ACCOUNT_NAME cannot be empty")
        
        if not self.namespace.strip():
            raise InvalidConfigError("NAMESPACE cannot be empty")


def load_config() -> AppConfig:
    """Load configuration from environment variables.
    
    Required environment variables:
        - SERVICE_B_URL: URL of Service B
        - OIDC_AUDIENCE: Expected audience for OIDC tokens
    
    Optional environment variables (with defaults):
        - OIDC_SERVICE_ACCOUNT_NAME: ServiceAccount to request tokens for (default: service-a-oidc-sa)
        - NAMESPACE: Namespace where ServiceAccount exists (default: servicea)
        - LOG_LEVEL: Logging level (default: INFO)
        - TOKEN_EXPIRATION_SECONDS: Token lifetime in seconds (default: 600)
        - TOKEN_REFRESH_THRESHOLD: Seconds before expiry to refresh (default: 120)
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
    oidc_service_account_name = os.getenv("OIDC_SERVICE_ACCOUNT_NAME", "service-a-oidc-sa")
    namespace = os.getenv("NAMESPACE", "servicea")
    log_level = os.getenv("LOG_LEVEL", "INFO")
    
    # Parse numeric values with error handling
    try:
        token_expiration_seconds = int(
            os.getenv("TOKEN_EXPIRATION_SECONDS", "600")
        )
    except ValueError as e:
        raise InvalidConfigError(
            f"TOKEN_EXPIRATION_SECONDS must be an integer: {e}"
        )
    
    try:
        token_refresh_threshold = int(
            os.getenv("TOKEN_REFRESH_THRESHOLD", "120")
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
        oidc_service_account_name=oidc_service_account_name,
        namespace=namespace,
        log_level=log_level,
        token_expiration_seconds=token_expiration_seconds,
        token_refresh_threshold=token_refresh_threshold,
        http_timeout=http_timeout,
        port=port,
    )


# Import exceptions at the end to avoid circular imports
from exceptions import MissingConfigError, InvalidConfigError
