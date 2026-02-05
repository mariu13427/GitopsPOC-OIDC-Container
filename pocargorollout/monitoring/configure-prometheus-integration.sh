#!/bin/bash

# Script para configurar integración de Argo Rollouts con Prometheus
# Versión simplificada para POC

set -e

NAMESPACE="argo-rollouts"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "🔧 Configurando integración Argo Rollouts con Prometheus..."

# Verificar que Prometheus esté disponible
echo "🔍 Verificando conectividad con Prometheus..."
PROMETHEUS_URL="http://prometheus-stack-kube-prom-prometheus.monitoring.svc.cluster.local:9090"

# Test de conectividad
if kubectl run test-prometheus --rm -i --restart=Never --image=curlimages/curl -- curl -s "${PROMETHEUS_URL}/api/v1/query?query=up" | grep -q "success"; then
    echo "✅ Prometheus encontrado en: ${PROMETHEUS_URL}"
else
    echo "❌ No se pudo conectar a Prometheus"
    echo "   Verifica que Prometheus esté instalado:"
    echo "   kubectl get pods -n monitoring"
    exit 1
fi

# Actualizar configuración del controlador
echo "🔧 Actualizando configuración del controlador..."
kubectl patch configmap argo-rollouts-config -n ${NAMESPACE} --type merge -p "{
  \"data\": {
    \"controller.yaml\": \"metricsBindAddress: \\\"0.0.0.0:8090\\\"\\nhealthzBindAddress: \\\"0.0.0.0:8080\\\"\\nleaderElect: true\\nleaderElectionNamespace: \\\"argo-rollouts\\\"\\nlogLevel: \\\"info\\\"\\nanalysis:\\n  defaultAnalysisRunTimeout: \\\"30m\\\"\\n  defaultAnalysisRunGracePeriod: \\\"30s\\\"\\n  prometheus:\\n    address: \\\"${PROMETHEUS_URL}\\\"\\ntrafficRouterPlugins:\\n  istio:\\n    enabled: true\\nnotifications:\\n  enabled: false\"
  }
}"

# Reiniciar el controlador
echo "🔄 Reiniciando controlador Argo Rollouts..."
kubectl rollout restart deployment/argo-rollouts -n ${NAMESPACE}
kubectl rollout status deployment/argo-rollouts -n ${NAMESPACE}

# Instalar Analysis Templates
echo "📊 Instalando Analysis Templates para Prometheus..."
kubectl apply -f "${SCRIPT_DIR}/../analysis-templates/prometheus-success-rate.yaml"

# Verificar que las plantillas se instalaron
echo "🔍 Verificando Analysis Templates..."
kubectl get analysistemplates -n ${NAMESPACE}

# Test de conectividad con AnalysisRun
echo "🧪 Probando conectividad con Prometheus..."
cat <<EOF | kubectl apply -f -
apiVersion: argoproj.io/v1alpha1
kind: AnalysisRun
metadata:
  name: prometheus-connectivity-test
  namespace: ${NAMESPACE}
spec:
  metrics:
  - name: prometheus-up
    provider:
      prometheus:
        address: ${PROMETHEUS_URL}
        query: "up"
    successCondition: "len(result) > 0"
    interval: 10s
    count: 1
EOF

# Esperar y verificar resultado
sleep 15
ANALYSIS_STATUS=$(kubectl get analysisrun prometheus-connectivity-test -n ${NAMESPACE} -o jsonpath='{.status.phase}')

if [ "${ANALYSIS_STATUS}" = "Successful" ]; then
    echo "✅ Test de conectividad con Prometheus exitoso"
else
    echo "⚠️  Test de conectividad falló. Estado: ${ANALYSIS_STATUS}"
    echo "   Verificar logs: kubectl logs -n ${NAMESPACE} deployment/argo-rollouts"
fi

# Limpiar test
kubectl delete analysisrun prometheus-connectivity-test -n ${NAMESPACE} --ignore-not-found=true

echo ""
echo "🎉 Configuración de Prometheus completada!"
echo ""
echo "📊 Prometheus URL: ${PROMETHEUS_URL}"
echo ""
echo "Analysis Templates disponibles:"
echo "- prometheus-success-rate: Para análisis de tasa de éxito HTTP"
echo ""
echo "🌐 Acceso a servicios:"
echo "📊 Prometheus: kubectl port-forward -n monitoring svc/prometheus-stack-kube-prom-prometheus 9090:9090"
echo "📈 Grafana: kubectl port-forward -n monitoring svc/prometheus-stack-grafana 3000:80 (admin/admin123)"
echo ""
echo "Próximos pasos:"
echo "1. Crear aplicaciones demo que expongan métricas"
echo "2. Configurar rollouts que usen Analysis Templates"
echo "3. Probar rollouts con análisis automatizado"