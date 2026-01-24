"""Custom exceptions for Service A with TokenRequest API.

This module defines all custom exceptions used throughout the application
for better error handling and debugging.
"""


# Token-related exceptions

class TokenNotFoundError(Exception):
    """Raised when the OIDC token file cannot be found.
    
    This typically indicates that the projected volume is not mounted correctly
    or the token path is misconfigured.
    
    NOTE: This exception is kept for compatibility but should not occur
    in TokenRequest API implementation since tokens are not read from filesystem.
    """
    pass


class TokenValidationError(Exception):
    """Raised when token validation fails.
    
    This can occur when:
    - The JWT is malformed or cannot be decoded
    - The token has expired
    - Required claims are missing
    - The token signature is invalid
    """
    pass


class AudienceMismatchError(TokenValidationError):
    """Raised when the token audience does not match the expected audience.
    
    This is a specific type of validation error that indicates the token
    was issued for a different audience than what this service expects.
    """
    pass


class TokenRequestError(Exception):
    """Raised when TokenRequest API call fails.
    
    This can occur when:
    - Kubernetes API is unavailable
    - RBAC permissions are insufficient
    - ServiceAccount does not exist
    - API returns an error response
    """
    pass


# Kubernetes-related exceptions

class K8sConfigError(Exception):
    """Raised when Kubernetes configuration cannot be loaded.
    
    This typically occurs when:
    - Application is not running inside a Kubernetes pod
    - In-cluster config files are missing or corrupted
    - ServiceAccount token is invalid
    """
    pass


# Service B communication exceptions

class ServiceBConnectionError(Exception):
    """Raised when unable to establish connection to Service B.
    
    This can occur due to:
    - Network connectivity issues
    - DNS resolution failures
    - Service B being unavailable
    """
    pass


class ServiceBAuthError(Exception):
    """Raised when Service B rejects authentication.
    
    This typically indicates:
    - HTTP 401 Unauthorized: Token is missing or invalid
    - HTTP 403 Forbidden: Token is valid but lacks required permissions
    """
    pass


class ServiceBTimeoutError(Exception):
    """Raised when a request to Service B times out.
    
    This indicates that Service B did not respond within the configured
    timeout period.
    """
    pass


# Configuration exceptions

class MissingConfigError(Exception):
    """Raised when a required configuration value is missing.
    
    This typically occurs when required environment variables are not set.
    """
    pass


class InvalidConfigError(Exception):
    """Raised when a configuration value is invalid.
    
    This can occur when:
    - A value has an incorrect format (e.g., non-numeric when number expected)
    - A value is outside the valid range
    - A value fails validation rules
    """
    pass
