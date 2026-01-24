"""Unit tests for TokenManager.

This module contains comprehensive unit tests for the TokenManager class,
covering token reading, validation, and expiration checking.
"""

import pytest
import jwt
import os
import tempfile
from datetime import datetime, timezone, timedelta
from unittest.mock import patch, mock_open

from token_manager import TokenManager
from exceptions import TokenNotFoundError, TokenValidationError, AudienceMismatchError


class TestTokenManagerInit:
    """Tests for TokenManager initialization."""
    
    def test_init_stores_parameters(self):
        """Test that __init__ correctly stores token_path and expected_audience."""
        token_path = "/var/run/secrets/tokens/oidc-token"
        expected_audience = "custom-audience"
        
        manager = TokenManager(token_path, expected_audience)
        
        assert manager.token_path == token_path
        assert manager.expected_audience == expected_audience


class TestGetToken:
    """Tests for the get_token method."""
    
    def test_get_token_success(self):
        """Test successful token reading from filesystem."""
        # Create a temporary file with a token
        with tempfile.NamedTemporaryFile(mode='w', delete=False) as f:
            f.write("test.token.here")
            temp_path = f.name
        
        try:
            manager = TokenManager(temp_path, "custom-audience")
            token = manager.get_token()
            
            assert token == "test.token.here"
        finally:
            os.unlink(temp_path)
    
    def test_get_token_strips_whitespace(self):
        """Test that get_token strips leading/trailing whitespace."""
        with tempfile.NamedTemporaryFile(mode='w', delete=False) as f:
            f.write("  test.token.here\n  ")
            temp_path = f.name
        
        try:
            manager = TokenManager(temp_path, "custom-audience")
            token = manager.get_token()
            
            assert token == "test.token.here"
        finally:
            os.unlink(temp_path)
    
    def test_get_token_file_not_exists(self):
        """Test error when token file does not exist."""
        manager = TokenManager("/nonexistent/path/token", "custom-audience")
        
        with pytest.raises(TokenNotFoundError) as exc_info:
            manager.get_token()
        
        assert "not found" in str(exc_info.value).lower()
        assert "/nonexistent/path/token" in str(exc_info.value)
    
    def test_get_token_empty_file(self):
        """Test error when token file is empty."""
        with tempfile.NamedTemporaryFile(mode='w', delete=False) as f:
            f.write("")
            temp_path = f.name
        
        try:
            manager = TokenManager(temp_path, "custom-audience")
            
            with pytest.raises(TokenNotFoundError) as exc_info:
                manager.get_token()
            
            assert "empty" in str(exc_info.value).lower()
        finally:
            os.unlink(temp_path)
    
    def test_get_token_io_error(self):
        """Test error handling when file cannot be read."""
        with tempfile.NamedTemporaryFile(mode='w', delete=False) as f:
            temp_path = f.name
        
        try:
            # Make file unreadable
            os.chmod(temp_path, 0o000)
            
            manager = TokenManager(temp_path, "custom-audience")
            
            with pytest.raises(TokenNotFoundError) as exc_info:
                manager.get_token()
            
            assert "failed to read" in str(exc_info.value).lower()
        finally:
            os.chmod(temp_path, 0o644)
            os.unlink(temp_path)


class TestValidateToken:
    """Tests for the validate_token method."""
    
    def create_test_token(self, audience, exp=None, include_exp=True):
        """Helper to create a test JWT token.
        
        Args:
            audience: Audience claim value (string or list)
            exp: Expiration timestamp (defaults to 1 hour from now)
            include_exp: Whether to include exp claim
        
        Returns:
            str: Encoded JWT token
        """
        if exp is None:
            exp = datetime.now(timezone.utc) + timedelta(hours=1)
            exp = int(exp.timestamp())
        
        payload = {
            "aud": audience,
            "iss": "https://oidc.eks.us-east-1.amazonaws.com/id/TEST",
            "sub": "system:serviceaccount:default:service-a-sa",
            "iat": int(datetime.now(timezone.utc).timestamp()),
        }
        
        if include_exp:
            payload["exp"] = exp
        
        # Use HS256 for testing since we're not verifying signatures
        # In production, tokens will be RS256 but we decode without verification
        token = jwt.encode(payload, "secret", algorithm="HS256")
        return token
    
    def test_validate_token_success_string_audience(self):
        """Test successful validation with string audience."""
        token = self.create_test_token("custom-audience")
        manager = TokenManager("/path/to/token", "custom-audience")
        
        claims = manager.validate_token(token)
        
        assert claims["aud"] == "custom-audience"
        assert "iss" in claims
        assert "sub" in claims
    
    def test_validate_token_success_list_audience(self):
        """Test successful validation with list audience."""
        token = self.create_test_token(["custom-audience", "other-audience"])
        manager = TokenManager("/path/to/token", "custom-audience")
        
        claims = manager.validate_token(token)
        
        assert "custom-audience" in claims["aud"]
    
    def test_validate_token_audience_mismatch(self):
        """Test validation fails when audience doesn't match."""
        token = self.create_test_token("wrong-audience")
        manager = TokenManager("/path/to/token", "custom-audience")
        
        with pytest.raises(AudienceMismatchError) as exc_info:
            manager.validate_token(token)
        
        assert "custom-audience" in str(exc_info.value)
        assert "wrong-audience" in str(exc_info.value)
    
    def test_validate_token_missing_audience(self):
        """Test validation fails when audience claim is missing."""
        # Create token without audience
        payload = {
            "iss": "https://oidc.eks.us-east-1.amazonaws.com/id/TEST",
            "sub": "system:serviceaccount:default:service-a-sa",
            "exp": int((datetime.now(timezone.utc) + timedelta(hours=1)).timestamp()),
        }
        token = jwt.encode(payload, "secret", algorithm="HS256")
        
        manager = TokenManager("/path/to/token", "custom-audience")
        
        with pytest.raises(TokenValidationError) as exc_info:
            manager.validate_token(token)
        
        assert "aud" in str(exc_info.value).lower()
    
    def test_validate_token_malformed(self):
        """Test validation fails with malformed token."""
        manager = TokenManager("/path/to/token", "custom-audience")
        
        with pytest.raises(TokenValidationError) as exc_info:
            manager.validate_token("not.a.valid.jwt.token")
        
        assert "decode" in str(exc_info.value).lower() or "invalid" in str(exc_info.value).lower()
    
    def test_validate_token_invalid_format(self):
        """Test validation fails with completely invalid token format."""
        manager = TokenManager("/path/to/token", "custom-audience")
        
        with pytest.raises(TokenValidationError):
            manager.validate_token("invalid-token-format")


class TestIsTokenExpired:
    """Tests for the is_token_expired method."""
    
    def create_test_token_with_exp(self, exp_timestamp):
        """Helper to create a test JWT token with specific expiration.
        
        Args:
            exp_timestamp: Expiration timestamp
        
        Returns:
            str: Encoded JWT token
        """
        payload = {
            "aud": "custom-audience",
            "iss": "https://oidc.eks.us-east-1.amazonaws.com/id/TEST",
            "sub": "system:serviceaccount:default:service-a-sa",
            "iat": int(datetime.now(timezone.utc).timestamp()),
            "exp": exp_timestamp,
        }
        token = jwt.encode(payload, "secret", algorithm="HS256")
        return token
    
    def test_is_token_expired_not_expired(self):
        """Test that a valid token is not detected as expired."""
        # Create token that expires in 1 hour
        exp = int((datetime.now(timezone.utc) + timedelta(hours=1)).timestamp())
        token = self.create_test_token_with_exp(exp)
        
        manager = TokenManager("/path/to/token", "custom-audience")
        
        assert manager.is_token_expired(token) is False
    
    def test_is_token_expired_expired(self):
        """Test that an expired token is detected."""
        # Create token that expired 1 hour ago
        exp = int((datetime.now(timezone.utc) - timedelta(hours=1)).timestamp())
        token = self.create_test_token_with_exp(exp)
        
        manager = TokenManager("/path/to/token", "custom-audience")
        
        assert manager.is_token_expired(token) is True
    
    def test_is_token_expired_just_expired(self):
        """Test that a token that just expired is detected."""
        # Create token that expired 1 second ago
        exp = int((datetime.now(timezone.utc) - timedelta(seconds=1)).timestamp())
        token = self.create_test_token_with_exp(exp)
        
        manager = TokenManager("/path/to/token", "custom-audience")
        
        assert manager.is_token_expired(token) is True
    
    def test_is_token_expired_missing_exp_claim(self):
        """Test error when token is missing exp claim."""
        # Create token without exp claim
        payload = {
            "aud": "custom-audience",
            "iss": "https://oidc.eks.us-east-1.amazonaws.com/id/TEST",
            "sub": "system:serviceaccount:default:service-a-sa",
        }
        token = jwt.encode(payload, "secret", algorithm="HS256")
        
        manager = TokenManager("/path/to/token", "custom-audience")
        
        with pytest.raises(TokenValidationError) as exc_info:
            manager.is_token_expired(token)
        
        assert "exp" in str(exc_info.value).lower()
    
    def test_is_token_expired_malformed_token(self):
        """Test error handling with malformed token."""
        manager = TokenManager("/path/to/token", "custom-audience")
        
        with pytest.raises(TokenValidationError):
            manager.is_token_expired("invalid-token")


class TestTokenManagerIntegration:
    """Integration tests combining multiple TokenManager methods."""
    
    def test_full_workflow(self):
        """Test complete workflow: read token, validate, check expiration."""
        # Create a valid token
        exp = int((datetime.now(timezone.utc) + timedelta(hours=1)).timestamp())
        payload = {
            "aud": "custom-audience",
            "iss": "https://oidc.eks.us-east-1.amazonaws.com/id/TEST",
            "sub": "system:serviceaccount:default:service-a-sa",
            "iat": int(datetime.now(timezone.utc).timestamp()),
            "exp": exp,
        }
        token = jwt.encode(payload, "secret", algorithm="HS256")
        
        # Write token to temporary file
        with tempfile.NamedTemporaryFile(mode='w', delete=False) as f:
            f.write(token)
            temp_path = f.name
        
        try:
            manager = TokenManager(temp_path, "custom-audience")
            
            # Read token
            read_token = manager.get_token()
            assert read_token == token
            
            # Validate token
            claims = manager.validate_token(read_token)
            assert claims["aud"] == "custom-audience"
            
            # Check expiration
            is_expired = manager.is_token_expired(read_token)
            assert is_expired is False
            
        finally:
            os.unlink(temp_path)
