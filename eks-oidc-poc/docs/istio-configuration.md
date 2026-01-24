# Istio Configuration Guide - JWT Authentication

This guide provides a deep dive into Istio's RequestAuthentication and AuthorizationPolicy resources used for validating OIDC tokens in the cross-account integration.

## Table of Contents

1. [Overview](#overview)
2. [RequestAuthentication Deep Dive](#requestauthentication-deep-dive)
3. [AuthorizationPolicy Deep Dive](#authorizationpolicy-deep-dive)
4. [How Istio Validates Tokens](#how-istio-validates-tokens)
5. [Advanced Configuration Examples](#advanced-configuration-examples)
6. [Security Best Practices](#security-best-practices)
7. [Troubleshooting](#troubleshooting)

## Overview

Istio provides two key Custom Resource Definitions (CRDs) for JWT-based authentication:

- **RequestAuthentication**: Defines how to validate JWT tokens
- **AuthorizationPolicy**: Defines access control rules based on validated tokens

These resources work together to provide a robust authentication and authorization layer at the service mesh level, without requiring changes to application code.

### Authentication vs Authorization

- **Authentication** (RequestAuthentication): Verifies the identity of the caller by validating the JWT token
- **Authorization** (AuthorizationPolicy): Determines what the authenticated caller is allowed to do

## RequestAuthentication Deep Dive

### Basic Configuration

```yaml
apiVersion: security.istio.io/v1beta1
kind: RequestAuthentication
metadata:
  name: service-b-jwt-auth
  namespace: default
spec:
  selector:
    matchLabels:
      app: service-b
  jwtRules:
  - issuer: "https://oidc.eks.us-east-1.amazonaws.com/id/EXAMPLED539D4633E53DE1B71EXAMPLE"
    jwksUri: "https://oidc.eks.us-east-1.amazonaws.com/id/EXAMPLED539D4633E53DE1B71EXAMPLE/keys"
    audiences:
    - "custom-audience"
```

### Field Explanations

#### `selector`

Determines which workloads this authentication policy applies to.

```yaml
selector:
  matchLabels:
    app: service-b
    version: v1
```

- Applies to pods with matching labels
- If omitted, applies to all workloads in the namespace
- Can use multiple labels for fine-grained control

#### `jwtRules`

Defines one or more JWT validation rules. Multiple rules create an OR relationship - if any rule validates successfully, the request is authenticated.

```yaml
jwtRules:
- issuer: "https://oidc.eks.us-east-1.amazonaws.com/id/CLUSTER_ID"
  jwksUri: "https://oidc.eks.us-east-1.amazonaws.com/id/CLUSTER_ID/keys"
  audiences:
  - "custom-audience"
  fromHeaders:
  - name: "Authorization"
    prefix: "Bearer "
  forwardOriginalToken: false
```

**Key Fields**:

- **issuer**: The JWT issuer (`iss` claim). Must match exactly.
- **jwksUri**: URL to fetch the JSON Web Key Set (JWKS) for signature verification
- **audiences**: List of valid audiences (`aud` claim). Token must contain at least one.
- **fromHeaders**: Where to extract the JWT from the request (default: Authorization header)
- **forwardOriginalToken**: Whether to forward the original token to the backend service

#### `issuer`

The expected value of the `iss` claim in the JWT.

```yaml
issuer: "https://oidc.eks.us-east-1.amazonaws.com/id/EXAMPLED539D4633E53DE1B71EXAMPLE"
```

**Important**: 
- Must match the OIDC provider URL from the EKS cluster exactly
- Case-sensitive
- Should not include trailing slash

**How to get the issuer**:
```bash
aws eks describe-cluster --name cluster-name --query "cluster.identity.oidc.issuer" --output text
```

#### `jwksUri`

URL where Istio can fetch the public keys to verify JWT signatures.

```yaml
jwksUri: "https://oidc.eks.us-east-1.amazonaws.com/id/CLUSTER_ID/keys"
```

**Important**:
- Must be publicly accessible from Cluster B
- Istio caches the JWKS and refreshes periodically
- Should use HTTPS for security
- Typically the issuer URL + `/keys`

**Verify accessibility**:
```bash
curl -s https://oidc.eks.us-east-1.amazonaws.com/id/CLUSTER_ID/keys | jq .
```

Expected response:
```json
{
  "keys": [
    {
      "use": "sig",
      "kty": "RSA",
      "kid": "...",
      "alg": "RS256",
      "n": "...",
      "e": "AQAB"
    }
  ]
}
```

#### `audiences`

List of acceptable values for the `aud` claim.

```yaml
audiences:
- "custom-audience"
- "another-audience"
```

**Important**:
- Token must contain at least one of the listed audiences
- Case-sensitive
- Can specify multiple audiences for flexibility
- Should be specific to your use case to prevent token misuse

### Token Extraction

By default, Istio extracts JWT from the `Authorization` header with `Bearer` prefix:

```
Authorization: Bearer eyJhbGciOiJSUzI1NiIsInR5cCI6IkpXVCJ9...
```

#### Custom Header Extraction

```yaml
jwtRules:
- issuer: "https://oidc.eks.us-east-1.amazonaws.com/id/CLUSTER_ID"
  jwksUri: "https://oidc.eks.us-east-1.amazonaws.com/id/CLUSTER_ID/keys"
  fromHeaders:
  - name: "X-Custom-Token"
    prefix: "Token "
  fromParams:
  - "access_token"
```

This configuration:
- Checks `X-Custom-Token` header with `Token ` prefix
- Falls back to `access_token` query parameter

### Multiple JWT Rules

You can define multiple JWT rules for different token issuers:

```yaml
jwtRules:
- issuer: "https://oidc.eks.us-east-1.amazonaws.com/id/CLUSTER_A_ID"
  jwksUri: "https://oidc.eks.us-east-1.amazonaws.com/id/CLUSTER_A_ID/keys"
  audiences:
  - "custom-audience"
- issuer: "https://oidc.eks.us-west-2.amazonaws.com/id/CLUSTER_C_ID"
  jwksUri: "https://oidc.eks.us-west-2.amazonaws.com/id/CLUSTER_C_ID/keys"
  audiences:
  - "custom-audience"
```

This allows tokens from either Cluster A or Cluster C.

### Output Claims

Istio extracts JWT claims and makes them available for authorization policies:

```yaml
jwtRules:
- issuer: "https://oidc.eks.us-east-1.amazonaws.com/id/CLUSTER_ID"
  jwksUri: "https://oidc.eks.us-east-1.amazonaws.com/id/CLUSTER_ID/keys"
  outputClaimToHeaders:
  - header: "x-jwt-sub"
    claim: "sub"
  - header: "x-jwt-namespace"
    claim: "kubernetes.io.namespace"
```

Claims are forwarded to the backend service as HTTP headers.

## AuthorizationPolicy Deep Dive

### Basic Configuration

```yaml
apiVersion: security.istio.io/v1beta1
kind: AuthorizationPolicy
metadata:
  name: service-b-require-jwt
  namespace: default
spec:
  selector:
    matchLabels:
      app: service-b
  action: ALLOW
  rules:
  - from:
    - source:
        requestPrincipals: ["*"]
    when:
    - key: request.auth.claims[aud]
      values: ["custom-audience"]
```

### Field Explanations

#### `action`

Defines what to do when rules match.

```yaml
action: ALLOW  # or DENY, AUDIT, CUSTOM
```

- **ALLOW**: Permit the request if rules match
- **DENY**: Reject the request if rules match
- **AUDIT**: Log the request but don't enforce
- **CUSTOM**: Use custom action provider

#### `rules`

List of rules that define when the action applies. Multiple rules create an OR relationship.

```yaml
rules:
- from:
  - source:
      requestPrincipals: ["*"]
  to:
  - operation:
      methods: ["GET", "POST"]
      paths: ["/api/*"]
  when:
  - key: request.auth.claims[aud]
    values: ["custom-audience"]
```

**Rule Structure**:
- **from**: Source of the request (who)
- **to**: Target of the request (what)
- **when**: Additional conditions (context)

All conditions within a rule must match (AND relationship).

#### `from` - Source Conditions

Specifies who can make the request.

```yaml
from:
- source:
    principals: ["cluster.local/ns/default/sa/service-a-sa"]
    requestPrincipals: ["*"]
    namespaces: ["default"]
```

**Fields**:
- **principals**: Service identity (mTLS)
- **requestPrincipals**: JWT subject (`iss/sub`)
- **namespaces**: Source namespace
- **ipBlocks**: Source IP addresses

**requestPrincipals Format**:
```
<issuer>/<subject>
```

Example:
```
https://oidc.eks.us-east-1.amazonaws.com/id/CLUSTER_ID/system:serviceaccount:default:service-a-sa
```

Use `["*"]` to match any authenticated request.

#### `to` - Target Conditions

Specifies what operations are allowed.

```yaml
to:
- operation:
    methods: ["GET", "POST"]
    paths: ["/api/*", "/health"]
    ports: ["8080"]
    hosts: ["service-b.default.svc.cluster.local"]
```

**Fields**:
- **methods**: HTTP methods
- **paths**: URL paths (supports wildcards)
- **ports**: Target ports
- **hosts**: Target hosts

#### `when` - Conditional Attributes

Additional conditions based on request attributes.

```yaml
when:
- key: request.auth.claims[aud]
  values: ["custom-audience"]
- key: request.auth.claims[sub]
  values: ["system:serviceaccount:default:service-a-sa"]
- key: request.headers[x-custom-header]
  values: ["expected-value"]
```

**Common Keys**:
- `request.auth.claims[<claim>]`: JWT claims
- `request.headers[<header>]`: HTTP headers
- `source.ip`: Source IP address
- `source.namespace`: Source namespace
- `destination.port`: Destination port

### Default Deny Policy

By default, Istio allows all traffic. To implement a default deny:

```yaml
apiVersion: security.istio.io/v1beta1
kind: AuthorizationPolicy
metadata:
  name: deny-all
  namespace: default
spec:
  {}  # Empty spec denies all
```

Then create specific ALLOW policies for permitted traffic.

### Combining Multiple Policies

Multiple AuthorizationPolicies are combined with AND logic:

```yaml
# Policy 1: Require JWT
apiVersion: security.istio.io/v1beta1
kind: AuthorizationPolicy
metadata:
  name: require-jwt
spec:
  selector:
    matchLabels:
      app: service-b
  action: ALLOW
  rules:
  - from:
    - source:
        requestPrincipals: ["*"]
---
# Policy 2: Restrict to specific paths
apiVersion: security.istio.io/v1beta1
kind: AuthorizationPolicy
metadata:
  name: restrict-paths
spec:
  selector:
    matchLabels:
      app: service-b
  action: ALLOW
  rules:
  - to:
    - operation:
        paths: ["/api/*"]
```

Both policies must allow the request for it to succeed.

## How Istio Validates Tokens

### Validation Flow

```
1. Request arrives at Istio Ingress Gateway or Sidecar
   ↓
2. Istio extracts JWT from Authorization header
   ↓
3. Istio decodes JWT header to get 'kid' (Key ID)
   ↓
4. Istio fetches JWKS from jwksUri (cached)
   ↓
5. Istio finds matching public key using 'kid'
   ↓
6. Istio verifies JWT signature using public key
   ↓
7. Istio validates JWT claims:
   - iss (issuer) matches configured issuer
   - aud (audience) contains one of configured audiences
   - exp (expiration) is in the future
   - nbf (not before) is in the past
   ↓
8. If valid, Istio extracts claims and makes them available
   ↓
9. AuthorizationPolicy evaluates rules
   ↓
10. Request is allowed or denied
```

### Signature Verification

Istio uses the public keys from JWKS to verify the JWT signature:

1. **Extract Key ID**: Read `kid` from JWT header
2. **Find Public Key**: Match `kid` with key in JWKS
3. **Verify Signature**: Use public key to verify JWT signature
4. **Validate Claims**: Check issuer, audience, expiration

### Claim Validation

Istio automatically validates these standard claims:

- **iss** (issuer): Must match configured issuer exactly
- **aud** (audience): Must contain at least one configured audience
- **exp** (expiration): Must be in the future
- **nbf** (not before): Must be in the past (if present)
- **iat** (issued at): Informational (if present)

### JWKS Caching

Istio caches JWKS to improve performance:

- **Cache Duration**: 20 minutes by default
- **Refresh**: Automatic refresh before expiration
- **Failure Handling**: Uses cached keys if refresh fails

To force JWKS refresh:
```bash
kubectl rollout restart deployment istio-ingressgateway -n istio-system
```

## Advanced Configuration Examples

### Example 1: Multiple Audiences

Allow tokens with different audiences:

```yaml
apiVersion: security.istio.io/v1beta1
kind: RequestAuthentication
metadata:
  name: multi-audience-auth
spec:
  selector:
    matchLabels:
      app: service-b
  jwtRules:
  - issuer: "https://oidc.eks.us-east-1.amazonaws.com/id/CLUSTER_ID"
    jwksUri: "https://oidc.eks.us-east-1.amazonaws.com/id/CLUSTER_ID/keys"
    audiences:
    - "custom-audience"
    - "admin-audience"
    - "readonly-audience"
---
apiVersion: security.istio.io/v1beta1
kind: AuthorizationPolicy
metadata:
  name: audience-based-access
spec:
  selector:
    matchLabels:
      app: service-b
  action: ALLOW
  rules:
  - from:
    - source:
        requestPrincipals: ["*"]
    to:
    - operation:
        methods: ["GET"]
    when:
    - key: request.auth.claims[aud]
      values: ["readonly-audience", "admin-audience"]
  - from:
    - source:
        requestPrincipals: ["*"]
    to:
    - operation:
        methods: ["POST", "PUT", "DELETE"]
    when:
    - key: request.auth.claims[aud]
      values: ["admin-audience"]
```

### Example 2: Path-Based Authorization

Different paths require different authentication:

```yaml
apiVersion: security.istio.io/v1beta1
kind: AuthorizationPolicy
metadata:
  name: path-based-auth
spec:
  selector:
    matchLabels:
      app: service-b
  action: ALLOW
  rules:
  # Public endpoints - no auth required
  - to:
    - operation:
        paths: ["/health", "/metrics"]
  # API endpoints - require JWT
  - from:
    - source:
        requestPrincipals: ["*"]
    to:
    - operation:
        paths: ["/api/*"]
    when:
    - key: request.auth.claims[aud]
      values: ["custom-audience"]
  # Admin endpoints - require specific subject
  - from:
    - source:
        requestPrincipals: ["*"]
    to:
    - operation:
        paths: ["/admin/*"]
    when:
    - key: request.auth.claims[sub]
      values: ["system:serviceaccount:default:admin-sa"]
```

### Example 3: Namespace-Based Authorization

Restrict access based on source namespace:

```yaml
apiVersion: security.istio.io/v1beta1
kind: AuthorizationPolicy
metadata:
  name: namespace-auth
spec:
  selector:
    matchLabels:
      app: service-b
  action: ALLOW
  rules:
  - from:
    - source:
        requestPrincipals: ["*"]
        namespaces: ["default", "production"]
    when:
    - key: request.auth.claims[aud]
      values: ["custom-audience"]
```

### Example 4: Time-Based Access

Use custom claims for time-based access:

```yaml
apiVersion: security.istio.io/v1beta1
kind: AuthorizationPolicy
metadata:
  name: time-based-auth
spec:
  selector:
    matchLabels:
      app: service-b
  action: ALLOW
  rules:
  - from:
    - source:
        requestPrincipals: ["*"]
    when:
    - key: request.auth.claims[aud]
      values: ["custom-audience"]
    - key: request.auth.claims[access_level]
      values: ["full", "admin"]
```

### Example 5: Deny Specific Tokens

Explicitly deny certain tokens:

```yaml
apiVersion: security.istio.io/v1beta1
kind: AuthorizationPolicy
metadata:
  name: deny-specific-sa
spec:
  selector:
    matchLabels:
      app: service-b
  action: DENY
  rules:
  - from:
    - source:
        requestPrincipals: ["*"]
    when:
    - key: request.auth.claims[sub]
      values: ["system:serviceaccount:default:blocked-sa"]
---
apiVersion: security.istio.io/v1beta1
kind: AuthorizationPolicy
metadata:
  name: allow-others
spec:
  selector:
    matchLabels:
      app: service-b
  action: ALLOW
  rules:
  - from:
    - source:
        requestPrincipals: ["*"]
```

### Example 6: Optional Authentication

Allow both authenticated and unauthenticated requests:

```yaml
apiVersion: security.istio.io/v1beta1
kind: RequestAuthentication
metadata:
  name: optional-jwt-auth
spec:
  selector:
    matchLabels:
      app: service-b
  jwtRules:
  - issuer: "https://oidc.eks.us-east-1.amazonaws.com/id/CLUSTER_ID"
    jwksUri: "https://oidc.eks.us-east-1.amazonaws.com/id/CLUSTER_ID/keys"
    audiences:
    - "custom-audience"
---
apiVersion: security.istio.io/v1beta1
kind: AuthorizationPolicy
metadata:
  name: optional-auth-policy
spec:
  selector:
    matchLabels:
      app: service-b
  action: ALLOW
  rules:
  # Allow authenticated requests to all paths
  - from:
    - source:
        requestPrincipals: ["*"]
  # Allow unauthenticated requests to public paths only
  - to:
    - operation:
        paths: ["/public/*", "/health"]
```

## Security Best Practices

### 1. Use Specific Audiences

Always use specific, purpose-built audiences:

```yaml
# Good
audiences:
- "service-b-production"
- "service-b-api"

# Bad
audiences:
- "sts.amazonaws.com"  # Too generic
- "*"  # Never use wildcard
```

### 2. Implement Default Deny

Start with a default deny policy:

```yaml
apiVersion: security.istio.io/v1beta1
kind: AuthorizationPolicy
metadata:
  name: default-deny
  namespace: default
spec:
  {}
```

Then explicitly allow required traffic.

### 3. Validate All Claims

Don't just check audience - validate other claims too:

```yaml
when:
- key: request.auth.claims[aud]
  values: ["custom-audience"]
- key: request.auth.claims[iss]
  values: ["https://oidc.eks.us-east-1.amazonaws.com/id/CLUSTER_ID"]
```

### 4. Use Namespace Isolation

Apply policies at namespace level:

```yaml
apiVersion: security.istio.io/v1beta1
kind: AuthorizationPolicy
metadata:
  name: namespace-isolation
  namespace: production
spec:
  action: ALLOW
  rules:
  - from:
    - source:
        namespaces: ["production"]
```

### 5. Monitor and Audit

Enable audit logging:

```yaml
apiVersion: security.istio.io/v1beta1
kind: AuthorizationPolicy
metadata:
  name: audit-policy
spec:
  action: AUDIT
  rules:
  - from:
    - source:
        requestPrincipals: ["*"]
```

### 6. Secure JWKS Endpoint

Ensure JWKS endpoint uses HTTPS and is properly secured:

```bash
# Verify HTTPS
curl -v https://oidc.eks.us-east-1.amazonaws.com/id/CLUSTER_ID/keys

# Should use TLS 1.2 or higher
```

### 7. Regular Key Rotation

EKS automatically rotates OIDC keys. Ensure Istio can fetch updated keys:

```yaml
# Istio automatically refreshes JWKS
# Verify cache settings if needed
```

## Troubleshooting

### Debug RequestAuthentication

```bash
# Check if RequestAuthentication is applied
kubectl get requestauthentication -n default

# Describe to see details
kubectl describe requestauthentication service-b-jwt-auth -n default

# Check Istio pilot logs
kubectl logs -n istio-system -l app=istiod | grep -i jwt
```

### Debug AuthorizationPolicy

```bash
# List all policies
kubectl get authorizationpolicy -n default

# Check policy details
kubectl describe authorizationpolicy service-b-require-jwt -n default

# Check Istio proxy logs
kubectl logs -l app=service-b -c istio-proxy | grep -i rbac
```

### Common Error Messages

**"Jwt is not in the form of Header.Payload.Signature"**
- Token is malformed
- Check token extraction configuration

**"Jwks doesn't have key to match kid"**
- JWKS doesn't contain the key ID from token
- Verify JWKS URI is correct and accessible

**"Jwt issuer is not configured"**
- Token issuer doesn't match configured issuer
- Verify issuer URL matches exactly

**"Audiences in Jwt are not allowed"**
- Token audience doesn't match configured audiences
- Check audience claim in token

**"RBAC: access denied"**
- AuthorizationPolicy is blocking the request
- Check policy rules and conditions

### Enable Debug Logging

```bash
# Enable debug logging for Istio proxy
kubectl exec POD_NAME -c istio-proxy -- curl -X POST http://localhost:15000/logging?level=debug

# View logs
kubectl logs POD_NAME -c istio-proxy --tail=100
```

## Additional Resources

- [Istio Security Documentation](https://istio.io/latest/docs/concepts/security/)
- [Istio Authorization Policy Reference](https://istio.io/latest/docs/reference/config/security/authorization-policy/)
- [Istio Request Authentication Reference](https://istio.io/latest/docs/reference/config/security/request_authentication/)
- [JWT.io](https://jwt.io/) - JWT decoder and validator
- [JWKS Specification](https://datatracker.ietf.org/doc/html/rfc7517)
