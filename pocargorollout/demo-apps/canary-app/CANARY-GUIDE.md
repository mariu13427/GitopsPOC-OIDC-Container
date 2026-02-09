# Canary Deployment Guide

Quick reference guide for working with the canary demo application.

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                     Istio VirtualService                     │
│                  (Traffic Split Controller)                  │
└─────────────────────────────────────────────────────────────┘
                              │
                ┌─────────────┴─────────────┐
                │                           │
         ┌──────▼──────┐            ┌──────▼──────┐
         │   Stable    │            │   Canary    │
         │  (v1.0.0)   │            │  (v2.0.0)   │
         │  100% → 0%  │            │   0% → 100% │
         └─────────────┘            └─────────────┘
                │                           │
                └─────────────┬─────────────┘
                              │
                    ┌─────────▼─────────┐
                    │   Prometheus      │
                    │   (Metrics)       │
                    └───────────────────┘
                              │
                    ┌─────────▼─────────┐
                    │ Analysis Templates│
                    │  (Success/Fail)   │
                    └───────────────────┘
```

## Deployment Flow

### 1. Initial Deployment

```bash
# Deploy the application with Rollout
./deploy-rollout.sh

# Verify deployment
kubectl argo rollouts get rollout canary-demo -n canary-demo
kubectl get pods -n canary-demo
```

### 2. Trigger Canary Deployment

```bash
# Update to new version
kubectl set image rollout/canary-demo \
  canary-demo=canary-demo:v2.0.0 \
  -n canary-demo

# Or use the test script
./test-canary.sh v2.0.0
```

### 3. Monitor Progress

```bash
# Watch rollout in real-time
kubectl argo rollouts get rollout canary-demo -n canary-demo --watch

# Check analysis runs
kubectl get analysisrun -n canary-demo

# View specific analysis
kubectl describe analysisrun <name> -n canary-demo
```

### 4. Control Rollout

```bash
# Promote to next step
kubectl argo rollouts promote canary-demo -n canary-demo

# Skip all steps and promote fully
kubectl argo rollouts promote canary-demo -n canary-demo --full

# Abort rollout (rollback to stable)
kubectl argo rollouts abort canary-demo -n canary-demo

# Retry failed rollout
kubectl argo rollouts retry rollout canary-demo -n canary-demo
```

## Traffic Split Progression

| Step | Stable | Canary | Duration | Analysis |
|------|--------|--------|----------|----------|
| 0    | 100%   | 0%     | -        | -        |
| 1    | 90%    | 10%    | 30s      | Success Rate |
| 2    | 75%    | 25%    | 30s      | Success Rate |
| 3    | 50%    | 50%    | 60s      | Success Rate + Latency |
| 4    | 25%    | 75%    | 30s      | Success Rate |
| 5    | 0%     | 100%   | Manual   | -        |

## Analysis Metrics

### Success Rate Analysis

**Query:**
```promql
sum(rate(http_requests_total{status!~"5.."}[2m])) 
/ 
sum(rate(http_requests_total[2m])) 
* 100
```

**Thresholds:**
- ✅ Success: ≥ 95%
- ❌ Failure: < 90%
- 🔄 Failure Limit: 3 consecutive failures

### Latency Analysis

**P95 Latency:**
- ✅ Success: ≤ 500ms
- ❌ Failure: > 1000ms

**P99 Latency:**
- ✅ Success: ≤ 1000ms
- ❌ Failure: > 2000ms

**Average Latency:**
- ✅ Success: ≤ 300ms
- ❌ Failure: > 500ms

## Testing Scenarios

### Scenario 1: Successful Rollout

```bash
# Deploy healthy version
kubectl set image rollout/canary-demo \
  canary-demo=canary-demo:v2.0.0 \
  -n canary-demo

# Watch automatic progression
kubectl argo rollouts get rollout canary-demo -n canary-demo --watch

# Promote through manual gate
kubectl argo rollouts promote canary-demo -n canary-demo
```

### Scenario 2: Failed Rollout (High Error Rate)

```bash
# Deploy version with 20% failure rate
kubectl set image rollout/canary-demo \
  canary-demo=canary-demo:v2.0.0 \
  -n canary-demo

kubectl set env rollout/canary-demo \
  FAILURE_RATE=0.2 \
  -n canary-demo

# Watch automatic rollback
kubectl argo rollouts get rollout canary-demo -n canary-demo --watch
```

### Scenario 3: Failed Rollout (High Latency)

```bash
# Deploy version with high latency
kubectl set image rollout/canary-demo \
  canary-demo=canary-demo:v2.0.0 \
  -n canary-demo

kubectl set env rollout/canary-demo \
  LATENCY_MS=1500 \
  -n canary-demo

# Watch automatic rollback at 50% step
kubectl argo rollouts get rollout canary-demo -n canary-demo --watch
```

### Scenario 4: Manual Abort

```bash
# Start rollout
kubectl set image rollout/canary-demo \
  canary-demo=canary-demo:v2.0.0 \
  -n canary-demo

# Manually abort during progression
kubectl argo rollouts abort canary-demo -n canary-demo

# Verify rollback to stable
kubectl get pods -n canary-demo -L version
```

## Troubleshooting

### Rollout Stuck

```bash
# Check rollout status
kubectl argo rollouts status canary-demo -n canary-demo

# Check events
kubectl get events -n canary-demo --sort-by='.lastTimestamp'

# Check analysis runs
kubectl get analysisrun -n canary-demo
kubectl describe analysisrun <name> -n canary-demo
```

### Analysis Failures

```bash
# Check Prometheus connectivity
kubectl run -it --rm debug --image=curlimages/curl --restart=Never -- \
  curl http://prometheus-operated.monitoring.svc.cluster.local:9090/-/healthy

# Test metric query
kubectl run -it --rm debug --image=curlimages/curl --restart=Never -- \
  curl -G http://prometheus-operated.monitoring.svc.cluster.local:9090/api/v1/query \
  --data-urlencode 'query=up{job="canary-demo"}'
```

### Traffic Not Splitting

```bash
# Check VirtualService
kubectl get virtualservice canary-demo-vsvc -n canary-demo -o yaml

# Check DestinationRule
kubectl get destinationrule canary-demo-dest-rule -n canary-demo -o yaml

# Check Istio sidecar injection
kubectl get pods -n canary-demo -o jsonpath='{.items[*].spec.containers[*].name}'
```

## Best Practices

1. **Start Small**: Begin with 10% traffic to minimize blast radius
2. **Monitor Closely**: Watch metrics during initial steps
3. **Set Realistic Thresholds**: Balance between safety and false positives
4. **Use Manual Gates**: Add approval steps for production deployments
5. **Test Rollbacks**: Regularly practice failure scenarios
6. **Document Changes**: Track what changed between versions
7. **Gradual Progression**: Don't skip steps in production
8. **Keep History**: Maintain rollout history for debugging

## Integration with GitOps

### ArgoCD Application

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: canary-demo
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://github.com/your-org/your-repo
    targetRevision: main
    path: pocargorollout/demo-apps/canary-app
  destination:
    server: https://kubernetes.default.svc
    namespace: canary-demo
  syncPolicy:
    automated:
      prune: true
      selfHeal: true
```

### Version Management

Store version in Git:
```yaml
# values.yaml
image:
  repository: canary-demo
  tag: v1.0.0
```

Update via Git commit:
```bash
# Update version in Git
sed -i 's/tag: v1.0.0/tag: v2.0.0/' values.yaml
git commit -am "Update canary-demo to v2.0.0"
git push

# ArgoCD syncs and triggers rollout
```

## References

- [Argo Rollouts Documentation](https://argoproj.github.io/argo-rollouts/)
- [Istio Traffic Management](https://istio.io/latest/docs/concepts/traffic-management/)
- [Prometheus Queries](https://prometheus.io/docs/prometheus/latest/querying/basics/)
