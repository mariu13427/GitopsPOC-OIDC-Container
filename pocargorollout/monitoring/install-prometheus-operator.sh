#!/bin/bash

# Script para instalar Prometheus Operator en EKS
# Esto habilitará las funcionalidades avanzadas de Analysis Templates en Argo Rollouts

set -e

echo "🚀 Instalando Prometheus Operator para Argo Rollouts..."

# Verificar que helm esté instalado
if ! command -v helm &> /dev/null; then
    echo "❌ Helm no está instalado. Instalando Helm..."
    curl https://raw.githubusercontent.com/helm/helm/main/scripts/get-helm-3 | bash
fi

# Agregar repositorio de Prometheus Community
echo "📦 Agregando repositorio Helm de Prometheus Community..."
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm repo update

# Crear namespace para monitoreo
echo "📦 Creando namespace monitoring..."
kubectl create namespace monitoring --dry-run=client -o yaml | kubectl apply -f -

# Instalar kube-prometheus-stack (incluye Prometheus Operator, Prometheus, Grafana, AlertManager)
echo "🎛️  Instalando kube-prometheus-stack..."
helm upgrade --install prometheus-stack prometheus-community/kube-prometheus-stack \
  --namespace monitoring \
  --set prometheus.prometheusSpec.serviceMonitorSelectorNilUsesHelmValues=false \
  --set prometheus.prometheusSpec.podMonitorSelectorNilUsesHelmValues=false \
  --set prometheus.prometheusSpec.ruleSelectorNilUsesHelmValues=false \
  --set prometheus.prometheusSpec.retention=30d \
  --set prometheus.prometheusSpec.storageSpec.volumeClaimTemplate.spec.resources.requests.storage=50Gi \
  --set grafana.adminPassword=admin123 \
  --set grafana.persistence.enabled=true \
  --set grafana.persistence.size=10Gi \
  --set alertmanager.alertmanagerSpec.storage.volumeClaimTemplate.spec.resources.requests.storage=10Gi

# Esperar a que los pods estén listos
echo "⏳ Esperando a que Prometheus Operator esté listo..."
kubectl wait --for=condition=available --timeout=300s deployment/prometheus-stack-kube-prom-operator -n monitoring

echo "⏳ Esperando a que Prometheus esté listo..."
kubectl wait --for=condition=ready --timeout=300s pod -l app.kubernetes.io/name=prometheus -n monitoring

# Verificar instalación
echo "🔍 Verificando instalación..."
kubectl get pods -n monitoring
kubectl get crd | grep monitoring.coreos.com

# Instalar ServiceMonitor para Argo Rollouts
echo "📊 Instalando ServiceMonitor para Argo Rollouts..."
kubectl apply -f ../controller/servicemonitor.yaml

echo ""
echo "🎉 Prometheus Operator instalado exitosamente!"
echo ""
echo "Acceso a servicios:"
echo "📊 Prometheus: kubectl port-forward -n monitoring svc/prometheus-stack-kube-prom-prometheus 9090:9090"
echo "📈 Grafana: kubectl port-forward -n monitoring svc/prometheus-stack-grafana 3000:80"
echo "   Usuario: admin"
echo "   Contraseña: admin123"
echo "🚨 AlertManager: kubectl port-forward -n monitoring svc/prometheus-stack-kube-prom-alertmanager 9093:9093"
echo ""
echo "Próximos pasos:"
echo "1. Acceder a Grafana y configurar dashboards para Argo Rollouts"
echo "2. Crear Analysis Templates que usen métricas de Prometheus"
echo "3. Configurar alertas para eventos de rollout"
echo ""
echo "Documentación:"
echo "- Prometheus: http://localhost:9090"
echo "- Grafana: http://localhost:3000"
echo "- Métricas Argo Rollouts: http://localhost:9090/targets (buscar argo-rollouts)"