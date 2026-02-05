#!/bin/bash

# Script completo para instalar Prometheus + Thanos + Stack de Observabilidad
# Este script instala todo lo necesario para la POC de Argo Rollouts

set -e

echo "🚀 Instalando Stack Completo de Observabilidad para Argo Rollouts POC..."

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

# Agregar repositorios Helm necesarios
echo "📦 Agregando repositorios Helm..."
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm repo add bitnami https://charts.bitnami.com/bitnami
helm repo add jaegertracing https://jaegertracing.github.io/helm-charts
helm repo update

echo "🎛️  Instalando Prometheus Operator + Prometheus + Grafana + AlertManager..."

# Instalar kube-prometheus-stack (base para todo)
helm upgrade --install prometheus-stack prometheus-community/kube-prometheus-stack \
  --namespace monitoring \
  --set prometheus.prometheusSpec.serviceMonitorSelectorNilUsesHelmValues=false \
  --set prometheus.prometheusSpec.podMonitorSelectorNilUsesHelmValues=false \
  --set prometheus.prometheusSpec.ruleSelectorNilUsesHelmValues=false \
  --set prometheus.prometheusSpec.retention=7d \
  --set prometheus.prometheusSpec.storageSpec.volumeClaimTemplate.spec.resources.requests.storage=20Gi \
  --set prometheus.prometheusSpec.storageSpec.volumeClaimTemplate.spec.storageClassName=gp2 \
  --set grafana.adminPassword=admin123 \
  --set grafana.persistence.enabled=true \
  --set grafana.persistence.size=5Gi \
  --set grafana.persistence.storageClassName=gp2 \
  --set alertmanager.alertmanagerSpec.storage.volumeClaimTemplate.spec.resources.requests.storage=5Gi \
  --set alertmanager.alertmanagerSpec.storage.volumeClaimTemplate.spec.storageClassName=gp2 \
  --set grafana.ingress.enabled=false \
  --set prometheus.ingress.enabled=false \
  --set alertmanager.ingress.enabled=false

echo "⏳ Esperando a que Prometheus esté listo..."
kubectl wait --for=condition=available --timeout=300s deployment/prometheus-stack-kube-prom-operator -n monitoring
kubectl wait --for=condition=ready --timeout=300s pod -l app.kubernetes.io/name=prometheus -n monitoring

echo "🗄️  Instalando Thanos para almacenamiento a largo plazo..."

# Crear configuración de Thanos
cat <<EOF | kubectl apply -f -
apiVersion: v1
kind: ConfigMap
metadata:
  name: thanos-storage-config
  namespace: monitoring
data:
  objstore.yml: |
    type: FILESYSTEM
    config:
      directory: "/data"
EOF

# Instalar Thanos
helm upgrade --install thanos bitnami/thanos \
  --namespace monitoring \
  --set query.enabled=true \
  --set queryFrontend.enabled=true \
  --set compactor.enabled=true \
  --set storegateway.enabled=true \
  --set ruler.enabled=true \
  --set receive.enabled=false \
  --set metrics.enabled=true \
  --set metrics.serviceMonitor.enabled=true \
  --set objstoreConfig="$(kubectl get configmap thanos-storage-config -n monitoring -o jsonpath='{.data.objstore\.yml}')" \
  --set query.stores[0]="prometheus-stack-kube-prom-prometheus.monitoring.svc.cluster.local:10901" \
  --set compactor.persistence.enabled=true \
  --set compactor.persistence.size=20Gi \
  --set compactor.persistence.storageClass=gp2 \
  --set storegateway.persistence.enabled=true \
  --set storegateway.persistence.size=20Gi \
  --set storegateway.persistence.storageClass=gp2

echo "🔍 Instalando Jaeger para trazas distribuidas..."

# Instalar Jaeger
helm upgrade --install jaeger jaegertracing/jaeger \
  --namespace monitoring \
  --set provisionDataStore.cassandra=false \
  --set storage.type=memory \
  --set agent.enabled=true \
  --set collector.enabled=true \
  --set query.enabled=true \
  --set spark.enabled=false \
  --set hotrod.enabled=false

echo "🗺️  Instalando Kiali para Service Mesh observability..."

# Crear secret para Kiali
kubectl create secret generic kiali \
  -n istio-system \
  --from-literal=username=admin \
  --from-literal=passphrase=admin123 \
  --dry-run=client -o yaml | kubectl apply -f -

# Instalar Kiali
cat <<EOF | kubectl apply -f -
apiVersion: v1
kind: ConfigMap
metadata:
  name: kiali
  namespace: istio-system
  labels:
    app: kiali
data:
  config.yaml: |
    istio_namespace: istio-system
    auth:
      strategy: login
    deployment:
      accessible_namespaces: ['**']
    external_services:
      prometheus:
        url: "http://thanos-query.monitoring.svc.cluster.local:9090"
      grafana:
        enabled: true
        in_cluster_url: "http://prometheus-stack-grafana.monitoring.svc.cluster.local"
        url: "http://prometheus-stack-grafana.monitoring.svc.cluster.local"
      jaeger:
        enabled: true
        in_cluster_url: "http://jaeger-query.monitoring.svc.cluster.local:16686"
        url: "http://jaeger-query.monitoring.svc.cluster.local:16686"
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: kiali
  namespace: istio-system
  labels:
    app: kiali
spec:
  replicas: 1
  selector:
    matchLabels:
      app: kiali
  template:
    metadata:
      labels:
        app: kiali
    spec:
      serviceAccountName: kiali-service-account
      containers:
      - image: quay.io/kiali/kiali:v1.73
        imagePullPolicy: Always
        name: kiali
        command:
        - "/opt/kiali/kiali"
        - "-config"
        - "/kiali-configuration/config.yaml"
        ports:
        - containerPort: 20001
          protocol: TCP
        readinessProbe:
          httpGet:
            path: /kiali/healthz
            port: 20001
          initialDelaySeconds: 5
          periodSeconds: 30
        livenessProbe:
          httpGet:
            path: /kiali/healthz
            port: 20001
          initialDelaySeconds: 5
          periodSeconds: 30
        env:
        - name: ACTIVE_NAMESPACE
          valueFrom:
            fieldRef:
              fieldPath: metadata.namespace
        volumeMounts:
        - name: kiali-configuration
          mountPath: "/kiali-configuration"
        - name: kiali-cert
          mountPath: "/kiali-cert"
        - name: kiali-secret
          mountPath: "/kiali-secret"
      volumes:
      - name: kiali-configuration
        configMap:
          name: kiali
      - name: kiali-cert
        secret:
          secretName: istio.kiali-service-account
          optional: true
      - name: kiali-secret
        secret:
          secretName: kiali
          optional: true
---
apiVersion: v1
kind: Service
metadata:
  name: kiali
  namespace: istio-system
  labels:
    app: kiali
spec:
  type: ClusterIP
  ports:
  - name: http-kiali
    port: 20001
    protocol: TCP
  selector:
    app: kiali
EOF

# Crear ServiceAccount para Kiali
cat <<EOF | kubectl apply -f -
apiVersion: v1
kind: ServiceAccount
metadata:
  name: kiali-service-account
  namespace: istio-system
  labels:
    app: kiali
---
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: kiali-viewer
  labels:
    app: kiali
rules:
- apiGroups: [""]
  resources:
  - configmaps
  - endpoints
  - pods/log
  verbs:
  - get
  - list
- apiGroups: [""]
  resources:
  - namespaces
  - pods
  - replicationcontrollers
  - services
  verbs:
  - get
  - list
  - watch
- apiGroups: [""]
  resources:
  - pods/portforward
  verbs:
  - create
  - get
  - list
- apiGroups: ["extensions", "apps"]
  resources:
  - daemonsets
  - deployments
  - replicasets
  - statefulsets
  verbs:
  - get
  - list
  - watch
- apiGroups: ["batch"]
  resources:
  - cronjobs
  - jobs
  verbs:
  - get
  - list
  - watch
- apiGroups:
  - networking.istio.io
  - security.istio.io
  - extensions.istio.io
  - telemetry.istio.io
  resources: ["*"]
  verbs:
  - get
  - list
  - watch
- apiGroups: ["apps.openshift.io"]
  resources:
  - deploymentconfigs
  verbs:
  - get
  - list
  - watch
- apiGroups: ["project.openshift.io"]
  resources:
  - projects
  verbs:
  - get
- apiGroups: ["route.openshift.io"]
  resources:
  - routes
  verbs:
  - get
- apiGroups: ["iter8.tools"]
  resources:
  - experiments
  verbs:
  - get
  - list
  - watch
- apiGroups: ["argoproj.io"]
  resources:
  - rollouts
  verbs:
  - get
  - list
  - watch
---
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRoleBinding
metadata:
  name: kiali
  labels:
    app: kiali
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: kiali-viewer
subjects:
- kind: ServiceAccount
  name: kiali-service-account
  namespace: istio-system
EOF

echo "⏳ Esperando a que todos los servicios estén listos..."

# Esperar a que Thanos esté listo
kubectl wait --for=condition=available --timeout=300s deployment/thanos-query -n monitoring || true
kubectl wait --for=condition=available --timeout=300s deployment/thanos-compactor -n monitoring || true

# Esperar a que Jaeger esté listo
kubectl wait --for=condition=available --timeout=300s deployment/jaeger-query -n monitoring || true

# Esperar a que Kiali esté listo
kubectl wait --for=condition=available --timeout=300s deployment/kiali -n istio-system || true

echo "📊 Instalando ServiceMonitor para Argo Rollouts..."
kubectl apply -f ../controller/servicemonitor.yaml || true

echo "🔍 Verificando instalación..."
echo ""
echo "Pods en namespace monitoring:"
kubectl get pods -n monitoring
echo ""
echo "Pods en namespace istio-system:"
kubectl get pods -n istio-system | grep kiali
echo ""
echo "Services disponibles:"
kubectl get svc -n monitoring
kubectl get svc -n istio-system | grep kiali

echo ""
echo "🎉 Stack de Observabilidad instalado exitosamente!"
echo ""
echo "🌐 Para acceder a los servicios, usa port-forward:"
echo ""
echo "📊 Thanos Query (Métricas):"
echo "   kubectl port-forward -n monitoring svc/thanos-query 9090:9090"
echo "   http://localhost:9090"
echo ""
echo "📈 Grafana (Dashboards):"
echo "   kubectl port-forward -n monitoring svc/prometheus-stack-grafana 3000:80"
echo "   http://localhost:3000 (admin/admin123)"
echo ""
echo "🚨 AlertManager (Alertas):"
echo "   kubectl port-forward -n monitoring svc/prometheus-stack-kube-prom-alertmanager 9093:9093"
echo "   http://localhost:9093"
echo ""
echo "🔍 Jaeger (Trazas):"
echo "   kubectl port-forward -n monitoring svc/jaeger-query 16686:16686"
echo "   http://localhost:16686"
echo ""
echo "🗺️  Kiali (Service Mesh):"
echo "   kubectl port-forward -n istio-system svc/kiali 20001:20001"
echo "   http://localhost:20001 (admin/admin123)"
echo ""
echo "📊 Prometheus (Métricas base):"
echo "   kubectl port-forward -n monitoring svc/prometheus-stack-kube-prom-prometheus 9091:9090"
echo "   http://localhost:9091"
echo ""
echo "🔧 Próximos pasos:"
echo "1. Configurar Argo Rollouts para usar Thanos:"
echo "   cd ../monitoring && ./configure-thanos-integration.sh"
echo "2. Crear aplicaciones demo con métricas"
echo "3. Configurar dashboards en Grafana"
echo "4. Probar rollouts con análisis automatizado"