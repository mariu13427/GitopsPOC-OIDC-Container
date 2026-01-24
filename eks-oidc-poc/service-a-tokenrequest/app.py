"""Flask application for Service A using TokenRequest API.

This is the main application that exposes HTTP endpoints for the OIDC
cross-account integration POC. This version uses TokenRequest API instead
of filesystem-based tokens.
"""

import logging
import json
from datetime import datetime, timezone
from flask import Flask, jsonify, request
from typing import Dict, Any

from config import load_config, AppConfig
from k8s_client import K8sClient
from token_manager_api import TokenManagerAPI
from service_b_client import ServiceBClient
from exceptions import (
    TokenRequestError,
    K8sConfigError,
    TokenValidationError,
    AudienceMismatchError,
    ServiceBConnectionError,
    ServiceBAuthError,
    ServiceBTimeoutError,
    MissingConfigError,
    InvalidConfigError
)


# Initialize Flask app
app = Flask(__name__)

# Global variables for configuration and clients
config: AppConfig = None
k8s_client: K8sClient = None
token_manager: TokenManagerAPI = None
service_b_client: ServiceBClient = None


def setup_logging(log_level: str):
    """Configure structured logging for the application.
    
    Args:
        log_level: Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
    """
    # Create custom formatter for structured JSON logging
    class StructuredFormatter(logging.Formatter):
        """Custom formatter that outputs logs in JSON format."""
        
        def format(self, record):
            log_data = {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "level": record.levelname,
                "service": "service-a-tokenrequest",
                "logger": record.name,
                "message": record.getMessage(),
            }
            
            # Add exception info if present
            if record.exc_info:
                log_data["exception"] = self.formatException(record.exc_info)
            
            # Add extra fields if present
            if hasattr(record, 'event'):
                log_data["event"] = record.event
            if hasattr(record, 'request_id'):
                log_data["request_id"] = record.request_id
            
            return json.dumps(log_data)
    
    # Configure root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(getattr(logging, log_level.upper()))
    
    # Remove existing handlers
    for handler in root_logger.handlers[:]:
        root_logger.removeHandler(handler)
    
    # Add console handler with structured formatter
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(StructuredFormatter())
    root_logger.addHandler(console_handler)
    
    # Set level for Flask's logger
    logging.getLogger('werkzeug').setLevel(logging.WARNING)
    
    root_logger.info(f"Logging configured with level: {log_level}")


def initialize_app():
    """Initialize the application by loading config and setting up clients.
    
    This function:
    - Loads configuration from environment variables
    - Sets up structured logging
    - Initializes Kubernetes client
    - Initializes TokenManagerAPI
    - Initializes ServiceBClient
    
    Raises:
        MissingConfigError: If required configuration is missing
        InvalidConfigError: If configuration is invalid
        K8sConfigError: If Kubernetes client initialization fails
    """
    global config, k8s_client, token_manager, service_b_client
    
    try:
        # Load configuration
        config = load_config()
        
        # Setup logging with configured level
        setup_logging(config.log_level)
        
        logger = logging.getLogger(__name__)
        logger.info("Initializing Service A application with TokenRequest API")
        logger.info(
            f"Configuration loaded: service_b_url={config.service_b_url}, "
            f"oidc_audience={config.oidc_audience}, "
            f"token_expiration={config.token_expiration_seconds}s, "
            f"log_level={config.log_level}, "
            f"port={config.port}"
        )
        
        # Initialize Kubernetes client
        k8s_client = K8sClient()
        logger.info("Kubernetes client initialized successfully")
        
        # Initialize TokenManagerAPI
        token_manager = TokenManagerAPI(
            k8s_client=k8s_client,
            service_account_name=config.oidc_service_account_name,
            namespace=config.namespace,
            audience=config.oidc_audience,
            expiration_seconds=config.token_expiration_seconds,
            refresh_threshold=config.token_refresh_threshold
        )
        logger.info("TokenManagerAPI initialized successfully")
        
        # Initialize ServiceBClient
        service_b_client = ServiceBClient(
            base_url=config.service_b_url,
            token_manager=token_manager,
            connection_timeout=5,
            read_timeout=config.http_timeout
        )
        logger.info("ServiceBClient initialized successfully")
        
        logger.info("Application initialization complete")
        
    except (MissingConfigError, InvalidConfigError, K8sConfigError) as e:
        # Log error and re-raise - application cannot start without valid config
        logging.error(f"Configuration error during initialization: {e}")
        raise
    except Exception as e:
        logging.error(f"Unexpected error during initialization: {e}", exc_info=True)
        raise


# Initialize the application when module is loaded
try:
    initialize_app()
except Exception as e:
    logging.critical(f"Failed to initialize application: {e}")
    # Allow the module to load but log the error
    # The health endpoint will report unhealthy status


@app.route('/hello', methods=['GET'])
def hello():
    """Hello World endpoint that demonstrates OIDC token handling via TokenRequest API.
    
    This endpoint:
    - Requests an OIDC token from Kubernetes API
    - Validates the token and extracts claims
    - Returns a Hello World message with token information
    
    Returns:
        JSON response with message, timestamp, service name, and token info
        
    Status Codes:
        200: Success
        500: Internal server error (token validation failed)
        503: Service unavailable (token request failed)
    """
    logger = logging.getLogger(__name__)
    logger.info("Received request to /hello endpoint")
    
    try:
        # Get the OIDC token (from API, not filesystem)
        token = token_manager.get_token()
        logger.debug("Successfully obtained OIDC token via TokenRequest API")
        
        # Validate token and extract claims
        claims = token_manager.validate_token(token)
        logger.info("Token validated successfully", extra={"event": "token_validated"})
        
        # Extract token information
        audience = claims.get('aud', [])
        if isinstance(audience, str):
            audience = [audience]
        
        exp_timestamp = claims.get('exp')
        expires_in = None
        if exp_timestamp:
            current_time = datetime.now(timezone.utc).timestamp()
            expires_in = int(exp_timestamp - current_time)
        
        issuer = claims.get('iss', 'N/A')
        subject = claims.get('sub', 'N/A')
        
        # Get cache info
        cache_info = token_manager.get_cache_info()
        
        # Construct response
        response_data = {
            "message": "Hello World (TokenRequest API)",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "service": "service-a-tokenrequest",
            "token_info": {
                "audience": audience,
                "expires_in": expires_in,
                "issuer": issuer,
                "subject": subject,
                "source": "kubernetes_tokenrequest_api"
            },
            "cache_info": cache_info
        }
        
        logger.info(
            f"Returning hello response with token info: "
            f"audience={audience}, expires_in={expires_in}s"
        )
        
        return jsonify(response_data), 200
        
    except TokenRequestError as e:
        logger.error(f"Failed to obtain token from Kubernetes API: {e}", extra={"event": "token_request_failed"})
        return jsonify({
            "error": "token_request_failed",
            "message": "Failed to obtain OIDC token from Kubernetes API",
            "details": str(e)
        }), 503
        
    except AudienceMismatchError as e:
        logger.error(f"Token audience mismatch: {e}", extra={"event": "audience_mismatch"})
        return jsonify({
            "error": "audience_mismatch",
            "message": "Token audience does not match expected value",
            "details": str(e)
        }), 500
        
    except TokenValidationError as e:
        logger.error(f"Token validation failed: {e}", extra={"event": "token_validation_failed"})
        return jsonify({
            "error": "token_invalid",
            "message": "Failed to validate OIDC token",
            "details": str(e)
        }), 500
        
    except Exception as e:
        logger.error(f"Unexpected error in /hello endpoint: {e}", exc_info=True)
        return jsonify({
            "error": "internal_error",
            "message": "An unexpected error occurred",
            "details": str(e)
        }), 500


@app.route('/call-service-b', methods=['GET'])
def call_service_b_endpoint():
    """Endpoint that demonstrates calling Service B with OIDC authentication.
    
    This endpoint:
    - Uses ServiceBClient to make an authenticated request to Service B
    - Returns the response from Service B along with request metadata
    - Handles various error scenarios appropriately
    
    Returns:
        JSON response with Service B's response and request metadata
        
    Status Codes:
        200: Success
        500: Internal server error (token validation failed)
        502: Bad Gateway (Service B authentication failed)
        503: Service unavailable (token request failed)
        504: Gateway timeout (Service B request timed out)
    """
    logger = logging.getLogger(__name__)
    logger.info("Received request to /call-service-b endpoint")
    
    # Get optional endpoint parameter (default to /api/endpoint)
    target_endpoint = request.args.get('endpoint', '/api/endpoint')
    
    try:
        # Record start time for duration calculation
        start_time = datetime.now(timezone.utc)
        
        # Make authenticated request to Service B
        logger.info(f"Calling Service B at endpoint: {target_endpoint}")
        service_b_response = service_b_client.call_service_b(target_endpoint)
        
        # Calculate request duration
        end_time = datetime.now(timezone.utc)
        duration_ms = int((end_time - start_time).total_seconds() * 1000)
        
        logger.info(
            f"Successfully received response from Service B in {duration_ms}ms",
            extra={"event": "service_b_call_success"}
        )
        
        # Construct response with Service B data and metadata
        response_data = {
            "status": "success",
            "service_b_response": service_b_response,
            "request_metadata": {
                "url": f"{config.service_b_url}{target_endpoint}",
                "duration_ms": duration_ms,
                "timestamp": end_time.isoformat(),
                "token_source": "kubernetes_tokenrequest_api"
            }
        }
        
        return jsonify(response_data), 200
        
    except TokenRequestError as e:
        logger.error(
            f"Failed to obtain token when calling Service B: {e}",
            extra={"event": "token_request_failed"}
        )
        return jsonify({
            "error": "token_request_failed",
            "message": "Failed to obtain OIDC token from Kubernetes API",
            "details": str(e)
        }), 503
        
    except (TokenValidationError, AudienceMismatchError) as e:
        logger.error(
            f"Token validation failed when calling Service B: {e}",
            extra={"event": "token_validation_failed"}
        )
        return jsonify({
            "error": "token_invalid",
            "message": "Failed to validate OIDC token before calling Service B",
            "details": str(e)
        }), 500
        
    except ServiceBAuthError as e:
        logger.error(
            f"Service B rejected authentication: {e}",
            extra={"event": "service_b_auth_failed"}
        )
        return jsonify({
            "error": "service_b_auth_failed",
            "message": "Service B rejected the OIDC token (401/403)",
            "details": str(e)
        }), 502
        
    except ServiceBTimeoutError as e:
        logger.error(
            f"Request to Service B timed out: {e}",
            extra={"event": "service_b_timeout"}
        )
        return jsonify({
            "error": "service_b_timeout",
            "message": "Request to Service B timed out",
            "details": str(e)
        }), 504
        
    except ServiceBConnectionError as e:
        logger.error(
            f"Failed to connect to Service B: {e}",
            extra={"event": "service_b_connection_failed"}
        )
        return jsonify({
            "error": "service_b_connection_failed",
            "message": "Failed to establish connection to Service B",
            "details": str(e)
        }), 502
        
    except Exception as e:
        logger.error(
            f"Unexpected error in /call-service-b endpoint: {e}",
            exc_info=True
        )
        return jsonify({
            "error": "internal_error",
            "message": "An unexpected error occurred while calling Service B",
            "details": str(e)
        }), 500


@app.route('/health', methods=['GET'])
def health():
    """Health check endpoint for Kubernetes probes.
    
    This endpoint verifies that:
    - The application is running
    - Kubernetes client is initialized
    - Configuration is loaded correctly
    
    Returns:
        JSON response with health status
        
    Status Codes:
        200: Service is healthy
        503: Service is unhealthy (config missing or K8s client not initialized)
    """
    logger = logging.getLogger(__name__)
    logger.debug("Health check requested")
    
    health_status = {
        "status": "healthy",
        "service": "service-a-tokenrequest",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "checks": {}
    }
    
    is_healthy = True
    
    # Check if configuration is loaded
    if config is None:
        health_status["checks"]["configuration"] = {
            "status": "unhealthy",
            "message": "Configuration not loaded"
        }
        is_healthy = False
    else:
        health_status["checks"]["configuration"] = {
            "status": "healthy",
            "message": "Configuration loaded successfully"
        }
    
    # Check if Kubernetes client is initialized
    if k8s_client is None:
        health_status["checks"]["k8s_client"] = {
            "status": "unhealthy",
            "message": "Kubernetes client not initialized"
        }
        is_healthy = False
    else:
        health_status["checks"]["k8s_client"] = {
            "status": "healthy",
            "message": "Kubernetes client initialized successfully"
        }
    
    # Check if TokenManager is initialized
    if token_manager is None:
        health_status["checks"]["token_manager"] = {
            "status": "unhealthy",
            "message": "TokenManager not initialized"
        }
        is_healthy = False
    else:
        health_status["checks"]["token_manager"] = {
            "status": "healthy",
            "message": "TokenManager initialized successfully"
        }
        
        # Add cache info if available
        try:
            cache_info = token_manager.get_cache_info()
            health_status["checks"]["token_cache"] = {
                "status": "healthy",
                "message": "Token cache operational",
                "details": cache_info
            }
        except Exception as e:
            health_status["checks"]["token_cache"] = {
                "status": "warning",
                "message": f"Cannot get cache info: {str(e)}"
            }
    
    # Check if ServiceBClient is initialized
    if service_b_client is None:
        health_status["checks"]["service_b_client"] = {
            "status": "unhealthy",
            "message": "ServiceBClient not initialized"
        }
        is_healthy = False
    else:
        health_status["checks"]["service_b_client"] = {
            "status": "healthy",
            "message": "ServiceBClient initialized successfully"
        }
    
    # Set overall status
    if not is_healthy:
        health_status["status"] = "unhealthy"
        logger.warning("Health check failed", extra={"event": "health_check_failed"})
        return jsonify(health_status), 503
    
    logger.debug("Health check passed", extra={"event": "health_check_passed"})
    return jsonify(health_status), 200


if __name__ == '__main__':
    logger = logging.getLogger(__name__)
    logger.info(f"Starting Flask application on port {config.port}")
    app.run(host='0.0.0.0', port=config.port, debug=False)
