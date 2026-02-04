# Clasificación de Cambios por Riesgo de Negocio (Corrección)

## ⚠️ Aclaración: El Riesgo Real

Tenías razón en cuestionar. Mi clasificación anterior era **incorrecta**.

**Riesgo real de negocio:**

| Cambio | Riesgo | Impacto | Requiere Testing |
|--------|--------|--------|---|
| **Imagen nueva (código)** | ⛔ ALTO | Lógica de negocio cambia | ✅ E2E + Performance + Security |
| **Replicas/CPU/Memory** | ✅ BAJO | Solo capacidad/performance | ⚠️ Health + Integration |
| **ConfigMap/Settings** | 🟡 MEDIO | Comportamiento, no lógica | ⚠️ Integration + Acceptance |
| **Secrets/RBAC** | ⛔ ALTO | Seguridad crítica | ✅ Security + Acceptance |

---

## 📋 Reclasificación Correcta

### MICRO: Cambios de Infraestructura (Bajo Riesgo)
```
├─ version.yaml INALTERADO
├─ CPU/Memory aumentados/disminuidos
├─ Replicas modificadas (HPA thresholds)
├─ Timeouts ajustados
└─ Storage requests modificados
```

**Impacto**: Solo performance/capacidad, NO código
**Testing**: ✅ Post-Sync Hooks (5 min)
- Health check
- Connection tests

**Timeout**: 5 minutos
**Bloquea deploy**: SÍ (si falla)

---

### MINOR: Cambios de Configuración (Riesgo Medio)
```
├─ settings.yaml modificado
├─ Feature flags nuevos/deshabilitados
├─ Timeouts de lógica de negocio
├─ ConfigMaps de aplicación
└─ Database connection strings (sin migration)
```

**Impacto**: Comportamiento de app, pero no cambio de código
**Testing**: ⚠️ Argo Workflows (15 min)
- Setup + seed data
- Acceptance tests (BDD)
- Integration tests
- Basic performance

**Timeout**: 15 minutos
**Bloquea deploy**: NO (async)

---

### MAJOR: Cambios de Código y Estructura (Riesgo Alto) ⛔
```
├─ version.yaml CAMBIÓ (imagen nueva)
├─ Migraciones de BD
├─ Nuevas dependencias
├─ Cambios en secrets/RBAC críticos
├─ Schema de BD alterado
└─ APIs removidas/modificadas
```

**Impacto**: Código nuevo, infraestructura crítica, riesgo de quiebre
**Testing**: ✅ Argo Workflows Full (30 min) + Aprobación
- Full DB setup + migrations
- Seed test data
- Acceptance tests (BDD)
- Performance tests (k6)
- E2E tests (Playwright)
- Security deep scan
- Manual UAT window

**Timeout**: 30 minutos
**Bloquea deploy**: NO (async)
**Requiere**: Aprobación manual antes de prod

---

## 🔍 Script de Análisis Corregido

```python
#!/usr/bin/env python3
"""
ChangeAnalyzer: Clasificación por riesgo de negocio
(CORREGIDO: version.yaml = MAJOR)
"""

class ChangeAnalyzer:
    def classify_change(self) -> Tuple[str, dict]:
        """
        Clasificación por RIESGO DE NEGOCIO
        """
        files = self.get_changed_files()
        
        # Detectar cambios peligrosos PRIMERO
        version_changes = [f for f in files if 'version.yaml' in f]
        migration_changes = [f for f in files if 'migration' in f or 'schema' in f]
        secret_changes = [f for f in files if 'secret' in f or 'rbac' in f]
        dependency_changes = [f for f in files if 'requirements.txt' in f or 'package.json' in f or 'Gemfile' in f]
        
        # MAJOR: Código o estructura crítica cambió
        if version_changes or migration_changes or secret_changes or dependency_changes:
            return "MAJOR", {
                "reason": "Code or critical infrastructure changed",
                "version_changes": len(version_changes),
                "migration_changes": len(migration_changes),
                "secret_changes": len(secret_changes),
                "dependency_changes": len(dependency_changes),
            }
        
        # MINOR: Configuración de aplicación cambió
        settings_changes = [f for f in files if 'settings.yaml' in f]
        config_changes = [f for f in files if 'configmap' in f]
        feature_flag_changes = [f for f in files if 'feature' in f]
        
        if settings_changes or config_changes or feature_flag_changes:
            return "MINOR", {
                "reason": "Application configuration changed",
                "settings_changes": len(settings_changes),
                "config_changes": len(config_changes),
                "feature_flag_changes": len(feature_flag_changes),
            }
        
        # MICRO: Solo infraestructura/capacidad
        replica_changes = [f for f in files if 'hpa' in f or 'autoscale' in f]
        resource_changes = [f for f in files if 'resources' in f or 'limits' in f or 'requests' in f]
        timeout_changes = [f for f in files if 'timeout' in f]
        storage_changes = [f for f in files if 'storage' in f or 'pvc' in f]
        
        if replica_changes or resource_changes or timeout_changes or storage_changes:
            return "MICRO", {
                "reason": "Infrastructure/capacity changes only",
                "replica_changes": len(replica_changes),
                "resource_changes": len(resource_changes),
                "timeout_changes": len(timeout_changes),
                "storage_changes": len(storage_changes),
            }
        
        # Por defecto: ser conservador
        return "MINOR", {"reason": "Unknown pattern, defaulting to conservative"}
```

---

## 📊 Tabla de Decisión Corregida

| Escenario | Cambio | Clasificación | Testing | Tiempo | Bloquea |
|-----------|--------|---|---|---|---|
| "Aumentar replicas de 2 a 5" | HPA modificado | MICRO | Health | 5 min | ✅ |
| "Bajar CPU de 500m a 200m" | Resource limit | MICRO | Health | 5 min | ✅ |
| "Cambiar BD connection timeout de 5s a 10s" | ConfigMap | MINOR | Acceptance | 15 min | ❌ |
| "Habilitar feature flag nuevo" | settings.yaml | MINOR | Acceptance + Integration | 15 min | ❌ |
| **"Versión de imagen: v1.2.0 → v1.3.0"** | **version.yaml** | **MAJOR** | **E2E + Performance + Security** | **30 min** | ❌ + Aprobación |
| "Nueva migración de BD" | migration file | MAJOR | E2E + Security | 30 min | ❌ + Aprobación |

---

## 🎯 Flujo Correcto para Tu Caso

### Scenario A: Incremento de Replicas (MICRO)

```
Developer modifica HPA (2 → 5 replicas)
  ↓
Git Diff detecta: "replicas:"
  ↓
Analyzer: MICRO (infra only)
  ↓
PostSync Hook (5 min, bloquea):
  ├─ Health check
  ├─ Connection test
  └─ Basic load endpoint
  ↓
✅ Deploy successful
✅ User sees results in < 10 min
```

---

### Scenario B: Cambio de ConfigMap (MINOR)

```
Developer modifica settings.yaml
  ↓
Analyzer: MINOR (app config)
  ↓
PostSync Hook (5 min):
  ├─ Health check
  └─ Connection test
  ↓
✅ Deploy starts immediately
  ↓
[ASYNC] Argo Workflow (15 min):
  ├─ Seed test data
  ├─ Acceptance tests (validar comportamiento)
  └─ Integration tests
  ↓
📊 Slack notification con resultados
```

**Usuario ve**: Deploy en 5 min, tests en background

---

### Scenario C: Versión de Imagen Nueva (MAJOR) ⛔

```
Developer pushea código nuevo → CI builds → Image v1.3.0
  ↓
Git Diff detecta: "tag: v1.2.0" → "tag: v1.3.0"
  ↓
Analyzer: MAJOR (code changed!)
  ↓
🚨 Classification: MAJOR - Requires full testing
  ↓
GitHub Environment: "Require approval"
  ↓
PostSync Hook (5 min):
  ├─ Health check
  └─ Connection test
  ↓
✅ Deploy starts to Dev immediately (expedited)
  ↓
[ASYNC] Comprehensive Argo Workflow (30 min):
  ├─ Full DB setup + migrations (por si acaso)
  ├─ Seed realistic test data
  ├─ Acceptance tests (BDD - flujos críticos)
  ├─ Integration tests (APIs, colas, etc)
  ├─ Performance tests (k6 - latencia, throughput)
  ├─ E2E tests (Playwright - UI flows)
  ├─ Security deep scan (trivy, SAST)
  └─ Logs para auditoría
  ↓
If Staging: Auto-deploy si tests pasan
If Production: REQUIERE APROBACIÓN MANUAL + tests exitosos
  ↓
📊 Detailed report + risk assessment
```

**Usuario ve**: Deploy en 5 min, pero deploy a Prod bloqueado hasta que pasen E2E/Performance

---

## 💾 GitHub Actions Routing Corregido

```yaml
name: Classify & Route Testing

on:
  push:
    branches: [ main ]

jobs:
  classify:
    name: Classify by Risk
    runs-on: ubuntu-latest
    outputs:
      classification: ${{ steps.analyze.outputs.classification }}
    steps:
      - uses: actions/checkout@v3
        with:
          fetch-depth: 0
      
      - name: Analyze Risk
        id: analyze
        run: |
          python3 .github/scripts/change_analyzer.py HEAD~1 HEAD > /tmp/analysis.json
          CLASSIFICATION=$(jq -r '.classification' /tmp/analysis.json)
          echo "classification=$CLASSIFICATION" >> $GITHUB_OUTPUT
          
          echo "🔍 Change Risk Analysis:"
          cat /tmp/analysis.json

  # MICRO: Solo capacidad (replicas, CPU)
  # Post-Sync Hooks en 5 min
  micro-route:
    name: Infrastructure Only (MICRO)
    needs: classify
    if: needs.classify.outputs.classification == 'MICRO'
    runs-on: ubuntu-latest
    steps:
      - run: echo "✅ MICRO: Infrastructure changes only"
      - run: echo "⏱️  Post-Sync Hooks will validate in 5 min"

  # MINOR: Config changes
  # Argo Workflows en 15 min (async)
  minor-route:
    name: Configuration Changes (MINOR)
    needs: classify
    if: needs.classify.outputs.classification == 'MINOR'
    runs-on: ubuntu-latest
    steps:
      - run: echo "⚠️  MINOR: App configuration changed"
      - run: echo "🧪 Argo Workflow will run acceptance tests (15 min, async)"

  # MAJOR: Code or critical infra
  # Argo Workflows Full (30 min) + Aprobación
  major-route:
    name: Code/Critical Infrastructure (MAJOR)
    needs: classify
    if: needs.classify.outputs.classification == 'MAJOR'
    runs-on: ubuntu-latest
    environment: major-change-approval  # APROBACIÓN REQUERIDA
    steps:
      - run: echo "🚨 MAJOR: Code or critical infrastructure changed"
      - run: echo "📋 This requires manual approval for production"
      - run: echo "🧪 Full test suite will run (E2E, Performance, Security)"
      - name: Trigger Full Argo Workflow
        run: |
          argo submit \
            --from wftmpl/major-full-tests \
            --param classification=major \
            --param commit-sha=${{ github.sha }}
      - name: Notify Slack - Manual Review Required
        run: |
          curl -X POST $SLACK_WEBHOOK \
            -d '{
              "text": "🚨 Major change detected - Code or critical infra modified",
              "attachments": [{
                "color": "danger",
                "fields": [
                  {"title": "Commit", "value": "${{ github.sha }}", "short": true},
                  {"title": "Risk Level", "value": "MAJOR", "short": true},
                  {"title": "Required Tests", "value": "E2E + Performance + Security", "short": false}
                ]
              }]
            }'
```

---

## 🎯 Mapeo Final (Lo que tu negocio necesita)

```
┌─────────────────────────────────────────────────────────┐
│ RIESGO: ¿Afecta el CÓDIGO/LÓGICA de negocio?          │
└─────────────────────────────────────────────────────────┘

NO: Solo capacidad/performance
  └─→ MICRO (Post-Sync, 5 min)
      ├─ Health check
      └─ Connection test

NO: Pero sí el comportamiento/config
  └─→ MINOR (Argo, 15 min async)
      ├─ Acceptance tests
      ├─ Integration tests
      └─ Basic performance

SÍ: Versión de imagen nueva, DB migrations, nuevas APIs
  └─→ MAJOR (Argo Full, 30 min async + Aprobación)
      ├─ E2E tests (flujos de usuario)
      ├─ Performance tests (latencia, throughput)
      ├─ Security scan (vulnerabilidades)
      └─ Require manual approval for prod
```

**La diferencia clave:** 
- **version.yaml cambió** = Tu código cambió = Riesgo alto = MAJOR
- **replicas cambió** = Solo infraestructura = Riesgo bajo = MICRO

Esto tiene mucho más sentido desde una perspectiva de impacto de negocio.
