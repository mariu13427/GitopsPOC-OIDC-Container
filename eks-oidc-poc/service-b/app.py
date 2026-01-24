"""Flask application for Service B.

This is a simple service that receives authenticated requests from Service A
and demonstrates the OIDC cross-account integration.
"""

import logging
import json
from datetime import datetime, timezone
from flask import Flask, jsonify, request


# Initialize Flask app
app = Flask(__name__)


def setup_logging():
    """Configure structured logging for the application."""
    
    class StructuredFormatter(logging.Formatter):
        """Custom formatter that outputs logs in JSON format."""
        
        def format(self, record):
            log_data = {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "level": record.levelname,
                "service": "service-b",
                "logger": record.name,
                "message": record.getMessage(),
            }
            
            if record.exc_info:
                log_data["exception"] = self.formatException(record.exc_info)
            
            if hasattr(record, 'event'):
                log_data["event"] = record.event
            
            return json.dumps(log_data)
    
    # Configure root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(logging.INFO)
    
    # Remove existing handlers
    for handler in root_logger.handlers[:]:
        root_logger.removeHandler(handler)
    
    # Add console handler with structured formatter
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(StructuredFormatter())
    root_logger.addHandler(console_handler)
    
    # Set level for Flask's logger
    logging.getLogger('werkzeug').setLevel(logging.WARNING)
    
    root_logger.info("Logging configured for Service B")


# Initialize logging
setup_logging()
logger = logging.getLogger(__name__)


@app.route('/api/endpoint', methods=['GET'])
def api_endpoint():
    """Main API endpoint that receives authenticated requests.
    
    This endpoint:
    - Logs the incoming request with headers
    - Returns a JSON response with timestamp and message
    - Demonstrates successful OIDC authentication
    
    Note: Authentication is handled by Istio at the service mesh level,
    so this endpoint assumes the request has already been authenticated.
    
    Returns:
        JSON response with message and timestamp
        
    Status Codes:
        200: Success
    """
    logger.info(
        "Received request to /api/endpoint",
        extra={"event": "request_received"}
    )
    
    # Log authorization header (without exposing the full token)
    auth_header = request.headers.get('Authorization', 'None')
    if auth_header and auth_header.startswith('Bearer '):
        logger.info(
            "Request includes Bearer token",
            extra={"event": "authenticated_request"}
        )
    else:
        logger.info(
            "Request does not include Bearer token",
            extra={"event": "unauthenticated_request"}
        )
    
    # Log other relevant headers
    logger.debug(f"Request headers: {dict(request.headers)}")
    
    # Construct response
    response_data = {
        "message": "Response from Service B",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "service": "service-b",
        "status": "success"
    }
    
    logger.info(
        "Returning successful response from Service B",
        extra={"event": "response_sent"}
    )
    
    return jsonify(response_data), 200


@app.route('/health', methods=['GET'])
def health():
    """Health check endpoint for Kubernetes probes.
    
    Returns:
        JSON response with health status
        
    Status Codes:
        200: Service is healthy
    """
    logger.debug("Health check requested")
    
    health_status = {
        "status": "healthy",
        "service": "service-b",
        "timestamp": datetime.now(timezone.utc).isoformat()
    }
    
    return jsonify(health_status), 200


if __name__ == '__main__':
    logger.info("Starting Service B Flask application on port 8080")
    app.run(host='0.0.0.0', port=8080, debug=False)
