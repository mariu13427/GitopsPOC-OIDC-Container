# Arquitectura de Gobernanza para 1500+ Aplicaciones

## 🎯 El Desafío

Con **1500 aplicaciones**, no puedes:
- ❌ Gestionar policies manualmente por app
- ❌ Responder cambios sin automatización
- ❌ Tener "un cambio" que rompa todo el ecosistema
- ❌ Usar un solo ArgoCD/Argo server (rebase en ~500 apps)

Necesitas:
- ✅ **Gobernanza descentralizada** pero con guardrails centrales
- ✅ **Equipos autónomos** con políticas uniformes
- ✅ **Observabilidad completa** de qué está pasando
- ✅ **Escalabilidad técnica** (múltiples clusters, sharding)

---

## 🏛 Arquitectura Recomendada: "Platform Team + App Teams"

```mermaid
graph TB
    subgraph "CENTRAL GOVERNANCE (Platform Team)"
        PolicyEngine["Policy Engine<br/>(AppProject templates)"]
        ChangeAnalyzer["Change Analyzer<br/>(Python + ML opcional)"]
        ObservabilityHub["Observability Hub<br/>(Dashboards, Metrics)"]
        AuditLog["Audit Log<br/>(Compliance)"]
        OnboardingAutomation["Onboarding<br/>(IaC templates)"]
    end
    
    subgraph "DISTRIBUTED GITOPS (Multiple Clusters)"
        ArgoCluster1["ArgoCD Cluster 1<br/>(Apps 1-250)"]
        ArgoCluster2["ArgoCD Cluster 2<br/>(Apps 251-500)"]
        ArgoCluster3["ArgoCD Cluster N<br/>(Apps N-1500)"]
    end
    
    subgraph "DISTRIBUTED TESTING"
        ArgoWF1["Argo Workflows<br/>Cluster 1"]
        ArgoWF2["Argo Workflows<br/>Cluster 2"]
        ArgoWFN["Argo Workflows<br/>Cluster N"]
    end
    
    subgraph "GIT REPOS (App Teams)"
        Repo1["payment-service-config"]
        Repo2["order-service-config"]
        RepoN["app-N-config"]
    end
    
    PolicyEngine -.->|Enforce| ArgoCluster1
    PolicyEngine -.->|Enforce| ArgoCluster2
    PolicyEngine -.->|Enforce| ArgoCluster3
    
    ChangeAnalyzer -->|Classify| Repo1
    ChangeAnalyzer -->|Classify| Repo2
    ChangeAnalyzer -->|Classify| RepoN
    
    ArgoCluster1 -->|Sync| ArgoWF1
    ArgoCluster2 -->|Sync| ArgoWF2
    ArgoCluster3 -->|Sync| ArgoWFN
    
    ArgoWF1 -->|Report| ObservabilityHub
    ArgoWF2 -->|Report| ObservabilityHub
    ArgoWFN -->|Report| ObservabilityHub
    
    ObservabilityHub -->|Audit Trail| AuditLog
    
    OnboardingAutomation -->|Template| Repo1
    OnboardingAutomation -->|Template| Repo2
    OnboardingAutomation -->|Template| RepoN
    
    style PolicyEngine fill:#FFE4B5
    style ChangeAnalyzer fill:#FFE4B5
    style ObservabilityHub fill:#B3E5FC
    style AuditLog fill:#C8E6C9
    style OnboardingAutomation fill:#F8BBD0
```

---

## 🎯 Decisión: Post-Sync Hooks vs Argo Workflows (Para 1500 apps)

### Recomendación: **Híbrido con Sharding**

| Componente | Enfoque | Razón |
|---|---|---|
| **MICRO Changes** | Post-Sync Hooks | Rápido, local al cluster |
| **MINOR Changes** | Argo Workflows | Orchestration, reportes |
| **MAJOR Changes** | Argo Workflows Full + Policy Engine | Control, aprobaciones, auditoría |
| **Escalabilidad** | Sharded (múltiples ArgoCD/WF) | 1500 apps > capacidad de 1 cluster |

---

## 📊 Modelo de Gobernanza: Tres Capas

### Capa 1: Platform Team (Central)
**Responsables**: Definir y mantener guardrails

```yaml
# AppProject Template (Aplicado a todas las apps)
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: default
spec:
  sourceRepos:
  - 'https://github.com/my-company/*-config'  # Solo repos de config autorizados
  
  destinations:
  - namespace: '*'
    server: '*'  # Pero controlado por RBAC
  
  # Políticas aplicadas a TODAS las apps
  namespaceResourceBlacklist:
  - group: '*'
    kind: ClusterRole  # No permitir ClusterRoles (security boundary)
  
  namespaceResourceWhitelist:
  - group: '*'
    kind: '*'
  
  # Signature verification: Solo cambios firmados
  signatureKeys:
  - keyID: org-signing-key
  
  # Sync policies por ambiente
  syncWindows:
  - kind: deny
    schedule: '0 22 * * *'  # No sync después de las 22:00 (prod)
    duration: 8h
    applications:
    - '*/prod'  # Solo prod
  
  - kind: allow
    schedule: '0 9 * * 1-5'  # Lunes-viernes 9-17:00 (dev/staging)
    duration: 8h
    applications:
    - '*/dev'
    - '*/staging'

---
apiVersion: v1
kind: ConfigMap
metadata:
  name: argocd-rbac-cm
  namespace: argocd
data:
  policy.default: 'role:readonly'
  
  # Policy: Cada app team solo puede ver sus apps
  policy.csv: |
    p, role:payment-team, applications, get, default/payment-*, allow
    p, role:payment-team, applications, sync, default/payment-*, allow
    p, role:payment-team, applications, delete, default/payment-*, deny
    
    p, role:order-team, applications, get, default/order-*, allow
    p, role:order-team, applications, sync, default/order-*, allow
    
    p, role:platform-admin, applications, *, default/*, allow
    
    g, devops-payment, role:payment-team
    g, devops-order, role:order-team
    g, platform-team, role:platform-admin
```

---

### Capa 2: Distributed ArgoCD (Sharded por Teams)

**1500 apps distribuidas en múltiples clusters:**

```yaml
# Cluster 1: Pagos (Apps 1-250)
apiVersion: v1
kind: Namespace
metadata:
  name: argocd-payments
---
apiVersion: argoproj.io/v1alpha1
kind: ArgoCD
metadata:
  name: argocd-payments
  namespace: argocd-payments
spec:
  # Configuración específica del cluster
  server:
    replicas: 3  # Alta disponibilidad
  controller:
    replicas: 2
  redis:
    enabled: true
  
  # Integración con policy engine central
  notifications:
    enabled: true
    slack:
      enabled: true
  
  rbac:
    policy: |
      # Inherited from central policy engine

---
# Cluster 2: Órdenes (Apps 251-500)
apiVersion: v1
kind: Namespace
metadata:
  name: argocd-orders
---
# Similar config...
```

**Patrón de Sharding:**
```
ArgoCD Cluster 1: Apps con prefijo "payment-", "billing-", "invoice-"
ArgoCD Cluster 2: Apps con prefijo "order-", "cart-", "checkout-"
ArgoCD Cluster 3: Apps con prefijo "user-", "auth-", "notification-"
...
ArgoCD Cluster N: Apps restantes
```

**Cómo descubrir sharding automáticamente:**

```yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: auto-cluster-selector
spec:
  generators:
  - git:
      repoURL: https://github.com/my-company/app-inventory.git
      revision: HEAD
      files:
      - path: apps/*/metadata.yaml
  
  template:
    metadata:
      name: '{{ appName }}'
    spec:
      destination:
        # Seleccionar cluster basado en etiqueta
        server: '{{ clusterURL }}'  # Leído de metadata.yaml
        namespace: '{{ appNamespace }}'
      source:
        repoURL: 'https://github.com/my-company/{{ appName }}-config.git'
```

---

### Capa 3: Change Analyzer y Policy Engine

**Automatizar clasificación a escala (1500 apps):**

```python
#!/usr/bin/env python3
"""
Distributed Change Analyzer
Corre en CI para CADA app, clasifica automáticamente
"""

import json
import os
from typing import Tuple, Dict
from enum import Enum

class ChangeClass(Enum):
    MICRO = "MICRO"
    MINOR = "MINOR"
    MAJOR = "MAJOR"

class PolicyEngine:
    """
    Define políticas centrales que aplican a todas las apps
    """
    
    # Políticas por ambiente
    ENV_POLICIES = {
        "dev": {
            "auto_sync": True,
            "prune": True,
            "allow_empty": False,
            "require_approval": False,
        },
        "staging": {
            "auto_sync": True,
            "prune": True,
            "allow_empty": False,
            "require_approval": False,  # Pero tests deben pasar
        },
        "prod": {
            "auto_sync": False,
            "prune": False,  # Cambios manuales en prod
            "allow_empty": False,
            "require_approval": True,
            "require_2fa": True,  # 2 personas autorizan
            "maintenance_window": "0 9-17 * * 1-5",  # Solo horario laboral
        }
    }
    
    @staticmethod
    def enforce_policy(env: str, change_class: ChangeClass) -> dict:
        """
        Retorna qué debe hacer el sistema basado en policy
        """
        policy = PolicyEngine.ENV_POLICIES.get(env, {})
        
        enforcement = {
            "environment": env,
            "change_class": change_class.value,
            "auto_sync": policy.get("auto_sync", False),
            "require_approval": policy.get("require_approval", False),
            "require_2fa": policy.get("require_2fa", False),
            "testing_gates": PolicyEngine._get_testing_gates(change_class),
        }
        
        return enforcement
    
    @staticmethod
    def _get_testing_gates(change_class: ChangeClass) -> list:
        """
        Qué tests DEBEN pasar antes de deploy
        """
        gates = {
            ChangeClass.MICRO: [
                "health_check",
                "connection_test",
            ],
            ChangeClass.MINOR: [
                "health_check",
                "connection_test",
                "acceptance_tests",
                "integration_tests",
            ],
            ChangeClass.MAJOR: [
                "health_check",
                "connection_test",
                "acceptance_tests",
                "integration_tests",
                "performance_tests",
                "e2e_tests",
                "security_scan",
            ],
        }
        return gates[change_class]

class DistributedChangeAnalyzer:
    """
    Versión escalada para 1500 apps
    Corre en cada repo de app, no centralizado
    """
    
    def __init__(self, app_name: str, environment: str):
        self.app_name = app_name
        self.environment = environment
        self.policy_engine = PolicyEngine()
    
    def classify(self) -> Tuple[ChangeClass, Dict]:
        """Clasificar cambio"""
        # ... lógica de clasificación (como antes) ...
        return ChangeClass.MAJOR, {}
    
    def enforce(self) -> dict:
        """Aplicar política"""
        change_class, metadata = self.classify()
        enforcement = self.policy_engine.enforce_policy(
            self.environment,
            change_class
        )
        
        return {
            "app": self.app_name,
            "environment": self.environment,
            "classification": change_class.value,
            "enforcement": enforcement,
            "metadata": metadata,
        }

# En CI (cada app repo):
if __name__ == "__main__":
    app_name = os.getenv("APP_NAME")
    environment = os.getenv("ENVIRONMENT", "dev")
    
    analyzer = DistributedChangeAnalyzer(app_name, environment)
    result = analyzer.enforce()
    
    # Output para el siguiente stage
    print(json.dumps(result, indent=2))
    
    # Fail fast si es un cambio crítico sin aprobación
    if result["enforcement"]["require_approval"] and not os.getenv("APPROVED"):
        print("❌ This change requires approval. Request access in GitHub.")
        exit(1)
```

---

## 📊 Observabilidad Centralizada (La Clave para 1500 apps)

**Sin observabilidad, no puedes governar 1500 apps.**

```yaml
# Prometheus + Grafana + Loki (Central)
apiVersion: v1
kind: ConfigMap
metadata:
  name: prometheus-rules
data:
  rules.yaml: |
    groups:
    - name: argocd.rules
      rules:
      # Métrica: Cambios por clasificación
      - record: argocd:changes:by_classification
        expr: count by (classification) (argocd_app_sync_total)
      
      # Métrica: Tiempo de sync por ambiente
      - record: argocd:sync:duration:by_env
        expr: histogram_quantile(0.99, argocd_app_sync_duration_seconds)
      
      # Alerta: Demasiados cambios MAJOR sin testing
      - alert: ManyMajorChangesWithoutTesting
        expr: count(argocd_app_health_status{classification="MAJOR", test_status="failed"}) > 5
        for: 10m
        annotations:
          summary: "{{ $value }} major changes failing tests"
      
      # Alerta: Cluster desbalanceado
      - alert: UnbalancedShardLoad
        expr: max(count by (cluster) (argocd_app_info)) / 
              min(count by (cluster) (argocd_app_info)) > 1.5
        annotations:
          summary: "Sharding imbalanced - rebalance needed"

---
# Grafana Dashboard (Global)
apiVersion: v1
kind: ConfigMap
metadata:
  name: grafana-argocd-dashboard
data:
  dashboard.json: |
    {
      "title": "ArgoCD Governance (1500+ Apps)",
      "panels": [
        {
          "title": "Changes by Classification",
          "targets": [{"expr": "argocd:changes:by_classification"}]
        },
        {
          "title": "Sync Duration (p99) by Env",
          "targets": [{"expr": "argocd:sync:duration:by_env"}]
        },
        {
          "title": "Test Pass Rate by Change Class",
          "targets": [{"expr": "count(test_passed) / count(test_total)"}]
        },
        {
          "title": "Cluster Sharding Load",
          "targets": [{"expr": "count by (cluster) (argocd_app_info)"}]
        },
        {
          "title": "Manual Approvals Pending",
          "targets": [{"expr": "count(approval_pending)"}]
        },
        {
          "title": "Audit Trail (Last 100 Changes)",
          "targets": [{"expr": "topk(100, audit_log)"}]
        }
      ]
    }
```

---

## 🔐 Audit Log y Compliance (Para Governance)

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: argocd-audit-policy
data:
  audit-policy.json: |
    {
      "auditLevel": "RequestResponse",
      "rules": [
        {
          "level": "RequestResponse",
          "resources": ["applications", "applicationsets"],
          "verbs": ["create", "update", "delete", "patch"],
          "omitStages": []
        },
        {
          "level": "Metadata",
          "resources": ["applications"],
          "verbs": ["get", "list", "watch"]
        }
      ]
    }

---
# Enviar audits a Splunk/CloudWatch/Datadog
apiVersion: v1
kind: ConfigMap
metadata:
  name: audit-export
data:
  export.sh: |
    #!/bin/bash
    # Exportar logs de auditoría a sistema central
    kubectl logs -n argocd -l app=argocd-application-controller \
      | jq '.[] | select(.action=="sync")' \
      | curl -X POST \
        -H "Authorization: Bearer $DATADOG_API_KEY" \
        -d @- \
        https://api.datadoghq.com/api/v2/logs
```

---

## 🚀 Onboarding Automatizado (La clave para crecer)

**Cuando alguien añade una aplicación nueva:**

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: app-onboarding-template
data:
  bootstrap.yaml: |
    apiVersion: argoproj.io/v1alpha1
    kind: Application
    metadata:
      name: "{{ APP_NAME }}"
      namespace: argocd
      # Auto-descubrimiento de cluster basado en team/domain
      labels:
        team: "{{ TEAM }}"
        domain: "{{ DOMAIN }}"
        cluster: "{{ auto-assigned-cluster }}"
    
    spec:
      # Políticas heredadas del AppProject central
      project: default
      
      source:
        repoURL: 'https://github.com/my-company/{{ APP_NAME }}-config.git'
        path: environments
      
      destination:
        server: 'https://{{ cluster }}'
        namespace: '{{ NAMESPACE }}'
      
      # Post-Sync Hooks estandarizados
      syncHooks:
      - name: platform-standard-gates
        template: |
          # Tests estandarizados para todas las apps
          # Definidos centralmente, inyectados en cada app
      
      # SyncPolicy estandarizada (heredada)
      syncPolicy:
        automated:
          prune: true
          selfHeal: true

---
# Script de onboarding
#!/bin/bash
# ci/onboard-new-app.sh

APP_NAME=$1
TEAM=$2
DOMAIN=$3

# 1. Crear repo de configuración
git init "https://github.com/my-company/${APP_NAME}-config.git"

# 2. Usar template de ArgoCD
envsubst < templates/app-template.yaml > "${APP_NAME}-application.yaml"

# 3. Registrar en inventario central
curl -X POST \
  -d "{\"app\": \"$APP_NAME\", \"team\": \"$TEAM\", \"domain\": \"$DOMAIN\"}" \
  https://inventory.company.com/register

# 4. Asignar cluster automáticamente
CLUSTER=$(python3 - << EOF
import requests
r = requests.post('https://policy-engine.company.com/assign-cluster',
                  json={'team': '$TEAM', 'domain': '$DOMAIN'})
print(r.json()['cluster'])
EOF
)

# 5. Crear namespace y policies de RBAC
kubectl create namespace "$APP_NAME"
kubectl label namespace "$APP_NAME" team="$TEAM"

# 6. Crear AppProject específico del team
cat > "${TEAM}-appproject.yaml" << EOF
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: "team-$TEAM"
spec:
  sourceRepos:
  - 'https://github.com/my-company/*-config'
  destinations:
  - namespace: '$TEAM-*'
    server: 'https://$CLUSTER'
EOF

kubectl apply -f "${TEAM}-appproject.yaml"

echo "✅ App $APP_NAME onboarded to cluster $CLUSTER"
```

---

## 📋 Resumen: Arquitectura para 1500+ Apps

| Componente | Recomendación |
|---|---|
| **Gobernanza** | Platform Team central + AppProjects con políticas uniformes |
| **Escalabilidad** | Sharding (múltiples ArgoCD por dominio/team) |
| **Testing** | Post-Sync Hooks (MICRO) + Argo Workflows (MINOR/MAJOR) |
| **Clasificación** | Distribuida (en cada repo) pero con Policy Engine central |
| **Observabilidad** | Prometheus + Grafana + Audit logs centralizados |
| **Compliance** | Audit trail completo, RBAC por team, aprobaciones requeridas |
| **Onboarding** | Automatizado con templates + inventario central |

---

## 🎯 Decisión Final: Híbrido Distribuido

```
┌─────────────────────────────────────────────┐
│ CENTRAL (Platform Team)                     │
├─────────────────────────────────────────────┤
│ ├─ Policy Engine (AppProject templates)     │
│ ├─ Change Analyzer (Clasificación)          │
│ ├─ Observability Hub (Metrics, Dashboards)  │
│ ├─ Audit Log (Compliance)                   │
│ └─ Onboarding Automation                    │
└─────────────────────────────────────────────┘
              │
              │ Enforce Policies
              ↓
┌──────────────────────────────────────────────┐
│ DISTRIBUTED (App Teams × 10)                 │
├──────────────────────────────────────────────┤
│ ├─ ArgoCD Cluster 1 (Payment apps)           │
│ │   ├─ Post-Sync Hooks (MICRO changes)       │
│ │   └─ Argo Workflows (MINOR/MAJOR changes) │
│ ├─ ArgoCD Cluster 2 (Order apps)             │
│ ├─ ArgoCD Cluster 3 (User apps)              │
│ └─ ArgoCD Cluster N (Other domains)          │
└──────────────────────────────────────────────┘
         │
         │ Report Metrics
         ↓
    [Observability Hub]
         │
         ↓
    [Dashboard]
    [Alerts]
    [Audit]
```

**Esto permite:**
- ✅ **Escalabilidad**: 1500 apps distribuidas
- ✅ **Gobernanza**: Políticas centrales enforcement
- ✅ **Autonomía**: Cada team gestiona sus apps
- ✅ **Observabilidad**: Dashboard global
- ✅ **Compliance**: Audit trail completo
