# Canary Demo Application

Simple HTTP service demonstrating canary deployment strategy with Argo Rollouts. This application provides health checks, Prometheus metrics, and configurable failure injection for testing rollout scenarios.

## Features

- **Health Endpoints**: `/health` (liveness) and `/ready` (readiness) probes
- **Prometheus Metrics**: Comprehensive metrics at `/metrics` endpoint
- **Configurable Failure Injection**: Simulate failures for testing rollback scenarios
- **Latency Injection**: Add artificial latency to test performance thresholds
- **Version Information**: Track deployment versions across rollouts
- **Admin Controls**: Endpoints to manually control health/readiness status

## Endpoints

### Application Endpoints
- `GET /` - Root endpoint with version and status information
- `GET /api/data` - Sample API endpoint with business logic
- `GET /config` - Display current configuration

### Health & Monitoring
- `GET /health` - Liveness probe (returns 200 if healthy)
- `GET /ready` - Readiness probe (returns 200 if ready)
- `GET /metrics` - Prometheus metrics endpoint

### Admin Endpoints
- `POST /admin/health` - Control health status `{"healthy": true/false}`
- `POST /admin/ready` - Control readiness status `{"ready": true/false}`

## Configuration

Environment variables:

| Variable | Description | Default |
|----------|-------------|---------|
| `APP_VERSION` | Application version identifier | `v1.0.0` |
| `FAILURE_RATE` | Probability of simulated failures (0.0-1.0) | `0.0` |
| `LATENCY_MS` | Additional latency in milliseconds | `0` |
| `PORT` | HTTP server port | `8080` |

## Prometheus Metrics

The application exposes the following metrics:

- `http_requests_total` - Total HTTP requests (labels: method, endpoint, status)
- `http_request_duration_seconds` - Request duration histogram (labels: method, endpoint)
- `http_errors_total` - Total HTTP errors (labels: endpoint, error_type)
- `http_active_requests` - Current number of active requests
- `app_info` - Application information (labels: version)

## Building

```bash
# Build Docker image
docker build -t canary-demo:v1.0.0 .

# Build with specific version
docker build -t canary-demo:v2.0.0 --build-arg APP_VERSION=v2.0.0 .
```

## Running Locally

```bash
# Run with default configuration
python app/app.py

# Run with failure injection
FAILURE_RATE=0.1 LATENCY_MS=100 python app/app.py
```

## Kubernetes Deployment

```bash
# Deploy to Kubernetes
kubectl apply -f k8s/namespace.yaml
kubectl apply -f k8s/configmap.yaml
kubectl apply -f k8s/service.yaml
kubectl apply -f k8s/deployment.yaml
kubectl apply -f k8s/servicemonitor.yaml

# Check deployment
kubectl get pods -n canary-demo
kubectl logs -n canary-demo -l app=canary-demo
```

## Testing Failure Scenarios

### Inject Failures via ConfigMap
```bash
kubectl patch configmap canary-demo-config -n canary-demo \
  --type merge -p '{"data":{"FAILURE_RATE":"0.2"}}'
kubectl rollout restart deployment/canary-demo -n canary-demo
```

### Manually Control Health
```bash
# Make app unhealthy
curl -X POST http://canary-demo/admin/health -H "Content-Type: application/json" -d '{"healthy": false}'

# Make app not ready
curl -X POST http://canary-demo/admin/ready -H "Content-Type: application/json" -d '{"ready": false}'
```

## Canary Deployment Strategy

This application is designed to work with Argo Rollouts canary strategy:

1. **Initial State**: All traffic goes to stable version (v1.0.0)
2. **Canary Start**: Deploy new version (v2.0.0) with 10% traffic
3. **Analysis**: Monitor metrics (success rate, latency, errors)
4. **Progressive Rollout**: Gradually increase traffic (10% → 25% → 50% → 75% → 100%)
5. **Automatic Rollback**: Revert if metrics exceed thresholds

### Rollout Steps

The canary deployment follows these steps:

1. **10% Traffic** - Initial canary deployment with 30s pause
2. **Analysis** - Success rate validation
3. **25% Traffic** - Increase traffic with 30s pause
4. **Analysis** - Success rate validation
5. **50% Traffic** - Half traffic with 60s pause
6. **Analysis** - Success rate and latency validation
7. **75% Traffic** - Majority traffic with 30s pause
8. **Analysis** - Final success rate validation
9. **Manual Gate** - Optional manual approval (can be skipped)
10. **100% Traffic** - Full promotion to stable

### Thresholds

**Success Rate Analysis:**
- Success Condition: ≥ 95% success rate
- Failure Condition: < 90% success rate
- Failure Limit: 3 consecutive failures trigger rollback

**Latency Analysis:**
- P95 Latency: ≤ 500ms (success), > 1000ms (failure)
- P99 Latency: ≤ 1000ms (success), > 2000ms (failure)
- Average Latency: ≤ 300ms (success), > 500ms (failure)

## Use Cases

- Demonstrate progressive traffic shifting
- Test automatic rollback on metric failures
- Validate Istio traffic management integration
- Show Prometheus metrics-based analysis
- Practice manual approval workflows

## Streamlit Dashboard

A visual dashboard is available to monitor rollout progress in real-time!

```bash
# Quick start
cd dashboard
pip install -r requirements.txt
streamlit run app.py

# Open http://localhost:8501
```

See [dashboard/QUICKSTART.md](dashboard/QUICKSTART.md) for detailed instructions.

**Dashboard Features:**
- Real-time rollout status and progress
- Interactive traffic distribution visualization
- Live metrics from Prometheus
- Step-by-step timeline
- Analysis run results
- Pod status monitoring

## Deploying with Argo Rollouts

### Prerequisites

- Kubernetes cluster with Argo Rollouts installed
- Istio service mesh configured
- Prometheus Operator for metrics collection
- kubectl and kubectl-argo-rollouts plugin

### Deploy the Application

```bash
# Deploy with Argo Rollouts
./deploy-rollout.sh

# Check rollout status
kubectl argo rollouts get rollout canary-demo -n canary-demo

# Watch rollout progress
kubectl argo rollouts get rollout canary-demo -n canary-demo --watch
```

### Test Canary Deployment

```bash
# Build new version
./build.sh v2.0.0

# Trigger canary deployment
./test-canary.sh v2.0.0

# Promote manually through steps
kubectl argo rollouts promote canary-demo -n canary-demo

# Skip to full promotion
kubectl argo rollouts promote canary-demo -n canary-demo --full

# Abort rollout
kubectl argo rollouts abort canary-demo -n canary-demo
```

### Simulate Failure Scenarios

```bash
# Inject 20% failure rate in canary version
kubectl set env rollout/canary-demo FAILURE_RATE=0.2 -n canary-demo

# Inject high latency
kubectl set env rollout/canary-demo LATENCY_MS=1500 -n canary-demo

# Watch automatic rollback
kubectl argo rollouts get rollout canary-demo -n canary-demo --watch
```
