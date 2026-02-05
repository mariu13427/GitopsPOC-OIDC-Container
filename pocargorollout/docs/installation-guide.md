# Guía de Instalación - Argo Rollouts POC

Esta guía proporciona instrucciones paso a paso para instalar y configurar el controlador Argo Rollouts en un cluster EKS.

## Prerrequisitos

### Cluster EKS
- Cluster EKS funcionando con acceso kubectl
- Versión de Kubernetes 1.19 o superior
- Permisos de administrador del cluster

### Herramientas Requeridas
- `kubectl` configurado para acceder al cluster
- `helm` (opcional, para instalación alternativa)
- Acceso a internet para descargar imágenes

### Componentes Existentes
- **ArgoCD**: Debe estar instalado y funcionando
- **Istio**: Requerido para gestión de tráfico
- **Prometheus**: Recomendado para métricas y análisis
- **Grafana**: Recomendado para visualización

## Instalación del Controlador

### Opción 1: Instalación Automática (Recomendada)

```bash
# Navegar al directorio del controlador
cd pocargorollout/controller

# Ejecutar script de instalación
./install.sh
```

### Opción 2: Instalación Manual

```bash
# 1. Instalar CRDs
kubectl apply -f pocargorollout/controller/crds.yaml

# 2. Crear namespace
kubectl apply -f pocargorollout/controller/namespace.yaml

# 3. Configurar RBAC
kubectl apply -f pocargorollout/controller/rbac.yaml

# 4. Instalar controlador
kubectl apply -f pocargorollout/controller/controller.yaml

# 5. Configurar servicios y monitoreo
kubectl apply -f pocargorollout/controller/service.yaml
```

### Opción 3: Instalación con Helm (Alternativa)

```bash
# Agregar repositorio Helm de Argo
helm repo add argo https://argoproj.github.io/argo-helm
helm repo update

# Instalar Argo Rollouts
helm install argo-rollouts argo/argo-rollouts \
  --namespace argo-rollouts \
  --create-namespace \
  --set controller.replicas=1 \
  --set controller.metrics.enabled=true \
  --set controller.metrics.serviceMonitor.enabled=true
```

## Verificación de la Instalación

### 1. Verificar Pods del Controlador

```bash
kubectl get pods -n argo-rollouts
```

Salida esperada:
```
NAME                            READY   STATUS    RESTARTS   AGE
argo-rollouts-xxxxxxxxx-xxxxx   1/1     Running   0          2m
```

### 2. Verificar CRDs

```bash
kubectl get crd | grep argoproj.io
```

Salida esperada:
```
analysisruns.argoproj.io        2024-02-05T10:00:00Z
analysistemplates.argoproj.io   2024-02-05T10:00:00Z
experiments.argoproj.io         2024-02-05T10:00:00Z
rollouts.argoproj.io           2024-02-05T10:00:00Z
```

### 3. Verificar Servicios

```bash
kubectl get services -n argo-rollouts
```

### 4. Verificar Logs del Controlador

```bash
kubectl logs -n argo-rollouts deployment/argo-rollouts
```

## Instalación del CLI (Opcional)

El plugin kubectl para Argo Rollouts proporciona comandos adicionales para gestión:

```bash
# Descargar plugin
curl -LO https://github.com/argoproj/argo-rollouts/releases/latest/download/kubectl-argo-rollouts-linux-amd64

# Hacer ejecutable
chmod +x ./kubectl-argo-rollouts-linux-amd64

# Mover a PATH
sudo mv ./kubectl-argo-rollouts-linux-amd64 /usr/local/bin/kubectl-argo-rollouts

# Verificar instalación
kubectl argo rollouts version
```

## Configuración de Integración

# Integración con Stack de Observabilidad Existente

## Tu Stack Actual

Tu entorno ya tiene un stack completo de observabilidad:

- **Thanos Querier** (`/thanos/`) - Compatible 100% con Argo Rollouts
- **Alertmanager** (`/alertmanager/`) - Para notificaciones de rollout
- **Thanos Ruler** (`/rules/`) - Para alertas basadas en métricas
- **Jaeger** (`/jaeger/`) - Trazas distribuidas
- **Kiali** (`/kiali/`) - Service mesh observability
- **Grafana** (`/grafana/`) - Dashboards y visualización

## Configuración Automática

```bash
# Configurar Argo Rollouts para usar Thanos
cd pocargorollout/monitoring
./configure-thanos-integration.sh
```

## Analysis Templates Disponibles

### 1. Tasa de Éxito HTTP
```yaml
templates:
- templateName: thanos-success-rate
  args:
  - name: service-name
    value: mi-app
  - name: namespace
    value: default
```

### 2. Análisis de Latencia
```yaml
templates:
- templateName: thanos-latency
  args:
  - name: service-name
    value: mi-app
  - name: latency-threshold
    value: "500"  # ms
```

### 3. Métricas de Istio
```yaml
templates:
- templateName: istio-metrics
  args:
  - name: service-name
    value: mi-app
  - name: destination-version
    value: canary
```

## Ventajas de tu Stack

✅ **Thanos** es superior a Prometheus standalone:
- Alta disponibilidad y almacenamiento a largo plazo
- Consultas federadas entre clusters
- Mejor rendimiento para consultas históricas

✅ **Integración completa**:
- Métricas (Thanos) ✅
- Alertas (Alertmanager) ✅  
- Trazas (Jaeger) ✅
- Service Mesh (Kiali) ✅
- Dashboards (Grafana) ✅

### Integración con Istio

Verificar que Istio esté instalado y funcionando:

```bash
kubectl get pods -n istio-system
```

### Integración con ArgoCD

El controlador Argo Rollouts trabajará automáticamente con ArgoCD. No se requiere configuración adicional.

## Configuración Avanzada

### Personalizar Configuración del Controlador

Editar el ConfigMap para personalizar el comportamiento:

```bash
kubectl edit configmap argo-rollouts-config -n argo-rollouts
```

### Configurar Múltiples Controladores

Para entornos grandes, puedes ejecutar múltiples instancias:

```yaml
spec:
  replicas: 2  # En controller.yaml
```

### Configurar Recursos

Ajustar límites de recursos según el tamaño del cluster:

```yaml
resources:
  limits:
    cpu: 1000m
    memory: 1Gi
  requests:
    cpu: 500m
    memory: 512Mi
```

## Solución de Problemas

### Problema: Pod del Controlador no Inicia

```bash
# Verificar eventos
kubectl describe pod -n argo-rollouts -l app.kubernetes.io/name=argo-rollouts

# Verificar permisos RBAC
kubectl auth can-i create rollouts --as=system:serviceaccount:argo-rollouts:argo-rollouts
```

### Problema: CRDs no se Instalan

```bash
# Verificar permisos de administrador
kubectl auth can-i create customresourcedefinitions

# Reinstalar CRDs manualmente
kubectl apply -f https://github.com/argoproj/argo-rollouts/releases/latest/download/install.yaml
```

### Problema: Métricas no Disponibles

```bash
# Verificar ServiceMonitor
kubectl get servicemonitor -n argo-rollouts

# Verificar endpoint de métricas
kubectl port-forward -n argo-rollouts svc/argo-rollouts-metrics 8090:8090
curl http://localhost:8090/metrics
```

## Próximos Pasos

1. **Crear Aplicaciones Demo**: Implementar aplicaciones de ejemplo para canary y blue-green
2. **Configurar Plantillas de Análisis**: Definir métricas de éxito automatizadas
3. **Integrar con Istio**: Configurar gestión de tráfico
4. **Configurar Monitoreo**: Crear dashboards y alertas
5. **Documentar Flujos de Trabajo**: Crear guías para desarrolladores

## Referencias

- [Documentación Oficial de Argo Rollouts](https://argo-rollouts.readthedocs.io/)
- [Ejemplos de Configuración](https://github.com/argoproj/argo-rollouts/tree/master/examples)
- [Integración con Istio](https://argo-rollouts.readthedocs.io/en/stable/features/traffic-management/istio/)
- [Métricas y Monitoreo](https://argo-rollouts.readthedocs.io/en/stable/features/analysis/)