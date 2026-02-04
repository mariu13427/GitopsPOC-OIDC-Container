# Estrategia Testing para 1000+ Aplicaciones

## 🎯 Contexto: Escala Enterprise

Con **1000+ aplicaciones**, la clave es **consistencia operacional** sin sacrificar velocidad.

**Tu idea es excelente**: Diferenciar entre:
- **Cambios Mínimos** → Post-Sync Hooks (rápido)
- **Cambios Completos** → Argo Workflows (exhaustivo)

---

## 📊 Recomendación: Estrategia Híbrida Clasificada

```mermaid
graph TD
    Change["Git Change Detected"]
    Analyze["Analyzer:<br/>¿Qué cambió?"]
    
    Micro["CAMBIO MÍNIMO<br/>├─ version.yaml actualizado<br/>├─ ConfigMap actualizado<br/>└─ Envvar editada"]
    Minor["CAMBIO MENOR<br/>├─ settings.yaml actualizado<br/>└─ Replicas modificadas"]
    Major["CAMBIO MAYOR<br/>├─ Dependencias nuevas<br/>├─ BD schema cambió<br/>└─ Secretos críticos"]
    
    PostSync1["PostSync Hook<br/>(5 min, bloquea)<br/>├─ Health Check<br/>└─ Integration Tests"]
    
    Workflow2["Argo Workflow<br/>(15 min, async)<br/>├─ Setup<br/>├─ Acceptance<br/>└─ Performance"]
    
    Workflow3["Argo Workflow<br/>(30 min, async)<br/>├─ Full Setup<br/>├─ Acceptance<br/>├─ Performance<br/>├─ E2E<br/>└─ Security Deep"]
    
    Approve["Manual Approval"]
    Deploy["Deploy"]
    
    Change --> Analyze
    Analyze --> Micro
    Analyze --> Minor
    Analyze --> Major
    
    Micro --> PostSync1
    Minor --> Workflow2
    Major --> Approve
    Major --> Workflow3
    
    PostSync1 -->|Pass| Deploy
    PostSync1 -->|Fail| Rollback["Rollback"]
    
    Workflow2 -->|Pass| Deploy
    Workflow3 -->|Pass| Deploy
    
    style Micro fill:#C8E6C9
    style Minor fill:#FFE4B5
    style Major fill:#FFCCBC
    style PostSync1 fill:#B3E5FC
    style Workflow2 fill:#FFE4B5
    style Workflow3 fill:#FFCCBC
```

---

## 🔍 Clasificación Automática de Cambios

### Script de Análisis (Python)

```python
#!/usr/bin/env python3
"""
Analyzer: Clasifica el tipo de cambio y recomienda testing strategy
Ejecutable desde CI o webhook
"""

import json
import sys
from pathlib import Path
from typing import List, Tuple

class ChangeAnalyzer:
    def __init__(self, base_commit: str, head_commit: str):
        self.base = base_commit
        self.head = head_commit
    
    def get_changed_files(self) -> List[str]:
        """Obtener archivos modificados"""
        import subprocess
        result = subprocess.run(
            ["git", "diff", "--name-only", f"{self.base}...{self.head}"],
            capture_output=True, text=True
        )
        return result.stdout.strip().split('\n')
    
    def classify_change(self) -> Tuple[str, dict]:
        """
        Clasificar el tipo de cambio
        Retorna: (classification, metadata)
        """
        files = self.get_changed_files()
        metadata = {
            "files_changed": len(files),
            "files": files,
            "patterns": [],
        }
        
        # Contar cambios por tipo
        version_changes = sum(1 for f in files if 'version.yaml' in f)
        settings_changes = sum(1 for f in files if 'settings.yaml' in f)
        helm_changes = sum(1 for f in files if f.endswith('.yaml') and 'helm' in f)
        db_changes = sum(1 for f in files if 'migration' in f or 'schema' in f)
        secret_changes = sum(1 for f in files if 'secret' in f)
        
        # Lógica de clasificación
        if secret_changes > 0 or db_changes > 0:
            metadata["patterns"].append("critical_changes")
            return "MAJOR", metadata
        
        if helm_changes > 3 or settings_changes > 5:
            metadata["patterns"].append("infrastructure_changes")
            return "MAJOR", metadata
        
        if settings_changes > 0:
            metadata["patterns"].append("config_changes")
            return "MINOR", metadata
        
        if version_changes > 0 and len(files) == 1:
            metadata["patterns"].append("version_only")
            return "MICRO", metadata
        
        # Por defecto
        return "MINOR", metadata
    
    def recommend_strategy(self) -> dict:
        """Recomendar strategy de testing basado en cambios"""
        classification, metadata = self.classify_change()
        
        strategies = {
            "MICRO": {
                "test_type": "post_sync_hooks",
                "tests": ["health_check", "integration_tests"],
                "timeout": 300,  # 5 min
                "blocks_deploy": True,
                "description": "Cambio mínimo: solo imagen. Tests rápidos."
            },
            "MINOR": {
                "test_type": "argo_workflow",
                "tests": ["setup", "acceptance_tests", "performance_tests"],
                "timeout": 900,  # 15 min
                "blocks_deploy": False,  # Async
                "description": "Cambio de configuración. Tests intermedios."
            },
            "MAJOR": {
                "test_type": "argo_workflow_full",
                "tests": ["setup", "acceptance_tests", "performance_tests", "e2e_tests", "security_deep_scan"],
                "timeout": 1800,  # 30 min
                "blocks_deploy": False,  # Async
                "requires_approval": True,
                "description": "Cambio mayor. Tests exhaustivos + aprobación manual."
            }
        }
        
        result = strategies[classification]
        result["classification"] = classification
        result["metadata"] = metadata
        
        return result

# Uso en CI
if __name__ == "__main__":
    base = sys.argv[1] if len(sys.argv) > 1 else "HEAD~1"
    head = sys.argv[2] if len(sys.argv) > 2 else "HEAD"
    
    analyzer = ChangeAnalyzer(base, head)
    strategy = analyzer.recommend_strategy()
    
    # Output para usarlo en GitHub Actions
    print(json.dumps(strategy, indent=2))
    
    # Output también como env vars
    print(f"CHANGE_CLASSIFICATION={strategy['classification']}")
    print(f"TEST_TYPE={strategy['test_type']}")
```

---

## 🛠 Implementación: GitHub Actions + Clasificación

### `.github/workflows/classify-and-test.yaml`

```yaml
name: Classify Changes & Route Testing

on:
  push:
    branches: [ main ]
    paths:
      - 'environments/**'
      - 'helm/**'

jobs:
  classify:
    name: Classify Change Type
    runs-on: ubuntu-latest
    outputs:
      classification: ${{ steps.analyze.outputs.classification }}
      test_type: ${{ steps.analyze.outputs.test_type }}
      metadata: ${{ steps.analyze.outputs.metadata }}
    
    steps:
      - uses: actions/checkout@v3
        with:
          fetch-depth: 0
      
      - name: Analyze Changes
        id: analyze
        run: |
          python3 .github/scripts/change_analyzer.py HEAD~1 HEAD > /tmp/strategy.json
          
          # Parse JSON y set outputs
          CLASSIFICATION=$(jq -r '.classification' /tmp/strategy.json)
          TEST_TYPE=$(jq -r '.test_type' /tmp/strategy.json)
          
          echo "classification=$CLASSIFICATION" >> $GITHUB_OUTPUT
          echo "test_type=$TEST_TYPE" >> $GITHUB_OUTPUT
          echo "metadata=$(cat /tmp/strategy.json | jq -c '.metadata')" >> $GITHUB_OUTPUT
          
          echo "📊 Change Classification: $CLASSIFICATION"
          echo "🧪 Testing Strategy: $TEST_TYPE"
          cat /tmp/strategy.json

  # RUTA 1: Post-Sync Hooks (MICRO changes)
  post-sync-gates:
    name: Quick Gates (Post-Sync Hooks)
    needs: classify
    if: needs.classify.outputs.classification == 'MICRO'
    runs-on: ubuntu-latest
    
    steps:
      - run: echo "✓ MICRO change detected - Using fast Post-Sync Hooks"
      - run: echo "Classification: ${{ needs.classify.outputs.classification }}"

  # RUTA 2: Argo Workflows (MINOR changes)
  minor-workflow:
    name: Route to Argo Workflow (MINOR)
    needs: classify
    if: needs.classify.outputs.classification == 'MINOR'
    runs-on: ubuntu-latest
    
    steps:
      - run: echo "⚠️  MINOR change detected - Dispatching Argo Workflow"
      - name: Trigger Argo Workflow
        run: |
          argo submit \
            --from wftmpl/minor-tests \
            --param classification=minor \
            --param commit-sha=${{ github.sha }}

  # RUTA 3: Argo Workflows Full + Aprobación (MAJOR changes)
  major-workflow:
    name: Route to Argo Workflow (MAJOR)
    needs: classify
    if: needs.classify.outputs.classification == 'MAJOR'
    runs-on: ubuntu-latest
    environment: major-change-approval  # GitHub Environment para aprobación
    
    steps:
      - run: echo "🚨 MAJOR change detected - Requires approval"
      - name: Trigger Comprehensive Argo Workflow
        run: |
          argo submit \
            --from wftmpl/major-tests \
            --param classification=major \
            --param requires-approval=true \
            --param commit-sha=${{ github.sha }}
      - name: Notify Slack for Approval
        run: |
          curl -X POST $SLACK_WEBHOOK \
            -d '{
              "text": "🚨 Major change in prod - Manual approval required",
              "attachments": [{
                "color": "danger",
                "fields": [{"title": "Commit", "value": "${{ github.sha }}", "short": true}]
              }]
            }'
```

---

## 🏗 Configuración de ArgoCD Apps (1000+ apps)

### AppSet Controller con Clasificación

```yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: payment-services
  namespace: argocd
spec:
  generators:
  - git:
      repoURL: https://github.com/my-company/payment-service-config.git
      revision: HEAD
      directories:
      - path: environments/prod/*/
      
  template:
    metadata:
      name: '{{path[2]}}-{{cluster}}'
    
    spec:
      source:
        repoURL: https://github.com/my-company/payment-service-config.git
        path: '{{path}}'
        
      destination:
        server: '{{cluster}}'
        namespace: '{{namespace}}'
      
      # Post-Sync Hooks SIEMPRE incluidos (para MICRO changes)
      syncHooks:
      - name: fast-gates
        type: Helm
        phases: [PostSync]
        failurePolicy: abort
        template: |
          apiVersion: batch/v1
          kind: Job
          metadata:
            name: fast-gates-{{ randAlphaNum 5 | lower }}
          spec:
            template:
              spec:
                containers:
                - name: tests
                  image: curlimages/curl:latest
                  command:
                    - /bin/sh
                    - -c
                    - |
                      set -e
                      # Health check
                      curl -f http://{{path[2]}}:8080/health
                      # Quick integration test
                      curl -f http://{{path[2]}}:8080/api/status
                      exit 0
              restartPolicy: Never
      
      # Dispatch Argo Workflow para MINOR/MAJOR changes
      # (Via webhook o evento externo)
```

---

## 🔄 Flujo Completo para 1000+ Apps

### Scenario 1: Cambio Mínimo (Versión de imagen)

```
Developer commit version.yaml
  ↓
GitHub Actions (Classify): MICRO
  ↓
CI: Build → Push image
  ↓
Update version.yaml
  ↓
ArgoCD: Detect change
  ↓
PostSync Hook (5 min, bloquea):
  ├─ Health Check ✅
  └─ Integration Tests ✅
  ↓
✅ App HEALTHY - Deploy complete
```

**Tiempo total**: ~5-10 minutos

---

### Scenario 2: Cambio de Configuración (settings.yaml)

```
Developer commit settings.yaml
  ↓
GitHub Actions (Classify): MINOR
  ↓
Dispatch Argo Workflow (async)
  ↓
PostSync Hook (5 min, rápido):
  ├─ Health Check ✅
  └─ Integration Tests ✅
  ↓
✅ App HEALTHY - Deploy start
  ↓
[ASYNC] Argo Workflow (15 min):
  ├─ Setup test data
  ├─ Acceptance tests
  └─ Performance tests
  ↓
📊 Report generated (Slack notification)
```

**Tiempo para deploy**: ~5 minutos
**Tiempo para reporte completo**: ~15 minutos (async)

---

### Scenario 3: Cambio Mayor (DB schema, nuevas dependencias)

```
Developer commit migration + dependencies
  ↓
GitHub Actions (Classify): MAJOR
  ↓
🚨 Manual Approval Environment
  ↓
Ops team: Review + Approve
  ↓
Dispatch Argo Workflow (full)
  ↓
PostSync Hook (5 min, rápido):
  ├─ Health Check ✅
  └─ Integration Tests ✅
  ↓
✅ App HEALTHY - Deploy start
  ↓
[ASYNC] Comprehensive Argo Workflow (30 min):
  ├─ Full DB setup + migrations
  ├─ Seed test data
  ├─ Acceptance tests
  ├─ Performance tests
  ├─ E2E tests
  ├─ Security deep scan
  └─ Manual UAT window (si requiere)
  ↓
📊 Detailed report + Approval for production
```

**Tiempo para deploy**: ~5 minutos (dev/staging)
**Tiempo para reporte completo**: ~30 minutos
**Aprobación manual**: Requerida antes de prod

---

## 📈 Escalabilidad Operacional

### Métricas para 1000+ Apps

| Métrica | Target | Beneficio |
|---------|--------|-----------|
| **MICRO changes** | 80% | Deploy en 5 min, sin espera |
| **MINOR changes** | 15% | Deploy en 5 min + async tests |
| **MAJOR changes** | 5% | Deploy en 5 min + aprobación |
| **Avg deploy time** | < 5 min | Feedback rápido |
| **Avg full test time** | 15-30 min | Thorough pero async |

### Governance por Clasificación

```yaml
# ArgoCD AppProject con políticas por tipo de cambio
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: payment-services
spec:
  destinations:
  - namespace: '*'
    server: '*'
  
  sourceRepos:
  - https://github.com/my-company/*
  
  # Políticas
  signatureKeys:
  - keyID: key-1
  
  # MICRO: Sin aprobación
  # MINOR: Sync automático en dev, manual en prod
  # MAJOR: Sync manual + aprobación
```

---

## 🎯 Recomendación Final para 1000+ Apps

| Dimensión | Recomendación |
|-----------|---|
| **Testing Strategy** | Híbrido clasificado (MICRO/MINOR/MAJOR) |
| **MICRO Changes** | Post-Sync Hooks (5 min, bloquea) |
| **MINOR Changes** | Argo Workflow (15 min, async) |
| **MAJOR Changes** | Argo Workflow Full (30 min, async) + Aprobación manual |
| **Escalabilidad** | Python analyzer + GitHub Actions routing |
| **Governance** | AppProject con políticas por tipo |
| **Visibility** | Clasificación + Testing metrics en dashboard |

**Ventajas:**
- ✅ 80% de cambios en 5 minutos (MICRO)
- ✅ Tests exhaustivos sin bloquear deploy
- ✅ Aprobación manual para cambios críticos
- ✅ Escalable a 1000+ aplicaciones
- ✅ Consistencia operacional
- ✅ Automatización máxima sin perder control
