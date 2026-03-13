# Canary Rollout Dashboard

Interactive Streamlit dashboard for visualizing Argo Rollouts canary deployments in real-time.

## Features

- **Real-time Rollout Status**: View current phase, step progress, and traffic distribution
- **Traffic Visualization**: Interactive pie chart showing stable vs canary traffic split
- **Live Metrics**: Success rate, error rate, P95 latency, and request rate from Prometheus
- **Step Timeline**: Visual representation of rollout steps with current progress
- **Analysis Runs**: View recent analysis runs and their results
- **Pod Status**: Monitor stable and canary pods
- **Control Panel**: Quick access to promote/abort commands
- **Auto-refresh**: Configurable automatic dashboard refresh

## Screenshots

The dashboard displays:

1. **Header Section**: Overall rollout status with key metrics
2. **Traffic Distribution**: Pie chart showing current traffic split
3. **Metrics Panel**: Real-time metrics with threshold indicators
4. **Steps Timeline**: Visual progress through rollout steps
5. **Analysis Runs**: Recent analysis results
6. **Pods Status**: Current pod states for stable and canary versions

## Prerequisites

- Kubernetes cluster with Argo Rollouts installed
- Prometheus for metrics collection
- kubectl configured to access the cluster
- Python 3.9+ (for local development)

## Running Locally

```bash
# Install dependencies
pip install -r requirements.txt

# Run the dashboard
streamlit run app.py

# Access at http://localhost:8501
```

## Running in Kubernetes

### Build and Deploy

```bash
# Build Docker image
./build.sh latest

# Deploy to Kubernetes
./deploy.sh

# Access via port-forward
kubectl port-forward -n canary-demo svc/canary-dashboard 8501:80

# Open http://localhost:8501 in your browser
```

### With Ingress

```bash
# Deploy with ingress
DEPLOY_INGRESS=true ./deploy.sh

# Add to /etc/hosts
echo "127.0.0.1 canary-dashboard.local" | sudo tee -a /etc/hosts

# Access at http://canary-dashboard.local
```

## Configuration

The dashboard can be configured through the sidebar:

- **Namespace**: Kubernetes namespace (default: canary-demo)
- **Rollout Name**: Name of the rollout to monitor (default: canary-demo)
- **Auto Refresh**: Enable/disable automatic refresh
- **Refresh Interval**: Time between refreshes (5-60 seconds)

## Metrics

The dashboard queries Prometheus for the following metrics:

### Success Rate
```promql
sum(rate(http_requests_total{status!~"5.."}[2m])) 
/ 
sum(rate(http_requests_total[2m])) 
* 100
```

### Error Rate
```promql
sum(rate(http_requests_total{status=~"5.."}[2m])) 
/ 
sum(rate(http_requests_total[2m])) 
* 100
```

### P95 Latency
```promql
histogram_quantile(0.95,
  sum(rate(http_request_duration_seconds_bucket[2m])) by (le)
)
```

### Request Rate
```promql
sum(rate(http_requests_total[2m]))
```

## RBAC Permissions

The dashboard requires the following Kubernetes permissions:

- **Read access** to:
  - Pods, Services, ConfigMaps
  - Rollouts, AnalysisRuns, Experiments (argoproj.io)
  - VirtualServices, DestinationRules (networking.istio.io)

These are configured in `k8s/serviceaccount.yaml`.

## Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `PROMETHEUS_URL` | Prometheus server URL | `http://prometheus-operated.monitoring.svc.cluster.local:9090` |

## Troubleshooting

### Dashboard shows "Could not connect to Kubernetes cluster"

- Ensure kubectl is configured correctly
- Check that the ServiceAccount has proper RBAC permissions
- Verify the dashboard pod can access the Kubernetes API

### Metrics show "N/A"

- Verify Prometheus is running and accessible
- Check that the canary-demo app is exposing metrics
- Ensure ServiceMonitor is configured correctly
- Test Prometheus connectivity:
  ```bash
  kubectl run -it --rm debug --image=curlimages/curl --restart=Never -- \
    curl http://prometheus-operated.monitoring.svc.cluster.local:9090/-/healthy
  ```

### Rollout not found

- Verify the rollout name and namespace are correct
- Check that the rollout is deployed:
  ```bash
  kubectl get rollouts -n canary-demo
  ```

### Analysis runs not showing

- Ensure analysis templates are deployed
- Check that the rollout has analysis steps configured
- Verify analysis runs exist:
  ```bash
  kubectl get analysisruns -n canary-demo
  ```

## Development

### Project Structure

```
dashboard/
├── app.py                    # Main Streamlit application
├── requirements.txt          # Python dependencies
├── Dockerfile               # Container image
├── build.sh                 # Build script
├── deploy.sh                # Deployment script
├── k8s/
│   ├── deployment.yaml      # Dashboard deployment
│   ├── service.yaml         # Dashboard service
│   ├── serviceaccount.yaml  # RBAC configuration
│   └── ingress.yaml         # Ingress (optional)
└── README.md               # This file
```

### Adding New Features

The dashboard is organized into functions:

- `render_header()` - Dashboard header
- `render_rollout_status()` - Rollout status section
- `render_traffic_distribution()` - Traffic pie chart
- `render_metrics()` - Metrics panel
- `render_rollout_steps()` - Steps timeline
- `render_analysis_runs()` - Analysis runs section
- `render_pods_status()` - Pods status
- `render_controls()` - Control buttons

To add new features, create a new render function and call it from `main()`.

### Custom Metrics

To add custom metrics, extend the `PrometheusClient` class:

```python
def get_custom_metric(self, service="canary-demo", namespace="canary-demo"):
    """Get custom metric"""
    query = f'''
    your_prometheus_query_here
    '''
    result = self.query(query)
    if result and len(result) > 0:
        return float(result[0]['value'][1])
    return None
```

## Integration with GitOps

The dashboard can be deployed via ArgoCD:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: canary-dashboard
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://github.com/your-org/your-repo
    targetRevision: main
    path: pocargorollout/demo-apps/canary-app/dashboard/k8s
  destination:
    server: https://kubernetes.default.svc
    namespace: canary-demo
  syncPolicy:
    automated:
      prune: true
      selfHeal: true
```

## Security Considerations

- Dashboard runs as non-root user
- Read-only access to Kubernetes resources
- No write permissions to rollouts (use kubectl commands)
- RBAC limited to canary-demo namespace
- Optional ingress with authentication

## Performance

- Lightweight: ~256MB memory, 100m CPU
- Efficient Kubernetes API queries
- Configurable refresh interval
- Caches Prometheus queries

## Future Enhancements

- [ ] Historical rollout data
- [ ] Comparison between rollouts
- [ ] Custom alert configuration
- [ ] Export metrics to CSV
- [ ] Multi-rollout monitoring
- [ ] Dark mode theme
- [ ] Mobile-responsive design

## References

- [Streamlit Documentation](https://docs.streamlit.io/)
- [Argo Rollouts API](https://argoproj.github.io/argo-rollouts/)
- [Kubernetes Python Client](https://github.com/kubernetes-client/python)
- [Plotly Documentation](https://plotly.com/python/)
