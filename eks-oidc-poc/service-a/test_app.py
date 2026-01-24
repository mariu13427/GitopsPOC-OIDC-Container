"""Unit tests for Flask application endpoints.

This module tests all HTTP endpoints exposed by the Flask application,
including success cases and error handling scenarios.
"""

import pytest
import json
import os
from unittest.mock import Mock, patch, MagicMock
from datetime import datetime, timezone

# Import the Flask app and related modules
import app as app_module
from exceptions import (
    TokenNotFoundError,
    TokenValidationError,
    AudienceMismatchError,
    ServiceBConnectionError,
    ServiceBAuthError,
    ServiceBTimeoutError
)


@pytest.fixture
def client():
    """Create a test client for the Flask application."""
    # Set up test environment variables
    os.environ['SERVICE_B_URL'] = 'https://test-service-b.example.com'
    os.environ['OIDC_AUDIENCE'] = 'test-audience'
    os.environ['TOKEN_PATH'] = '/tmp/test-token'
    os.environ['LOG_LEVEL'] = 'ERROR'  # Reduce log noise during tests
    
    # Create test client
    app_module.app.config['TESTING'] = True
    with app_module.app.test_client() as client:
        yield client


@pytest.fixture
def mock_token_manager():
    """Create a mock TokenManager for testing."""
    mock = Mock()
    mock.get_token.return_value = "test.jwt.token"
    mock.validate_token.return_value = {
        'aud': ['test-audience'],
        'exp': int(datetime.now(timezone.utc).timestamp()) + 3600,
        'iss': 'https://test-issuer.example.com',
        'sub': 'system:serviceaccount:default:test-sa'
    }
    return mock


@pytest.fixture
def mock_service_b_client():
    """Create a mock ServiceBClient for testing."""
    mock = Mock()
    mock.call_service_b.return_value = {
        'message': 'Response from Service B',
        'received_at': datetime.now(timezone.utc).isoformat()
    }
    return mock


class TestHelloEndpoint:
    """Tests for the /hello endpoint."""
    
    def test_hello_returns_200_with_valid_token(self, client, mock_token_manager):
        """Test that /hello returns 200 with correct structure when token is valid."""
        # Patch the global token_manager
        with patch.object(app_module, 'token_manager', mock_token_manager):
            response = client.get('/hello')
            
            assert response.status_code == 200
            data = json.loads(response.data)
            
            # Verify response structure
            assert 'message' in data
            assert data['message'] == 'Hello World'
            assert 'timestamp' in data
            assert 'service' in data
            assert data['service'] == 'service-a'
            assert 'token_info' in data
            
            # Verify token_info structure
            token_info = data['token_info']
            assert 'audience' in token_info
            assert 'test-audience' in token_info['audience']
            assert 'expires_in' in token_info
            assert 'issuer' in token_info
            assert 'subject' in token_info
            
            # Verify TokenManager was called
            mock_token_manager.get_token.assert_called_once()
            mock_token_manager.validate_token.assert_called_once()
    
    def test_hello_returns_503_when_token_not_found(self, client, mock_token_manager):
        """Test that /hello returns 503 when token file is not found."""
        mock_token_manager.get_token.side_effect = TokenNotFoundError(
            "Token file not found"
        )
        
        with patch.object(app_module, 'token_manager', mock_token_manager):
            response = client.get('/hello')
            
            assert response.status_code == 503
            data = json.loads(response.data)
            
            assert 'error' in data
            assert data['error'] == 'token_unavailable'
            assert 'message' in data
            assert 'details' in data
    
    def test_hello_returns_500_when_audience_mismatch(self, client, mock_token_manager):
        """Test that /hello returns 500 when token audience doesn't match."""
        mock_token_manager.validate_token.side_effect = AudienceMismatchError(
            "Audience mismatch"
        )
        
        with patch.object(app_module, 'token_manager', mock_token_manager):
            response = client.get('/hello')
            
            assert response.status_code == 500
            data = json.loads(response.data)
            
            assert 'error' in data
            assert data['error'] == 'audience_mismatch'
            assert 'message' in data
    
    def test_hello_returns_500_when_token_validation_fails(self, client, mock_token_manager):
        """Test that /hello returns 500 when token validation fails."""
        mock_token_manager.validate_token.side_effect = TokenValidationError(
            "Invalid token"
        )
        
        with patch.object(app_module, 'token_manager', mock_token_manager):
            response = client.get('/hello')
            
            assert response.status_code == 500
            data = json.loads(response.data)
            
            assert 'error' in data
            assert data['error'] == 'token_invalid'


class TestCallServiceBEndpoint:
    """Tests for the /call-service-b endpoint."""
    
    def test_call_service_b_returns_200_with_valid_response(
        self, client, mock_service_b_client
    ):
        """Test that /call-service-b returns 200 with Service B response."""
        mock_config = Mock()
        mock_config.service_b_url = 'https://test-service-b.example.com'
        
        with patch.object(app_module, 'service_b_client', mock_service_b_client), \
             patch.object(app_module, 'config', mock_config):
            response = client.get('/call-service-b')
            
            assert response.status_code == 200
            data = json.loads(response.data)
            
            # Verify response structure
            assert 'status' in data
            assert data['status'] == 'success'
            assert 'service_b_response' in data
            assert 'request_metadata' in data
            
            # Verify service_b_response contains expected data
            service_b_response = data['service_b_response']
            assert 'message' in service_b_response
            assert service_b_response['message'] == 'Response from Service B'
            
            # Verify request_metadata
            metadata = data['request_metadata']
            assert 'url' in metadata
            assert 'duration_ms' in metadata
            assert 'timestamp' in metadata
            
            # Verify ServiceBClient was called
            mock_service_b_client.call_service_b.assert_called_once_with('/api/endpoint')
    
    def test_call_service_b_with_custom_endpoint(self, client, mock_service_b_client):
        """Test that /call-service-b accepts custom endpoint parameter."""
        mock_config = Mock()
        mock_config.service_b_url = 'https://test-service-b.example.com'
        
        with patch.object(app_module, 'service_b_client', mock_service_b_client), \
             patch.object(app_module, 'config', mock_config):
            response = client.get('/call-service-b?endpoint=/custom/path')
            
            assert response.status_code == 200
            
            # Verify ServiceBClient was called with custom endpoint
            mock_service_b_client.call_service_b.assert_called_once_with('/custom/path')
    
    def test_call_service_b_returns_503_when_token_not_found(
        self, client, mock_service_b_client
    ):
        """Test that /call-service-b returns 503 when token is not found."""
        mock_service_b_client.call_service_b.side_effect = TokenNotFoundError(
            "Token file not found"
        )
        
        with patch.object(app_module, 'service_b_client', mock_service_b_client):
            response = client.get('/call-service-b')
            
            assert response.status_code == 503
            data = json.loads(response.data)
            
            assert 'error' in data
            assert data['error'] == 'token_unavailable'
    
    def test_call_service_b_returns_500_when_token_validation_fails(
        self, client, mock_service_b_client
    ):
        """Test that /call-service-b returns 500 when token validation fails."""
        mock_service_b_client.call_service_b.side_effect = TokenValidationError(
            "Invalid token"
        )
        
        with patch.object(app_module, 'service_b_client', mock_service_b_client):
            response = client.get('/call-service-b')
            
            assert response.status_code == 500
            data = json.loads(response.data)
            
            assert 'error' in data
            assert data['error'] == 'token_invalid'
    
    def test_call_service_b_returns_502_when_auth_fails(
        self, client, mock_service_b_client
    ):
        """Test that /call-service-b returns 502 when Service B rejects auth."""
        mock_service_b_client.call_service_b.side_effect = ServiceBAuthError(
            "Service B returned 401"
        )
        
        with patch.object(app_module, 'service_b_client', mock_service_b_client):
            response = client.get('/call-service-b')
            
            assert response.status_code == 502
            data = json.loads(response.data)
            
            assert 'error' in data
            assert data['error'] == 'service_b_auth_failed'
    
    def test_call_service_b_returns_504_when_timeout(
        self, client, mock_service_b_client
    ):
        """Test that /call-service-b returns 504 when request times out."""
        mock_service_b_client.call_service_b.side_effect = ServiceBTimeoutError(
            "Request timed out"
        )
        
        with patch.object(app_module, 'service_b_client', mock_service_b_client):
            response = client.get('/call-service-b')
            
            assert response.status_code == 504
            data = json.loads(response.data)
            
            assert 'error' in data
            assert data['error'] == 'service_b_timeout'
    
    def test_call_service_b_returns_502_when_connection_fails(
        self, client, mock_service_b_client
    ):
        """Test that /call-service-b returns 502 when connection fails."""
        mock_service_b_client.call_service_b.side_effect = ServiceBConnectionError(
            "Connection failed"
        )
        
        with patch.object(app_module, 'service_b_client', mock_service_b_client):
            response = client.get('/call-service-b')
            
            assert response.status_code == 502
            data = json.loads(response.data)
            
            assert 'error' in data
            assert data['error'] == 'service_b_connection_failed'


class TestHealthEndpoint:
    """Tests for the /health endpoint."""
    
    def test_health_returns_200_when_all_checks_pass(self, client):
        """Test that /health returns 200 when all health checks pass."""
        # Create a temporary token file
        token_path = '/tmp/test-health-token'
        with open(token_path, 'w') as f:
            f.write('test.token.content')
        
        try:
            # Mock the config to use our test token path
            mock_config = Mock()
            mock_config.token_path = token_path
            
            # Mock token_manager and service_b_client as initialized
            mock_token_manager = Mock()
            mock_service_b_client = Mock()
            
            with patch.object(app_module, 'config', mock_config), \
                 patch.object(app_module, 'token_manager', mock_token_manager), \
                 patch.object(app_module, 'service_b_client', mock_service_b_client):
                
                response = client.get('/health')
                
                assert response.status_code == 200
                data = json.loads(response.data)
                
                # Verify response structure
                assert 'status' in data
                assert data['status'] == 'healthy'
                assert 'service' in data
                assert data['service'] == 'service-a'
                assert 'timestamp' in data
                assert 'checks' in data
                
                # Verify all checks passed
                checks = data['checks']
                assert 'configuration' in checks
                assert checks['configuration']['status'] == 'healthy'
                assert 'token_file' in checks
                assert checks['token_file']['status'] == 'healthy'
                assert 'service_b_client' in checks
                assert checks['service_b_client']['status'] == 'healthy'
        finally:
            # Clean up test file
            if os.path.exists(token_path):
                os.remove(token_path)
    
    def test_health_returns_503_when_token_file_missing(self, client):
        """Test that /health returns 503 when token file doesn't exist."""
        # Mock the config with a non-existent token path
        mock_config = Mock()
        mock_config.token_path = '/tmp/nonexistent-token-file'
        
        mock_token_manager = Mock()
        mock_service_b_client = Mock()
        
        with patch.object(app_module, 'config', mock_config), \
             patch.object(app_module, 'token_manager', mock_token_manager), \
             patch.object(app_module, 'service_b_client', mock_service_b_client):
            
            response = client.get('/health')
            
            assert response.status_code == 503
            data = json.loads(response.data)
            
            assert data['status'] == 'unhealthy'
            assert 'checks' in data
            assert 'token_file' in data['checks']
            assert data['checks']['token_file']['status'] == 'unhealthy'
    
    def test_health_returns_503_when_config_not_loaded(self, client):
        """Test that /health returns 503 when configuration is not loaded."""
        with patch.object(app_module, 'config', None):
            response = client.get('/health')
            
            assert response.status_code == 503
            data = json.loads(response.data)
            
            assert data['status'] == 'unhealthy'
            assert 'checks' in data
            assert 'configuration' in data['checks']
            assert data['checks']['configuration']['status'] == 'unhealthy'
    
    def test_health_returns_503_when_token_manager_not_initialized(self, client):
        """Test that /health returns 503 when TokenManager is not initialized."""
        mock_config = Mock()
        mock_config.token_path = '/tmp/test-token'
        
        with patch.object(app_module, 'config', mock_config), \
             patch.object(app_module, 'token_manager', None):
            
            response = client.get('/health')
            
            assert response.status_code == 503
            data = json.loads(response.data)
            
            assert data['status'] == 'unhealthy'
            assert 'checks' in data
            assert 'token_manager' in data['checks']
            assert data['checks']['token_manager']['status'] == 'unhealthy'
    
    def test_health_returns_503_when_service_b_client_not_initialized(self, client):
        """Test that /health returns 503 when ServiceBClient is not initialized."""
        token_path = '/tmp/test-health-token-2'
        with open(token_path, 'w') as f:
            f.write('test.token.content')
        
        try:
            mock_config = Mock()
            mock_config.token_path = token_path
            mock_token_manager = Mock()
            
            with patch.object(app_module, 'config', mock_config), \
                 patch.object(app_module, 'token_manager', mock_token_manager), \
                 patch.object(app_module, 'service_b_client', None):
                
                response = client.get('/health')
                
                assert response.status_code == 503
                data = json.loads(response.data)
                
                assert data['status'] == 'unhealthy'
                assert 'checks' in data
                assert 'service_b_client' in data['checks']
                assert data['checks']['service_b_client']['status'] == 'unhealthy'
        finally:
            if os.path.exists(token_path):
                os.remove(token_path)


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
