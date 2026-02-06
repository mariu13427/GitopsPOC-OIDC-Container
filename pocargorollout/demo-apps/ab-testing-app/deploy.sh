#!/bin/bash

# Script de despliegue para A/B Testing Demo App
# Este script despliega el experimento A/B usando Argo Rollouts

set -e

NAMESPACE=${NAMESPACE:-default}
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "🧪 Desplegando A/B Testing Demo App..."

# Verificar que Argo Rollouts esté instalado
if ! kubectl get crd experiments.argoproj.io &> /dev/null; then
    echo "❌ Argo Rollouts no está instalado. Instala primero el controlador."
    exit 1
fi

# Verificar que Istio esté instalado
if ! kubectl get crd virtualservices.networking.istio.io &> /dev/null; then
    echo "❌ Istio no está instalado. Se requiere Istio para A/B Testing."
    exit 1
fi

# Crear namespace si no existe
kubectl create namespace ${NAMESPACE} --dry-run=client -o yaml | kubectl apply -f -

# Habilitar inyección de Istio en el namespace
kubectl label namespace ${NAMESPACE} istio-injection=enabled --overwrite

echo "📊 Instalando Analysis Templates..."
kubectl apply -f "${SCRIPT_DIR}/k8s/analysis-templates.yaml" -n ${NAMESPACE}

echo "🌐 Configurando Istio (VirtualService y DestinationRule)..."
kubectl apply -f "${SCRIPT_DIR}/istio/virtualservice.yaml" -n ${NAMESPACE}
kubectl apply -f "${SCRIPT_DIR}/istio/destinationrule.yaml" -n ${NAMESPACE}

echo "🧪 Iniciando Experimento A/B..."
kubectl apply -f "${SCRIPT_DIR}/k8s/experiment.yaml" -n ${NAMESPACE}

echo "⏳ Esperando a que el experimento esté listo..."
kubectl wait --for=condition=available --timeout=300s deployment -l app=ab-testing-demo -n ${NAMESPACE} || true

echo "🔍 Verificando estado del experimento..."
kubectl get experiments -n ${NAMESPACE}
kubectl get pods -l app=ab-testing-demo -n ${NAMESPACE}
kubectl get services -l app=ab-testing-demo -n ${NAMESPACE}

echo ""
echo "🎉 A/B Testing Demo desplegado exitosamente!"
echo ""
echo "📊 Monitorear el experimento:"
echo "   kubectl get experiment ab-testing-demo -n ${NAMESPACE} -w"
echo ""
echo "📈 Ver análisis en tiempo real:"
echo "   kubectl get analysisrun -n ${NAMESPACE}"
echo ""
echo "🌐 Acceder a la aplicación:"
echo "   # Port-forward para testing local"
echo "   kubectl port-forward svc/ab-testing-demo 8080:80 -n ${NAMESPACE}"
echo "   # Luego visita: http://localhost:8080"
echo ""
echo "🧪 Probar variantes específicas:"
echo "   # Variante A: curl -H 'x-variant: a' http://localhost:8080"
echo "   # Variante B: curl -H 'x-variant: b' http://localhost:8080"
echo ""
echo "📊 Ver métricas de Prometheus:"
echo "   # Conversiones: conversions_total"
echo "   # Page views: page_views_total"
echo "   # Clicks: clicks_total"
echo "   # Revenue: revenue_total"
echo ""
echo "⏰ El experimento durará 10 minutos por defecto."
echo "   Después de ese tiempo, Argo Rollouts determinará la variante ganadora."