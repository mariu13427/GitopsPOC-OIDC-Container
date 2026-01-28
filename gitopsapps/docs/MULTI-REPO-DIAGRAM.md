# 🏗️ Multi-Repo GitOps Architecture - Diagrams

## 📊 Arquitectura General

```mermaid
graph TB
    subgraph "Developer Workflow"
        DEV[👨‍💻 Developer]
        BACKSTAGE[🎭 Backstage]
    end
    
    subgraph "Source Code Repo"
        SOURCE[📦 app-source<br/>código fuente]
        CI[⚙️ GitHub Actions<br/>CI Pipeline]
    end
    
    subgraph "Container Registry"
        ECR[🐳 Amazon ECR<br/>Container Images]
    end
    
    subgraph "Config Repo (Per App)"
        CONFIG[⚙️ app-config<br/>configuración]
        VERSION[📄 version.yaml<br/>imagen + replicas]
        SETTINGS[📄 settings.yaml<br/>configuración app]
        METADATA[📄 metadata.yaml<br/>discovery]
    end
    
    subgraph "GitOps Central Repo"
        GITOPS[🎯 gitops-apps<br/>solo ApplicationSets]
        APPSET[📋 ApplicationSet<br/>BU1-Tier1]
    end
    
    subgraph "ArgoCD"
        ARGOCD[🔄 ArgoCD Server]
        APP[📱 Application<br/>app-dev]
    end
    
    subgraph "Kubernetes Cluster"
        K8S[☸️ Kubernetes]
        DEPLOY[🚀 Deployment]
        POD[📦 Pods]
    end
    
    DEV -->|1. Scaffold App| BACKSTAGE
    BACKSTAGE -->|2. Create Repos| SOURCE
    BACKSTAGE -->|2. Create Repos| CONFIG
    
    DEV -->|3. Push Code| SOURCE
    SOURCE -->|4. Trigger| CI
    CI -->|5. Build & Test| CI
    CI -->|6. Push Image| ECR
    CI -->|7. Update version.yaml| VERSION
    
    DEV -->|8. Update Config| SETTINGS
    
    CONFIG --> VERSION
    CONFIG --> SETTINGS
    CONFIG --> METADATA
    
    GITOPS --> APPSET
    APPSET -->|9. Discover Apps| METADATA
    APPSET -->|10. Create Application| ARGOCD
    
    ARGOCD -->|11. Read Config| CONFIG
    ARGOCD -->|12. Create| APP
    APP -->|13. Deploy| K8S
    K8S --> DEPLOY
    DEPLOY --> POD
    
    style DEV fill:#e1f5ff
    style BACKSTAGE fill:#e1f5ff
    style SOURCE fill:#fff3e0
    style CI fill:#fff3e0
    style ECR fill:#e8f5e9
    style CONFIG fill:#f3e5f5
    style VERSION fill:#f3e5f5
    style SETTINGS fill:#f3e5f5
    style METADATA fill:#f3e5f5
    style GITOPS fill:#fce4ec
    style APPSET fill:#fce4ec
    style ARGOCD fill:#e0f2f1
    style APP fill:#e0f2f1
    style K8S fill:#e3f2fd
    style DEPLOY fill:#e3f2fd
    style POD fill:#e3f2fd
```

---

## 🔄 Flujo de Cambio de Código

```mermaid
sequenceDiagram
    participant Dev as 👨‍💻 Developer
    participant Source as 📦 app-source
    participant CI as ⚙️ GitHub Actions
    participant ECR as 🐳 ECR
    participant Config as ⚙️ app-config
    participant ArgoCD as 🔄 ArgoCD
    participant K8s as ☸️ Kubernetes

    Dev->>Source: 1. git push (código)
    Source->>CI: 2. Trigger CI
    CI->>CI: 3. Build & Test
    CI->>ECR: 4. Push image v1.2.4
    CI->>Config: 5. Update version.yaml
    Note over Config: image.tag: v1.2.4
    Config->>ArgoCD: 6. Webhook notification
    ArgoCD->>ArgoCD: 7. Detect change
    ArgoCD->>K8s: 8. Deploy new version
    K8s-->>Dev: 9. Deployment complete
```

---

## ⚙️ Flujo de Cambio de Configuración

```mermaid
sequenceDiagram
    participant Dev as 👨‍💻 Developer
    participant Config as ⚙️ app-config
    participant PR as 📝 Pull Request
    participant CI as ✅ Validation
    participant ArgoCD as 🔄 ArgoCD
    participant K8s as ☸️ Kubernetes

    Dev->>Config: 1. Create branch
    Dev->>Config: 2. Edit settings.yaml
    Dev->>PR: 3. Create PR
    PR->>CI: 4. Run validation
    CI-->>PR: 5. ✅ Validation passed
    Dev->>PR: 6. Request review
    PR->>PR: 7. Approve & merge
    Config->>ArgoCD: 8. Webhook notification
    ArgoCD->>ArgoCD: 9. Detect change
    ArgoCD->>K8s: 10. Apply new config
    Note over K8s: Sin rebuild de imagen
    K8s-->>Dev: 11. Config updated
```

---

## 🎯 ApplicationSet Discovery

```mermaid
graph TB
    subgraph "GitHub Organization"
        APP1[📦 payment-service-config]
        APP2[📦 user-service-config]
        APP3[📦 order-service-config]
        APP4[📦 notification-service-config]
    end
    
    subgraph "ApplicationSet"
        APPSET[📋 ApplicationSet<br/>BU1-Tier1]
        FILTER[🔍 Filters:<br/>- repositoryMatch: .*-config$<br/>- pathExists: metadata.yaml<br/>- labelMatch: tier=tier1]
    end
    
    subgraph "Generated Applications"
        APPDEV1[📱 payment-service-dev]
        APPSTG1[📱 payment-service-staging]
        APPPRD1[📱 payment-service-prod]
        
        APPDEV2[📱 user-service-dev]
        APPSTG2[📱 user-service-staging]
        APPPRD2[📱 user-service-prod]
    end
    
    APP1 --> FILTER
    APP2 --> FILTER
    APP3 --> FILTER
    APP4 --> FILTER
    
    FILTER --> APPSET
    
    APPSET -->|Matrix: Apps × Envs| APPDEV1
    APPSET --> APPSTG1
    APPSET --> APPPRD1
    APPSET --> APPDEV2
    APPSET --> APPSTG2
    APPSET --> APPPRD2
    
    style APP1 fill:#f3e5f5
    style APP2 fill:#f3e5f5
    style APP3 fill:#f3e5f5
    style APP4 fill:#f3e5f5
    style APPSET fill:#fce4ec
    style FILTER fill:#fff3e0
    style APPDEV1 fill:#e0f2f1
    style APPSTG1 fill:#e0f2f1
    style APPPRD1 fill:#e0f2f1
    style APPDEV2 fill:#e0f2f1
    style APPSTG2 fill:#e0f2f1
    style APPPRD2 fill:#e0f2f1
```

---

## 📁 Estructura de Repositorios

```mermaid
graph LR
    subgraph "Organización GitHub"
        subgraph "Repos de Código"
            SRC1[payment-service-source]
            SRC2[user-service-source]
            SRC3[order-service-source]
        end
        
        subgraph "Repos de Config"
            CFG1[payment-service-config]
            CFG2[user-service-config]
            CFG3[order-service-config]
        end
        
        subgraph "Repo GitOps Central"
            GITOPS[gitops-apps<br/>Solo ApplicationSets]
        end
    end
    
    SRC1 -.->|CI actualiza| CFG1
    SRC2 -.->|CI actualiza| CFG2
    SRC3 -.->|CI actualiza| CFG3
    
    CFG1 -->|Lee config| GITOPS
    CFG2 -->|Lee config| GITOPS
    CFG3 -->|Lee config| GITOPS
    
    style SRC1 fill:#fff3e0
    style SRC2 fill:#fff3e0
    style SRC3 fill:#fff3e0
    style CFG1 fill:#f3e5f5
    style CFG2 fill:#f3e5f5
    style CFG3 fill:#f3e5f5
    style GITOPS fill:#fce4ec
```

---

## 🔐 RBAC y Permisos

```mermaid
graph TB
    subgraph "Equipos"
        DEVS[👥 Developers]
        OPS[👥 DevOps/SRE]
        PLATFORM[👥 Platform Team]
    end
    
    subgraph "app-source repo"
        SRC_WRITE[✏️ Write Access]
        SRC_READ[👁️ Read Access]
    end
    
    subgraph "app-config repo"
        CFG_WRITE[✏️ Write Access]
        CFG_PR[📝 PR Only]
        CFG_READ[👁️ Read Access]
    end
    
    subgraph "gitops-apps repo"
        GITOPS_WRITE[✏️ Write Access]
        GITOPS_READ[👁️ Read Access]
    end
    
    DEVS --> SRC_WRITE
    DEVS --> CFG_PR
    DEVS --> GITOPS_READ
    
    OPS --> SRC_READ
    OPS --> CFG_WRITE
    OPS --> GITOPS_READ
    
    PLATFORM --> SRC_READ
    PLATFORM --> CFG_READ
    PLATFORM --> GITOPS_WRITE
    
    style DEVS fill:#e1f5ff
    style OPS fill:#e8f5e9
    style PLATFORM fill:#fff3e0
    style SRC_WRITE fill:#c8e6c9
    style CFG_WRITE fill:#c8e6c9
    style GITOPS_WRITE fill:#c8e6c9
    style CFG_PR fill:#fff9c4
    style SRC_READ fill:#e0e0e0
    style CFG_READ fill:#e0e0e0
    style GITOPS_READ fill:#e0e0e0
```

---

## 🚀 Comparación: Mono-Repo vs Multi-Repo

```mermaid
graph TB
    subgraph "Mono-Repo (Centralizado)"
        MR_GITOPS[🎯 gitops-apps<br/>ÚNICO REPO]
        MR_VALUES[📁 values/<br/>1000 apps]
        MR_ARGOCD[📋 ApplicationSets]
        
        MR_GITOPS --> MR_VALUES
        MR_GITOPS --> MR_ARGOCD
        
        MR_BOTTLE[⚠️ Bottleneck:<br/>Todas las apps<br/>en un repo]
    end
    
    subgraph "Multi-Repo (Distribuido)"
        MR2_APP1[⚙️ app1-config]
        MR2_APP2[⚙️ app2-config]
        MR2_APP3[⚙️ app3-config]
        MR2_APPN[⚙️ ... 1000 apps]
        
        MR2_GITOPS[🎯 gitops-apps<br/>Solo ApplicationSets]
        
        MR2_APP1 --> MR2_GITOPS
        MR2_APP2 --> MR2_GITOPS
        MR2_APP3 --> MR2_GITOPS
        MR2_APPN --> MR2_GITOPS
        
        MR2_AUTO[✅ Autonomía:<br/>Cada equipo<br/>su repo]
    end
    
    style MR_GITOPS fill:#ffcdd2
    style MR_BOTTLE fill:#ffcdd2
    style MR2_GITOPS fill:#c8e6c9
    style MR2_AUTO fill:#c8e6c9
    style MR2_APP1 fill:#e1f5ff
    style MR2_APP2 fill:#e1f5ff
    style MR2_APP3 fill:#e1f5ff
    style MR2_APPN fill:#e1f5ff
```

---

## 📊 Escalabilidad

```mermaid
graph LR
    subgraph "1-50 Apps"
        SMALL[Mono-Repo<br/>✅ Simple<br/>✅ Fácil gestión]
    end
    
    subgraph "50-200 Apps"
        MEDIUM[Mono-Repo con Sharding<br/>⚠️ Empieza a ser complejo<br/>⚠️ Aprobaciones lentas]
    end
    
    subgraph "200-1000+ Apps"
        LARGE[Multi-Repo<br/>✅ Autonomía<br/>✅ Sin bottlenecks<br/>✅ Escalable]
    end
    
    SMALL -->|Crecimiento| MEDIUM
    MEDIUM -->|Crecimiento| LARGE
    
    style SMALL fill:#c8e6c9
    style MEDIUM fill:#fff9c4
    style LARGE fill:#e1f5ff
```

---

## 🔄 Rollback Process

```mermaid
sequenceDiagram
    participant Ops as 👨‍💻 Operator
    participant Config as ⚙️ app-config
    participant Git as 📚 Git History
    participant ArgoCD as 🔄 ArgoCD
    participant K8s as ☸️ Kubernetes

    Ops->>Git: 1. git log (find commit)
    Git-->>Ops: 2. Show history
    Ops->>Config: 3. git revert abc123
    Config->>Config: 4. Create revert commit
    Ops->>Config: 5. git push
    Config->>ArgoCD: 6. Webhook notification
    ArgoCD->>ArgoCD: 7. Detect change
    ArgoCD->>K8s: 8. Rollback deployment
    K8s-->>Ops: 9. Rollback complete
    
    Note over Ops,K8s: Rollback en < 2 minutos
```

---

## 📈 Métricas y Observabilidad

```mermaid
graph TB
    subgraph "Sources"
        CONFIG[⚙️ Config Repos]
        ARGOCD[🔄 ArgoCD]
        K8S[☸️ Kubernetes]
    end
    
    subgraph "Metrics Collection"
        PROM[📊 Prometheus]
        LOGS[📝 Logs]
        TRACES[🔍 Traces]
    end
    
    subgraph "Visualization"
        GRAFANA[📈 Grafana<br/>Dashboards]
        ALERTS[🚨 Alertmanager]
        SLACK[💬 Slack<br/>Notifications]
    end
    
    CONFIG -->|Config changes| PROM
    ARGOCD -->|Sync metrics| PROM
    K8S -->|Pod metrics| PROM
    
    CONFIG -->|Git logs| LOGS
    ARGOCD -->|Sync logs| LOGS
    K8S -->|Container logs| LOGS
    
    K8S -->|Distributed tracing| TRACES
    
    PROM --> GRAFANA
    PROM --> ALERTS
    LOGS --> GRAFANA
    TRACES --> GRAFANA
    
    ALERTS --> SLACK
    
    style CONFIG fill:#f3e5f5
    style ARGOCD fill:#e0f2f1
    style K8S fill:#e3f2fd
    style PROM fill:#fff3e0
    style GRAFANA fill:#e1f5ff
    style ALERTS fill:#ffcdd2
    style SLACK fill:#c8e6c9
```

---

**Estos diagramas ilustran la arquitectura completa de la estrategia Multi-Repo con ApplicationSet** 🚀
