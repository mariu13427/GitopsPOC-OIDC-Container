# Hybrid Enterprise Template - Backstage + ArgoCD + Argo Workflows

## 🎯 Objetivo

Este template evoluciona el POC original de Backstage + GitHub Actions + ArgoCD hacia una **estrategia híbrida enterprise** que soporta:

- ✅ **3000 desarrolladores**
- ✅ **1000 aplicaciones**
- ✅ **ApplicationSet** (en lugar de Applications individuales)
- ✅ **Argo Workflows** para promoción automatizada
- ✅ **Sharding por Business Unit y Tier**
- ✅ **Testing gates** (smoke, E2E, performance)
- ✅ **Multi-región y multi-ambiente**

---

## 📊 Comparación: POC vs Enterprise

| Aspecto | POC Original | Hybrid Enterprise |
|---------|--------------|-------------------|
| **Scaffolding** | Backstage ✅ | Backstage ✅ |
| **CI/CD** | GitHub Actions | GitHub Actions + Argo Workflows |
| **ArgoCD** | Individual Applications | ApplicationSet (sharded) |
| **Promoción** | Manual PR | Automated workflows + gates |
| **Escala** | ~10-50 apps | 1000+ apps |
| **Sharding** | No | Por BU + Tier |
| **Testing** | Básico | Smoke + E2E + Performance |
| **RBAC** | Simple | Enterprise (Azure AD) |

---

## 🏗️ Arquitectura

```
Developer
    ↓
Backstage (Scaffold App)
    ↓
GitHub Repo Created
    ↓
GitHub Actions (CI)
    ├─ Build & Test
    ├─ Push to ECR
    └─ Update GitOps Repo (metadata.yaml)
    ↓
ApplicationSet (ArgoCD)
    ├─ Detects new app via Git generator
    ├─ Creates Application automatically
    └─ Syncs to dev environment
    ↓
Argo Workflow (Triggered)
    ├─ Wait for dev deployment
    ├─ Run smoke tests
    ├─ Promote to staging (if passed)
    ├─ Run E2E tests
    └─ Notify team
    ↓
Manual Approval (for prod)
    ↓
Production Deployment
```

---

## 📁 Estructura del Template

```
examples/hybrid-enterprise-template/
├── README.md                           # Este archivo
├── template.yaml                       # Template de Backstage (mejorado)
│
├── content/                            # Archivos para el repo de la app
│   ├── .github/
│   │   └── workflows/
│   │       └── ci-hybrid.yaml         # CI mejorado con Argo Workflows
│   ├── Dockerfile
│   ├── catalog-info.yaml
│   └── README.md
│
├── gitops-structure/                   # Estructura para gitops-apps
│   ├── values/
│   │   └── {env}/
│   │       └── {app-name}/
│   │           ├── metadata.yaml      # ⭐ NUEVO: metadata para ApplicationSet
│   │           ├── version.yaml
│   │           └── settings.yaml
│   │
│   └── argocd/
│       └── applicationsets/
│           ├── bu1-tier1.yaml         # ApplicationSet por BU y tier
│           ├── bu1-tier2.yaml
│           └── bu1-tier3.yaml
│
├── workflows/                          # Argo Workflows templates
│   ├── promote-staging.yaml
│   ├── promote-prod.yaml
│   └── rollback.yaml
│
└── docs/
    ├── MIGRATION-GUIDE.md             # Cómo migrar desde POC
    ├── DEVELOPER-GUIDE.md             # Guía para desarrolladores
    └── OPERATOR-GUIDE.md              # Guía para operadores
```

---

## 🚀 Quick Start

### 1. Prerequisitos

```bash
# ArgoCD con ApplicationSet controller
kubectl get deployment argocd-applicationset-controller -n argocd

# Argo Workflows instalado
kubectl get deployment workflow-controller -n argo

# Backstage con este template configurado
# GitHub Actions con secrets configurados
```

### 2. Usar el Template en Backstage

1. Ir a **Create Component** en Backstage
2. Seleccionar **Hybrid Enterprise Template**
3. Llenar parámetros:
   - **App Name**: `my-app`
   - **Business Unit**: `bu1`
   - **Tier**: `tier1` (critical), `tier2` (normal), `tier3` (low)
   - **Environment**: `dev` (inicial)
4. Click **Create**

### 3. Qué Sucede Automáticamente

```
✅ Repo de app creado en GitHub
✅ CI/CD pipeline configurado
✅ metadata.yaml creado en gitops-apps
✅ ApplicationSet detecta la app
✅ Application creada automáticamente
✅ App desplegada en dev
✅ Argo Workflow triggered para testing
```

---

## 🔑 Diferencias Clave vs POC

### 1. metadata.yaml (NUEVO)

**POC Original**: Creaba `Application` individual en `argocd/applications/{env}/{app}.yaml`

**Hybrid Enterprise**: Crea solo `metadata.yaml` que el ApplicationSet lee:

```yaml
# values/dev/my-app/metadata.yaml
app:
  name: my-app
  bu: bu1
  tier: tier1
  owner: team-platform
  team: platform-engineering

deployment:
  replicas:
    dev: 1
    staging: 2
    prod: 5
  
  resources:
    dev:
      requests: { cpu: 200m, memory: 512Mi }
      limits: { cpu: 500m, memory: 1Gi }
    prod:
      requests: { cpu: 1000m, memory: 2Gi }
      limits: { cpu: 2000m, memory: 4Gi }
```

### 2. ApplicationSet en lugar de Applications

**POC Original**:
```yaml
# argocd/applications/dev/my-app.yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: my-app-dev
# ... resto de config
```

**Hybrid Enterprise**:
```yaml
# argocd/applicationsets/bu1-tier1.yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: bu1-tier1-apps
spec:
  generators:
    - git:
        files:
          - path: "values/*/*/metadata.yaml"
  template:
    # Genera Applications automáticamente
```

### 3. CI/CD con Argo Workflows

**POC Original**: GitHub Actions solo hace PR al gitops repo

**Hybrid Enterprise**: GitHub Actions + trigger Argo Workflow

```yaml
# .github/workflows/ci-hybrid.yaml
- name: Trigger Argo Workflow
  run: |
    argo submit workflows/promote-staging.yaml \
      --parameter app-name=${{ env.APP_NAME }} \
      --parameter image-tag=${{ steps.image-tag.outputs.tag }}
```

---

## 📈 Escalabilidad

### Sharding por BU y Tier

```
gitops-apps/
├── argocd/
│   └── applicationsets/
│       ├── bu1-tier1.yaml    # 50 apps críticas BU1
│       ├── bu1-tier2.yaml    # 100 apps normales BU1
│       ├── bu1-tier3.yaml    # 50 apps low priority BU1
│       ├── bu2-tier1.yaml    # 100 apps críticas BU2
│       └── ...               # Total: 1000 apps
│
└── values/
    ├── dev/
    │   ├── bu1-app-001/
    │   ├── bu1-app-002/
    │   └── ...
    └── prod/
```

**Ventajas**:
- ✅ Cada ApplicationSet maneja ~50-200 apps
- ✅ Políticas diferentes por tier
- ✅ Sync policies diferentes (tier1=manual, tier2/3=auto)
- ✅ Blast radius limitado

---

## 🧪 Testing Gates

### Smoke Tests (Dev → Staging)

```yaml
# workflows/promote-staging.yaml
- name: smoke-tests
  container:
    image: curlimages/curl
    command: [sh, -c]
    args:
      - |
        curl -f $APP_URL/health || exit 1
        curl -f $APP_URL/api/status || exit 1
```

### E2E Tests (Staging → Prod)

```yaml
- name: e2e-tests
  container:
    image: mcr.microsoft.com/playwright
    command: [sh, -c]
    args:
      - |
        npx playwright test --config=e2e.config.js
```

### Performance Tests (Pre-Prod)

```yaml
- name: performance-tests
  container:
    image: grafana/k6
    command: [sh, -c]
    args:
      - |
        k6 run --vus 100 --duration 5m load-test.js
```

---

## 🔐 RBAC Enterprise

### Roles por Tier

```yaml
# Developers: Solo pueden ver dev
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: bu1-developer
  namespace: bu1-dev
rules:
  - apiGroups: ["argoproj.io"]
    resources: ["applications"]
    verbs: ["get", "list", "watch"]

---
# Operators: Pueden sincronizar staging
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: bu1-operator
  namespace: bu1-staging
rules:
  - apiGroups: ["argoproj.io"]
    resources: ["applications"]
    verbs: ["get", "list", "watch", "patch"]

---
# Admins: Control total sobre BU
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: bu1-admin
rules:
  - apiGroups: ["*"]
    resources: ["*"]
    verbs: ["*"]
    resourceNames: ["bu1-*"]
```

---

## 📊 Métricas y Monitoring

### Dashboards Clave

1. **Deployment Frequency**: Cuántos deploys por día
2. **Lead Time**: Tiempo desde commit hasta producción
3. **Change Failure Rate**: % de deploys que fallan
4. **MTTR**: Tiempo promedio de recuperación

### Alertas

```yaml
# Prometheus alerts
- alert: HighDeploymentFailureRate
  expr: rate(argocd_app_sync_total{phase="Failed"}[5m]) > 0.1
  for: 10m
  annotations:
    summary: "High deployment failure rate in {{ $labels.bu }}"
```

---

## 🔄 Migración desde POC

Ver [MIGRATION-GUIDE.md](./docs/MIGRATION-GUIDE.md) para pasos detallados.

**Resumen**:
1. ✅ Instalar ApplicationSet controller
2. ✅ Instalar Argo Workflows
3. ✅ Crear ApplicationSets por BU/tier
4. ✅ Migrar Applications existentes a metadata.yaml
5. ✅ Actualizar CI pipelines
6. ✅ Probar con 1-2 apps pilot
7. ✅ Migrar resto gradualmente

---

## 📚 Documentación Adicional

- [MIGRATION-GUIDE.md](./docs/MIGRATION-GUIDE.md) - Migración paso a paso
- [DEVELOPER-GUIDE.md](./docs/DEVELOPER-GUIDE.md) - Guía para desarrolladores
- [OPERATOR-GUIDE.md](./docs/OPERATOR-GUIDE.md) - Guía para operadores
- [TROUBLESHOOTING.md](./docs/TROUBLESHOOTING.md) - Solución de problemas

---

## 🤝 Soporte

- 💬 Slack: #gitops-support
- 📧 Email: platform-team@company.com
- 📚 Docs: https://docs.company.com/gitops-hybrid

---

## 📝 Changelog

### v2.0.0 - Hybrid Enterprise (2026-01)
- ✅ ApplicationSet support
- ✅ Argo Workflows integration
- ✅ Sharding por BU y tier
- ✅ Testing gates automatizados
- ✅ RBAC enterprise

### v1.0.0 - POC Original (2025-12)
- ✅ Backstage scaffolding
- ✅ GitHub Actions CI/CD
- ✅ ArgoCD individual Applications
