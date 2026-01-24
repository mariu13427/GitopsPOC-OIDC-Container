# Testing Guide - EKS OIDC Cross-Account Integration

This guide provides comprehensive testing procedures to verify the EKS OIDC cross-account integration is working correctly.

## Table of Contents

1. [Prerequisites](#prerequisites)
2. [Token Verification](#token-verification)
3. [Service A Testing](#service-a-testing)
4. [Service B Testing](#service-b-testing)
5. [End-to-End Integration Testing](#end-to-end-integration-testing)
6. [Negative Testing](#negative-testing)
7. [Performance Testing](#performance-testing)
8. [Troubleshooting Common Issues](#troubleshooting-common-issues)

## Prerequisites

### Required Tools

- `kubectl` configured for both clusters
- `curl` or similar HTTP client
- `jq` for JSON parsing
- `base64` for decoding JWTs
- `openssl` (optional, for advanced token inspection)

### Environment Setup

```bash
# Set cluster contexts
export CLUSTER_A_CONTEXT="cluster-a-context"
export CLUSTER_B_CONTEXT="cluster-b-context"

# Set service URLs (update with your actual URLs)
export SERVICE_A_URL="http://your-service-a-ingress.example.com"
export SERVICE_B_URL="https://your-service-b-ingress.example.com"

# Set namespace (if using non-default)
export NAMESPACE="oidc-poc"
```

## Token Verification

### Test 1: Verify Token File Exists

```bash
# Switch to Cluster A
kubectl config use-context $CLUSTER_A_CONTEXT

# Get Service A pod name
export POD_A=$(kubectl get pod -l app=service-a -n $NAMESPACE -o jsonpath='{.items[0].metadata.name}')

# Check if token file exists
kubectl exec -n $NAMESPACE $POD_A -- ls -la /var/run/secrets/tokens/

# Expected output: oidc-token file should be present
```

### Test 2: Read and Decode Token

```bash
# Read the token
kubectl exec -n $NAMESPACE $POD_A -- cat /var/run/secrets/tokens/oidc-token

# Decode the JWT payload (middle section)
kubectl exec -n $NAMESPACE $POD_A -- sh -c \
  'cat /var/run/secrets/tokens/oidc-token | cut -d"." -f2 | base64 -d' | jq .

# Expected output: JSON with claims including aud, iss, exp, sub
```

### Test 3: Verify Token Claims

```bash
# Extract and verify specific claims
TOKEN_CLAIMS=$(kubectl exec -n $NAMESPACE $POD_A -- sh -c \
  'cat /var/run/secrets/tokens/oidc-token | cut -d"." -f2 | base64 -d')

# Verify audience
echo $TOKEN_CLAIMS | jq -r '.aud[]'
# Expected: custom-audience

# Verify issuer (should match Cluster A OIDC provider)
echo $TOKEN_CLAIMS | jq -r '.iss'
# Expected: https://oidc.eks.region.amazonaws.com/id/CLUSTER_ID

# Verify expiration (should be in the future)
EXP=$(echo $TOKEN_CLAIMS | jq -r '.exp')
NOW=$(date +%s)
echo "Token expires in: $(( ($EXP - $NOW) / 60 )) minutes"

# Verify subject (should reference the ServiceAccount)
echo $TOKEN_CLAIMS | jq -r '.sub'
# Expected: system:serviceaccount:default:service-a-sa
```

### Test 4: Verify Token Structure

```bash
# Get full token
TOKEN=$(kubectl exec -n $NAMESPACE $POD_A -- cat /var/run/secrets/tokens/oidc-token)

# Count sections (should be 3: header.payload.signature)
echo $TOKEN | awk -F'.' '{print NF}'
# Expected: 3

# Decode header
echo $TOKEN | cut -d'.' -f1 | base64 -d | jq .
# Expected: {"alg":"RS256","kid":"..."}

# Decode payload
echo $TOKEN | cut -d'.' -f2 | base64 -d | jq .
# Expected: Full claims object
```

### Test 5: Verify Token Rotation

```bash
# Get current token
TOKEN1=$(kubectl exec -n $NAMESPACE $POD_A -- cat /var/run/secrets/tokens/oidc-token)

# Wait for token to be close to expiration (or force pod restart)
# For testing, you can reduce expirationSeconds in deployment and restart

# Restart pod to trigger new token
kubectl rollout restart deployment service-a -n $NAMESPACE
kubectl wait --for=condition=ready pod -l app=service-a -n $NAMESPACE --timeout=60s

# Get new pod name
export POD_A=$(kubectl get pod -l app=service-a -n $NAMESPACE -o jsonpath='{.items[0].metadata.name}')

# Get new token
TOKEN2=$(kubectl exec -n $NAMESPACE $POD_A -- cat /var/run/secrets/tokens/oidc-token)

# Verify tokens are different
if [ "$TOKEN1" != "$TOKEN2" ]; then
  echo "✓ Token rotation verified - tokens are different"
else
  echo "✗ Token rotation failed - tokens are the same"
fi
```

## Service A Testing

### Test 6: Health Check Endpoint

```bash
# Test health endpoint
curl -v $SERVICE_A_URL/health

# Expected: 200 OK
# Response: {"status": "healthy"}
```

### Test 7: Hello Endpoint

```bash
# Test hello endpoint
curl -s $SERVICE_A_URL/hello | jq .

# Expected output structure:
# {
#   "message": "Hello World",
#   "timestamp": "2024-12-23T...",
#   "service": "service-a",
#   "token_info": {
#     "audience": "custom-audience",
#     "expires_in": 3456
#   }
# }

# Verify response fields
RESPONSE=$(curl -s $SERVICE_A_URL/hello)
echo $RESPONSE | jq -e '.message == "Hello World"' && echo "✓ Message correct"
echo $RESPONSE | jq -e '.token_info.audience == "custom-audience"' && echo "✓ Audience correct"
echo $RESPONSE | jq -e '.token_info.expires_in > 0' && echo "✓ Token not expired"
```

### Test 8: Service A Logs

```bash
# Check Service A logs for errors
kubectl logs -n $NAMESPACE -l app=service-a --tail=50

# Look for:
# - Token read successfully
# - Token validated successfully
# - No error messages
```

## Service B Testing

### Test 9: Direct Access Without Token (Should Fail)

```bash
# Attempt to access Service B without authentication
curl -v $SERVICE_B_URL/api/endpoint

# Expected: 403 Forbidden
# Response: RBAC: access denied
```

### Test 10: Direct Access With Valid Token (Should Succeed)

```bash
# Get token from Service A pod
kubectl config use-context $CLUSTER_A_CONTEXT
TOKEN=$(kubectl exec -n $NAMESPACE $POD_A -- cat /var/run/secrets/tokens/oidc-token)

# Make authenticated request to Service B
curl -v -H "Authorization: Bearer $TOKEN" $SERVICE_B_URL/api/endpoint

# Expected: 200 OK
# Response: JSON with message from Service B
```

### Test 11: Service B Logs

```bash
# Switch to Cluster B
kubectl config use-context $CLUSTER_B_CONTEXT

# Get Service B pod name
export POD_B=$(kubectl get pod -l app=service-b -n $NAMESPACE -o jsonpath='{.items[0].metadata.name}')

# Check Service B application logs
kubectl logs -n $NAMESPACE $POD_B -c service-b --tail=50

# Check Istio proxy logs
kubectl logs -n $NAMESPACE $POD_B -c istio-proxy --tail=50

# Look for successful authentication events
```

## End-to-End Integration Testing

### Test 12: Service A Calls Service B

```bash
# Test the /call-service-b endpoint
curl -s $SERVICE_A_URL/call-service-b | jq .

# Expected output structure:
# {
#   "status": "success",
#   "service_b_response": {
#     "message": "Response from Service B",
#     "received_at": "2024-12-23T..."
#   },
#   "request_metadata": {
#     "url": "https://service-b...",
#     "duration_ms": 234
#   }
# }

# Verify response
RESPONSE=$(curl -s $SERVICE_A_URL/call-service-b)
echo $RESPONSE | jq -e '.status == "success"' && echo "✓ Integration successful"
echo $RESPONSE | jq -e '.service_b_response.message' && echo "✓ Service B responded"
```

### Test 13: Multiple Sequential Requests

```bash
# Test multiple requests to verify consistency
for i in {1..10}; do
  echo "Request $i:"
  curl -s $SERVICE_A_URL/call-service-b | jq -r '.status'
  sleep 1
done

# Expected: All requests should return "success"
```

### Test 14: Concurrent Requests

```bash
# Test concurrent requests
for i in {1..5}; do
  curl -s $SERVICE_A_URL/call-service-b &
done
wait

# All requests should complete successfully
```

### Test 15: End-to-End Latency

```bash
# Measure end-to-end latency
time curl -s $SERVICE_A_URL/call-service-b > /dev/null

# Check duration_ms in response
curl -s $SERVICE_A_URL/call-service-b | jq '.request_metadata.duration_ms'

# Typical latency should be < 500ms for cross-account calls
```

## Negative Testing

### Test 16: Invalid Token

```bash
# Create an invalid token
INVALID_TOKEN="eyJhbGciOiJSUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIxMjM0NTY3ODkwIiwibmFtZSI6IkpvaG4gRG9lIiwiYWRtaW4iOnRydWV9.invalid"

# Try to access Service B with invalid token
curl -v -H "Authorization: Bearer $INVALID_TOKEN" $SERVICE_B_URL/api/endpoint

# Expected: 401 Unauthorized or 403 Forbidden
```

### Test 17: Expired Token

```bash
# Create a token with past expiration (for testing purposes)
# Note: This requires manually crafting a JWT, which is complex
# Instead, we can test by waiting for token expiration

# Get token expiration
kubectl config use-context $CLUSTER_A_CONTEXT
EXP=$(kubectl exec -n $NAMESPACE $POD_A -- sh -c \
  'cat /var/run/secrets/tokens/oidc-token | cut -d"." -f2 | base64 -d' | jq -r '.exp')

echo "Token expires at: $(date -d @$EXP)"

# If testing expiration, wait until after expiration time
# Then try to use the old token (should fail)
```

### Test 18: Wrong Audience

```bash
# This test requires modifying the deployment to use a different audience
# Update service-a/k8s/deployment.yaml to use audience: "wrong-audience"
# Then redeploy and test

# The token will have wrong audience, and Istio should reject it
# Expected: 403 Forbidden
```

### Test 19: Missing Authorization Header

```bash
# Try to access Service B without Authorization header
curl -v $SERVICE_B_URL/api/endpoint

# Expected: 403 Forbidden
# Response: RBAC: access denied
```

### Test 20: Malformed Authorization Header

```bash
# Try with malformed header
curl -v -H "Authorization: InvalidFormat" $SERVICE_B_URL/api/endpoint

# Expected: 401 Unauthorized or 403 Forbidden
```

## Performance Testing

### Test 21: Load Testing

```bash
# Simple load test using curl in a loop
echo "Running load test..."
SUCCESS=0
FAILURE=0

for i in {1..100}; do
  STATUS=$(curl -s -o /dev/null -w "%{http_code}" $SERVICE_A_URL/call-service-b)
  if [ "$STATUS" = "200" ]; then
    ((SUCCESS++))
  else
    ((FAILURE++))
  fi
done

echo "Success: $SUCCESS, Failures: $FAILURE"
echo "Success rate: $(echo "scale=2; $SUCCESS / 100 * 100" | bc)%"
```

### Test 22: Token Read Performance

```bash
# Measure token read performance
kubectl exec -n $NAMESPACE $POD_A -- sh -c \
  'time for i in $(seq 1 100); do cat /var/run/secrets/tokens/oidc-token > /dev/null; done'

# Should be very fast (< 1ms per read)
```

### Test 23: Response Time Distribution

```bash
# Collect response times
echo "Collecting response times..."
for i in {1..20}; do
  curl -s -w "%{time_total}\n" -o /dev/null $SERVICE_A_URL/call-service-b
done | awk '{sum+=$1; sumsq+=$1*$1} END {
  print "Average:", sum/NR, "seconds"
  print "Std Dev:", sqrt(sumsq/NR - (sum/NR)^2), "seconds"
}'
```

## Troubleshooting Common Issues

### Issue: Token File Not Found

**Symptoms**: Service A returns 503, logs show "Token file not found"

**Diagnosis**:
```bash
# Check if volume is mounted
kubectl exec -n $NAMESPACE $POD_A -- ls -la /var/run/secrets/tokens/

# Check deployment configuration
kubectl get deployment service-a -n $NAMESPACE -o yaml | grep -A 30 volumes

# Check pod events
kubectl describe pod -n $NAMESPACE $POD_A | grep -A 10 Events
```

**Solution**: Verify projected volume configuration in deployment.yaml

### Issue: Token Validation Fails

**Symptoms**: Service A logs show "Token validation failed"

**Diagnosis**:
```bash
# Decode token and check claims
kubectl exec -n $NAMESPACE $POD_A -- sh -c \
  'cat /var/run/secrets/tokens/oidc-token | cut -d"." -f2 | base64 -d' | jq .

# Verify audience matches expected value
# Verify token is not expired
```

**Solution**: Check audience configuration in deployment and ConfigMap

### Issue: Istio Rejects Token (401)

**Symptoms**: Direct calls to Service B return 401

**Diagnosis**:
```bash
# Check Istio RequestAuthentication
kubectl config use-context $CLUSTER_B_CONTEXT
kubectl get requestauthentication -n $NAMESPACE -o yaml

# Verify JWKS URI is accessible
curl -s $(kubectl get requestauthentication service-b-jwt-auth -n $NAMESPACE \
  -o jsonpath='{.spec.jwtRules[0].jwksUri}') | jq .

# Check Istio proxy logs
kubectl logs -n $NAMESPACE $POD_B -c istio-proxy | grep -i jwt
```

**Solution**: Verify JWKS URI matches Cluster A OIDC provider and is accessible

### Issue: Istio Rejects Token (403)

**Symptoms**: Direct calls to Service B return 403 RBAC: access denied

**Diagnosis**:
```bash
# Check AuthorizationPolicy
kubectl get authorizationpolicy -n $NAMESPACE -o yaml

# Verify token audience
kubectl config use-context $CLUSTER_A_CONTEXT
kubectl exec -n $NAMESPACE $POD_A -- sh -c \
  'cat /var/run/secrets/tokens/oidc-token | cut -d"." -f2 | base64 -d' | jq -r '.aud[]'

# Should match audience in AuthorizationPolicy
```

**Solution**: Verify audience claim in token matches AuthorizationPolicy requirements

### Issue: Service B Not Reachable

**Symptoms**: Service A cannot connect to Service B, timeout errors

**Diagnosis**:
```bash
# Test DNS resolution
kubectl exec -n $NAMESPACE $POD_A -- nslookup service-b.example.com

# Test connectivity
kubectl exec -n $NAMESPACE $POD_A -- curl -v --max-time 5 $SERVICE_B_URL/api/endpoint

# Check Service B ingress
kubectl config use-context $CLUSTER_B_CONTEXT
kubectl get ingress -n $NAMESPACE
```

**Solution**: Verify network connectivity, DNS, and ingress configuration

### Issue: Intermittent Failures

**Symptoms**: Some requests succeed, others fail

**Diagnosis**:
```bash
# Check pod health
kubectl get pods -n $NAMESPACE -l app=service-a
kubectl get pods -n $NAMESPACE -l app=service-b

# Check for pod restarts
kubectl describe pod -n $NAMESPACE $POD_A | grep "Restart Count"

# Check resource limits
kubectl top pod -n $NAMESPACE

# Check logs for errors
kubectl logs -n $NAMESPACE -l app=service-a --tail=100 | grep -i error
kubectl logs -n $NAMESPACE -l app=service-b -c service-b --tail=100 | grep -i error
```

**Solution**: Check resource limits, pod health, and network stability

## Automated Testing Script

Save this as `test-integration.sh`:

```bash
#!/bin/bash

set -e

# Configuration
SERVICE_A_URL="${SERVICE_A_URL:-http://service-a.example.com}"
NAMESPACE="${NAMESPACE:-default}"
CLUSTER_A_CONTEXT="${CLUSTER_A_CONTEXT:-cluster-a}"

echo "=== EKS OIDC Integration Test Suite ==="
echo ""

# Test 1: Health Check
echo "Test 1: Health Check"
if curl -sf $SERVICE_A_URL/health > /dev/null; then
  echo "✓ Health check passed"
else
  echo "✗ Health check failed"
  exit 1
fi

# Test 2: Hello Endpoint
echo "Test 2: Hello Endpoint"
RESPONSE=$(curl -sf $SERVICE_A_URL/hello)
if echo $RESPONSE | jq -e '.message == "Hello World"' > /dev/null; then
  echo "✓ Hello endpoint passed"
else
  echo "✗ Hello endpoint failed"
  exit 1
fi

# Test 3: Token Verification
echo "Test 3: Token Verification"
kubectl config use-context $CLUSTER_A_CONTEXT
POD_A=$(kubectl get pod -l app=service-a -n $NAMESPACE -o jsonpath='{.items[0].metadata.name}')
if kubectl exec -n $NAMESPACE $POD_A -- test -f /var/run/secrets/tokens/oidc-token; then
  echo "✓ Token file exists"
else
  echo "✗ Token file not found"
  exit 1
fi

# Test 4: Token Claims
echo "Test 4: Token Claims"
AUDIENCE=$(kubectl exec -n $NAMESPACE $POD_A -- sh -c \
  'cat /var/run/secrets/tokens/oidc-token | cut -d"." -f2 | base64 -d' | jq -r '.aud[]')
if [ "$AUDIENCE" = "custom-audience" ]; then
  echo "✓ Token audience correct"
else
  echo "✗ Token audience incorrect: $AUDIENCE"
  exit 1
fi

# Test 5: End-to-End Integration
echo "Test 5: End-to-End Integration"
RESPONSE=$(curl -sf $SERVICE_A_URL/call-service-b)
if echo $RESPONSE | jq -e '.status == "success"' > /dev/null; then
  echo "✓ End-to-end integration passed"
else
  echo "✗ End-to-end integration failed"
  exit 1
fi

echo ""
echo "=== All tests passed! ==="
```

Make it executable:
```bash
chmod +x test-integration.sh
./test-integration.sh
```

## Next Steps

- Set up continuous monitoring with Prometheus and Grafana
- Configure alerting for authentication failures
- Implement distributed tracing with Jaeger or AWS X-Ray
- Review [Istio Configuration Guide](istio-configuration.md) for advanced security policies
- Set up automated testing in CI/CD pipeline

## Additional Resources

- [JWT.io](https://jwt.io/) - JWT decoder and validator
- [Istio Security Best Practices](https://istio.io/latest/docs/ops/best-practices/security/)
- [EKS Security Best Practices](https://aws.github.io/aws-eks-best-practices/security/docs/)
