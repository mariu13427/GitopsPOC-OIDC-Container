# Estrategia de Despliegue por Tipo de Cambio

## 🎯 Concepto

Diferenciamos dos tipos de cambios para optimizar el proceso de despliegue:

1. **Cambios de VERSION** (código) → Proceso completo con testing gates
2. **Cambios de SETTINGS** (configuración) → Proceso liviano y rápido

---

## 📊 Comparación de Flujos

| Aspecto | VERSION (Código) | SETTINGS (Config) |
|---------|------------------|-------------------|
| **Trigger** | Push a código fuente | PR a settings.yaml |
| **Build** | ✅ Sí (Docker) | ❌ No |
| **Unit Tests** | ✅ Sí | ❌ No |
| **Smoke Tests** | ✅ Sí | ✅ Sí (básicos) |
| **E2E Tests** | ✅ Sí | ⚠️ Opcional |
| **Performance Tests** | ✅ Sí (tier1) | ❌ No |
| **Tiempo** | 15-20 min | 2-5 min |
| **Aprobación Prod** | ✅ Requerida | ⚠️ Según tier |

---

## 🔄 Flujo 1: Cambios de VERSION (Código)

### Trigger
```yaml
# Cambios en el código fuente de la aplicación
- src/**
- lib/**
- package.json
- requirements.txt
- Dockerfile
```

### Proceso Completo

```
Developer Push
    ↓
GitHub Actions (CI)
    ├─ Build Docker Image
    ├─ Run Unit Tests
    ├─ Push to ECR
    └─ Update version.yaml
    ↓
ArgoCD Sync (dev)
    ↓
Argo Workflow (Automated)
    ├─ Wait for deployment
    ├─ Smoke Tests (health, api)
    ├─ Promote to staging
    ├─ E2E Tests (playwright)
    ├─ Performance Tests (tier1)
    └─ Notify team
    ↓
Manual Approval (prod)
    ↓
Production Deployment
```

**Tiempo total**: 15-20 minutos

---

## ⚙️ Flujo 2: Cambios de SETTINGS (Configuración)

### Trigger
```yaml
# Cambios solo en configuración
- values/*/settings.yaml
- Cambios en:
  - replicas
  - resources (CPU/memory)
  - environment variables
  - feature flags
  - timeouts
  - logging levels
```

### Proceso Liviano

```
Developer PR
    ↓
Review + Approval
    ↓
Merge to main
    ↓
ArgoCD Sync (dev)
    ↓
Argo Workflow (Lightweight)
    ├─ Wait for deployment
    ├─ Basic Health Check
    └─ Notify team
    ↓
Auto-promote to staging (tier2/3)
Manual approval (tier1)
    ↓
Production Deployment
```

**Tiempo total**: 2-5 minutos

---

## 📁 Estructura de Archivos

```
gitops-apps/values/dev/my-app/
├── metadata.yaml       # Metadata de la app (BU, tier, owner)
├── version.yaml        # ⭐ CÓDIGO: Imagen Docker + tag
└── settings.yaml       # ⚙️  CONFIG: Réplicas, recursos, env vars
```

### version.yaml (Cambios de Código)
```yaml
# Actualizado por CI/CD cuando hay cambios de código
image:
  repository: "123456789.dkr.ecr.us-east-1.amazonaws.com/my-app"
  tag: "main-a1b2c3d-123"  # ← Cambia con cada build
  pullPolicy: IfNotPresent

metadata:
  buildNumber: 123
  commitSha: "a1b2c3d4e5f6"
  branch: "main"
  buildDate: "2026-01-19T10:30:00Z"
```

### settings.yaml (Cambios de Configuración)
```yaml
# Actualizado manualmente vía PR
microservice:
  name: "my-app"
  namespace: "bu1-dev"
  port: 8000
  replicas: 2  # ← Cambio de config

# Resources
resources:
  requests:
    cpu: "200m"      # ← Cambio de config
    memory: "512Mi"  # ← Cambio de config
  limits:
    cpu: "500m"
    memory: "1Gi"

# Environment variables
env:
  - name: LOG_LEVEL
    value: "info"    # ← Cambio de config
  - name: FEATURE_FLAG_X
    value: "true"    # ← Cambio de config
  - name: TIMEOUT_SECONDS
    value: "30"      # ← Cambio de config

# Health checks
healthCheck:
  liveness:
    initialDelaySeconds: 30  # ← Cambio de config
    periodSeconds: 10
  readiness:
    initialDelaySeconds: 10
    periodSeconds: 5
```

---

## 🔀 Workflows Diferenciados

### Workflow 1: Version Changes (Completo)

```yaml
# workflows/promote-version-change.yaml
apiVersion: argoproj.io/v1alpha1
kind: WorkflowTemplate
metadata:
  name: promote-version-change
  namespace: argo
spec:
  entrypoint: full-promotion
  
  arguments:
    parameters:
      - name: app-name
      - name: image-tag
      - name: change-type
        value: "version"  # ← Indica cambio de código
  
  templates:
    - name: full-promotion
      steps:
        # Paso 1: Smoke tests completos
        - - name: smoke-tests
            template: comprehensive-smoke-tests
        
        # Paso 2: Promote to staging
        - - name: promote-staging
            template: git-promote
        
        # Paso 3: E2E tests
        - - name: e2e-tests
            template: run-e2e-tests
        
        # Paso 4: Performance tests (tier1)
        - - name: perf-tests
            template: run-performance-tests
            when: "{{workflow.parameters.tier}} == tier1"
        
        # Paso 5: Notify
        - - name: notify
            template: send-notification
```

### Workflow 2: Settings Changes (Liviano)

```yaml
# workflows/promote-settings-change.yaml
apiVersion: argoproj.io/v1alpha1
kind: WorkflowTemplate
metadata:
  name: promote-settings-change
  namespace: argo
spec:
  entrypoint: lightweight-promotion
  
  arguments:
    parameters:
      - name: app-name
      - name: change-type
        value: "settings"  # ← Indica cambio de config
  
  templates:
    - name: lightweight-promotion
      steps:
        # Paso 1: Health check básico
        - - name: health-check
            template: basic-health-check
        
        # Paso 2: Auto-promote (tier2/3)
        - - name: auto-promote
            template: git-promote
            when: "{{workflow.parameters.tier}} != tier1"
        
        # Paso 3: Notify
        - - name: notify
            template: send-notification
    
    - name: basic-health-check
      inputs:
        parameters:
          - name: app-name
      container:
        image: curlimages/curl:latest
        command: [sh, -c]
        args:
          - |
            APP_URL="https://{{inputs.parameters.app-name}}-dev.example.com"
            
            # Solo health check básico
            curl -f $APP_URL/health || exit 1
            
            echo "✅ Health check passed"
```

---

## 🤖 GitHub Actions: Detección Automática

### CI Workflow Inteligente

```yaml
# .github/workflows/ci-smart.yaml
name: Smart CI/CD Pipeline

on:
  push:
    branches: [main, develop]

jobs:
  detect-change-type:
    runs-on: ubuntu-latest
    outputs:
      change-type: ${{ steps.detect.outputs.type }}
      has-code-changes: ${{ steps.detect.outputs.has-code }}
      has-settings-changes: ${{ steps.detect.outputs.has-settings }}
    
    steps:
      - uses: actions/checkout@v4
        with:
          fetch-depth: 2
      
      - name: Detect change type
        id: detect
        run: |
          # Obtener archivos cambiados
          CHANGED_FILES=$(git diff --name-only HEAD^ HEAD)
          
          # Detectar cambios de código
          CODE_CHANGES=$(echo "$CHANGED_FILES" | grep -E '^(src/|lib/|Dockerfile|package\.json|requirements\.txt)' || true)
          
          # Detectar cambios de settings
          SETTINGS_CHANGES=$(echo "$CHANGED_FILES" | grep -E 'settings\.yaml$' || true)
          
          if [ -n "$CODE_CHANGES" ]; then
            echo "type=version" >> $GITHUB_OUTPUT
            echo "has-code=true" >> $GITHUB_OUTPUT
            echo "🔨 Detected CODE changes"
          elif [ -n "$SETTINGS_CHANGES" ]; then
            echo "type=settings" >> $GITHUB_OUTPUT
            echo "has-settings=true" >> $GITHUB_OUTPUT
            echo "⚙️  Detected SETTINGS changes"
          else
            echo "type=none" >> $GITHUB_OUTPUT
            echo "ℹ️  No relevant changes"
          fi

  # Job condicional: Build (solo para código)
  build:
    needs: detect-change-type
    if: needs.detect-change-type.outputs.change-type == 'version'
    runs-on: ubuntu-latest
    steps:
      - name: Build Docker image
        run: |
          echo "🔨 Building Docker image..."
          # ... build steps
      
      - name: Run unit tests
        run: |
          echo "🧪 Running unit tests..."
          # ... test steps
      
      - name: Push to ECR
        run: |
          echo "📦 Pushing to ECR..."
          # ... push steps

  # Job condicional: Update GitOps
  update-gitops:
    needs: [detect-change-type, build]
    if: always() && needs.detect-change-type.outputs.change-type != 'none'
    runs-on: ubuntu-latest
    steps:
      - name: Update version.yaml
        if: needs.detect-change-type.outputs.change-type == 'version'
        run: |
          echo "📝 Updating version.yaml..."
          # Update image tag
      
      - name: Trigger appropriate workflow
        run: |
          CHANGE_TYPE="${{ needs.detect-change-type.outputs.change-type }}"
          
          if [ "$CHANGE_TYPE" == "version" ]; then
            echo "🚀 Triggering FULL promotion workflow"
            argo submit --from workflowtemplate/promote-version-change \
              --parameter app-name=$APP_NAME \
              --parameter change-type=version
          elif [ "$CHANGE_TYPE" == "settings" ]; then
            echo "⚡ Triggering LIGHTWEIGHT promotion workflow"
            argo submit --from workflowtemplate/promote-settings-change \
              --parameter app-name=$APP_NAME \
              --parameter change-type=settings
          fi
```

---

## 📋 Matriz de Decisión

### ¿Qué workflow usar?

| Cambio | Archivos | Workflow | Tiempo |
|--------|----------|----------|--------|
| Nuevo feature | `src/**` | Version (Full) | 15-20 min |
| Bug fix | `src/**` | Version (Full) | 15-20 min |
| Dependency update | `package.json` | Version (Full) | 15-20 min |
| Dockerfile update | `Dockerfile` | Version (Full) | 15-20 min |
| Aumentar réplicas | `settings.yaml` | Settings (Light) | 2-5 min |
| Cambiar CPU/memory | `settings.yaml` | Settings (Light) | 2-5 min |
| Feature flag | `settings.yaml` | Settings (Light) | 2-5 min |
| Env variable | `settings.yaml` | Settings (Light) | 2-5 min |
| Timeout config | `settings.yaml` | Settings (Light) | 2-5 min |
| Log level | `settings.yaml` | Settings (Light) | 2-5 min |

---

## 🎯 Beneficios

### Para Cambios de Settings

✅ **Velocidad**: 2-5 min vs 15-20 min (75% más rápido)
✅ **Simplicidad**: Sin build, sin tests complejos
✅ **Frecuencia**: Permite ajustes rápidos en producción
✅ **Costo**: Menos recursos de CI/CD
✅ **Rollback**: Más rápido (solo config)

### Para Cambios de Version

✅ **Seguridad**: Testing completo antes de prod
✅ **Calidad**: Detecta bugs antes de desplegar
✅ **Confianza**: Proceso robusto y probado
✅ **Trazabilidad**: Historial completo de cambios

---

## 🔐 Políticas por Tier

### Tier 1 (Critical)

| Cambio | Proceso |
|--------|---------|
| **Version** | Full workflow + manual approval prod |
| **Settings** | Lightweight + manual approval prod |

### Tier 2 (Normal)

| Cambio | Proceso |
|--------|---------|
| **Version** | Full workflow + auto-promote staging |
| **Settings** | Lightweight + auto-promote all |

### Tier 3 (Low Priority)

| Cambio | Proceso |
|--------|---------|
| **Version** | Full workflow + auto-promote all |
| **Settings** | Lightweight + auto-promote all |

---

## 📊 Métricas

### Antes (Sin Diferenciación)

```
Cambios de settings: 15-20 min
Cambios de código:   15-20 min
Total tiempo/día:    ~300 min (20 cambios)
```

### Después (Con Diferenciación)

```
Cambios de settings: 2-5 min (60% de cambios)
Cambios de código:   15-20 min (40% de cambios)
Total tiempo/día:    ~150 min (20 cambios)
Ahorro:              50% de tiempo
```

---

## 🚀 Implementación

### Paso 1: Separar Archivos

```bash
# Migrar de values.yaml único a version.yaml + settings.yaml
cd gitops-apps/values/dev/my-app

# Extraer version info
yq eval '.image' values.yaml > version.yaml

# Extraer settings
yq eval 'del(.image)' values.yaml > settings.yaml
```

### Paso 2: Actualizar ApplicationSet

```yaml
# Cargar ambos archivos
valueFiles:
  - .../version.yaml    # Actualizado por CI/CD
  - .../settings.yaml   # Actualizado por PR manual
```

### Paso 3: Crear Workflows

```bash
# Aplicar workflows
kubectl apply -f workflows/promote-version-change.yaml
kubectl apply -f workflows/promote-settings-change.yaml
```

### Paso 4: Actualizar CI/CD

```bash
# Actualizar GitHub Actions
cp .github/workflows/ci-smart.yaml .github/workflows/ci.yaml
```

---

## 📝 Ejemplo Completo

### Escenario 1: Cambio de Código

```bash
# Developer hace cambio en código
git commit -m "feat: add new feature"
git push origin main

# CI detecta: change-type=version
# ↓
# Build Docker image (5 min)
# ↓
# Run unit tests (2 min)
# ↓
# Push to ECR (1 min)
# ↓
# Update version.yaml
# ↓
# Trigger full workflow
# ↓
# Smoke tests (2 min)
# ↓
# Promote to staging (1 min)
# ↓
# E2E tests (5 min)
# ↓
# Notify team
#
# Total: 16 minutos
```

### Escenario 2: Cambio de Settings

```bash
# Developer hace PR para aumentar réplicas
# PR: "chore: increase replicas to 5"
# Merge to main

# CI detecta: change-type=settings
# ↓
# ArgoCD sync (30 seg)
# ↓
# Trigger lightweight workflow
# ↓
# Basic health check (30 seg)
# ↓
# Auto-promote to staging (30 seg)
# ↓
# Notify team
#
# Total: 2 minutos
```

---

## 🎓 Best Practices

1. **Separación Clara**: Mantén version.yaml y settings.yaml separados
2. **Automatización**: Detecta automáticamente el tipo de cambio
3. **Documentación**: Documenta qué va en cada archivo
4. **Validación**: Valida settings.yaml con JSON Schema
5. **Rollback**: Mantén historial de ambos archivos
6. **Monitoreo**: Trackea métricas por tipo de cambio

---

## 🔗 Referencias

- [Version YAML Template](../examples/hybrid-enterprise-template/gitops-structure/values/dev/$%7B%7B%20values.name%20%7D%7D/version.yaml)
- [Settings YAML Template](../examples/hybrid-enterprise-template/gitops-structure/values/dev/$%7B%7B%20values.name%20%7D%7D/settings.yaml)
- [Smart CI Workflow](../examples/hybrid-enterprise-template/content/.github/workflows/ci-smart.yaml)
