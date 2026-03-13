# Quick Start Guide - Canary Dashboard

Get the dashboard running in 5 minutes!

## Option 1: Local Development (Fastest)

```bash
# Navigate to dashboard directory
cd pocargorollout/demo-apps/canary-app/dashboard

# Install dependencies
pip install -r requirements.txt

# Make sure kubectl is configured
kubectl get pods -n canary-demo

# Run the dashboard
streamlit run app.py

# Open http://localhost:8501 in your browser
```

## Option 2: Kubernetes Deployment

```bash
# Navigate to dashboard directory
cd pocargorollout/demo-apps/canary-app/dashboard

# Build the Docker image
./build.sh latest

# Deploy to Kubernetes
./deploy.sh

# Port-forward to access
kubectl port-forward -n canary-demo svc/canary-dashboard 8501:80

# Open http://localhost:8501 in your browser
```

## What You'll See

### 1. Rollout Status
- Current phase (Healthy, Progressing, Degraded, Paused)
- Step progress (e.g., "Step 3 / 9")
- Traffic weights (Canary: 25%, Stable: 75%)

### 2. Traffic Distribution
- Interactive pie chart
- Real-time traffic split visualization

### 3. Metrics
- ✅ Success Rate: 98.5% (Target: 95%)
- ❌ Error Rate: 1.5% (Target: <5%)
- ⏱️ P95 Latency: 245ms (Target: <500ms)
- 📊 Request Rate: 150 req/s

### 4. Rollout Steps Timeline
```
✅ Step 1: Traffic Shift - Set canary weight to 10%
✅ Step 2: Pause - Wait for 30s
🔄 Step 3: Analysis - Run analysis: canary-success-rate
⏳ Step 4: Traffic Shift - Set canary weight to 25%
⏳ Step 5: Pause - Wait for 30s
...
```

### 5. Analysis Runs
- Recent analysis results
- Success/failure status
- Metric values

### 6. Pods Status
- Stable pods (v1.0.0)
- Canary pods (v2.0.0)
- Health status

## Testing the Dashboard

### 1. Deploy the Canary App

```bash
cd pocargorollout/demo-apps/canary-app
./deploy-rollout.sh
```

### 2. Start the Dashboard

```bash
cd dashboard
streamlit run app.py
```

### 3. Trigger a Canary Deployment

```bash
# In another terminal
cd pocargorollout/demo-apps/canary-app
./test-canary.sh v2.0.0
```

### 4. Watch the Dashboard

You'll see:
- Status changes from "Healthy" to "Progressing"
- Traffic weight increasing: 0% → 10% → 25% → 50% → 75% → 100%
- Steps completing one by one
- Analysis runs executing
- Metrics updating in real-time

### 5. Test Failure Scenario

```bash
# Inject failures
kubectl set env rollout/canary-demo FAILURE_RATE=0.2 -n canary-demo

# Trigger deployment
kubectl set image rollout/canary-demo canary-demo=canary-demo:v2.0.0 -n canary-demo

# Watch automatic rollback in dashboard
```

## Dashboard Controls

### Sidebar Configuration
- **Namespace**: Change the namespace to monitor
- **Rollout Name**: Change the rollout to monitor
- **Auto Refresh**: Toggle automatic refresh
- **Refresh Interval**: Set refresh rate (5-60 seconds)

### Control Buttons
- **▶️ Promote**: Move to next step (shows kubectl command)
- **⏹️ Abort**: Abort rollout and rollback (shows kubectl command)

## Troubleshooting

### "Could not connect to Kubernetes cluster"
```bash
# Check kubectl access
kubectl get nodes

# If using in-cluster, check ServiceAccount
kubectl get sa canary-dashboard -n canary-demo
```

### "Rollout not found"
```bash
# Verify rollout exists
kubectl get rollouts -n canary-demo

# Check the name matches
kubectl argo rollouts get rollout canary-demo -n canary-demo
```

### Metrics show "N/A"
```bash
# Check Prometheus
kubectl get pods -n monitoring

# Test Prometheus query
kubectl run -it --rm debug --image=curlimages/curl --restart=Never -- \
  curl "http://prometheus-operated.monitoring.svc.cluster.local:9090/api/v1/query?query=up"
```

## Next Steps

1. **Customize the Dashboard**: Edit `app.py` to add your own metrics
2. **Add Authentication**: Configure ingress with OAuth/OIDC
3. **Deploy to Production**: Use the Kubernetes deployment
4. **Integrate with GitOps**: Add ArgoCD Application manifest
5. **Monitor Multiple Rollouts**: Extend to support multiple namespaces

## Tips

- Use **Auto Refresh** to watch rollouts in real-time
- Set **Refresh Interval** to 5s for fast updates during active rollouts
- Use **port-forward** for quick local access
- Deploy with **Ingress** for team access
- Check **Analysis Runs** to understand why rollouts fail
- Monitor **Pods Status** to see version distribution

## Demo Workflow

Perfect for demonstrations:

1. Open dashboard in browser
2. Show current stable state (100% stable traffic)
3. Trigger canary deployment: `./test-canary.sh v2.0.0`
4. Watch traffic shift in real-time
5. Show metrics staying healthy
6. Demonstrate manual promotion
7. Show final state (100% canary traffic)

For failure demo:
1. Inject failures: `FAILURE_RATE=0.2`
2. Trigger deployment
3. Watch analysis fail
4. Show automatic rollback
5. Verify return to stable state

Enjoy your Canary Rollout Dashboard! 🚀
