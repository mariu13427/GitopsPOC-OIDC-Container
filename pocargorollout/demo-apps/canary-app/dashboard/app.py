"""
Streamlit Dashboard for Argo Rollouts Canary Deployment Visualization
Displays real-time rollout status, traffic distribution, and metrics
"""
import streamlit as st
import requests
import json
import time
from datetime import datetime
import plotly.graph_objects as go
import plotly.express as px
from kubernetes import client, config
from kubernetes.client.rest import ApiException
import pandas as pd

# Page configuration
st.set_page_config(
    page_title="Canary Rollout Dashboard",
    page_icon="🚀",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS
st.markdown("""
<style>
    .main-header {
        font-size: 2.5rem;
        font-weight: bold;
        color: #1f77b4;
        text-align: center;
        margin-bottom: 2rem;
    }
    .metric-card {
        background-color: #f0f2f6;
        padding: 1rem;
        border-radius: 0.5rem;
        border-left: 4px solid #1f77b4;
    }
    .status-healthy {
        color: #28a745;
        font-weight: bold;
    }
    .status-progressing {
        color: #ffc107;
        font-weight: bold;
    }
    .status-degraded {
        color: #dc3545;
        font-weight: bold;
    }
    .status-paused {
        color: #17a2b8;
        font-weight: bold;
    }
</style>
""", unsafe_allow_html=True)


class KubernetesClient:
    """Client for interacting with Kubernetes API"""
    
    def __init__(self, namespace="canary-demo"):
        self.namespace = namespace
        try:
            config.load_incluster_config()
        except:
            try:
                config.load_kube_config()
            except:
                st.error("Could not load Kubernetes configuration")
                self.api = None
                self.custom_api = None
                return
        
        self.api = client.CoreV1Api()
        self.custom_api = client.CustomObjectsApi()
    
    def get_rollout_status(self, rollout_name="canary-demo"):
        """Get rollout status from Kubernetes"""
        try:
            rollout = self.custom_api.get_namespaced_custom_object(
                group="argoproj.io",
                version="v1alpha1",
                namespace=self.namespace,
                plural="rollouts",
                name=rollout_name
            )
            return rollout
        except ApiException as e:
            st.error(f"Error fetching rollout: {e}")
            return None
    
    def get_analysis_runs(self):
        """Get analysis runs for the rollout"""
        try:
            analysis_runs = self.custom_api.list_namespaced_custom_object(
                group="argoproj.io",
                version="v1alpha1",
                namespace=self.namespace,
                plural="analysisruns"
            )
            return analysis_runs.get('items', [])
        except ApiException as e:
            st.error(f"Error fetching analysis runs: {e}")
            return []
    
    def get_pods(self):
        """Get pods in the namespace"""
        try:
            pods = self.api.list_namespaced_pod(
                namespace=self.namespace,
                label_selector="app=canary-demo"
            )
            return pods.items
        except ApiException as e:
            st.error(f"Error fetching pods: {e}")
            return []
    
    def promote_rollout(self, rollout_name="canary-demo"):
        """Promote rollout to next step"""
        try:
            # This would require kubectl plugin or direct API call
            st.info("Use: kubectl argo rollouts promote canary-demo -n canary-demo")
        except Exception as e:
            st.error(f"Error promoting rollout: {e}")
    
    def abort_rollout(self, rollout_name="canary-demo"):
        """Abort the rollout"""
        try:
            st.info("Use: kubectl argo rollouts abort canary-demo -n canary-demo")
        except Exception as e:
            st.error(f"Error aborting rollout: {e}")


class PrometheusClient:
    """Client for querying Prometheus metrics"""
    
    def __init__(self, prometheus_url="http://prometheus-operated.monitoring.svc.cluster.local:9090"):
        self.prometheus_url = prometheus_url
    
    def query(self, query):
        """Execute Prometheus query"""
        try:
            response = requests.get(
                f"{self.prometheus_url}/api/v1/query",
                params={'query': query},
                timeout=5
            )
            if response.status_code == 200:
                data = response.json()
                if data['status'] == 'success':
                    return data['data']['result']
            return []
        except Exception as e:
            st.warning(f"Could not query Prometheus: {e}")
            return []
    
    def get_success_rate(self, service="canary-demo", namespace="canary-demo"):
        """Get success rate metric"""
        query = f'''
        sum(rate(http_requests_total{{job="{service}",namespace="{namespace}",status!~"5.."}}[2m])) 
        / 
        sum(rate(http_requests_total{{job="{service}",namespace="{namespace}"}}[2m])) 
        * 100
        '''
        result = self.query(query)
        if result and len(result) > 0:
            return float(result[0]['value'][1])
        return None
    
    def get_error_rate(self, service="canary-demo", namespace="canary-demo"):
        """Get error rate metric"""
        query = f'''
        sum(rate(http_requests_total{{job="{service}",namespace="{namespace}",status=~"5.."}}[2m])) 
        / 
        sum(rate(http_requests_total{{job="{service}",namespace="{namespace}"}}[2m])) 
        * 100
        '''
        result = self.query(query)
        if result and len(result) > 0:
            return float(result[0]['value'][1])
        return 0.0
    
    def get_latency_p95(self, service="canary-demo", namespace="canary-demo"):
        """Get P95 latency"""
        query = f'''
        histogram_quantile(0.95,
            sum(rate(http_request_duration_seconds_bucket{{job="{service}",namespace="{namespace}"}}[2m])) by (le)
        )
        '''
        result = self.query(query)
        if result and len(result) > 0:
            return float(result[0]['value'][1]) * 1000  # Convert to ms
        return None
    
    def get_request_rate(self, service="canary-demo", namespace="canary-demo"):
        """Get request rate"""
        query = f'''
        sum(rate(http_requests_total{{job="{service}",namespace="{namespace}"}}[2m]))
        '''
        result = self.query(query)
        if result and len(result) > 0:
            return float(result[0]['value'][1])
        return 0.0


def render_header():
    """Render dashboard header"""
    st.markdown('<div class="main-header">🚀 Canary Rollout Dashboard</div>', unsafe_allow_html=True)
    st.markdown("---")


def render_rollout_status(rollout_data):
    """Render rollout status section"""
    if not rollout_data:
        st.warning("No rollout data available")
        return
    
    status = rollout_data.get('status', {})
    spec = rollout_data.get('spec', {})
    
    # Extract key information
    phase = status.get('phase', 'Unknown')
    current_step = status.get('currentStepIndex', 0)
    total_steps = len(spec.get('strategy', {}).get('canary', {}).get('steps', []))
    canary_weight = status.get('canaryWeight', 0)
    stable_rs = status.get('stableRS', 'N/A')
    canary_rs = status.get('currentPodHash', 'N/A')
    
    # Get versions from metadata
    stable_version = "v1.0.0"  # Default
    canary_version = "v2.0.0"  # Default
    
    # Status styling
    status_class = {
        'Healthy': 'status-healthy',
        'Progressing': 'status-progressing',
        'Degraded': 'status-degraded',
        'Paused': 'status-paused'
    }.get(phase, '')
    
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        st.metric("Status", phase)
        st.markdown(f'<span class="{status_class}">{phase}</span>', unsafe_allow_html=True)
    
    with col2:
        st.metric("Current Step", f"{current_step + 1} / {total_steps}")
        progress = (current_step + 1) / total_steps if total_steps > 0 else 0
        st.progress(progress)
    
    with col3:
        st.metric("Canary Weight", f"{canary_weight}%")
        st.progress(canary_weight / 100)
    
    with col4:
        st.metric("Stable Weight", f"{100 - canary_weight}%")
        st.progress((100 - canary_weight) / 100)
    
    st.markdown("---")
    
    # Version information
    col1, col2 = st.columns(2)
    with col1:
        st.info(f"**Stable Version:** {stable_version} (RS: {stable_rs[:8]}...)")
    with col2:
        st.success(f"**Canary Version:** {canary_version} (RS: {canary_rs[:8]}...)")


def render_traffic_distribution(canary_weight):
    """Render traffic distribution visualization"""
    st.subheader("📊 Traffic Distribution")
    
    # Create pie chart
    fig = go.Figure(data=[go.Pie(
        labels=['Stable', 'Canary'],
        values=[100 - canary_weight, canary_weight],
        hole=.4,
        marker_colors=['#1f77b4', '#ff7f0e']
    )])
    
    fig.update_layout(
        title_text="Traffic Split",
        annotations=[dict(text=f'{canary_weight}%<br>Canary', x=0.5, y=0.5, font_size=20, showarrow=False)],
        height=400
    )
    
    st.plotly_chart(fig, use_container_width=True)


def render_metrics(prom_client):
    """Render metrics section"""
    st.subheader("📈 Real-time Metrics")
    
    col1, col2, col3, col4 = st.columns(4)
    
    # Get metrics
    success_rate = prom_client.get_success_rate()
    error_rate = prom_client.get_error_rate()
    latency_p95 = prom_client.get_latency_p95()
    request_rate = prom_client.get_request_rate()
    
    with col1:
        if success_rate is not None:
            delta_color = "normal" if success_rate >= 95 else "inverse"
            st.metric("Success Rate", f"{success_rate:.2f}%", 
                     delta=f"Target: 95%", delta_color=delta_color)
        else:
            st.metric("Success Rate", "N/A")
    
    with col2:
        if error_rate is not None:
            delta_color = "normal" if error_rate <= 5 else "inverse"
            st.metric("Error Rate", f"{error_rate:.2f}%",
                     delta=f"Target: <5%", delta_color=delta_color)
        else:
            st.metric("Error Rate", "N/A")
    
    with col3:
        if latency_p95 is not None:
            delta_color = "normal" if latency_p95 <= 500 else "inverse"
            st.metric("P95 Latency", f"{latency_p95:.0f}ms",
                     delta=f"Target: <500ms", delta_color=delta_color)
        else:
            st.metric("P95 Latency", "N/A")
    
    with col4:
        if request_rate is not None:
            st.metric("Request Rate", f"{request_rate:.2f} req/s")
        else:
            st.metric("Request Rate", "N/A")
    
    # Metrics thresholds
    st.markdown("---")
    st.caption("**Thresholds:** Success Rate ≥95% | Error Rate ≤5% | P95 Latency ≤500ms")


def render_rollout_steps(rollout_data):
    """Render rollout steps timeline"""
    if not rollout_data:
        return
    
    st.subheader("📋 Rollout Steps")
    
    spec = rollout_data.get('spec', {})
    status = rollout_data.get('status', {})
    steps = spec.get('strategy', {}).get('canary', {}).get('steps', [])
    current_step = status.get('currentStepIndex', 0)
    
    if not steps:
        st.info("No steps defined")
        return
    
    # Create timeline
    for idx, step in enumerate(steps):
        step_num = idx + 1
        is_current = idx == current_step
        is_completed = idx < current_step
        
        # Determine step type and details
        step_type = "Unknown"
        step_details = ""
        
        if 'setWeight' in step:
            step_type = "Traffic Shift"
            step_details = f"Set canary weight to {step['setWeight']}%"
        elif 'pause' in step:
            pause = step['pause']
            if pause == {} or pause is None:
                step_type = "Manual Approval"
                step_details = "Waiting for manual promotion"
            else:
                step_type = "Pause"
                step_details = f"Wait for {pause.get('duration', 'N/A')}"
        elif 'analysis' in step:
            step_type = "Analysis"
            templates = step['analysis'].get('templates', [])
            template_names = [t.get('templateName', 'unknown') for t in templates]
            step_details = f"Run analysis: {', '.join(template_names)}"
        
        # Status icon
        if is_completed:
            icon = "✅"
            status_text = "Completed"
        elif is_current:
            icon = "🔄"
            status_text = "In Progress"
        else:
            icon = "⏳"
            status_text = "Pending"
        
        # Render step
        col1, col2, col3 = st.columns([1, 6, 2])
        with col1:
            st.markdown(f"### {icon}")
        with col2:
            st.markdown(f"**Step {step_num}: {step_type}**")
            st.caption(step_details)
        with col3:
            st.markdown(f"*{status_text}*")
        
        if idx < len(steps) - 1:
            st.markdown("↓")


def render_analysis_runs(analysis_runs):
    """Render analysis runs section"""
    st.subheader("🔬 Analysis Runs")
    
    if not analysis_runs:
        st.info("No analysis runs found")
        return
    
    # Sort by creation time (most recent first)
    sorted_runs = sorted(
        analysis_runs,
        key=lambda x: x.get('metadata', {}).get('creationTimestamp', ''),
        reverse=True
    )
    
    for run in sorted_runs[:5]:  # Show last 5 runs
        metadata = run.get('metadata', {})
        status = run.get('status', {})
        
        name = metadata.get('name', 'Unknown')
        phase = status.get('phase', 'Unknown')
        
        # Status styling
        if phase == 'Successful':
            status_icon = "✅"
            status_color = "green"
        elif phase == 'Failed':
            status_icon = "❌"
            status_color = "red"
        elif phase == 'Running':
            status_icon = "🔄"
            status_color = "blue"
        else:
            status_icon = "⏳"
            status_color = "gray"
        
        with st.expander(f"{status_icon} {name} - {phase}"):
            metrics = status.get('metricResults', [])
            if metrics:
                for metric in metrics:
                    metric_name = metric.get('name', 'Unknown')
                    metric_phase = metric.get('phase', 'Unknown')
                    measurements = metric.get('measurements', [])
                    
                    st.markdown(f"**{metric_name}:** {metric_phase}")
                    
                    if measurements:
                        latest = measurements[-1]
                        value = latest.get('value', 'N/A')
                        st.caption(f"Latest value: {value}")
            else:
                st.caption("No metrics available")


def render_pods_status(pods):
    """Render pods status"""
    st.subheader("🎯 Pods Status")
    
    if not pods:
        st.info("No pods found")
        return
    
    # Group pods by version
    stable_pods = []
    canary_pods = []
    
    for pod in pods:
        version = pod.metadata.labels.get('version', 'unknown')
        if 'v2' in version or 'canary' in pod.metadata.name:
            canary_pods.append(pod)
        else:
            stable_pods.append(pod)
    
    col1, col2 = st.columns(2)
    
    with col1:
        st.markdown("**Stable Pods**")
        for pod in stable_pods:
            status = pod.status.phase
            icon = "🟢" if status == "Running" else "🔴"
            st.caption(f"{icon} {pod.metadata.name} - {status}")
    
    with col2:
        st.markdown("**Canary Pods**")
        for pod in canary_pods:
            status = pod.status.phase
            icon = "🟢" if status == "Running" else "🔴"
            st.caption(f"{icon} {pod.metadata.name} - {status}")


def render_controls(k8s_client):
    """Render control buttons"""
    st.sidebar.markdown("## 🎮 Controls")
    
    col1, col2 = st.sidebar.columns(2)
    
    with col1:
        if st.button("▶️ Promote", use_container_width=True):
            k8s_client.promote_rollout()
    
    with col2:
        if st.button("⏹️ Abort", use_container_width=True):
            k8s_client.abort_rollout()
    
    st.sidebar.markdown("---")
    st.sidebar.markdown("### Commands")
    st.sidebar.code("kubectl argo rollouts promote canary-demo -n canary-demo", language="bash")
    st.sidebar.code("kubectl argo rollouts abort canary-demo -n canary-demo", language="bash")


def main():
    """Main dashboard function"""
    render_header()
    
    # Initialize clients
    k8s_client = KubernetesClient()
    prom_client = PrometheusClient()
    
    # Sidebar configuration
    st.sidebar.title("⚙️ Configuration")
    namespace = st.sidebar.text_input("Namespace", value="canary-demo")
    rollout_name = st.sidebar.text_input("Rollout Name", value="canary-demo")
    auto_refresh = st.sidebar.checkbox("Auto Refresh", value=True)
    refresh_interval = st.sidebar.slider("Refresh Interval (seconds)", 5, 60, 10)
    
    # Render controls
    render_controls(k8s_client)
    
    # Main content
    if k8s_client.api is None:
        st.error("Could not connect to Kubernetes cluster")
        st.info("Make sure you have kubectl configured and can access the cluster")
        return
    
    # Fetch data
    rollout_data = k8s_client.get_rollout_status(rollout_name)
    analysis_runs = k8s_client.get_analysis_runs()
    pods = k8s_client.get_pods()
    
    if rollout_data:
        # Main sections
        render_rollout_status(rollout_data)
        
        col1, col2 = st.columns([1, 1])
        
        with col1:
            canary_weight = rollout_data.get('status', {}).get('canaryWeight', 0)
            render_traffic_distribution(canary_weight)
        
        with col2:
            render_metrics(prom_client)
        
        st.markdown("---")
        
        col1, col2 = st.columns([1, 1])
        
        with col1:
            render_rollout_steps(rollout_data)
        
        with col2:
            render_analysis_runs(analysis_runs)
        
        st.markdown("---")
        render_pods_status(pods)
    else:
        st.warning(f"Rollout '{rollout_name}' not found in namespace '{namespace}'")
        st.info("Make sure the rollout is deployed and the name is correct")
    
    # Auto refresh
    if auto_refresh:
        time.sleep(refresh_interval)
        st.rerun()


if __name__ == "__main__":
    main()
