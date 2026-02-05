#!/bin/bash

# Script MÍNIMO para instalar solo lo esencial para la POC de Argo Rollouts
# Instala solo Prometheus + Grafana + AlertManager (sin Thanos para simplicidad)

set -e

echo "🚀 Instalando Stack MÍNIMO para POC de Argo Rollouts..."

# Verificar prerrequisitos
if ! command -v kubectl &> /dev/null; then
    echo "❌ kubectl no está instalado"
    exit 1
fi

if ! command -v helm &> /dev/null; then
    echo "📦 Instalando Helm..."
    curl https://raw.githubusercontent.com/helm/helm/main/scripts/get-helm-3 | bash
fi

# Crear namespace para monitoreo
echo "📦 Creando namespace monitoring..."
kubectl create namespace monitoring --dry-run=client -o yaml | kubectl apply -f -

# Agregar repositorio Helm
echo "📦 Agregando repositorio Helm..."
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm repo update

echo "🎛️  Instalando Prometheus + Grafana + AlertManager (configuración mínima)..."

# Instalar kube-prometheus-stack con configuración mínima para POC
helm upgrade --install prometheus-stack prometheus-community/kube-prometheus-stack \
  --namespace monitoring \
  --set prometheus.prometheusSpec.serviceMonitorSelectorNilUsesHelmValues=false \
  --set prometheus.prometheusSpec.podMonitorSelectorNilUsesHelmValues=false \
  --set prometheus.prometheusSpec.ruleSelectorNilUsesHelmValues=false \
  --set prometheus.prometheusSpec.retention=3d \
  --set prometheus.prometheusSpec.resources.requests.memory=1Gi \
  --set prometheus.prometheusSpec.resources.requests.cpu=500m \
  --set prometheus.prometheusSpec.resources.limits.memory=2Gi \
  --set prometheus.prometheusSpec.resources.limits.cpu=1000m \
  --set grafana.adminPassword=admin123 \
  --set grafana.resources.requests.memory=256Mi \
  --set grafana.resources.requests.cpu=100m \
  --set alertmanager.alertmanagerSpec.resources.requests.memory=256Mi \
  --set alertmanager.alertmanagerSpec.resources.requests.cpu=100m \
  --set nodeExporter.enabled=true \
  --set kubeStateMetrics.enabled=true \
  --set grafana.sidecar.dashboards.enabled=true \
  --set grafana.sidecar.datasources.enabled=true

echo "⏳ Esperando a que los servicios estén listos..."
kubectl wait --for=condition=available --timeout=300s deployment/prometheus-stack-kube-prom-operator -n monitoring
kubectl wait --for=condition=available --timeout=300s deployment/prometheus-stack-grafana -n monitoring

# Esperar a que Prometheus esté listo
echo "⏳ Esperando a que Prometheus esté completamente listo..."
kubectl wait --for=condition=ready --timeout=300s pod -l app.kubernetes.io/name=prometheus -n monitoring

echo "📊 Instalando ServiceMonitor para Argo Rollouts..."
kubectl apply -f ../controller/servicemonitor.yaml

echo "🔍 Verificando instalación..."
echo ""
echo "Pods en namespace monitoring:"
kubectl get pods -n monitoring
echo ""
echo "Services disponibles:"
kubectl get svc -n monitoring

# Crear un dashboard básico para Argo Rollouts en Grafana
echo "📈 Creando dashboard básico para Argo Rollouts..."
cat <<EOF | kubectl apply -f -
apiVersion: v1
kind: ConfigMap
metadata:
  name: argo-rollouts-dashboard
  namespace: monitoring
  labels:
    grafana_dashboard: "1"
data:
  argo-rollouts-dashboard.json: |
    {
      "dashboard": {
        "id": null,
        "title": "Argo Rollouts",
        "tags": ["argo-rollouts"],
        "style": "dark",
        "timezone": "browser",
        "panels": [
          {
            "id": 1,
            "title": "Rollout Status",
            "type": "stat",
            "targets": [
              {
                "expr": "argo_rollouts_info",
                "legendFormat": "{{name}} - {{namespace}}"
              }
            ],
            "gridPos": {"h": 8, "w": 12, "x": 0, "y": 0}
          },
          {
            "id": 2,
            "title": "Analysis Runs",
            "type": "graph",
            "targets": [
              {
                "expr": "argo_rollouts_analysis_run_info",
                "legendFormat": "{{name}} - {{phase}}"
              }
            ],
            "gridPos": {"h": 8, "w": 12, "x": 12, "y": 0}
          }
        ],
        "time": {"from": "now-1h", "to": "now"},
        "refresh": "30s"
      }
    }
EOF

echo ""
echo "🎉 Stack mínimo instalado exitosamente!"
echo ""
echo "🌐 Para acceder a los servicios:"
echo ""
echo "📊 Prometheus (Métricas):"
echo "   kubectl port-forward -n monitoring svc/prometheus-stack-kube-prom-prometheus 9090:9090"
echo "   http://localhost:9090"
echo ""
echo "📈 Grafana (Dashboards):"
echo "   kubectl port-forward -n monitoring svc/prometheus-stack-grafana 3000:80"
echo "   http://localhost:3000"
echo "   Usuario: admin"
echo "   Contraseña: admin123"
echo ""
echo "🚨 AlertManager (Alertas):"
echo "   kubectl port-forward -n monitoring svc/prometheus-stack-kube-prom-alertmanager 9093:9093"
echo "   http://localhost:9093"
echo ""
echo "🔧 Próximos pasos:"
echo "1. Verificar que Argo Rollouts puede conectarse a Prometheus:"
echo "   kubectl logs -n argo-rollouts deployment/argo-rollouts"
echo "2. Crear aplicaciones demo con métricas"
echo "3. Probar rollouts con análisis automatizado"
echo ""
echo "💡 Tip: Este es un setup mínimo para POC. Para producción, considera usar Thanos."