"""Unit tests for ServiceBClient.

This module tests the HTTP client functionality for communicating with Service B,
including token handling, request construction, and error scenarios.
"""

import pytest
from unittest.mock import Mock, patch, MagicMock
import requests
from requests.exceptions import Timeout, ConnectionError, RequestException

from service_b_client import ServiceBClient
from token_manager import TokenManager
from exceptions import (
    ServiceBAuthError,
    ServiceBTimeoutError,
    ServiceBConnectionError,
    TokenNotFoundError,
    TokenValidationError
)


@pytest.fixture
def mock_token_manager():
    """Create a mock TokenManager for testing."""
    mock_tm = Mock(spec=TokenManager)
    mock_tm.get_token.return_value = "mock.jwt.token"
    mock_tm.validate_token.return_value = {
        "aud": ["custom-audience"],
        "sub": "system:serviceaccount:default:service-a-sa",
        "iss": "https://oidc.eks.region.amazonaws.com/id/CLUSTER_ID",
        "exp": 1735000000
    }
    return mock_tm


@pytest.fixture
def service_b_client(mock_token_manager):
    """Create a ServiceBClient instance for testing."""
    return ServiceBClient(
        base_url="https://service-b.example.com",
        token_manager=mock_token_manager,
        connection_timeout=5,
        read_timeout=10
    )


def create_mock_response(status_code=200, json_data=None, text="", content=None):
    """Helper function to create a properly configured mock response."""
    mock_response = Mock()
    mock_response.status_code = status_code
    if json_data is not None:
        mock_response.json.return_value = json_data
        if content is None:
            import json as json_module
            content = json_module.dumps(json_data).encode('utf-8')
    if content is not None:
        mock_response.content = content
    else:
        mock_response.content = text.encode('utf-8') if text else b''
    mock_response.text = text
    mock_response.reason = ""
    mock_response.headers = {}
    return mock_response


class TestServiceBClientInit:
    """Tests for ServiceBClient initialization."""
    
    def test_init_with_valid_parameters(self, mock_token_manager):
        """Test that ServiceBClient initializes correctly with valid parameters."""
        client = ServiceBClient(
            base_url="https://service-b.example.com",
            token_manager=mock_token_manager
        )
        
        assert client.base_url == "https://service-b.example.com"
        assert client.token_manager == mock_token_manager
        assert client.connection_timeout == 5
        assert client.read_timeout == 10
        assert client.session is not None
    
    def test_init_strips_trailing_slash(self, mock_token_manager):
        """Test that trailing slash is removed from base_url."""
        client = ServiceBClient(
            base_url="https://service-b.example.com/",
            token_manager=mock_token_manager
        )
        
        assert client.base_url == "https://service-b.example.com"
    
    def test_init_with_custom_timeouts(self, mock_token_manager):
        """Test initialization with custom timeout values."""
        client = ServiceBClient(
            base_url="https://service-b.example.com",
            token_manager=mock_token_manager,
            connection_timeout=3,
            read_timeout=15
        )
        
        assert client.connection_timeout == 3
        assert client.read_timeout == 15


class TestServiceBClientHeaders:
    """Tests for HTTP header construction."""
    
    @patch('service_b_client.requests.Session.request')
    def test_authorization_header_construction(
        self,
        mock_request,
        service_b_client,
        mock_token_manager
    ):
        """Test that Authorization header is constructed correctly."""
        # Setup mock response
        mock_response = create_mock_response(json_data={"status": "ok"})
        mock_request.return_value = mock_response
        
        # Make request
        service_b_client.call_service_b("/api/endpoint")
        
        # Verify Authorization header was set correctly
        call_args = mock_request.call_args
        headers = call_args.kwargs['headers']
        
        assert 'Authorization' in headers
        assert headers['Authorization'] == "Bearer mock.jwt.token"
    
    @patch('service_b_client.requests.Session.request')
    def test_content_type_header(
        self,
        mock_request,
        service_b_client
    ):
        """Test that Content-Type header is set to application/json."""
        mock_response = create_mock_response(json_data={"status": "ok"})
        mock_request.return_value = mock_response
        
        service_b_client.call_service_b("/api/endpoint")
        
        call_args = mock_request.call_args
        headers = call_args.kwargs['headers']
        
        assert headers['Content-Type'] == "application/json"
    
    @patch('service_b_client.requests.Session.request')
    def test_user_agent_header(
        self,
        mock_request,
        service_b_client
    ):
        """Test that User-Agent header is set."""
        mock_response = create_mock_response(json_data={"status": "ok"})
        mock_request.return_value = mock_response
        
        service_b_client.call_service_b("/api/endpoint")
        
        call_args = mock_request.call_args
        headers = call_args.kwargs['headers']
        
        assert 'User-Agent' in headers
        assert headers['User-Agent'] == "ServiceA-Client/1.0"


class TestServiceBClientSuccessfulRequests:
    """Tests for successful HTTP requests."""
    
    @patch('service_b_client.requests.Session.request')
    def test_successful_get_request(
        self,
        mock_request,
        service_b_client
    ):
        """Test successful GET request returns response data."""
        expected_response = {
            "message": "Hello from Service B",
            "timestamp": "2024-12-22T10:30:00Z"
        }
        
        mock_response = create_mock_response(json_data=expected_response)
        mock_request.return_value = mock_response
        
        result = service_b_client.call_service_b("/api/endpoint")
        
        assert result == expected_response
        
        # Verify request was made with correct parameters
        call_args = mock_request.call_args
        assert call_args.kwargs['method'] == 'GET'
        assert call_args.kwargs['url'] == "https://service-b.example.com/api/endpoint"
    
    @patch('service_b_client.requests.Session.request')
    def test_successful_post_request_with_data(
        self,
        mock_request,
        service_b_client
    ):
        """Test successful POST request with JSON data."""
        request_data = {"key": "value"}
        expected_response = {"status": "created", "id": 123}
        
        mock_response = create_mock_response(json_data=expected_response)
        mock_request.return_value = mock_response
        
        result = service_b_client.call_service_b(
            "/api/endpoint",
            method="POST",
            data=request_data
        )
        
        assert result == expected_response
        
        # Verify request parameters
        call_args = mock_request.call_args
        assert call_args.kwargs['method'] == 'POST'
        assert call_args.kwargs['json'] == request_data
    
    @patch('service_b_client.requests.Session.request')
    def test_request_with_query_parameters(
        self,
        mock_request,
        service_b_client
    ):
        """Test request with query parameters."""
        params = {"filter": "active", "limit": 10}
        
        mock_response = create_mock_response(json_data={"results": []})
        mock_request.return_value = mock_response
        
        service_b_client.call_service_b("/api/endpoint", params=params)
        
        call_args = mock_request.call_args
        assert call_args.kwargs['params'] == params
    
    @patch('service_b_client.requests.Session.request')
    def test_endpoint_without_leading_slash(
        self,
        mock_request,
        service_b_client
    ):
        """Test that endpoint without leading slash is handled correctly."""
        mock_response = create_mock_response(json_data={"status": "ok"})
        mock_request.return_value = mock_response
        
        service_b_client.call_service_b("api/endpoint")
        
        call_args = mock_request.call_args
        assert call_args.kwargs['url'] == "https://service-b.example.com/api/endpoint"
    
    @patch('service_b_client.requests.Session.request')
    def test_non_json_response_handling(
        self,
        mock_request,
        service_b_client
    ):
        """Test handling of non-JSON responses."""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.side_effect = ValueError("Not JSON")
        mock_response.text = "Plain text response"
        mock_response.content = b"Plain text response"
        mock_response.headers = {"Content-Type": "text/plain"}
        mock_request.return_value = mock_response
        
        result = service_b_client.call_service_b("/api/endpoint")
        
        assert result['status'] == 'success'
        assert result['content'] == "Plain text response"
        assert result['content_type'] == "text/plain"


class TestServiceBClientAuthenticationErrors:
    """Tests for authentication and authorization error handling."""
    
    @patch('service_b_client.requests.Session.request')
    def test_401_unauthorized_error(
        self,
        mock_request,
        service_b_client
    ):
        """Test that 401 Unauthorized raises ServiceBAuthError."""
        mock_response = create_mock_response(status_code=401)
        mock_response.reason = "Unauthorized"
        mock_request.return_value = mock_response
        
        with pytest.raises(ServiceBAuthError) as exc_info:
            service_b_client.call_service_b("/api/endpoint")
        
        assert "401 Unauthorized" in str(exc_info.value)
        assert "invalid or expired" in str(exc_info.value)
    
    @patch('service_b_client.requests.Session.request')
    def test_403_forbidden_error(
        self,
        mock_request,
        service_b_client
    ):
        """Test that 403 Forbidden raises ServiceBAuthError."""
        mock_response = create_mock_response(status_code=403)
        mock_response.reason = "Forbidden"
        mock_request.return_value = mock_response
        
        with pytest.raises(ServiceBAuthError) as exc_info:
            service_b_client.call_service_b("/api/endpoint")
        
        assert "403 Forbidden" in str(exc_info.value)
        assert "lacks required permissions" in str(exc_info.value)


class TestServiceBClientTimeoutErrors:
    """Tests for timeout error handling."""
    
    @patch('service_b_client.requests.Session.request')
    def test_timeout_error(
        self,
        mock_request,
        service_b_client
    ):
        """Test that request timeout raises ServiceBTimeoutError."""
        mock_request.side_effect = Timeout("Connection timed out")
        
        with pytest.raises(ServiceBTimeoutError) as exc_info:
            service_b_client.call_service_b("/api/endpoint")
        
        assert "timed out" in str(exc_info.value)
        assert "15 seconds" in str(exc_info.value)  # 5 + 10


class TestServiceBClientConnectionErrors:
    """Tests for connection error handling."""
    
    @patch('service_b_client.requests.Session.request')
    def test_connection_error(
        self,
        mock_request,
        service_b_client
    ):
        """Test that connection failure raises ServiceBConnectionError."""
        mock_request.side_effect = ConnectionError("Failed to establish connection")
        
        with pytest.raises(ServiceBConnectionError) as exc_info:
            service_b_client.call_service_b("/api/endpoint")
        
        assert "Failed to establish connection" in str(exc_info.value)
        assert "unavailable or unreachable" in str(exc_info.value)
    
    @patch('service_b_client.requests.Session.request')
    def test_generic_request_exception(
        self,
        mock_request,
        service_b_client
    ):
        """Test that generic RequestException raises ServiceBConnectionError."""
        mock_request.side_effect = RequestException("Unknown error")
        
        with pytest.raises(ServiceBConnectionError) as exc_info:
            service_b_client.call_service_b("/api/endpoint")
        
        assert "Request to Service B failed" in str(exc_info.value)
    
    @patch('service_b_client.requests.Session.request')
    def test_http_500_error(
        self,
        mock_request,
        service_b_client
    ):
        """Test that HTTP 500 error raises ServiceBConnectionError."""
        mock_response = create_mock_response(status_code=500, text="Server error details")
        mock_response.reason = "Internal Server Error"
        mock_request.return_value = mock_response
        
        with pytest.raises(ServiceBConnectionError) as exc_info:
            service_b_client.call_service_b("/api/endpoint")
        
        assert "500" in str(exc_info.value)
    
    @patch('service_b_client.requests.Session.request')
    def test_http_502_error(
        self,
        mock_request,
        service_b_client
    ):
        """Test that HTTP 502 error raises ServiceBConnectionError."""
        mock_response = create_mock_response(status_code=502, text="Gateway error")
        mock_response.reason = "Bad Gateway"
        mock_request.return_value = mock_response
        
        with pytest.raises(ServiceBConnectionError) as exc_info:
            service_b_client.call_service_b("/api/endpoint")
        
        assert "502" in str(exc_info.value)


class TestServiceBClientTokenHandling:
    """Tests for token retrieval and validation."""
    
    @patch('service_b_client.requests.Session.request')
    def test_token_retrieved_from_manager(
        self,
        mock_request,
        service_b_client,
        mock_token_manager
    ):
        """Test that token is retrieved from TokenManager."""
        mock_response = create_mock_response(json_data={"status": "ok"})
        mock_request.return_value = mock_response
        
        service_b_client.call_service_b("/api/endpoint")
        
        # Verify token was requested from TokenManager
        mock_token_manager.get_token.assert_called_once()
    
    @patch('service_b_client.requests.Session.request')
    def test_token_validated_before_use(
        self,
        mock_request,
        service_b_client,
        mock_token_manager
    ):
        """Test that token is validated before making request."""
        mock_response = create_mock_response(json_data={"status": "ok"})
        mock_request.return_value = mock_response
        
        service_b_client.call_service_b("/api/endpoint")
        
        # Verify token was validated
        mock_token_manager.validate_token.assert_called_once_with("mock.jwt.token")
    
    def test_token_not_found_error_propagates(
        self,
        service_b_client,
        mock_token_manager
    ):
        """Test that TokenNotFoundError from TokenManager propagates."""
        mock_token_manager.get_token.side_effect = TokenNotFoundError(
            "Token file not found"
        )
        
        with pytest.raises(TokenNotFoundError):
            service_b_client.call_service_b("/api/endpoint")
    
    def test_token_validation_error_propagates(
        self,
        service_b_client,
        mock_token_manager
    ):
        """Test that TokenValidationError from TokenManager propagates."""
        mock_token_manager.validate_token.side_effect = TokenValidationError(
            "Invalid token"
        )
        
        with pytest.raises(TokenValidationError):
            service_b_client.call_service_b("/api/endpoint")


class TestServiceBClientTimeoutConfiguration:
    """Tests for timeout configuration."""
    
    @patch('service_b_client.requests.Session.request')
    def test_timeout_tuple_passed_to_request(
        self,
        mock_request,
        service_b_client
    ):
        """Test that timeout tuple is passed correctly to requests."""
        mock_response = create_mock_response(json_data={"status": "ok"})
        mock_request.return_value = mock_response
        
        service_b_client.call_service_b("/api/endpoint")
        
        call_args = mock_request.call_args
        timeout = call_args.kwargs['timeout']
        
        assert timeout == (5, 10)  # (connection_timeout, read_timeout)
