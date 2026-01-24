# Deployment Guide - EKS OIDC Cross-Account Integration

This guide provides step-by-step instructions for deploying the EKS OIDC cross-account integration POC.

## Table of Contents

1. [Prerequisites](#prerequisites)
2. [Obtain OIDC Issuer from Cluster A](#obtain-oidc-issuer-from-cluster-a)
3. [Build and Push Container Images](#build-and-push-container-images)
4. [Deploy Service A to Cluster A](#deploy-service-a-to-cluster-a)
5. [Configure Istio in Cluster B](#configure-istio-in-cluster-b)
6. [Deploy Service B to Cluster B](#deploy-service-b-to-cluster-b)
7. [Verify Deployment](#verify-deployment)
8. [Troubleshooting](#troubleshooting)

## Prerequisites

### Required Tools

- `kubectl` (v1.24+)
- `aws-cli` (v2.0+)
- `docker` or `podman`
- `jq` (for JSON parsing)
- Access to two AWS accounts with EKS clusters

### Cluster Requirements

**Cluster A (Service A - Token Issuer)**
- EKS cluster with OIDC provider enabled
- Ingress controller installed (AWS ALB Controller or NGINX)
- kubectl context configured

**Cluster B (Service B - Token Validator)**
- EKS cluster with OIDC provider enabled
- Istio installed (v1.18+)
- Ingress controller or LoadBalancer for exposing Service B
- kubectl context configured
- Network connectivity to Cluster A's OIDC provider (public endpoint)

### Verify Prerequisites

```bash
# Verify kubectl access to both clusters
kubectl config get-contexts

# Verify AWS CLI
aws --version

# Verify Istio installation on Cluster B
kubectl get pods -n istio-system

# Verify Ingress controller on Cluster A
kubectl get pods -n kube-system | grep -E 'alb|nginx'
```

## Obtain OIDC Issuer from Cluster A

The OIDC issuer URL from Cluster A is required to configure Istio in Cluster B.

### Method 1: Using AWS CLI

```bash
# Set your cluster name and region
export CLUSTER_A_NAME="your-cluster-a-name"
export CLUSTER_A_REGION="us-east-1"

# Get the OIDC issuer URL
export OIDC_ISSUER=$(aws eks describe-cluster \
  --name $CLUSTER_A_NAME \
  --region $CLUSTER_A_REGION \
  --query "cluster.identity.oidc.issuer" \
  --output text)

echo "OIDC Issuer: $OIDC_ISSUER"

# Get the JWKS URI (append /keys to the issuer)
export JWKS_URI="${OIDC_ISSUER}/keys"
echo "JWKS URI: $JWKS_URI"
```

### Method 2: Using AWS Console

1. Navigate to EKS in the AWS Console
2. Select Cluster A
3. Go to the "Configuration" tab
4. Find "OpenID Connect provider URL" under the cluster details
5. Copy the URL (e.g., `https://oidc.eks.us-east-1.amazonaws.com/id/EXAMPLED539D4633E53DE1B71EXAMPLE`)

### Verify OIDC Provider Accessibility

The OIDC provider must be publicly accessible from Cluster B:

```bash
# Test JWKS endpoint accessibility
curl -s $JWKS_URI | jq .

# Expected output: JSON with "keys" array containing public keys
```

**Important**: If the JWKS endpoint is not accessible, Istio in Cluster B will not be able to validate tokens.

## Build and Push Container Images

### Build Service A Image

```bash
cd service-a

# Build the image
docker build -t your-registry/service-a:latest .

# Push to your container registry
docker push your-registry/service-a:latest
```

### Build Service B Image

```bash
cd ../service-b

# Build the image
docker build -t your-registry/service-b:latest .

# Push to your container registry
docker push your-registry/service-b:latest
```

### Update Image References

Update the image references in the deployment manifests:

```bash
# Update service-a/k8s/deployment.yaml
sed -i 's|image:.*|image: your-registry/service-a:latest|' service-a/k8s/deployment.yaml

# Update service-b/k8s/deployment.yaml
sed -i 's|image:.*|image: your-registry/service-b:latest|' service-b/k8s/deployment.yaml
```

## Deploy Service A to Cluster A

### Step 1: Switch to Cluster A Context

```bash
kubectl config use-context cluster-a-context
```

### Step 2: Create Namespace (Optional)

```bash
kubectl create namespace oidc-poc
kubectl config set-context --current --namespace=oidc-poc
```

### Step 3: Configure Service B URL

Before deploying, update the ConfigMap with the Service B URL:

```bash
# Edit service-a/k8s/configmap.yaml
# Update SERVICE_B_URL to point to Service B's ingress/loadbalancer
# Example: https://service-b.cluster-b.example.com
```

### Step 4: Deploy Service A Components

```bash
cd service-a/k8s

# Deploy ServiceAccount
kubectl apply -f serviceaccount.yaml

# Deploy ConfigMap
kubectl apply -f configmap.yaml

# Deploy Deployment (with projected token volume)
kubectl apply -f deployment.yaml

# Deploy Service
kubectl apply -f service.yaml

# Deploy Ingress
kubectl apply -f ingress.yaml
```

### Step 5: Verify Service A Deployment

```bash
# Check pod status
kubectl get pods -l app=service-a

# Check if token is mounted
kubectl exec -it $(kubectl get pod -l app=service-a -o jsonpath='{.items[0].metadata.name}') \
  -- ls -la /var/run/secrets/tokens/

# Expected output: oidc-token file should exist

# Check token content (decode JWT)
kubectl exec -it $(kubectl get pod -l app=service-a -o jsonpath='{.items[0].metadata.name}') \
  -- cat /var/run/secrets/tokens/oidc-token | cut -d'.' -f2 | base64 -d | jq .

# Verify audience is "custom-audience"
```

### Step 6: Get Service A Ingress URL

```bash
# For ALB Ingress
kubectl get ingress service-a-ingress -o jsonpath='{.status.loadBalancer.ingress[0].hostname}'

# For NGINX Ingress
kubectl get ingress service-a-ingress -o jsonpath='{.status.loadBalancer.ingress[0].ip}'

# Test Service A endpoint
export SERVICE_A_URL="http://$(kubectl get ingress service-a-ingress -o jsonpath='{.status.loadBalancer.ingress[0].hostname}')"
curl $SERVICE_A_URL/hello
```

## Configure Istio in Cluster B

### Step 1: Switch to Cluster B Context

```bash
kubectl config use-context cluster-b-context
```

### Step 2: Create Namespace (Optional)

```bash
kubectl create namespace oidc-poc
kubectl label namespace oidc-poc istio-injection=enabled
kubectl config set-context --current --namespace=oidc-poc
```

### Step 3: Update RequestAuthentication

Edit `service-b/istio/request-authentication.yaml` with the OIDC issuer from Cluster A:

```yaml
apiVersion: security.istio.io/v1beta1
kind: RequestAuthentication
metadata:
  name: service-b-jwt-auth
  namespace: oidc-poc
spec:
  selector:
    matchLabels:
      app: service-b
  jwtRules:
  - issuer: "https://oidc.eks.us-east-1.amazonaws.com/id/EXAMPLED539D4633E53DE1B71EXAMPLE"  # Replace with your OIDC issuer
    jwksUri: "https://oidc.eks.us-east-1.amazonaws.com/id/EXAMPLED539D4633E53DE1B71EXAMPLE/keys"  # Replace with your JWKS URI
    audiences:
    - "custom-audience"
```

### Step 4: Apply Istio Configurations

```bash
cd service-b/istio

# Apply RequestAuthentication
kubectl apply -f request-authentication.yaml

# Apply AuthorizationPolicy
kubectl apply -f authorization-policy.yaml

# Verify Istio configurations
kubectl get requestauthentication
kubectl get authorizationpolicy
```

### Step 5: Verify Istio Configuration

```bash
# Check RequestAuthentication details
kubectl describe requestauthentication service-b-jwt-auth

# Check AuthorizationPolicy details
kubectl describe authorizationpolicy service-b-require-jwt
```

## Deploy Service B to Cluster B

### Step 1: Deploy Service B Components

```bash
cd service-b/k8s

# Deploy Deployment
kubectl apply -f deployment.yaml

# Deploy Service
kubectl apply -f service.yaml

# Deploy Ingress (to expose Service B for cross-account access)
kubectl apply -f ingress.yaml
```

### Step 2: Verify Service B Deployment

```bash
# Check pod status
kubectl get pods -l app=service-b

# Check if Istio sidecar is injected
kubectl get pod -l app=service-b -o jsonpath='{.items[0].spec.containers[*].name}'
# Expected output: service-b istio-proxy

# Check pod logs
kubectl logs -l app=service-b -c service-b
```

### Step 3: Get Service B URL

```bash
# For ALB Ingress
kubectl get ingress service-b-ingress -o jsonpath='{.status.loadBalancer.ingress[0].hostname}'

# For NGINX Ingress
kubectl get ingress service-b-ingress -o jsonpath='{.status.loadBalancer.ingress[0].ip}'

# Save Service B URL
export SERVICE_B_URL="https://$(kubectl get ingress service-b-ingress -o jsonpath='{.status.loadBalancer.ingress[0].hostname}')"
echo "Service B URL: $SERVICE_B_URL"
```

### Step 4: Update Service A ConfigMap

Switch back to Cluster A and update the ConfigMap with the Service B URL:

```bash
kubectl config use-context cluster-a-context

# Edit the ConfigMap
kubectl edit configmap service-a-config

# Update SERVICE_B_URL with the Service B ingress URL
# Save and exit

# Restart Service A pods to pick up the new configuration
kubectl rollout restart deployment service-a
```

## Verify Deployment

### Test 1: Verify Service A is Running

```bash
kubectl config use-context cluster-a-context

# Test /hello endpoint
curl $SERVICE_A_URL/hello

# Expected output: JSON with message, timestamp, and token_info
```

### Test 2: Verify Token Projection

```bash
# Get token from Service A pod
kubectl exec -it $(kubectl get pod -l app=service-a -o jsonpath='{.items[0].metadata.name}') \
  -- cat /var/run/secrets/tokens/oidc-token

# Decode and verify token claims
kubectl exec -it $(kubectl get pod -l app=service-a -o jsonpath='{.items[0].metadata.name}') \
  -- sh -c 'cat /var/run/secrets/tokens/oidc-token | cut -d"." -f2 | base64 -d' | jq .

# Verify:
# - "aud" contains "custom-audience"
# - "iss" matches Cluster A OIDC issuer
# - "exp" is in the future
```

### Test 3: Test Cross-Account Communication

```bash
# Call Service B from Service A
curl $SERVICE_A_URL/call-service-b

# Expected output: JSON with service_b_response
```

### Test 4: Verify Istio Validation

```bash
kubectl config use-context cluster-b-context

# Test without token (should fail with 401/403)
curl -v $SERVICE_B_URL/api/endpoint

# Expected: 403 RBAC: access denied

# Get token from Service A
kubectl config use-context cluster-a-context
TOKEN=$(kubectl exec $(kubectl get pod -l app=service-a -o jsonpath='{.items[0].metadata.name}') \
  -- cat /var/run/secrets/tokens/oidc-token)

# Test with valid token (should succeed)
curl -v -H "Authorization: Bearer $TOKEN" $SERVICE_B_URL/api/endpoint

# Expected: 200 OK with JSON response
```

### Test 5: Check Logs

```bash
# Service A logs
kubectl config use-context cluster-a-context
kubectl logs -l app=service-a --tail=50

# Service B logs
kubectl config use-context cluster-b-context
kubectl logs -l app=service-b -c service-b --tail=50

# Istio proxy logs (for debugging)
kubectl logs -l app=service-b -c istio-proxy --tail=50
```

## Troubleshooting

### Issue: Token File Not Found

**Symptoms**: Service A logs show "Token file not found"

**Solution**:
```bash
# Verify projected volume configuration
kubectl get deployment service-a -o yaml | grep -A 20 volumes

# Check pod events
kubectl describe pod -l app=service-a

# Verify ServiceAccount exists
kubectl get serviceaccount service-a-sa
```

### Issue: Istio Returns 401 Unauthorized

**Symptoms**: Requests to Service B return 401

**Solution**:
```bash
# Verify JWKS URI is accessible from Cluster B
kubectl run -it --rm debug --image=curlimages/curl --restart=Never \
  -- curl -s $JWKS_URI

# Check RequestAuthentication configuration
kubectl get requestauthentication service-b-jwt-auth -o yaml

# Verify issuer and jwksUri match Cluster A OIDC provider
```

### Issue: Istio Returns 403 Forbidden

**Symptoms**: Requests to Service B return 403 RBAC: access denied

**Solution**:
```bash
# Verify token has correct audience
kubectl config use-context cluster-a-context
kubectl exec $(kubectl get pod -l app=service-a -o jsonpath='{.items[0].metadata.name}') \
  -- sh -c 'cat /var/run/secrets/tokens/oidc-token | cut -d"." -f2 | base64 -d' | jq .aud

# Should contain "custom-audience"

# Check AuthorizationPolicy
kubectl config use-context cluster-b-context
kubectl get authorizationpolicy service-b-require-jwt -o yaml

# Verify audience claim matches
```

### Issue: Service B Not Reachable

**Symptoms**: Service A cannot connect to Service B

**Solution**:
```bash
# Verify Service B ingress
kubectl config use-context cluster-b-context
kubectl get ingress service-b-ingress

# Test DNS resolution from Service A
kubectl config use-context cluster-a-context
kubectl exec -it $(kubectl get pod -l app=service-a -o jsonpath='{.items[0].metadata.name}') \
  -- nslookup service-b.cluster-b.example.com

# Test connectivity
kubectl exec -it $(kubectl get pod -l app=service-a -o jsonpath='{.items[0].metadata.name}') \
  -- curl -v $SERVICE_B_URL/api/endpoint
```

### Issue: Token Expired

**Symptoms**: Intermittent 401 errors

**Solution**:
```bash
# Check token expiration
kubectl exec $(kubectl get pod -l app=service-a -o jsonpath='{.items[0].metadata.name}') \
  -- sh -c 'cat /var/run/secrets/tokens/oidc-token | cut -d"." -f2 | base64 -d' | jq .exp

# Compare with current time
date +%s

# Kubernetes should auto-rotate tokens, but you can force a pod restart
kubectl rollout restart deployment service-a
```

### Enable Debug Logging

**Service A**:
```bash
kubectl edit configmap service-a-config
# Set LOG_LEVEL: "DEBUG"

kubectl rollout restart deployment service-a
```

**Istio**:
```bash
# Enable debug logging for Istio proxy
kubectl exec $(kubectl get pod -l app=service-b -o jsonpath='{.items[0].metadata.name}') \
  -c istio-proxy -- curl -X POST http://localhost:15000/logging?level=debug
```

## Next Steps

- Review the [Testing Guide](testing-guide.md) for comprehensive testing procedures
- Review the [Istio Configuration Guide](istio-configuration.md) for advanced configurations
- Set up monitoring and alerting for production deployments
- Configure TLS/HTTPS for all endpoints
- Implement network policies for additional security

## Additional Resources

- [EKS OIDC Documentation](https://docs.aws.amazon.com/eks/latest/userguide/enable-iam-roles-for-service-accounts.html)
- [Istio Security Documentation](https://istio.io/latest/docs/concepts/security/)
- [Kubernetes Projected Volumes](https://kubernetes.io/docs/concepts/storage/projected-volumes/)
