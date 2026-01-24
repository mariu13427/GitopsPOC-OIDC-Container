"""Flask application for Service A.

This is the main application that exposes HTTP endpoints for the OIDC
cross-account integration POC.
"""

import logging
import json
from datetime import datetime, timezone
from flask import Flask, jsonify, request
from typing import Dict, Any

from config import load_config, AppConfig
from token_manager import TokenManager
from service_b_client import ServiceBClient
from exceptions import (
    TokenNotFoundError,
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
token_manager: TokenManager = None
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
                "service": "service-a",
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
    - Initializes TokenManager
    - Initializes ServiceBClient
    
    Raises:
        MissingConfigError: If required configuration is missing
        InvalidConfigError: If configuration is invalid
    """
    global config, token_manager, service_b_client
    
    try:
        # Load configuration
        config = load_config()
        
        # Setup logging with configured level
        setup_logging(config.log_level)
        
        logger = logging.getLogger(__name__)
        logger.info("Initializing Service A application")
        logger.info(
            f"Configuration loaded: service_b_url={config.service_b_url}, "
            f"oidc_audience={config.oidc_audience}, "
            f"token_path={config.token_path}, "
            f"log_level={config.log_level}, "
            f"port={config.port}"
        )
        
        # Initialize TokenManager
        token_manager = TokenManager(
            token_path=config.token_path,
            expected_audience=config.oidc_audience
        )
        logger.info("TokenManager initialized successfully")
        
        # Initialize ServiceBClient
        service_b_client = ServiceBClient(
            base_url=config.service_b_url,
            token_manager=token_manager,
            connection_timeout=5,
            read_timeout=config.http_timeout
        )
        logger.info("ServiceBClient initialized successfully")
        
        logger.info("Application initialization complete")
        
    except (MissingConfigError, InvalidConfigError) as e:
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
    """Hello World endpoint that demonstrates OIDC token handling.
    
    This endpoint:
    - Reads the OIDC token from the filesystem
    - Validates the token and extracts claims
    - Returns a Hello World message with token information
    
    Returns:
        JSON response with message, timestamp, service name, and token info
        
    Status Codes:
        200: Success
        500: Internal server error (token validation failed)
        503: Service unavailable (token file not found)
    """
    logger = logging.getLogger(__name__)
    logger.info("Received request to /hello endpoint")
    
    try:
        # Get the OIDC token
        token = token_manager.get_token()
        logger.debug("Successfully obtained OIDC token")
        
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
        
        # Construct response
        response_data = {
            "message": "Hello World",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "service": "service-a",
            "token_info": {
                "audience": audience,
                "expires_in": expires_in,
                "issuer": issuer,
                "subject": subject
            }
        }
        
        logger.info(
            f"Returning hello response with token info: "
            f"audience={audience}, expires_in={expires_in}s"
        )
        
        return jsonify(response_data), 200
        
    except TokenNotFoundError as e:
        logger.error(f"Token file not found: {e}", extra={"event": "token_not_found"})
        return jsonify({
            "error": "token_unavailable",
            "message": "OIDC token file not found. Ensure projected volume is mounted correctly.",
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
        503: Service unavailable (token file not found)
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
                "timestamp": end_time.isoformat()
            }
        }
        
        return jsonify(response_data), 200
        
    except TokenNotFoundError as e:
        logger.error(
            f"Token file not found when calling Service B: {e}",
            extra={"event": "token_not_found"}
        )
        return jsonify({
            "error": "token_unavailable",
            "message": "OIDC token file not found. Cannot authenticate with Service B.",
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
    - The OIDC token file exists and is accessible
    - Configuration is loaded correctly
    
    Returns:
        JSON response with health status
        
    Status Codes:
        200: Service is healthy
        503: Service is unhealthy (token file not accessible or config missing)
    """
    logger = logging.getLogger(__name__)
    logger.debug("Health check requested")
    
    health_status = {
        "status": "healthy",
        "service": "service-a",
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
    
    # Check if token file exists and is accessible
    if token_manager is None:
        health_status["checks"]["token_manager"] = {
            "status": "unhealthy",
            "message": "TokenManager not initialized"
        }
        is_healthy = False
    else:
        try:
            import os
            if os.path.exists(config.token_path):
                # Try to read the token to ensure it's accessible
                with open(config.token_path, 'r') as f:
                    token_content = f.read().strip()
                    if token_content:
                        health_status["checks"]["token_file"] = {
                            "status": "healthy",
                            "message": f"Token file accessible at {config.token_path}"
                        }
                    else:
                        health_status["checks"]["token_file"] = {
                            "status": "unhealthy",
                            "message": f"Token file at {config.token_path} is empty"
                        }
                        is_healthy = False
            else:
                health_status["checks"]["token_file"] = {
                    "status": "unhealthy",
                    "message": f"Token file not found at {config.token_path}"
                }
                is_healthy = False
        except Exception as e:
            health_status["checks"]["token_file"] = {
                "status": "unhealthy",
                "message": f"Cannot access token file: {str(e)}"
            }
            is_healthy = False
    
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
