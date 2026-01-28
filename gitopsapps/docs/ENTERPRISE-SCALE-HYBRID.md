# Estrategia Híbrida GitOps para Enterprise Scale

## 🏢 Contexto: 3000 Desarrolladores, 1000 Aplicaciones

![Enterprise Architecture](../../generated-diagrams/enterprise-hybrid-architecture.png)

---

## 📊 Desafíos de Escala Enterprise

### Números que Importan

```
👥 Desarrolladores:     3,000
📦 Aplicaciones:        1,000
🌍 Regiones:            3-5 (US, EU, ASIA, LATAM, etc.)
🔄 Deployments/día:     500-1000
⚡ Ambientes:           4-6 (dev, qa, staging, pre-prod, prod, dr)
🎯 Clusters K8s:        20-50
📈 Applications ArgoCD: 4,000-6,000 (1000 apps × 4-6 ambientes)
```

### Problemas Comunes a Esta Escala

| Problema | Impacto | Solución Híbrida |
|----------|---------|------------------|
| **ArgoCD Overload** | 6000 apps en 1 instancia = crash | Sharding por equipo/región |
| **Git Repo Size** | 1000 apps en 1 repo = lento | Sharding por dominio |
| **Pipeline Bottleneck** | 1000 builds concurrentes | Agent pools distribuidos |
| **Blast Radius** | 1 error afecta 1000 apps | Aislamiento por tenant |
| **RBAC Complexity** | 3000 devs × permisos | Federación con Azure AD |
| **Network Congestion** | Todos a 1 registry | Multi-region registries |

---

## 🏗️ Arquitectura Enterprise Híbrida

### Principio: Divide y Vencerás

```
┌─────────────────────────────────────────────────────────────────┐
│                    CAPA 1: SHARDING STRATEGY                    │
│                                                                 │
│  Shard por:                                                     │
│  • Business Unit (BU1, BU2, BU3...)                            │
│  • Región (US, EU, ASIA)                                       │
│  • Criticidad (Tier1, Tier2, Tier3)                           │
│                                                                 │
│  Resultado: 10-20 shards independientes                        │
└─────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────┐
│              CAPA 2: CI DISTRIBUIDO (Azure DevOps)              │
│                                                                 │
│  • Agent Pools por BU (dedicados)                              │
│  • Parallel Pipelines: 100-200 concurrentes                    │
│  • Multi-region ACR (US, EU, ASIA)                             │
│  • Build caching agresivo                                      │
└─────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────┐
│         CAPA 3: GITOPS REPOS (Sharded por Dominio)             │
│                                                                 │
│  gitops-platform/     (infra, shared services)                 │
│  gitops-bu1/          (apps BU1: 200 apps)                     │
│  gitops-bu2/          (apps BU2: 300 apps)                     │
│  gitops-bu3/          (apps BU3: 500 apps)                     │
│                                                                 │
│  Cada repo: ApplicationSet + Argo Workflows                    │
└─────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────┐
│           CAPA 4: ARGOCD (Multi-Instance Sharding)              │
│                                                                 │
│  argocd-platform      (shared services)                        │
│  argocd-bu1           (apps BU1)                               │
│  argocd-bu2           (apps BU2)                               │
│  argocd-bu3           (apps BU3)                               │
│                                                                 │
│  Cada instancia: 500-1000 Applications max                     │
└─────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────┐
│        CAPA 5: ARGO WORKFLOWS (Distributed Execution)           │
│                                                                 │
│  • Workflow pools por BU                                       │
│  • Parallel execution: 50-100 workflows                        │
│  • Resource quotas por tenant                                  │
└─────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────┐
│              CAPA 6: KUBERNETES (Multi-Region)                  │
│                                                                 │
│  Region US:    10 clusters (dev, staging, prod × BUs)         │
│  Region EU:    10 clusters                                     │
│  Region ASIA:  10 clusters                                     │
│                                                                 │
│  Total: 30-50 clusters                                         │
└─────────────────────────────────────────────────────────────────┘
```

---

## 🎯 Estrategia de Sharding

### Opción 1: Sharding por Business Unit (Recomendado)

```
Organization
├── Platform Team (shared services)
│   └── gitops-platform/
│       ├── argocd/
│       ├── istio/
│       ├── monitoring/
│       └── security/
│
├── Business Unit 1 (E-commerce: 200 apps)
│   └── gitops-bu1/
│       ├── values/
│       │   ├── dev/      (200 apps)
│       │   ├── staging/  (200 apps)
│       │   └── prod/     (200 apps)
│       ├── argocd/
│       │   └── applicationsets/
│       │       └── bu1-apps.yaml
│       └── workflows/
│           ├── promote-staging.yaml
│           └── promote-prod.yaml
│
├── Business Unit 2 (Payments: 300 apps)
│   └── gitops-bu2/
│
└── Business Unit 3 (Analytics: 500 apps)
    └── gitops-bu3/
```

**Ventajas:**
- ✅ Aislamiento por dominio de negocio
- ✅ Equipos autónomos
- ✅ Blast radius limitado
- ✅ RBAC simplificado

### Opción 2: Sharding por Región

```
Organization
├── gitops-us/      (apps deployed to US)
├── gitops-eu/      (apps deployed to EU)
└── gitops-asia/    (apps deployed to ASIA)
```

**Ventajas:**
- ✅ Compliance regional (GDPR, etc.)
- ✅ Latencia reducida
- ✅ Disaster recovery por región

### Opción 3: Sharding Híbrido (BU + Región)

```
Organization
├── gitops-bu1-us/
├── gitops-bu1-eu/
├── gitops-bu2-us/
└── gitops-bu2-eu/
```

**Ventajas:**
- ✅ Máximo aislamiento
- ✅ Compliance + autonomía

---

## 📁 Estructura de Repositorio Enterprise

### Repo Template para cada Shard

```
gitops-bu1/
├── README.md
├── OWNERS                      # GitHub CODEOWNERS
│
├── argocd/
│   ├── applicationsets/
│   │   ├── tier1-apps.yaml    # Apps críticas
│   │   ├── tier2-apps.yaml    # Apps normales
│   │   └── tier3-apps.yaml    # Apps no críticas
│   ├── projects/
│   │   ├── bu1-dev.yaml
│   │   ├── bu1-staging.yaml
│   │   └── bu1-prod.yaml
│   └── bootstrap/
│       └── root.yaml
│
├── values/
│   ├── dev/
│   │   ├── app-001/
│   │   ├── app-002/
│   │   └── ...                # 200 apps
│   ├── staging/
│   └── prod/
│
├── workflows/
│   ├── templates/
│   │   ├── promote-base.yaml  # Template base
│   │   ├── rollback-base.yaml
│   │   └── canary-base.yaml
│   ├── tier1/                 # Workflows para apps críticas
│   │   ├── promote-staging.yaml
│   │   └── promote-prod.yaml
│   └── tier2/                 # Workflows para apps normales
│
├── policies/
│   ├── rbac/
│   │   ├── developers.yaml
│   │   ├── operators.yaml
│   │   └── admins.yaml
│   ├── network-policies/
│   └── pod-security-policies/
│
└── monitoring/
    ├── dashboards/
    ├── alerts/
    └── slos/
```

---

## 🔐 RBAC Enterprise

### Modelo de Permisos por Rol

```yaml
# policies/rbac/developers.yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: bu1-developer
  namespace: bu1-dev
rules:
  # Pueden ver sus apps
  - apiGroups: ["argoproj.io"]
    resources: ["applications"]
    verbs: ["get", "list", "watch"]
  
  # Pueden actualizar dev (via PR)
  - apiGroups: [""]
    resources: ["configmaps"]
    verbs: ["get", "list"]
  
  # NO pueden tocar staging/prod
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: bu1-operator
  namespace: bu1-staging
rules:
  # Pueden sincronizar staging
  - apiGroups: ["argoproj.io"]
    resources: ["applications"]
    verbs: ["get", "list", "watch", "patch"]
  
  # Pueden aprobar workflows
  - apiGroups: ["argoproj.io"]
    resources: ["workflows"]
    verbs: ["get", "list", "patch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: bu1-admin
rules:
  # Control total sobre BU1
  - apiGroups: ["*"]
    resources: ["*"]
    verbs: ["*"]
    resourceNames: ["bu1-*"]
```

### Integración con Azure AD

```yaml
# argocd-cm ConfigMap
apiVersion: v1
kind: ConfigMap
metadata:
  name: argocd-cm
  namespace: argocd
data:
  # Azure AD SSO
  url: https://argocd-bu1.example.com
  dex.config: |
    connectors:
    - type: microsoft
      id: microsoft
      name: Microsoft
      config:
        clientID: $AZURE_AD_CLIENT_ID
        clientSecret: $AZURE_AD_CLIENT_SECRET
        redirectURI: https://argocd-bu1.example.com/api/dex/callback
        tenant: $AZURE_AD_TENANT_ID
        groups:
          - bu1-developers
          - bu1-operators
          - bu1-admins
```

---

## ⚡ Optimizaciones de Performance

### 1. ArgoCD Sharding Configuration

```yaml
# argocd-application-controller deployment
apiVersion: apps/v1
kind: Deployment
metadata:
  name: argocd-application-controller
spec:
  replicas: 5  # Horizontal scaling
  template:
    spec:
      containers:
      - name: argocd-application-controller
        env:
          # Sharding
          - name: ARGOCD_CONTROLLER_REPLICAS
            value: "5"
          - name: ARGOCD_CONTROLLER_SHARD
            valueFrom:
              fieldRef:
                fieldPath: metadata.name
          
          # Performance tuning
          - name: ARGOCD_RECONCILIATION_TIMEOUT
            value: "180s"
          - name: ARGOCD_REPO_SERVER_TIMEOUT_SECONDS
            value: "180"
          
          # Resource limits
        resources:
          requests:
            cpu: "2"
            memory: "4Gi"
          limits:
            cpu: "4"
            memory: "8Gi"
```

### 2. ApplicationSet con Filtros

```yaml
# argocd/applicationsets/bu1-tier1-apps.yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: bu1-tier1-applications
  namespace: argocd
spec:
  generators:
    - git:
        repoURL: https://github.com/company/gitops-bu1
        revision: HEAD
        directories:
          - path: values/prod/*
        # Filtro: solo apps tier1
        files:
          - path: "values/prod/*/metadata.yaml"
            # metadata.yaml contiene: tier: tier1
  
  template:
    metadata:
      name: '{{path.basename}}-prod'
      labels:
        tier: tier1
        bu: bu1
    spec:
      project: bu1-prod
      
      # Sync más frecuente para tier1
      syncPolicy:
        automated:
          prune: true
          selfHeal: true
        syncOptions:
          - CreateNamespace=true
        retry:
          limit: 5
          backoff:
            duration: 5s
            factor: 2
            maxDuration: 1m
      
      source:
        repoURL: https://github.com/company/eks_baseline_chart_Helm
        targetRevision: HEAD
        path: .
        helm:
          valueFiles:
            - https://raw.githubusercontent.com/company/gitops-bu1/main/{{path}}/version.yaml
            - https://raw.githubusercontent.com/company/gitops-bu1/main/{{path}}/settings.yaml
      
      destination:
        server: https://kubernetes.default.svc
        namespace: bu1-prod
```

### 3. Argo Workflows con Resource Quotas

```yaml
# workflows/resource-quotas.yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: bu1-workflow-quota
  namespace: argo
spec:
  hard:
    # Límites por BU
    requests.cpu: "50"
    requests.memory: "100Gi"
    persistentvolumeclaims: "10"
    
    # Límite de workflows concurrentes
    count/workflows.argoproj.io: "50"
---
apiVersion: v1
kind: LimitRange
metadata:
  name: bu1-workflow-limits
  namespace: argo
spec:
  limits:
    - max:
        cpu: "4"
        memory: "8Gi"
      min:
        cpu: "100m"
        memory: "128Mi"
      default:
        cpu: "500m"
        memory: "512Mi"
      defaultRequest:
        cpu: "200m"
        memory: "256Mi"
      type: Container
```

---

## 🚀 Pipeline CI Optimizado para Escala

### Azure DevOps con Build Caching

```yaml
# azure-pipelines-enterprise.yml
trigger:
  batch: true  # Batch builds para reducir carga
  branches:
    include:
      - main

variables:
  - group: Enterprise-Config
  - name: DOCKER_BUILDKIT
    value: 1
  - name: BUILDKIT_INLINE_CACHE
    value: 1

pool:
  name: 'BU1-Agent-Pool'  # Pool dedicado por BU
  demands:
    - agent.name -equals BU1-Agent-*

stages:
  - stage: Build
    jobs:
      - job: BuildWithCache
        timeoutInMinutes: 30
        steps:
          # Cache de dependencias
          - task: Cache@2
            inputs:
              key: 'npm | "$(Agent.OS)" | package-lock.json'
              path: $(Pipeline.Workspace)/.npm
              restoreKeys: |
                npm | "$(Agent.OS)"
            displayName: 'Cache npm packages'
          
          # Cache de Docker layers
          - task: Cache@2
            inputs:
              key: 'docker | "$(Agent.OS)" | Dockerfile'
              path: /tmp/.buildx-cache
            displayName: 'Cache Docker layers'
          
          # Build con cache
          - task: Docker@2
            inputs:
              command: build
              dockerfile: Dockerfile
              arguments: |
                --cache-from=$(ACR_URL)/$(imageRepository):cache
                --build-arg BUILDKIT_INLINE_CACHE=1
              tags: |
                $(tag)
                cache
          
          # Push solo si cambió
          - task: Docker@2
            condition: and(succeeded(), ne(variables['Build.Reason'], 'PullRequest'))
            inputs:
              command: push
              tags: |
                $(tag)
                cache
```

---

## 📊 Monitoring & Observability Enterprise

### Métricas Clave por Shard

```yaml
# monitoring/prometheus-rules.yaml
apiVersion: monitoring.coreos.com/v1
kind: PrometheusRule
metadata:
  name: gitops-enterprise-alerts
spec:
  groups:
    - name: argocd-scale
      interval: 30s
      rules:
        # Alert: ArgoCD overloaded
        - alert: ArgoCDHighApplicationCount
          expr: |
            count(argocd_app_info{namespace="argocd-bu1"}) > 800
          for: 5m
          labels:
            severity: warning
            bu: bu1
          annotations:
            summary: "ArgoCD BU1 approaching application limit"
            description: "{{ $value }} applications in ArgoCD BU1 (limit: 1000)"
        
        # Alert: Sync failures
        - alert: ArgoCDHighSyncFailureRate
          expr: |
            rate(argocd_app_sync_total{phase="Failed"}[5m]) > 0.1
          for: 10m
          labels:
            severity: critical
          annotations:
            summary: "High ArgoCD sync failure rate"
        
        # Alert: Workflow queue backlog
        - alert: ArgoWorkflowQueueBacklog
          expr: |
            argo_workflow_queue_depth > 20
          for: 5m
          labels:
            severity: warning
          annotations:
            summary: "Argo Workflows queue backlog"
```

### Dashboards Grafana

```json
{
  "dashboard": {
    "title": "GitOps Enterprise Overview",
    "panels": [
      {
        "title": "Applications by BU",
        "targets": [{
          "expr": "count(argocd_app_info) by (bu)"
        }]
      },
      {
        "title": "Deployment Frequency",
        "targets": [{
          "expr": "rate(argocd_app_sync_total{phase='Succeeded'}[1h])"
        }]
      },
      {
        "title": "Workflow Success Rate",
        "targets": [{
          "expr": "sum(rate(argo_workflow_status_phase{phase='Succeeded'}[5m])) / sum(rate(argo_workflow_status_phase[5m]))"
        }]
      },
      {
        "title": "Lead Time (Commit to Deploy)",
        "targets": [{
          "expr": "histogram_quantile(0.95, rate(deployment_lead_time_seconds_bucket[1h]))"
        }]
      }
    ]
  }
}
```

---

## 🎯 Governance & Compliance

### Policy as Code con OPA

```rego
# policies/opa/deployment-policies.rego
package kubernetes.admission

# Regla: Todas las apps deben tener labels requeridos
deny[msg] {
  input.request.kind.kind == "Application"
  not input.request.object.metadata.labels.bu
  msg := "Application must have 'bu' label"
}

deny[msg] {
  input.request.kind.kind == "Application"
  not input.request.object.metadata.labels.tier
  msg := "Application must have 'tier' label (tier1/tier2/tier3)"
}

# Regla: Apps tier1 deben tener health checks
deny[msg] {
  input.request.kind.kind == "Deployment"
  input.request.object.metadata.labels.tier == "tier1"
  not input.request.object.spec.template.spec.containers[_].livenessProbe
  msg := "Tier1 applications must have liveness probes"
}

# Regla: Prod requiere resource limits
deny[msg] {
  input.request.kind.kind == "Deployment"
  input.request.namespace contains "prod"
  not input.request.object.spec.template.spec.containers[_].resources.limits
  msg := "Production deployments must have resource limits"
}
```

---

## 💰 Cost Optimization

### Estimación de Costos

```
Componente                    Costo Mensual (USD)
─────────────────────────────────────────────────
Azure DevOps Pipelines        $4,000 - $8,000
  • 100 parallel jobs × $40
  • Build agents (VMs)

Azure Container Registry      $2,000 - $4,000
  • Premium tier × 3 regions
  • Storage + bandwidth

Kubernetes Clusters           $50,000 - $100,000
  • 30-50 clusters
  • Worker nodes
  • Load balancers

ArgoCD (self-hosted)          $5,000 - $10,000
  • Compute resources
  • Storage for repos

Argo Workflows (self-hosted)  $3,000 - $6,000
  • Compute resources

Monitoring Stack              $5,000 - $10,000
  • Prometheus
  • Grafana
  • Loki

─────────────────────────────────────────────────
TOTAL                         $69,000 - $138,000/mes
```

### Optimizaciones de Costo

1. **Spot Instances para Workflows**: -70% costo
2. **Build Cache Agresivo**: -40% tiempo build
3. **ArgoCD Sharding**: Evita sobre-provisioning
4. **Auto-scaling Inteligente**: -30% recursos idle

---

## 📈 Roadmap de Implementación

### Fase 1: Pilot (Mes 1-2)
- ✅ 1 BU, 50 apps
- ✅ 1 ArgoCD instance
- ✅ Workflows básicos
- ✅ Validar arquitectura

### Fase 2: Scale-out (Mes 3-6)
- ✅ 3 BUs, 300 apps
- ✅ 3 ArgoCD instances
- ✅ Workflows avanzados
- ✅ Monitoring completo

### Fase 3: Enterprise (Mes 7-12)
- ✅ Todas las BUs, 1000 apps
- ✅ Multi-región
- ✅ Disaster recovery
- ✅ Full automation

---

## 🎓 Training & Onboarding

### Programa de Capacitación

```
Semana 1: GitOps Fundamentals
  • Conceptos básicos
  • ArgoCD UI
  • Primer deployment

Semana 2: ApplicationSet
  • Generators
  • Templates
  • Multi-ambiente

Semana 3: Argo Workflows
  • Workflows básicos
  • Testing gates
  • Rollbacks

Semana 4: Enterprise Patterns
  • Sharding
  • RBAC
  • Troubleshooting
```

---

## 📞 Soporte

### Modelo de Soporte por Tiers

| Tier | Equipo | Responsabilidad |
|------|--------|-----------------|
| **L1** | Developers | Self-service, docs |
| **L2** | Platform Team | Troubleshooting, guidance |
| **L3** | SRE Team | Incidents, escalations |

### Canales

- 💬 Slack: #gitops-support
- 📧 Email: platform-team@company.com
- 🎫 Jira: PLATFORM project
- 📚 Docs: https://docs.company.com/gitops

---

## 🔗 Referencias

- [ArgoCD at Scale](https://argo-cd.readthedocs.io/en/stable/operator-manual/high_availability/)
- [Argo Workflows Best Practices](https://argoproj.github.io/argo-workflows/best-practices/)
- [Azure DevOps Scale](https://docs.microsoft.com/en-us/azure/devops/pipelines/agents/scale-set-agents)
