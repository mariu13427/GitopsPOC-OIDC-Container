#!/bin/bash

# Script para configurar integración de Argo Rollouts con Thanos
# Este script configura Argo Rollouts para usar tu stack existente de observabilidad

set -e

NAMESPACE="argo-rollouts"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "🔧 Configurando integración Argo Rollouts con Thanos..."

# Verificar que Thanos Querier esté disponible
echo "🔍 Verificando conectividad con Thanos Querier..."

# Intentar diferentes formas comunes de acceder a Thanos
THANOS_ENDPOINTS=(
    "http://thanos-querier.monitoring.svc.cluster.local:9090"
    "http://thanos-query.monitoring.svc.cluster.local:9090"
    "http://thanos-querier.thanos.svc.cluster.local:9090"
    "http://thanos-query.thanos.svc.cluster.local:9090"
)

THANOS_URL=""
for endpoint in "${THANOS_ENDPOINTS[@]}"; do
    if kubectl run test-thanos --rm -i --restart=Never --image=curlimages/curl -- curl -s "${endpoint}/api/v1/query?query=up" | grep -q "success"; then
        THANOS_URL="${endpoint}"
        echo "✅ Thanos Querier encontrado en: ${THANOS_URL}"
        break
    fi
done

if [ -z "${THANOS_URL}" ]; then
    echo "⚠️  No se pudo conectar automáticamente a Thanos Querier"
    echo "   Por favor, verifica la URL de Thanos Querier y actualiza manualmente:"
    echo "   kubectl edit configmap argo-rollouts-config -n ${NAMESPACE}"
    THANOS_URL="http://thanos-querier.monitoring.svc.cluster.local:9090"
fi

# Actualizar configuración del controlador con la URL de Thanos
echo "🔧 Actualizando configuración del controlador..."
kubectl patch configmap argo-rollouts-config -n ${NAMESPACE} --type merge -p "{
  \"data\": {
    \"controller.yaml\": \"metricsBindAddress: \\\"0.0.0.0:8090\\\"\\nhealthzBindAddress: \\\"0.0.0.0:8080\\\"\\nleaderElect: true\\nleaderElectionNamespace: \\\"argo-rollouts\\\"\\nlogLevel: \\\"info\\\"\\nanalysis:\\n  defaultAnalysisRunTimeout: \\\"30m\\\"\\n  defaultAnalysisRunGracePeriod: \\\"30s\\\"\\n  prometheus:\\n    address: \\\"${THANOS_URL}\\\"\\ntrafficRouterPlugins:\\n  istio:\\n    enabled: true\\nnotifications:\\n  enabled: false\"
  }
}"

# Reiniciar el controlador para aplicar la nueva configuración
echo "🔄 Reiniciando controlador Argo Rollouts..."
kubectl rollout restart deployment/argo-rollouts -n ${NAMESPACE}
kubectl rollout status deployment/argo-rollouts -n ${NAMESPACE}

# Instalar Analysis Templates
echo "📊 Instalando Analysis Templates para Thanos..."
kubectl apply -f "${SCRIPT_DIR}/../analysis-templates/thanos-success-rate.yaml"
kubectl apply -f "${SCRIPT_DIR}/../analysis-templates/thanos-latency.yaml"
kubectl apply -f "${SCRIPT_DIR}/../analysis-templates/istio-metrics.yaml"

# Verificar que las plantillas se instalaron correctamente
echo "🔍 Verificando Analysis Templates..."
kubectl get analysistemplates -n ${NAMESPACE}

# Crear un test básico de conectividad
echo "🧪 Probando conectividad con Thanos..."
cat <<EOF | kubectl apply -f -
apiVersion: argoproj.io/v1alpha1
kind: AnalysisRun
metadata:
  name: thanos-connectivity-test
  namespace: ${NAMESPACE}
spec:
  metrics:
  - name: thanos-up
    provider:
      prometheus:
        address: ${THANOS_URL}
        query: "up"
    successCondition: "len(result) > 0"
    interval: 10s
    count: 1
EOF

# Esperar un momento y verificar el resultado
sleep 15
ANALYSIS_STATUS=$(kubectl get analysisrun thanos-connectivity-test -n ${NAMESPACE} -o jsonpath='{.status.phase}')

if [ "${ANALYSIS_STATUS}" = "Successful" ]; then
    echo "✅ Test de conectividad con Thanos exitoso"
else
    echo "⚠️  Test de conectividad falló. Estado: ${ANALYSIS_STATUS}"
    echo "   Verificar logs: kubectl logs -n ${NAMESPACE} deployment/argo-rollouts"
fi

# Limpiar test
kubectl delete analysisrun thanos-connectivity-test -n ${NAMESPACE} --ignore-not-found=true

echo ""
echo "🎉 Configuración de Thanos completada!"
echo ""
echo "URLs de tu stack de observabilidad:"
echo "📊 Thanos Querier: ${THANOS_URL}"
echo "🚨 Alertmanager: /alertmanager/"
echo "📏 Thanos Ruler: /rules/"
echo "🔍 Jaeger: /jaeger/"
echo "🗺️  Kiali: /kiali/"
echo "📈 Grafana: /grafana/"
echo ""
echo "Analysis Templates disponibles:"
echo "- thanos-success-rate: Para análisis de tasa de éxito HTTP"
echo "- thanos-latency: Para análisis de latencia"
echo "- istio-metrics: Para métricas del service mesh"
echo ""
echo "Próximos pasos:"
echo "1. Crear aplicaciones demo que expongan métricas"
echo "2. Configurar rollouts que usen estas Analysis Templates"
echo "3. Crear dashboards en Grafana para visualizar rollouts"
echo "4. Configurar alertas en Alertmanager para eventos de rollout"