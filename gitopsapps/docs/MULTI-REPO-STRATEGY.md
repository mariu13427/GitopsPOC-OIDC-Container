# 🔀 Estrategia Multi-Repo con ApplicationSet

## 🎯 Objetivo

Desacoplar completamente la configuración (values) del código fuente y del repo central de GitOps, permitiendo que cada aplicación tenga **autonomía total** sobre sus configuraciones sin depender de aprobaciones en repos centralizados.

---

## 📊 Comparación de Estrategias

| Aspecto | Mono-Repo GitOps | Multi-Repo por App |
|---------|------------------|-------------------|
| **Repo de código** | `app-source` | `app-source` |
| **Repo de values** | `gitops-apps` (centralizado) | `app-config` (por app) |
| **Aprobaciones** | Requiere PR en repo central | Autonomía total del equipo |
| **RBAC** | Complejo (muchos equipos) | Simple (1 equipo = 1 repo) |
| **Velocidad** | Más lenta (bottleneck) | Más rápida (sin dependencias) |
| **Auditabilidad** | Centralizada | Distribuida |
| **Complejidad** | Baja | Media |
| **Escalabilidad** | Limitada (1000+ apps) | Alta (sin límite) |

---

## 🏗️ Arquitectura Multi-Repo

### Estructura de Repositorios

```
┌─────────────────────────────────────────────────────────────┐
│                    ORGANIZACIÓN GITHUB                       │
├─────────────────────────────────────────────────────────────┤
│                                                              │
│  📦 app-source-repo (Código)                                │
│     ├── src/                                                │
│     ├── Dockerfile                                          │
│     ├── .github/workflows/ci.yaml                           │
│     └── README.md                                           │
│                                                              │
│  ⚙️  app-config-repo (Configuración)                        │
│     ├── environments/                                       │
│     │   ├── dev/                                            │
│     │   │   ├── version.yaml                                │
│     │   │   └── settings.yaml                               │
│     │   ├── staging/                                        │
│     │   │   ├── version.yaml                                │
│     │   │   └── settings.yaml                               │
│     │   └── prod/                                           │
│     │       ├── version.yaml                                │
│     │       └── settings.yaml                               │
│     ├── metadata.yaml                                       │
│     └── README.md                                           │
│                                                              │
│  🎯 gitops-apps (Solo ApplicationSets)                      │
│     └── argocd/                                             │
│         └── applicationsets/                                │
│             ├── bu1-tier1.yaml                              │
│             ├── bu1-tier2.yaml                              │
│             └── bu1-tier3.yaml                              │
│                                                              │
└─────────────────────────────────────────────────────────────┘
```

---

## 📁 Estructura Detallada

### 1. Repo de Código Fuente (`my-app-source`)

```
my-app-source/
├── src/
│   └── index.js
├── tests/
│   └── unit.test.js
├── Dockerfile
├── package.json
├── .github/
│   └── workflows/
│       └── ci.yaml              # CI que actualiza app-config-repo
├── catalog-info.yaml
└── README.md
```

### 2. Repo de Configuración (`my-app-config`)

```
my-app-config/
├── metadata.yaml                # Metadata para ApplicationSet discovery
├── environments/
│   ├── dev/
│   │   ├── version.yaml        # Versión de imagen
│   │   └── settings.yaml       # Configuración específica de dev
│   ├── staging/
│   │   ├── version.yaml
│   │   └── settings.yaml
│   └── prod/
│       ├── version.yaml
│       └── settings.yaml
├── base/
│   └── common.yaml             # Valores comunes a todos los ambientes
├── .github/
│   └── workflows/
│       └── validate.yaml       # Validación de YAML
└── README.md
```

### 3. Repo Central GitOps (`gitops-apps`)

```
gitops-apps/
└── argocd/
    └── applicationsets/
        ├── bu1-tier1.yaml      # Solo ApplicationSets
        ├── bu1-tier2.yaml
        └── bu1-tier3.yaml
```

---

## 🔧 Configuración de ApplicationSet

### ApplicationSet con Multi-Repo

```yaml
# gitops-apps/argocd/applicationsets/bu1-tier1.yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: bu1-tier1-applications
  namespace: argocd
spec:
  goTemplate: true
  goTemplateOptions: ["missingkey=error"]
  
  generators:
    # Matrix: Apps × Environments
    - matrix:
        generators:
          # Generator 1: Descubre apps desde GitHub
          - scmProvider:
              github:
                organization: my-company
                tokenRef:
                  secretName: github-token
                  key: token
                # Solo repos que terminan en -config
                allBranches: false
                cloneProtocol: https
                filters:
                  - repositoryMatch: ".*-config$"
                  - branchMatch: "^main$"
                  # Solo apps con metadata.yaml que tengan tier=tier1
                  - pathExists: metadata.yaml
          
          # Generator 2: Ambientes
          - list:
              elements:
                - env: dev
                  cluster: https://dev-cluster.company.com
                  namespace: bu1-dev
                  syncPolicy: auto
                  selfHeal: "true"
                
                - env: staging
                  cluster: https://staging-cluster.company.com
                  namespace: bu1-staging
                  syncPolicy: auto
                  selfHeal: "false"
                
                - env: prod
                  cluster: https://prod-cluster.company.com
                  namespace: bu1-prod
                  syncPolicy: manual
                  selfHeal: "false"
  
  template:
    metadata:
      name: '{{ .repository }}-{{ .env }}'
      labels:
        app: '{{ .repository }}'
        environment: '{{ .env }}'
        bu: bu1
        tier: tier1
    
    spec:
      project: bu1-{{ .env }}
      
      sources:
        # Source 1: Helm Chart (base)
        - repoURL: https://github.com/my-company/eks_baseline_chart_Helm
          targetRevision: v2.0.0
          path: .
          helm:
            releaseName: '{{ .repository }}'
            valueFiles:
              # Carga values desde el repo de configuración de la app
              - $values/base/common.yaml
              - $values/environments/{{ .env }}/version.yaml
              - $values/environments/{{ .env }}/settings.yaml
        
        # Source 2: Repo de configuración de la app
        - repoURL: '{{ .url }}'  # URL del repo -config
          targetRevision: main
          ref: values
      
      destination:
        server: '{{ .cluster }}'
        namespace: '{{ .namespace }}'
      
      syncPolicy:
        {{- if eq .syncPolicy "auto" }}
        automated:
          prune: true
          selfHeal: {{ .selfHeal }}
        {{- end }}
        syncOptions:
          - CreateNamespace=true
          - PruneLast=true

---

## 📝 Archivos de Configuración

### metadata.yaml (En repo de config)

```yaml
# my-app-config/metadata.yaml
app:
  name: my-app
  bu: bu1
  tier: tier1
  owner: team-platform
  team: platform-engineering
  repository:
    source: https://github.com/my-company/my-app-source
    config: https://github.com/my-company/my-app-config

contacts:
  slack: "#team-platform"
  email: "platform@company.com"
  oncall: "platform-oncall@company.com"

links:
  docs: "https://docs.company.com/apps/my-app"
  runbook: "https://runbooks.company.com/my-app"
  dashboard: "https://grafana.company.com/d/my-app"
```

### version.yaml (Por ambiente)

```yaml
# my-app-config/environments/dev/version.yaml
image:
  repository: 123456789012.dkr.ecr.us-east-1.amazonaws.com/my-app
  tag: "v1.2.3-abc123"
  pullPolicy: Always

deployment:
  replicas: 1
  
  resources:
    requests:
      cpu: 200m
      memory: 512Mi
    limits:
      cpu: 500m
      memory: 1Gi
```

### settings.yaml (Por ambiente)

```yaml
# my-app-config/environments/dev/settings.yaml
config:
  environment: dev
  logLevel: debug
  features:
    newUI: true
    betaFeatures: true
  
  database:
    host: dev-db.company.internal
    port: 5432
    name: myapp_dev
    maxConnections: 10
  
  cache:
    enabled: true
    ttl: 300
    redis:
      host: dev-redis.company.internal
      port: 6379
  
  monitoring:
    enabled: true
    sampleRate: 1.0
    tracing: true
```

### common.yaml (Base compartida)

```yaml
# my-app-config/base/common.yaml
# Valores comunes a todos los ambientes

service:
  type: ClusterIP
  port: 8080
  targetPort: 8080

ingress:
  enabled: true
  className: nginx
  annotations:
    cert-manager.io/cluster-issuer: letsencrypt-prod

serviceAccount:
  create: true
  annotations:
    eks.amazonaws.com/role-arn: arn:aws:iam::123456789012:role/my-app-role

autoscaling:
  enabled: true
  minReplicas: 1
  maxReplicas: 10
  targetCPUUtilizationPercentage: 70
  targetMemoryUtilizationPercentage: 80

probes:
  liveness:
    httpGet:
      path: /health
      port: 8080
    initialDelaySeconds: 30
    periodSeconds: 10
  
  readiness:
    httpGet:
      path: /ready
      port: 8080
    initialDelaySeconds: 5
    periodSeconds: 5
```

---

## 🔄 Flujo de Trabajo

### 1. Cambio de Código (Version)

```mermaid
sequenceDiagram
    participant Dev as Developer
    participant Source as app-source repo
    participant CI as GitHub Actions
    participant ECR as ECR Registry
    participant Config as app-config repo
    participant ArgoCD as ArgoCD
    participant K8s as Kubernetes

    Dev->>Source: git push (código)
    Source->>CI: Trigger CI
    CI->>CI: Build & Test
    CI->>ECR: Push image (v1.2.4)
    CI->>Config: Update version.yaml
    Config->>ArgoCD: Webhook notification
    ArgoCD->>ArgoCD: Detect change
    ArgoCD->>K8s: Deploy new version
```

### 2. Cambio de Configuración (Settings)

```mermaid
sequenceDiagram
    participant Dev as Developer
    participant Config as app-config repo
    participant ArgoCD as ArgoCD
    participant K8s as Kubernetes

    Dev->>Config: git push (settings.yaml)
    Config->>ArgoCD: Webhook notification
    ArgoCD->>ArgoCD: Detect change
    ArgoCD->>K8s: Apply new config
    Note over ArgoCD,K8s: Sin rebuild de imagen
```

---

## 🚀 CI/CD Pipeline

### GitHub Actions en app-source

```yaml
# my-app-source/.github/workflows/ci.yaml
name: CI/CD Pipeline

on:
  push:
    branches: [main]

env:
  AWS_REGION: us-east-1
  ECR_REPOSITORY: my-app
  CONFIG_REPO: my-company/my-app-config

jobs:
  build-and-deploy:
    runs-on: ubuntu-latest
    
    steps:
      - name: Checkout source code
        uses: actions/checkout@v3
      
      - name: Configure AWS credentials
        uses: aws-actions/configure-aws-credentials@v2
        with:
          aws-access-key-id: ${{ secrets.AWS_ACCESS_KEY_ID }}
          aws-secret-access-key: ${{ secrets.AWS_SECRET_ACCESS_KEY }}
          aws-region: ${{ env.AWS_REGION }}
      
      - name: Login to Amazon ECR
        id: login-ecr
        uses: aws-actions/amazon-ecr-login@v1
      
      - name: Generate image tag
        id: image-tag
        run: |
          SHORT_SHA=$(git rev-parse --short HEAD)
          VERSION=$(cat package.json | jq -r .version)
          TAG="${VERSION}-${SHORT_SHA}"
          echo "tag=${TAG}" >> $GITHUB_OUTPUT
          echo "short_sha=${SHORT_SHA}" >> $GITHUB_OUTPUT
      
      - name: Build Docker image
        env:
          ECR_REGISTRY: ${{ steps.login-ecr.outputs.registry }}
          IMAGE_TAG: ${{ steps.image-tag.outputs.tag }}
        run: |
          docker build -t $ECR_REGISTRY/$ECR_REPOSITORY:$IMAGE_TAG .
          docker tag $ECR_REGISTRY/$ECR_REPOSITORY:$IMAGE_TAG \
                     $ECR_REGISTRY/$ECR_REPOSITORY:latest
      
      - name: Run tests
        run: |
          npm install
          npm test
      
      - name: Push to ECR
        env:
          ECR_REGISTRY: ${{ steps.login-ecr.outputs.registry }}
          IMAGE_TAG: ${{ steps.image-tag.outputs.tag }}
        run: |
          docker push $ECR_REGISTRY/$ECR_REPOSITORY:$IMAGE_TAG
          docker push $ECR_REGISTRY/$ECR_REPOSITORY:latest
      
      - name: Checkout config repo
        uses: actions/checkout@v3
        with:
          repository: ${{ env.CONFIG_REPO }}
          token: ${{ secrets.GH_PAT }}
          path: config-repo
      
      - name: Update version.yaml in dev
        env:
          ECR_REGISTRY: ${{ steps.login-ecr.outputs.registry }}
          IMAGE_TAG: ${{ steps.image-tag.outputs.tag }}
        run: |
          cd config-repo
          
          # Update dev environment
          yq eval -i ".image.tag = \"$IMAGE_TAG\"" \
            environments/dev/version.yaml
          
          # Commit and push
          git config user.name "GitHub Actions"
          git config user.email "actions@github.com"
          git add environments/dev/version.yaml
          git commit -m "chore(dev): update image to $IMAGE_TAG"
          git push
      
      - name: Trigger Argo Workflow for promotion
        run: |
          # Trigger workflow para testing y promoción
          argo submit workflows/promote-staging.yaml \
            --parameter app-name=my-app \
            --parameter image-tag=${{ steps.image-tag.outputs.tag }} \
            --parameter environment=dev
```

---

## 🎯 Ventajas de Multi-Repo

### 1. Autonomía Total

```
✅ Cada equipo controla su configuración
✅ No requiere aprobaciones de otros equipos
✅ Velocidad de cambio independiente
✅ Sin bottlenecks en repo central
```

### 2. RBAC Simplificado

```yaml
# Permisos en app-config repo
team-platform:
  - admin (full access)

team-security:
  - read (audit only)

argocd-service-account:
  - read (sync only)
```

### 3. Auditabilidad por App

```bash
# Ver historial de cambios de configuración
cd my-app-config
git log --oneline environments/prod/

# Ver quién cambió qué
git blame environments/prod/settings.yaml

# Rollback fácil
git revert abc123
```

### 4. Separación de Responsabilidades

```
┌─────────────────────────────────────────┐
│  app-source repo                        │
│  - Desarrolladores: Full access         │
│  - CI/CD: Build & push images          │
│  - Foco: Código y features              │
└─────────────────────────────────────────┘

┌─────────────────────────────────────────┐
│  app-config repo                        │
│  - DevOps/SRE: Full access              │
│  - Developers: Read + PR                │
│  - Foco: Configuración y despliegue     │
└─────────────────────────────────────────┘

┌─────────────────────────────────────────┐
│  gitops-apps repo                       │
│  - Platform team: Full access           │
│  - Otros: Read only                     │
│  - Foco: ApplicationSets y políticas    │
└─────────────────────────────────────────┘
```

---

## 🔐 Seguridad y Compliance

### 1. Branch Protection

```yaml
# app-config repo: Branch protection rules
branches:
  main:
    protection:
      required_reviews: 1
      required_status_checks:
        - yaml-validation
        - security-scan
      enforce_admins: true
      
  prod/*:
    protection:
      required_reviews: 2
      required_status_checks:
        - yaml-validation
        - security-scan
        - compliance-check
      enforce_admins: true
```

### 2. Validación Automática

```yaml
# app-config/.github/workflows/validate.yaml
name: Validate Configuration

on:
  pull_request:
    paths:
      - 'environments/**/*.yaml'

jobs:
  validate:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3
      
      - name: Validate YAML syntax
        run: |
          for file in environments/**/*.yaml; do
            yamllint $file
          done
      
      - name: Validate against schema
        run: |
          for file in environments/**/*.yaml; do
            yq eval $file > /dev/null
          done
      
      - name: Check for secrets
        uses: trufflesecurity/trufflehog@main
        with:
          path: ./
      
      - name: Validate resource limits
        run: |
          # Ensure all envs have resource limits
          python scripts/validate-resources.py
```

### 3. Secrets Management

```yaml
# NO almacenar secrets en app-config repo
# Usar External Secrets Operator

# app-config/environments/prod/settings.yaml
config:
  database:
    host: prod-db.company.internal
    port: 5432
    # ❌ NO HACER ESTO
    # password: "supersecret123"
    
    # ✅ HACER ESTO
    passwordFrom:
      secretKeyRef:
        name: my-app-db-credentials
        key: password

externalSecrets:
  - name: my-app-db-credentials
    backend: aws-secrets-manager
    data:
      - key: prod/my-app/database
        property: password
```

---

## 📊 Monitoreo y Observabilidad

### 1. Métricas de Configuración

```yaml
# Prometheus metrics
- name: config_changes_total
  type: counter
  labels: [app, environment, type]
  description: "Total configuration changes"

- name: config_sync_duration_seconds
  type: histogram
  labels: [app, environment]
  description: "Time to sync configuration changes"

- name: config_validation_failures_total
  type: counter
  labels: [app, environment, reason]
  description: "Configuration validation failures"
```

### 2. Alertas

```yaml
# Prometheus alerts
groups:
  - name: config-changes
    rules:
      - alert: HighConfigChangeRate
        expr: rate(config_changes_total[5m]) > 10
        for: 10m
        annotations:
          summary: "High configuration change rate for {{ $labels.app }}"
      
      - alert: ConfigSyncFailure
        expr: argocd_app_sync_total{phase="Failed"} > 0
        for: 5m
        annotations:
          summary: "Configuration sync failed for {{ $labels.app }}"
```

---

## 🔄 Migración desde Mono-Repo

### Paso 1: Crear Repos de Configuración

```bash
# Para cada aplicación
for app in $(ls gitops-apps/values/dev/); do
  # Crear repo
  gh repo create my-company/${app}-config --private
  
  # Clonar
  git clone https://github.com/my-company/${app}-config
  cd ${app}-config
  
  # Crear estructura
  mkdir -p environments/{dev,staging,prod}
  mkdir -p base
  
  # Copiar archivos existentes
  cp ../../gitops-apps/values/dev/${app}/* environments/dev/
  cp ../../gitops-apps/values/staging/${app}/* environments/staging/
  cp ../../gitops-apps/values/prod/${app}/* environments/prod/
  
  # Crear metadata.yaml
  cat > metadata.yaml <<EOF
app:
  name: ${app}
  bu: bu1
  tier: tier2
EOF
  
  # Commit inicial
  git add .
  git commit -m "Initial configuration structure"
  git push
done
```

### Paso 2: Actualizar ApplicationSets

```yaml
# Cambiar de:
generators:
  - git:
      repoURL: https://github.com/my-company/gitops-apps
      files:
        - path: "values/*/*/metadata.yaml"

# A:
generators:
  - scmProvider:
      github:
        organization: my-company
        filters:
          - repositoryMatch: ".*-config$"
```

### Paso 3: Actualizar CI Pipelines

```yaml
# Cambiar de:
- name: Update GitOps repo
  run: |
    cd gitops-apps
    yq eval -i ".image.tag = \"$TAG\"" values/dev/my-app/version.yaml

# A:
- name: Update config repo
  run: |
    cd my-app-config
    yq eval -i ".image.tag = \"$TAG\"" environments/dev/version.yaml
```

### Paso 4: Validar y Probar

```bash
# 1. Probar con 1-2 apps pilot
# 2. Verificar que ArgoCD detecta los cambios
# 3. Hacer un cambio de configuración
# 4. Verificar que se despliega correctamente
# 5. Migrar resto de apps gradualmente
```

---

## 🎓 Best Practices

### 1. Naming Convention

```
Repos de código:    {app-name}-source
Repos de config:    {app-name}-config
Repos de GitOps:    gitops-{bu}

Ejemplos:
- payment-service-source
- payment-service-config
- gitops-bu1
```

### 2. Estructura de Branches

```
app-config repo:
├── main                    # Producción
├── staging                 # Staging (opcional)
└── feature/*              # Features en desarrollo
```

### 3. Versionado de Configuración

```yaml
# metadata.yaml
version: "2.1.0"  # Semantic versioning para config

# Changelog
changelog:
  - version: "2.1.0"
    date: "2026-01-20"
    changes:
      - "Added Redis cache configuration"
      - "Updated resource limits for prod"
```

### 4. Documentación

```markdown
# my-app-config/README.md

## Configuration Repository

This repo contains all configuration for my-app across environments.

### Structure
- `environments/dev/` - Development configuration
- `environments/staging/` - Staging configuration
- `environments/prod/` - Production configuration
- `base/` - Common configuration

### Making Changes

1. Create a branch: `git checkout -b feature/add-redis`
2. Update configuration files
3. Run validation: `make validate`
4. Create PR
5. After approval, merge to main
6. ArgoCD will auto-sync (dev/staging) or wait for manual sync (prod)

### Rollback

```bash
# Find the commit to rollback to
git log --oneline

# Revert to previous version
git revert abc123
git push
```
```

---

## 🆘 Troubleshooting

### Problema: ApplicationSet no detecta el repo

**Síntoma**: Nuevo repo -config creado pero ApplicationSet no lo detecta

**Solución**:
```bash
# 1. Verificar que el repo tiene metadata.yaml
ls my-app-config/metadata.yaml

# 2. Verificar filtros en ApplicationSet
kubectl get applicationset bu1-tier1 -o yaml | grep repositoryMatch

# 3. Verificar token de GitHub
kubectl get secret github-token -n argocd -o yaml

# 4. Forzar refresh
argocd appset get bu1-tier1 --refresh
```

### Problema: Cambios no se sincronizan

**Síntoma**: Push a app-config pero ArgoCD no detecta cambios

**Solución**:
```bash
# 1. Verificar webhook en GitHub
# Settings > Webhooks > Check recent deliveries

# 2. Verificar logs de ArgoCD
kubectl logs -n argocd deployment/argocd-repo-server

# 3. Forzar refresh manual
argocd app get my-app-dev --refresh

# 4. Verificar que el path es correcto
argocd app get my-app-dev -o yaml | grep path
```

### Problema: Permisos insuficientes

**Síntoma**: CI no puede actualizar app-config repo

**Solución**:
```bash
# 1. Verificar que GH_PAT tiene permisos correctos
# Scopes necesarios: repo, workflow

# 2. Verificar que el token no expiró
gh auth status

# 3. Regenerar token si es necesario
# GitHub > Settings > Developer settings > Personal access tokens
```

---

## 📚 Referencias

- [ArgoCD Multiple Sources](https://argo-cd.readthedocs.io/en/stable/user-guide/multiple_sources/)
- [ApplicationSet SCM Provider Generator](https://argocd-applicationset.readthedocs.io/en/stable/Generators-SCM-Provider/)
- [GitOps Best Practices](https://www.gitops.tech/)

---

## 📝 Resumen

### ✅ Ventajas Multi-Repo

1. **Autonomía**: Cada equipo controla su configuración
2. **Velocidad**: Sin bottlenecks en repo central
3. **RBAC**: Permisos simples por repo
4. **Auditabilidad**: Historial claro por app
5. **Escalabilidad**: Sin límite de apps

### ⚠️ Consideraciones

1. **Complejidad**: Más repos para gestionar
2. **Consistencia**: Necesita validación automatizada
3. **Discovery**: ApplicationSet debe descubrir repos dinámicamente
4. **Secrets**: Usar External Secrets Operator

### 🎯 Cuándo Usar Multi-Repo

✅ **Usar cuando**:
- Tienes 100+ aplicaciones
- Múltiples equipos independientes
- Necesitas autonomía por equipo
- Quieres evitar bottlenecks

❌ **No usar cuando**:
- Tienes < 20 aplicaciones
- Un solo equipo gestiona todo
- Prefieres simplicidad sobre autonomía
- No tienes automatización madura

---

**¡Listo para escalar a 1000+ aplicaciones con autonomía total! 🚀**
