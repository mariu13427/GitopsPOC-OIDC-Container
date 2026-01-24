# EKS OIDC Cross-Account Integration POC

## Overview

This proof of concept demonstrates cross-account service authentication between two EKS clusters using OIDC (OpenID Connect) with custom audience tokens. Service A (Python Flask application) running in Cluster A obtains an OIDC token with a custom audience and uses it to authenticate requests to Service B running in Cluster B (different AWS account), where Istio validates the token before allowing access.

## Architecture

```
┌─────────────────────────────────────────────────────────────────────────┐
│                         AWS Account A - EKS Cluster A                    │
│                                                                           │
│  ┌──────────────────────────────────────────────────────────────────┐  │
│  │                         Service A Pod                             │  │
│  │                                                                    │  │
│  │  • Projected Volume with OIDC Token                              │  │
│  │    - Custom audience: "custom-audience"                          │  │
│  │    - Path: /var/run/secrets/tokens/oidc-token                    │  │
│  │                                                                    │  │
│  │  • Python Flask Application                                       │  │
│  │    - Reads token from filesystem                                  │  │
│  │    - Validates JWT and audience                                   │  │
│  │    - Sends authenticated requests to Service B                    │  │
│  └──────────────────────────────────────────────────────────────────┘  │
│                                   ↑                                      │
│                    Exposed via Ingress (ALB/NGINX)                      │
│                    (External access for testing/users)                  │
└─────────────────────────────────────────────────────────────────────────┘
                                    │
                                    │ Service A makes HTTP request
                                    ↓ with Authorization: Bearer <token>
┌─────────────────────────────────────────────────────────────────────────┐
│                         AWS Account B - EKS Cluster B                    │
│                                   ↓                                      │
│                    Exposed via Ingress/LoadBalancer                     │
│                    (Cross-account access from Service A)                │
│                                                                           │
│  ┌──────────────────────────────────────────────────────────────────┐  │
│  │                    Istio Service Mesh                             │  │
│  │                                                                    │  │
│  │  • RequestAuthentication                                          │  │
│  │    - Validates JWT against Cluster A OIDC provider               │  │
│  │    - Verifies custom audience                                     │  │
│  │                                                                    │  │
│  │  • AuthorizationPolicy                                            │  │
│  │    - Requires valid JWT                                           │  │
│  │    - Validates claims (aud, exp, iss)                            │  │
│  └──────────────────────────────────────────────────────────────────┘  │
│                                   ↓                                      │
│  ┌──────────────────────────────────────────────────────────────────┐  │
│  │                         Service B Pod                             │  │
│  │  • Receives request only if token is valid                       │  │
│  │  • Processes request and returns response                        │  │
│  └──────────────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────────────┘
```

## Key Features

- **Projected Service Account Tokens**: Uses Kubernetes projected volumes to obtain OIDC tokens with custom audience
- **Cross-Account Authentication**: Service A in Account A authenticates to Service B in Account B using OIDC
- **Istio-Based Validation**: Token validation happens at the service mesh layer, not in application code
- **Custom Audience**: Tokens are scoped to a specific audience, preventing misuse
- **Automatic Token Rotation**: Kubernetes automatically rotates tokens before expiration

## Components

### Service A (Cluster A)
- Python Flask application with endpoints:
  - `/hello` - Returns Hello World with token information
  - `/call-service-b` - Demonstrates authenticated call to Service B
  - `/health` - Health check endpoint
- Token management for reading and validating OIDC tokens
- HTTP client for making authenticated requests to Service B

### Service B (Cluster B)
- Simple Python Flask application that receives authenticated requests
- Exposed via Ingress/LoadBalancer for cross-account access from Service A
- Protected by Istio RequestAuthentication and AuthorizationPolicy
- Returns responses only to requests with valid OIDC tokens

### Istio Configuration (Cluster B)
- **RequestAuthentication**: Configures JWT validation with JWKS from Cluster A
- **AuthorizationPolicy**: Enforces access control based on JWT claims

## Prerequisites

- Two EKS clusters in different AWS accounts
- OIDC provider configured on both clusters
- Istio installed on Cluster B
- kubectl configured for both clusters
- AWS CLI configured with appropriate credentials
- Ingress controller installed on Cluster A (ALB or NGINX)

## Project Structure

```
eks-oidc-poc/
├── README.md                    # This file
├── .gitignore                   # Python and Kubernetes gitignore
├── service-a/                   # Service A implementation
│   ├── app.py                   # Flask application
│   ├── token_manager.py         # Token management logic
│   ├── service_b_client.py      # HTTP client for Service B
│   ├── config.py                # Configuration management
│   ├── exceptions.py            # Custom exceptions
│   ├── requirements.txt         # Python dependencies
│   ├── Dockerfile               # Container image
│   ├── k8s/                     # Kubernetes manifests
│   │   ├── serviceaccount.yaml
│   │   ├── configmap.yaml
│   │   ├── deployment.yaml
│   │   ├── service.yaml
│   │   └── ingress.yaml
│   └── tests/                   # Unit and integration tests
├── service-b/                   # Service B implementation
│   ├── app.py                   # Simple Flask application
│   ├── requirements.txt         # Python dependencies
│   ├── Dockerfile               # Container image
│   ├── k8s/                     # Kubernetes manifests
│   │   ├── deployment.yaml
│   │   ├── service.yaml
│   │   └── ingress.yaml         # Expose Service B for cross-account access
│   └── istio/                   # Istio configurations
│       ├── request-authentication.yaml
│       └── authorization-policy.yaml
├── docs/                        # Documentation
│   ├── deployment-guide.md      # Step-by-step deployment instructions
│   ├── testing-guide.md         # Testing and validation procedures
│   └── istio-configuration.md   # Istio configuration details
└── scripts/                     # Utility scripts
    ├── decode-token.sh          # Extract and decode JWT from pod
    ├── test-integration.sh      # End-to-end integration test
    └── get-oidc-issuer.sh       # Get OIDC issuer from EKS cluster
```

## Quick Start

1. **Deploy Service A to Cluster A**
   ```bash
   kubectl apply -f service-a/k8s/
   ```

2. **Configure Istio in Cluster B**
   ```bash
   # Update OIDC issuer URL in request-authentication.yaml
   kubectl apply -f service-b/istio/
   ```

3. **Deploy Service B to Cluster B**
   ```bash
   kubectl apply -f service-b/k8s/
   ```

4. **Test the Integration**
   ```bash
   curl https://service-a.example.com/call-service-b
   ```

## Documentation

- [Deployment Guide](docs/deployment-guide.md) - Detailed deployment instructions
- [Testing Guide](docs/testing-guide.md) - How to test and validate the integration
- [Istio Configuration](docs/istio-configuration.md) - Deep dive into Istio setup

## Security Considerations

- Tokens are automatically rotated by Kubernetes before expiration
- Custom audience prevents token misuse for other purposes
- Istio validates tokens at the service mesh layer
- All communication should use HTTPS/TLS
- Tokens are read-only and mounted securely in pods

## Troubleshooting

Common issues and solutions:

1. **Token file not found**: Verify projected volume configuration in deployment
2. **Istio rejects token (401/403)**: Check JWKS URI accessibility and audience match
3. **Service B timeout**: Verify network policies and DNS configuration

See [Testing Guide](docs/testing-guide.md) for detailed troubleshooting steps.

## License

This is a proof of concept for demonstration purposes.
