"""HTTP client for communicating with Service B.

This module provides an HTTP client that handles authenticated requests
to Service B using OIDC tokens.
"""

import logging
from typing import Dict, Any, Optional
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from token_manager_api import TokenManagerAPI
from exceptions import (
    ServiceBConnectionError,
    ServiceBAuthError,
    ServiceBTimeoutError
)


logger = logging.getLogger(__name__)


class ServiceBClient:
    """HTTP client for making authenticated requests to Service B.
    
    This client handles:
    - Obtaining OIDC tokens from TokenManagerAPI
    - Constructing proper Authorization headers
    - Making HTTP requests with appropriate timeouts
    - Connection pooling for better performance
    - Error handling for various failure scenarios
    
    Attributes:
        base_url: Base URL of Service B
        token_manager: TokenManagerAPI instance for obtaining OIDC tokens
        session: Requests session with connection pooling configured
        connection_timeout: Timeout for establishing connections (seconds)
        read_timeout: Timeout for reading responses (seconds)
    """
    
    def __init__(
        self,
        base_url: str,
        token_manager: TokenManagerAPI,
        connection_timeout: int = 5,
        read_timeout: int = 10
    ):
        """Initialize the ServiceBClient.
        
        Args:
            base_url: Base URL of Service B (e.g., "https://service-b.example.com")
            token_manager: TokenManagerAPI instance for obtaining OIDC tokens
            connection_timeout: Timeout for establishing connections in seconds (default: 5)
            read_timeout: Timeout for reading responses in seconds (default: 10)
        """
        self.base_url = base_url.rstrip('/')  # Remove trailing slash if present
        self.token_manager = token_manager
        self.connection_timeout = connection_timeout
        self.read_timeout = read_timeout
        
        # Configure session with connection pooling
        self.session = requests.Session()
        
        # Configure retry strategy for transient failures
        retry_strategy = Retry(
            total=3,  # Total number of retries
            backoff_factor=1,  # Wait 1, 2, 4 seconds between retries
            status_forcelist=[500, 502, 503, 504],  # Retry on these HTTP status codes
            allowed_methods=["GET", "POST", "PUT", "DELETE"]  # Methods to retry
        )
        
        # Configure HTTP adapter with connection pooling
        adapter = HTTPAdapter(
            pool_connections=10,  # Number of connection pools to cache
            pool_maxsize=20,  # Maximum number of connections to save in the pool
            max_retries=retry_strategy
        )
        
        # Mount adapter for both HTTP and HTTPS
        self.session.mount("http://", adapter)
        self.session.mount("https://", adapter)
        
        logger.info(
            f"ServiceBClient initialized with base_url={base_url}, "
            f"connection_timeout={connection_timeout}s, read_timeout={read_timeout}s"
        )

    def call_service_b(
        self,
        endpoint: str,
        method: str = "GET",
        data: Optional[Dict[str, Any]] = None,
        params: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Make an authenticated HTTP request to Service B.
        
        This method:
        1. Obtains the current OIDC token from TokenManagerAPI
        2. Constructs the Authorization header
        3. Makes the HTTP request with configured timeouts
        4. Handles various error scenarios appropriately
        
        Args:
            endpoint: API endpoint path (e.g., "/api/endpoint")
            method: HTTP method (GET, POST, PUT, DELETE). Default: GET
            data: Optional request body data (for POST/PUT requests)
            params: Optional query parameters
        
        Returns:
            Dict[str, Any]: Response data from Service B
        
        Raises:
            ServiceBAuthError: If Service B returns 401 or 403
            ServiceBTimeoutError: If the request times out
            ServiceBConnectionError: If connection fails or other HTTP errors occur
        """
        # Ensure endpoint starts with /
        if not endpoint.startswith('/'):
            endpoint = '/' + endpoint
        
        url = f"{self.base_url}{endpoint}"
        
        try:
            # Obtain token from TokenManagerAPI
            logger.debug(f"Obtaining OIDC token for request to {url}")
            token = self.token_manager.get_token()
            
            # Validate token before using it
            self.token_manager.validate_token(token)
            
            # Construct headers with Authorization Bearer token
            headers = {
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
                "User-Agent": "ServiceA-TokenRequest-Client/1.0"
            }
            
            logger.info(
                f"Making {method} request to Service B: {url} "
                f"(params={params is not None})"
            )
            
            # Make HTTP request with configured timeouts
            response = self.session.request(
                method=method.upper(),
                url=url,
                headers=headers,
                json=data,
                params=params,
                timeout=(self.connection_timeout, self.read_timeout)
            )
            
            # Log response details
            logger.info(
                f"Received response from Service B: status={response.status_code}, "
                f"content_length={len(response.content)}"
            )
            
            # Handle authentication/authorization errors
            if response.status_code == 401:
                logger.error(
                    f"Service B returned 401 Unauthorized. "
                    f"Token may be invalid or expired."
                )
                raise ServiceBAuthError(
                    f"Service B rejected authentication (401 Unauthorized). "
                    f"The OIDC token may be invalid or expired."
                )
            
            if response.status_code == 403:
                logger.error(
                    f"Service B returned 403 Forbidden. "
                    f"Token is valid but lacks required permissions."
                )
                raise ServiceBAuthError(
                    f"Service B rejected authorization (403 Forbidden). "
                    f"The token is valid but lacks required permissions or claims."
                )
            
            # Handle other HTTP errors
            if response.status_code >= 400:
                logger.error(
                    f"Service B returned error status {response.status_code}: "
                    f"{response.text[:200]}"
                )
                raise ServiceBConnectionError(
                    f"Service B returned error status {response.status_code}: "
                    f"{response.reason}"
                )
            
            # Parse and return JSON response
            try:
                response_data = response.json()
                logger.debug(f"Successfully parsed JSON response from Service B")
                return response_data
            except ValueError as e:
                # If response is not JSON, return text content
                logger.warning(
                    f"Service B response is not JSON, returning text content: {e}"
                )
                return {
                    "status": "success",
                    "content": response.text,
                    "content_type": response.headers.get("Content-Type", "unknown")
                }
        
        except requests.exceptions.Timeout as e:
            logger.error(
                f"Request to Service B timed out after "
                f"{self.connection_timeout + self.read_timeout}s: {e}"
            )
            raise ServiceBTimeoutError(
                f"Request to Service B at {url} timed out after "
                f"{self.connection_timeout + self.read_timeout} seconds"
            )
        
        except requests.exceptions.ConnectionError as e:
            logger.error(f"Failed to connect to Service B at {url}: {e}")
            raise ServiceBConnectionError(
                f"Failed to establish connection to Service B at {url}. "
                f"Service may be unavailable or unreachable. Error: {e}"
            )
        
        except requests.exceptions.RequestException as e:
            logger.error(f"Request to Service B failed with unexpected error: {e}")
            raise ServiceBConnectionError(
                f"Request to Service B failed: {e}"
            )
    
    def __del__(self):
        """Clean up resources when the client is destroyed."""
        if hasattr(self, 'session'):
            self.session.close()
            logger.debug("ServiceBClient session closed")
