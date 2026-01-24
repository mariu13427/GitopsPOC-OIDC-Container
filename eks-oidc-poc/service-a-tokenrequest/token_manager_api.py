"""Token management module using Kubernetes TokenRequest API.

This module provides functionality to obtain and manage OIDC tokens
using the Kubernetes TokenRequest API instead of reading from filesystem.
"""

import logging
from typing import Dict, Any, Optional
from datetime import datetime, timezone
import jwt

from k8s_client import K8sClient, TokenRequestError
from exceptions import TokenValidationError, AudienceMismatchError


logger = logging.getLogger(__name__)


class TokenManagerAPI:
    """Manages OIDC tokens using Kubernetes TokenRequest API.
    
    This class handles:
    - Requesting tokens from Kubernetes API
    - Caching tokens in memory
    - Automatic token refresh before expiration
    - Token validation
    
    Key differences from filesystem-based TokenManager:
    - Tokens are stored in memory only (not on disk)
    - Tokens are requested on-demand via API
    - Application controls token lifetime and refresh
    - More secure but requires RBAC permissions
    
    Attributes:
        k8s_client: Kubernetes API client
        service_account_name: Name of ServiceAccount to request tokens for
        namespace: Namespace where ServiceAccount exists
        audience: Audience claim for tokens
        expiration_seconds: Token lifetime in seconds
        refresh_threshold: Seconds before expiry to trigger refresh
        _cached_token: Currently cached token (in memory)
        _token_expiration: Expiration timestamp of cached token
    """
    
    def __init__(
        self,
        k8s_client: K8sClient,
        service_account_name: str,
        namespace: str,
        audience: str,
        expiration_seconds: int = 600,
        refresh_threshold: int = 120
    ):
        """Initialize the TokenManagerAPI.
        
        Args:
            k8s_client: Initialized Kubernetes API client
            service_account_name: ServiceAccount to request tokens for
            namespace: Namespace of the ServiceAccount
            audience: Audience claim for tokens
            expiration_seconds: Token lifetime in seconds (default: 600 = 10 min)
            refresh_threshold: Refresh token this many seconds before expiry (default: 120)
        """
        self.k8s_client = k8s_client
        self.service_account_name = service_account_name
        self.namespace = namespace
        self.audience = audience
        self.expiration_seconds = expiration_seconds
        self.refresh_threshold = refresh_threshold
        
        # In-memory token cache
        self._cached_token: Optional[str] = None
        self._token_expiration: Optional[datetime] = None
        
        logger.info(
            f"TokenManagerAPI initialized with ServiceAccount='{service_account_name}', "
            f"namespace='{namespace}', audience='{audience}', "
            f"expiration={expiration_seconds}s, refresh_threshold={refresh_threshold}s"
        )
        
        # Verify ServiceAccount exists
        if not k8s_client.verify_service_account_exists(service_account_name, namespace):
            logger.warning(
                f"ServiceAccount '{service_account_name}' not found in namespace '{namespace}'. "
                f"Token requests will fail until ServiceAccount is created."
            )
    
    def get_token(self, force_refresh: bool = False) -> str:
        """Get a valid OIDC token, refreshing if necessary.
        
        This method:
        1. Checks if cached token exists and is still valid
        2. If token is expired or close to expiring, requests a new one
        3. Returns the valid token
        
        Args:
            force_refresh: If True, always request a new token regardless of cache
        
        Returns:
            str: Valid OIDC token
        
        Raises:
            TokenRequestError: If unable to obtain token from Kubernetes API
        """
        # Check if we need to refresh the token
        needs_refresh = (
            force_refresh or
            self._cached_token is None or
            self._is_token_expiring_soon()
        )
        
        if needs_refresh:
            logger.info("Token refresh needed, requesting new token from Kubernetes API")
            self._refresh_token()
        else:
            logger.debug("Using cached token (still valid)")
        
        return self._cached_token
    
    def _refresh_token(self):
        """Request a new token from Kubernetes API and cache it.
        
        Raises:
            TokenRequestError: If unable to obtain token from API
        """
        try:
            # Request new token from Kubernetes API
            token, expiration_timestamp = self.k8s_client.request_token(
                service_account_name=self.service_account_name,
                namespace=self.namespace,
                audience=self.audience,
                expiration_seconds=self.expiration_seconds
            )
            
            # Parse expiration timestamp
            expiration_dt = datetime.fromisoformat(expiration_timestamp.replace('Z', '+00:00'))
            
            # Cache the token in memory
            self._cached_token = token
            self._token_expiration = expiration_dt
            
            # Calculate time until expiration
            time_until_expiry = (expiration_dt - datetime.now(timezone.utc)).total_seconds()
            
            logger.info(
                f"Token refreshed successfully. "
                f"Expires in {time_until_expiry:.0f} seconds at {expiration_timestamp}"
            )
            
        except TokenRequestError as e:
            logger.error(f"Failed to refresh token: {e}")
            # If we have a cached token, keep using it (might still be valid)
            if self._cached_token:
                logger.warning("Token refresh failed, continuing with cached token")
            raise
    
    def _is_token_expiring_soon(self) -> bool:
        """Check if the cached token is expiring soon.
        
        Returns:
            bool: True if token will expire within refresh_threshold seconds
        """
        if self._token_expiration is None:
            return True
        
        current_time = datetime.now(timezone.utc)
        time_until_expiry = (self._token_expiration - current_time).total_seconds()
        
        is_expiring = time_until_expiry <= self.refresh_threshold
        
        if is_expiring:
            logger.info(
                f"Token expiring soon: {time_until_expiry:.0f}s remaining "
                f"(threshold: {self.refresh_threshold}s)"
            )
        
        return is_expiring
    
    def validate_token(self, token: str) -> Dict[str, Any]:
        """Decode and validate the JWT token.
        
        This method decodes the JWT without verifying the signature (since
        signature verification will be done by Istio on the receiving end).
        It validates the audience claim and checks basic token structure.
        
        Args:
            token: The JWT token string to validate
        
        Returns:
            Dict[str, Any]: The decoded JWT claims
        
        Raises:
            TokenValidationError: If the token is malformed or invalid
            AudienceMismatchError: If the audience claim doesn't match expected value
        """
        try:
            # Decode JWT without verifying signature
            decoded = jwt.decode(
                token,
                options={"verify_signature": False},
                algorithms=["RS256"]
            )
            
            logger.debug("Successfully decoded JWT token")
            
            # Validate audience claim
            token_audience = decoded.get('aud')
            if not token_audience:
                logger.error("Token missing 'aud' claim")
                raise TokenValidationError("Token is missing the 'aud' (audience) claim")
            
            # Handle both string and list audience formats
            audiences = token_audience if isinstance(token_audience, list) else [token_audience]
            
            if self.audience not in audiences:
                logger.error(
                    f"Audience mismatch: expected '{self.audience}', got {audiences}"
                )
                raise AudienceMismatchError(
                    f"Token audience mismatch. Expected '{self.audience}', "
                    f"but token has audiences: {audiences}"
                )
            
            logger.info(
                f"Token validated successfully. Audience: {audiences}, "
                f"Subject: {decoded.get('sub', 'N/A')}, "
                f"Issuer: {decoded.get('iss', 'N/A')}"
            )
            
            return decoded
            
        except jwt.DecodeError as e:
            logger.error(f"Failed to decode JWT: {e}")
            raise TokenValidationError(f"Failed to decode JWT token: {e}")
        except jwt.InvalidTokenError as e:
            logger.error(f"Invalid JWT token: {e}")
            raise TokenValidationError(f"Invalid JWT token: {e}")
    
    def is_token_expired(self, token: str) -> bool:
        """Check if the token is expired.
        
        Args:
            token: The JWT token string to check
        
        Returns:
            bool: True if the token is expired, False otherwise
        
        Raises:
            TokenValidationError: If the token cannot be decoded or is missing exp claim
        """
        try:
            decoded = jwt.decode(
                token,
                options={"verify_signature": False},
                algorithms=["RS256"]
            )
            
            exp_timestamp = decoded.get('exp')
            if not exp_timestamp:
                logger.warning("Token missing 'exp' claim, cannot determine expiration")
                raise TokenValidationError("Token is missing the 'exp' (expiration) claim")
            
            current_time = datetime.now(timezone.utc).timestamp()
            is_expired = current_time >= exp_timestamp
            
            if is_expired:
                logger.warning(
                    f"Token is expired. Current time: {current_time}, "
                    f"Expiration: {exp_timestamp}"
                )
            else:
                time_until_expiry = exp_timestamp - current_time
                logger.debug(f"Token is valid. Time until expiry: {time_until_expiry:.0f} seconds")
            
            return is_expired
            
        except jwt.DecodeError as e:
            logger.error(f"Failed to decode JWT for expiration check: {e}")
            raise TokenValidationError(f"Failed to decode JWT token: {e}")
        except jwt.InvalidTokenError as e:
            logger.error(f"Invalid JWT token for expiration check: {e}")
            raise TokenValidationError(f"Invalid JWT token: {e}")
    
    def clear_cache(self):
        """Clear the cached token.
        
        This forces the next get_token() call to request a new token.
        Useful for testing or error recovery.
        """
        logger.info("Clearing token cache")
        self._cached_token = None
        self._token_expiration = None
    
    def get_cache_info(self) -> Dict[str, Any]:
        """Get information about the cached token.
        
        Returns:
            Dict with cache status information
        """
        if self._cached_token is None:
            return {
                "cached": False,
                "message": "No token cached"
            }
        
        current_time = datetime.now(timezone.utc)
        time_until_expiry = (self._token_expiration - current_time).total_seconds()
        
        return {
            "cached": True,
            "expiration": self._token_expiration.isoformat(),
            "time_until_expiry_seconds": int(time_until_expiry),
            "is_expiring_soon": time_until_expiry <= self.refresh_threshold
        }
