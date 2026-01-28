# Estrategia Híbrida GitOps: Lo Mejor de los 3 Mundos

## 🎯 Visión General

La estrategia híbrida combina las fortalezas de ApplicationSet, Azure DevOps y Argo Workflows para crear un pipeline GitOps completo, flexible y robusto.

![Hybrid Architecture](../../generated-diagrams/hybrid-gitops-architecture.png)

---

## 🏗️ Arquitectura de la Estrategia Híbrida

### Componentes y Responsabilidades

```
┌─────────────────────────────────────────────────────────────────┐
│                    CAPA 1: CI (Azure DevOps)                    │
│  Responsabilidad: Build, Test, Security Scan, Push Image       │
│  ✅ Familiar para equipos                                       │
│  ✅ Integración con Azure services                              │
│  ✅ UI completa para debugging                                  │
└─────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────┐
│              CAPA 2: App Management (ApplicationSet)            │
│  Responsabilidad: Gestión declarativa de Applications          │
│  ✅ Auto-genera apps para todos los ambientes                   │
│  ✅ Reduce duplicación de YAML                                  │
│  ✅ Multi-cluster nativo                                        │
└─────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────┐
│            CAPA 3: CD Orchestration (Argo Workflows)            │
│  Responsabilidad: Promoción inteligente entre ambientes        │
│  ✅ Testing gates automatizados                                 │
│  ✅ Rollback automático                                         │
│  ✅ Lógica compleja de promoción                                │
└─────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────┐
│                 CAPA 4: Deployment (ArgoCD)                     │
│  Responsabilidad: Sincronización continua con K8s              │
│  ✅ GitOps nativo                                               │
│  ✅ Drift detection                                             │
│  ✅ Health monitoring                                           │
└─────────────────────────────────────────────────────────────────┘
```

---

## 💡 ¿Por Qué Híbrida?

### Ventajas de Cada Componente

| Componente | Aporta | Alternativa | Por Qué Híbrida es Mejor |
|------------|--------|-------------|--------------------------|
| **Azure DevOps** | CI familiar | GitHub Actions | Equipos ya lo conocen, integración Azure |
| **ApplicationSet** | Gestión apps | App of Apps | Menos YAML, auto-discovery |
| **Argo Workflows** | CD flexible | Azure Pipelines | Nativo K8s, sin costo runners |
| **ArgoCD** | GitOps | Flux | Madurez, UI, comunidad |

### Comparación con Estrategias Puras

| Característica | Híbrida | Solo ApplicationSet | Solo Azure DevOps | Solo Argo Workflows |
|----------------|---------|---------------------|-------------------|---------------------|
| **CI Familiar** | ✅ | ❌ | ✅ | ❌ |
| **Gestión Apps Simple** | ✅ | ✅ | ❌ | ❌ |
| **Testing Gates** | ✅ | ❌ | ✅ | ✅ |
| **Rollback Auto** | ✅ | ❌ | ✅ | ✅ |
| **Costo** | 💰 Medio | 💰 Bajo | 💰 Alto | 💰 Bajo |
| **Complejidad** | 🟡 Media | 🟢 Baja | 🟡 Media | 🔴 Alta |
| **Flexibilidad** | ✅✅✅ | ✅ | ✅✅ | ✅✅✅ |

---

## 🔄 Flujo Completo End-to-End

### Flujo Detallado con Tiempos

```
┌─────────────────────────────────────────────────────────────────┐
│ 1. DEVELOPER PUSH (t=0)                                         │
│    Developer → Git push → Azure Repos                           │
└─────────────────────────────────────────────────────────────────┘
                              ↓ (webhook trigger)
┌─────────────────────────────────────────────────────────────────┐
│ 2. CI PIPELINE - Azure DevOps (t=0 → t=5min)                   │
│    ├─ Checkout code                                             │
│    ├─ Run unit tests                                            │
│    ├─ Build Docker image                                        │
│    ├─ Security scan (Trivy)                                     │
│    ├─ Push to ACR                                               │
│    └─ Update gitops-apps/values/dev/app/version.yaml           │
└─────────────────────────────────────────────────────────────────┘
                              ↓ (git commit)
┌─────────────────────────────────────────────────────────────────┐
│ 3. APPLICATIONSET SYNC (t=5min → t=6min)                       │
│    ├─ ApplicationSet detecta cambio en values/dev/             │
│    ├─ Actualiza Application "app-dev"                           │
│    └─ ArgoCD auto-sync → Deploy to Dev                          │
└─────────────────────────────────────────────────────────────────┘
                              ↓ (Argo Events webhook)
┌─────────────────────────────────────────────────────────────────┐
│ 4. ARGO WORKFLOW - Promotion to Staging (t=6min → t=20min)     │
│    ├─ Step 1: Wait for dev deployment (2min)                   │
│    ├─ Step 2: Run smoke tests (3min)                            │
│    │   ├─ Health check                                          │
│    │   ├─ Basic API tests                                       │
│    │   └─ ✅ Pass → Continue | ❌ Fail → Stop                   │
│    ├─ Step 3: Copy files dev → staging (1min)                  │
│    │   ├─ cp version.yaml                                       │
│    │   ├─ cp settings.yaml                                      │
│    │   └─ git commit + push                                     │
│    ├─ Step 4: Wait for staging deployment (2min)                │
│    ├─ Step 5: Run E2E tests (10min)                             │
│    │   ├─ Playwright tests                                      │
│    │   ├─ Integration tests                                     │
│    │   └─ ✅ Pass → Continue | ❌ Fail → Rollback               │
│    └─ Step 6: Notify Slack (1min)                               │
└─────────────────────────────────────────────────────────────────┘
                              ↓ (manual trigger or schedule)
┌─────────────────────────────────────────────────────────────────┐
│ 5. ARGO WORKFLOW - Promotion to Prod (t=20min → t=40min)       │
│    ├─ Step 1: Pre-flight checks (2min)                          │
│    │   ├─ Verify staging health                                 │
│    │   ├─ Check change window                                   │
│    │   └─ Verify no active incidents                            │
│    ├─ Step 2: [MANUAL APPROVAL] (variable)                      │
│    │   └─ Senior team approval required                         │
│    ├─ Step 3: Run performance tests (10min)                     │
│    │   ├─ Load tests (k6)                                       │
│    │   ├─ Stress tests                                          │
│    │   └─ ✅ Pass → Continue | ❌ Fail → Stop                   │
│    ├─ Step 4: Copy files staging → prod (1min)                 │
│    ├─ Step 5: Progressive rollout (15min)                       │
│    │   ├─ Deploy to 20% pods                                    │
│    │   ├─ Monitor metrics (5min)                                │
│    │   ├─ Deploy to 50% pods                                    │
│    │   ├─ Monitor metrics (5min)                                │
│    │   └─ Deploy to 100% pods                                   │
│    ├─ Step 6: Post-deployment verification (5min)               │
│    │   ├─ Health checks                                         │
│    │   ├─ Smoke tests                                           │
│    │   └─ ✅ Pass → Success | ❌ Fail → Auto Rollback           │
│    └─ Step 7: Notify stakeholders (1min)                        │
└─────────────────────────────────────────────────────────────────┘

Total time: ~40 minutes (dev → staging → prod)
```

---

## 📁 Estructura de Repositorios

### Repositorio 1: Source Code (Azure Repos)

```
my-app/
├── src/
├── tests/
├── Dockerfile
├── azure-pipelines.yml          # CI pipeline
└── package.json
```

### Repositorio 2: GitOps (GitHub/Azure Repos)

```
gitops-apps/
├── argocd/
│   ├── applicationsets/
│   │   └── all-apps.yaml        # ⭐ Gestiona todas las apps
│   ├── bootstrap/
│   │   └── root.yaml
│   └── projects/
│       ├── dev-project.yaml
│       ├── staging-project.yaml
│       └── prod-project.yaml
├── values/
│   ├── dev/
│   │   └── my-app/
│   │       ├── version.yaml     # Actualizado por CI
│   │       ├── replicas.yaml
│   │       └── settings.yaml
│   ├── staging/
│   │   └── my-app/              # Actualizado por Workflow
│   └── prod/
│       └── my-app/              # Actualizado por Workflow
├── workflows/
│   ├── promote-to-staging.yaml  # ⭐ Argo Workflow
│   ├── promote-to-prod.yaml     # ⭐ Argo Workflow
│   └── rollback.yaml            # ⭐ Argo Workflow
└── base/
    └── common-values.yaml
```

---

## 🚀 Implementación Paso a Paso

### Fase 1: Setup Inicial (30 minutos)

#### Paso 1.1: Instalar Componentes en Kubernetes

```bash
# 1. ArgoCD
kubectl create namespace argocd
kubectl apply -n argocd -f https://raw.githubusercontent.com/argoproj/argo-cd/stable/manifests/install.yaml

# 2. Argo Workflows
kubectl create namespace argo
kubectl apply -n argo -f https://github.com/argoproj/argo-workflows/releases/latest/download/install.yaml

# 3. Argo Events
kubectl create namespace argo-events
kubectl apply -f https://raw.githubusercontent.com/argoproj/argo-events/stable/manifests/install.yaml
kubectl apply -n argo-events -f https://raw.githubusercontent.com/argoproj/argo-events/stable/examples/eventbus/native.yaml

# 4. Verificar instalación
kubectl get pods -n argocd
kubectl get pods -n argo
kubectl get pods -n argo-events
```

#### Paso 1.2: Configurar RBAC

