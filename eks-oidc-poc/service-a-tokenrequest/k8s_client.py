"""Kubernetes API client for TokenRequest operations.

This module provides a wrapper around the Kubernetes Python client
for making TokenRequest API calls.
"""

import logging
from typing import Optional
from kubernetes import client, config
from kubernetes.client.rest import ApiException

from exceptions import TokenRequestError, K8sConfigError


logger = logging.getLogger(__name__)


class K8sClient:
    """Client for interacting with Kubernetes API.
    
    This client handles:
    - Loading in-cluster configuration
    - Making TokenRequest API calls
    - Error handling and retries
    
    Attributes:
        core_v1_api: Kubernetes CoreV1Api client
    """
    
    def __init__(self):
        """Initialize the Kubernetes client.
        
        Loads the in-cluster configuration automatically. This assumes
        the application is running inside a Kubernetes pod.
        
        Raises:
            K8sConfigError: If unable to load Kubernetes configuration
        """
        try:
            # Load in-cluster configuration
            # This reads from /var/run/secrets/kubernetes.io/serviceaccount/
            config.load_incluster_config()
            logger.info("Successfully loaded in-cluster Kubernetes configuration")
            
            # Create CoreV1Api client for ServiceAccount operations
            self.core_v1_api = client.CoreV1Api()
            
        except config.ConfigException as e:
            logger.error(f"Failed to load Kubernetes configuration: {e}")
            raise K8sConfigError(
                f"Failed to load in-cluster Kubernetes configuration. "
                f"Ensure the application is running inside a Kubernetes pod. Error: {e}"
            )
        except Exception as e:
            logger.error(f"Unexpected error initializing Kubernetes client: {e}")
            raise K8sConfigError(f"Failed to initialize Kubernetes client: {e}")
    
    def request_token(
        self,
        service_account_name: str,
        namespace: str,
        audience: str,
        expiration_seconds: int = 600
    ) -> tuple[str, str]:
        """Request a new service account token from Kubernetes API.
        
        This method calls the TokenRequest API to generate a new OIDC token
        for the specified ServiceAccount.
        
        Args:
            service_account_name: Name of the ServiceAccount to request token for
            namespace: Namespace where the ServiceAccount exists
            audience: Audience claim for the token
            expiration_seconds: Token lifetime in seconds (default: 600 = 10 minutes)
        
        Returns:
            tuple[str, str]: (token, expiration_timestamp)
                - token: The JWT token string
                - expiration_timestamp: ISO 8601 timestamp when token expires
        
        Raises:
            TokenRequestError: If the API call fails or returns an error
        """
        try:
            logger.info(
                f"Requesting token for ServiceAccount '{service_account_name}' "
                f"in namespace '{namespace}' with audience '{audience}' "
                f"and expiration {expiration_seconds}s"
            )
            
            # Create TokenRequest body
            token_request_spec = client.V1TokenRequestSpec(
                audiences=[audience],
                expiration_seconds=expiration_seconds
            )
            
            token_request = client.V1TokenRequest(
                spec=token_request_spec
            )
            
            # Make API call
            response = self.core_v1_api.create_namespaced_service_account_token(
                name=service_account_name,
                namespace=namespace,
                body=token_request
            )
            
            # Extract token and expiration from response
            token = response.status.token
            expiration_timestamp = response.status.expiration_timestamp.isoformat()
            
            if not token:
                logger.error("TokenRequest API returned empty token")
                raise TokenRequestError(
                    "TokenRequest API returned empty token. "
                    "Check ServiceAccount configuration and RBAC permissions."
                )
            
            logger.info(
                f"Successfully obtained token via TokenRequest API. "
                f"Token length: {len(token)} characters, "
                f"Expires at: {expiration_timestamp}"
            )
            
            return token, expiration_timestamp
            
        except ApiException as e:
            logger.error(
                f"Kubernetes API error during TokenRequest: "
                f"Status={e.status}, Reason={e.reason}, Body={e.body}"
            )
            
            # Provide helpful error messages based on status code
            if e.status == 403:
                raise TokenRequestError(
                    f"Forbidden: ServiceAccount '{service_account_name}' does not have "
                    f"permission to create tokens. Ensure RBAC is configured correctly "
                    f"with 'serviceaccounts/token' create permission. Error: {e.reason}"
                )
            elif e.status == 404:
                raise TokenRequestError(
                    f"Not Found: ServiceAccount '{service_account_name}' does not exist "
                    f"in namespace '{namespace}'. Error: {e.reason}"
                )
            elif e.status == 401:
                raise TokenRequestError(
                    f"Unauthorized: Pod's ServiceAccount cannot authenticate to Kubernetes API. "
                    f"This should not happen with in-cluster config. Error: {e.reason}"
                )
            else:
                raise TokenRequestError(
                    f"Kubernetes API error (status {e.status}): {e.reason}"
                )
        
        except Exception as e:
            logger.error(f"Unexpected error during TokenRequest: {e}", exc_info=True)
            raise TokenRequestError(f"Failed to request token from Kubernetes API: {e}")
    
    def verify_service_account_exists(
        self,
        service_account_name: str,
        namespace: str
    ) -> bool:
        """Verify that a ServiceAccount exists.
        
        This is useful for validation during initialization.
        
        Args:
            service_account_name: Name of the ServiceAccount
            namespace: Namespace where the ServiceAccount should exist
        
        Returns:
            bool: True if ServiceAccount exists, False otherwise
        """
        try:
            self.core_v1_api.read_namespaced_service_account(
                name=service_account_name,
                namespace=namespace
            )
            logger.debug(
                f"ServiceAccount '{service_account_name}' exists in namespace '{namespace}'"
            )
            return True
        except ApiException as e:
            if e.status == 404:
                logger.warning(
                    f"ServiceAccount '{service_account_name}' not found in namespace '{namespace}'"
                )
                return False
            else:
                logger.error(f"Error checking ServiceAccount existence: {e}")
                raise TokenRequestError(f"Failed to verify ServiceAccount: {e}")
