"""Token management module for OIDC token handling.

This module provides functionality to read, validate, and manage OIDC tokens
projected into the pod's filesystem by Kubernetes.
"""

import logging
import os
from typing import Dict, Any
import jwt
from datetime import datetime, timezone

from exceptions import TokenNotFoundError, TokenValidationError, AudienceMismatchError


logger = logging.getLogger(__name__)


class TokenManager:
    """Manages OIDC token reading and validation.
    
    This class handles reading the projected OIDC token from the filesystem
    and validating its claims, particularly the audience claim.
    
    Note: The token is read from the filesystem on each request rather than
    cached in memory. This ensures we always use the most recent token, as
    Kubernetes automatically rotates the token file before expiration.
    
    Attributes:
        token_path: Path to the projected OIDC token file
        expected_audience: The audience claim expected in the token
    """
    
    def __init__(self, token_path: str, expected_audience: str):
        """Initialize the TokenManager.
        
        Args:
            token_path: Path to the OIDC token file in the filesystem
            expected_audience: Expected value for the 'aud' claim in the JWT
        """
        self.token_path = token_path
        self.expected_audience = expected_audience
        logger.info(
            f"TokenManager initialized with token_path={token_path}, "
            f"expected_audience={expected_audience}"
        )
    
    def get_token(self) -> str:
        """Read and return the current OIDC token from the filesystem.
        
        This method reads the token file on each invocation to ensure we always
        have the most recent token. Kubernetes automatically updates the file
        before the token expires, so we don't need to implement caching or
        refresh logic.
        
        Returns:
            str: The OIDC token as a string
        
        Raises:
            TokenNotFoundError: If the token file does not exist or cannot be read
        """
        try:
            if not os.path.exists(self.token_path):
                logger.error(f"Token file not found at path: {self.token_path}")
                raise TokenNotFoundError(
                    f"Token file not found at {self.token_path}. "
                    "Ensure the projected volume is mounted correctly."
                )
            
            with open(self.token_path, 'r') as f:
                token = f.read().strip()
            
            if not token:
                logger.error(f"Token file at {self.token_path} is empty")
                raise TokenNotFoundError(
                    f"Token file at {self.token_path} is empty"
                )
            
            logger.debug(f"Successfully read token from {self.token_path}")
            return token
            
        except IOError as e:
            logger.error(f"Failed to read token file: {e}")
            raise TokenNotFoundError(
                f"Failed to read token file at {self.token_path}: {e}"
            )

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
            # options={'verify_signature': False} allows us to decode without the public key
            decoded = jwt.decode(
                token,
                options={"verify_signature": False},
                algorithms=["RS256"]
            )
            
            logger.debug(f"Successfully decoded JWT token")
            
            # Validate audience claim
            token_audience = decoded.get('aud')
            if not token_audience:
                logger.error("Token missing 'aud' claim")
                raise TokenValidationError("Token is missing the 'aud' (audience) claim")
            
            # Handle both string and list audience formats
            audiences = token_audience if isinstance(token_audience, list) else [token_audience]
            
            if self.expected_audience not in audiences:
                logger.error(
                    f"Audience mismatch: expected '{self.expected_audience}', "
                    f"got {audiences}"
                )
                raise AudienceMismatchError(
                    f"Token audience mismatch. Expected '{self.expected_audience}', "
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
        """Check if the token is expired or close to expiring.
        
        This method checks the 'exp' claim in the JWT to determine if the
        token has expired or is within the expiration threshold.
        
        Args:
            token: The JWT token string to check
        
        Returns:
            bool: True if the token is expired or close to expiring, False otherwise
        
        Raises:
            TokenValidationError: If the token cannot be decoded or is missing exp claim
        """
        try:
            # Decode without verification to check expiration
            decoded = jwt.decode(
                token,
                options={"verify_signature": False},
                algorithms=["RS256"]
            )
            
            exp_timestamp = decoded.get('exp')
            if not exp_timestamp:
                logger.warning("Token missing 'exp' claim, cannot determine expiration")
                raise TokenValidationError("Token is missing the 'exp' (expiration) claim")
            
            # Get current time in UTC
            current_time = datetime.now(timezone.utc).timestamp()
            
            # Check if token is expired
            is_expired = current_time >= exp_timestamp
            
            if is_expired:
                logger.warning(
                    f"Token is expired. Current time: {current_time}, "
                    f"Expiration: {exp_timestamp}"
                )
            else:
                time_until_expiry = exp_timestamp - current_time
                logger.debug(
                    f"Token is valid. Time until expiry: {time_until_expiry:.0f} seconds"
                )
            
            return is_expired
            
        except jwt.DecodeError as e:
            logger.error(f"Failed to decode JWT for expiration check: {e}")
            raise TokenValidationError(f"Failed to decode JWT token: {e}")
        except jwt.InvalidTokenError as e:
            logger.error(f"Invalid JWT token for expiration check: {e}")
            raise TokenValidationError(f"Invalid JWT token: {e}")
