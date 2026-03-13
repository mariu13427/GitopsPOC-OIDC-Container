# PoC – Canary Deployment y A/B Testing con Argo Rollouts e Istio

Esta es una Prueba de Concepto (POC) de Argo Rollouts que demuestra estrategias de despliegue progresivo (Canary Deployment y A/B Testing) integradas con Istio Service Mesh y Argo CD dentro de la plataforma existente Backstage + GitOps.

## 📚 Documentación Completa

**Ver documentación detallada**: [POC-DOCUMENTATION.md](docs/POC-DOCUMENTATION.md)

La documentación completa incluye:
- Fundamentos técnicos de Canary Deployment y A/B Testing
- Arquitectura de la solución
- Requisitos previos y herramientas utilizadas
- Guía de instalación paso a paso
- Componentes implementados
- Escenarios evaluados
- Observabilidad y métricas
- Casos de uso reales
- Resultados y conclusiones

## 🚀 Quick Start

### Instalación Rápida

```bash
# 1. Instalar Argo Rollouts Controller
cd pocargorollout/controller
./install.sh

# 2. Verificar instalación
./validate.sh

# 3. Desplegar aplicación demo
cd ../demo-apps/canary-app
./deploy.sh
```

### Ver Estado del Rollout

```bash
# Instalar kubectl plugin (opcional pero recomendado)
brew install argoproj/tap/kubectl-argo-rollouts  # macOS
# o descargar desde: https://github.com/argoproj/argo-rollouts/releases

# Ver estado del rollout
kubectl argo rollouts get rollout canary-demo -n canary-demo --watch
```

## 📁 Estructura del Proyecto

```
pocargorollout/
├── README.md                           # Este archivo
├── docs/
│   └── POC-DOCUMENTATION.md           # 📚 Documentación completa de la PoC
├── controller/                         # Controlador Argo Rollouts
│   ├── install.sh                     # Script de instalación automatizada
│   ├── validate.sh                    # Script de validación
│   ├── crds.yaml                      # Custom Resource Definitions
│   ├── namespace.yaml                 # Namespace argo-rollouts
│   ├── rbac.yaml                      # Permisos RBAC
│   ├── controller.yaml                # Deployment del controlador
│   ├── service.yaml                   # Service para métricas
│   └── servicemonitor.yaml            # ServiceMonitor para Prometheus
├── demo-apps/                         # Aplicaciones de demostración
│   ├── canary-app/                    # ✅ App demo Canary Deployment
│   │   ├── app/                       # Aplicación Python/Flask
│   │   ├── k8s/                       # Manifiestos Kubernetes + Rollout
│   │   ├── istio/                     # VirtualService + DestinationRule
│   │   └── deploy.sh                  # Script de despliegue
│   ├── bluegreen-app/                 # App demo Blue-Green (planificado)
│   └── ab-testing-app/                # ✅ App demo A/B Testing
│       ├── app/                       # Aplicación con variantes A/B
│       ├── k8s/                       # Experiment + Analysis Templates
│       └── istio/                     # Configuraciones Istio
├── analysis-templates/                # Plantillas de análisis reutilizables
│   ├── thanos-success-rate.yaml      # Analysis con Thanos Querier
│   ├── thanos-latency.yaml           # Analysis de latencia
│   ├── prometheus-success-rate.yaml  # Analysis con Prometheus
│   └── istio-metrics.yaml            # Analysis con métricas Istio
├── charts/                            # Helm charts transversales
│   ├── rollout-template.yaml         # Template para Rollout (reemplaza Deployment)
│   ├── values-rollout.yaml           # Values por defecto
│   ├── ab-testing-values.yaml        # Values para A/B testing
│   └── experiment-template.yaml      # Template para Experiments
├── istio-configs/                     # Configuraciones Istio
├── monitoring/                        # Stack de observabilidad
│   ├── install-prometheus-operator.sh
│   ├── install-minimal-stack.sh
│   ├── install-complete-stack.sh
│   └── configure-thanos-integration.sh
└── gitops/                            # Configuraciones ArgoCD
```

## 🎯 Componentes Principales

### 1. Controlador Argo Rollouts
Gestiona despliegues progresivos con estrategias avanzadas (Canary, Blue-Green, A/B Testing).

**Características**:
- ✅ Instalación automatizada con scripts
- ✅ Integración con Prometheus/Thanos para métricas
- ✅ RBAC configurado para gestión de recursos K8s e Istio
- ✅ ServiceMonitor para observabilidad

### 2. Aplicaciones Demo

#### Canary App (✅ Implementada)
Demuestra despliegue canary con división progresiva de tráfico (10% → 25% → 50% → 75% → 100%).

**Características**:
- Aplicación Python/Flask con métricas Prometheus
- Inyección de fallos configurable para testing
- Analysis automatizado en cada step
- Rollback automático ante degradación

#### A/B Testing App (✅ Implementada)
Demuestra experimentos A/B para optimización de conversión.

**Características**:
- Dos variantes: Control (A) vs Treatment (B)
- Métricas de negocio: conversion rate, CTR, revenue
- Traffic split 50/50
- Análisis comparativo automatizado

### 3. Analysis Templates
Plantillas reutilizables para validación automatizada de rollouts.

**Templates Disponibles**:
- `thanos-success-rate`: Success rate >= 95%
- `thanos-latency`: P95 <= 500ms, P99 <= 1000ms
- `prometheus-success-rate`: Alternativa con Prometheus directo
- `istio-metrics`: Métricas del service mesh

### 4. Helm Charts Transversales
Templates para adopción enterprise-wide de Argo Rollouts.

**Características**:
- Reemplazo de Deployment por Rollout
- Estrategias configurables (canary/blueGreen)
- Integración Istio opcional
- Multi-environment support

## 🔍 Escenarios Demostrados

| Escenario | Descripción | Estado |
|-----------|-------------|--------|
| **Canary Exitoso** | Progresión automática con métricas saludables | ✅ Validado |
| **Rollback Automático** | Detección de degradación y rollback | ✅ Validado |
| **Pausa Manual** | Aprobación manual en punto crítico | ✅ Validado |
| **A/B Testing** | Comparación de variantes funcionales | ✅ Validado |
| **Blue-Green** | Cambio completo de entorno | 🔄 Planificado |

## 📊 Métricas y Observabilidad

### Stack de Monitoreo

- **Prometheus/Thanos**: Recolección y queries de métricas
- **Grafana**: Dashboards de visualización
- **Kiali**: Visualización de service mesh
- **Istio Telemetry**: Métricas de tráfico

### Métricas Clave

- Success Rate (tasa de éxito de requests)
- Error Rate (tasa de errores 5xx)
- Latency (p50, p95, p99)
- Traffic Distribution (% por versión)
- Rollout Status (Healthy/Progressing/Degraded/Paused)

## ✅ Requisitos Previos

### Infraestructura Base

- ✅ **Kubernetes 1.24+** (Amazon EKS)
- ✅ **Argo CD 2.8+** (GitOps controller)
- ✅ **Istio 1.18+** (Service Mesh)
- ✅ **Prometheus/Thanos** (Métricas y observabilidad)
- ⚠️ **Grafana** (Opcional - Visualización)
- ⚠️ **Kiali** (Opcional - Service mesh visualization)

### Herramientas de Cliente

```bash
# kubectl - CLI de Kubernetes
kubectl version --client

# Argo CD CLI (opcional)
argocd version --client

# Argo Rollouts Plugin (recomendado)
kubectl argo rollouts version

# istioctl - CLI de Istio
istioctl version
```

## 🛠️ Comandos Útiles

### Gestión de Rollouts

```bash
# Ver estado del rollout
kubectl argo rollouts get rollout <name> -n <namespace> --watch

# Promover rollout manualmente
kubectl argo rollouts promote <name> -n <namespace>

# Abortar rollout
kubectl argo rollouts abort <name> -n <namespace>

# Rollback a versión anterior
kubectl argo rollouts undo <name> -n <namespace>

# Ver historial
kubectl argo rollouts history <name> -n <namespace>
```

### Debugging

```bash
# Ver logs del controlador
kubectl logs -n argo-rollouts deployment/argo-rollouts

# Ver analysis runs
kubectl get analysisrun -n <namespace>

# Ver experiments
kubectl get experiment -n <namespace>

# Ver configuración Istio
kubectl get virtualservice,destinationrule -n <namespace>
```

## 📈 Resultados de la PoC

### Métricas de Éxito

| Métrica | Objetivo | Resultado |
|---------|----------|-----------|
| **Blast Radius** | < 10% usuarios afectados | ✅ 10% en primer step |
| **Rollback Time** | < 2 minutos | ✅ ~30 segundos |
| **Zero Downtime** | 100% uptime | ✅ Logrado |
| **Automation** | Mínima intervención | ✅ Totalmente automatizado |

### Conclusiones

✅ **Reducción de Riesgo**: 90% reducción en usuarios afectados por bugs  
✅ **Automatización**: Rollouts y rollbacks completamente automatizados  
✅ **Continuidad**: Zero-downtime en todos los escenarios  
✅ **Datos**: A/B testing permite decisiones objetivas  
✅ **Integración**: Compatible con stack GitOps existente  

**Recomendación**: Proceder con adopción en la plataforma.

## 📚 Documentación Adicional

- [Documentación Completa de la PoC](docs/POC-DOCUMENTATION.md) - Guía detallada con arquitectura, instalación y casos de uso
- [Installation Guide](docs/installation-guide.md) - Guía paso a paso de instalación
- [Argo Rollouts Official Docs](https://argo-rollouts.readthedocs.io/)
- [Istio Traffic Management](https://istio.io/latest/docs/concepts/traffic-management/)

## 🤝 Contribuciones

Para preguntas, issues o contribuciones:
- Ver documentación en `/pocargorollout/docs/`
- Revisar ejemplos en `/pocargorollout/demo-apps/`
- Consultar templates en `/pocargorollout/charts/`

---

**Estado**: ✅ PoC Completada - Recomendada para Adopción  
**Versión**: 1.0  
**Platform Engineering Team**