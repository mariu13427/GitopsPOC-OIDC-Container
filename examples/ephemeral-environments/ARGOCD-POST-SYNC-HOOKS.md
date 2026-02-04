# ArgoCD Post-Sync Hooks para Automatizar Testing

## 💡 La Observación: "¿Por Qué Workflows Separados Si Argo Puede Ejecutar Pruebas?"

Estás 100% en lo correcto. En lugar de tener workflows de GitHub Actions que ejecuten pruebas de forma desacoplada, puedes usar **ArgoCD Sync Hooks** para ejecutar las pruebas **directamente después** de que la aplicación se despliega.

## 📊 Comparación: Workflows vs Post-Sync Hooks

### ❌ Antes (Desacoplado - Más Complejo)
```
1. Commit to main
   ↓
2. GitHub Actions: Build + Push imagen
   ↓
3. GitHub Actions actualiza version.yaml
   ↓
4. ArgoCD Sync (Deploy aplicación)
   ↓
5. GitHub Actions: Trigger workflow "Run Tests"
   ↓
6. Tests ejecutan en paralelo (esperas que terminen)
   ↓
7. Si tests pasan → Trigger workflow "Promote to Staging"
```

**Problemas:**
- Tests se ejecutan por fuera de ArgoCD
- Si tests fallan, tienes que intervenir manualmente
- No hay trazabilidad clara en ArgoCD
- Múltiples sistemas orquestando el flujo

### ✅ Ahora (Acoplado en ArgoCD)
```
1. Commit to main
   ↓
2. GitHub Actions: Build + Push imagen + Update version.yaml
   ↓
3. ArgoCD Sync (Deploy aplicación)
   ↓
4. ArgoCD Post-Sync Hook: Ejecuta Tests (Job, Pods)
   ↓
5. Si tests pasan → ArgoCD marca "Healthy" y puede proseguir
   ↓
6. Si tests fallan → ArgoCD marca "Degraded" y bloquea promoción
   ↓
7. Siguiente paso (Promotion) se dispara automáticamente si está configurado
```

**Ventajas:**
- Todo en ArgoCD UI
- Trazabilidad completa (Logs del sync, logs de tests)
- Tests bloqueados a nivel de aplicación
- No necesitas múltiples sistemas

---

## 🛠 Implementación: Post-Sync Hooks en ArgoCD

### Paso 1: Crear un ConfigMap con script de tests

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: test-scripts
  namespace: payment-service
data:
  integration-tests.sh: |
    #!/bin/bash
    set -e
    
    echo "🧪 Running Integration Tests..."
    
    # Esperar a que el pod esté listo
    kubectl wait --for=condition=ready pod \
      -l app=payment-service \
      -n payment-service \
      --timeout=300s
    
    # Ejecutar tests contra el endpoint de la aplicación
    curl -f http://payment-service.payment-service.svc.cluster.local:8080/health || exit 1
    
    # Tests más complejos
    docker run --rm \
      --network host \
      -v /tests:/tests \
      postman/newman \
      run /tests/payment-service-postman-collection.json \
      --environment /tests/env-dev.json
    
    echo "✅ Integration Tests Passed"
  
  security-scan.sh: |
    #!/bin/bash
    set -e
    
    echo "🔒 Running Security Scan..."
    
    # Trivy scan de la imagen
    trivy image $(kubectl get deployment payment-service -o jsonpath='{.spec.template.spec.containers[0].image}')
    
    echo "✅ Security Scan Passed"
  
  performance-test.sh: |
    #!/bin/bash
    set -e
    
    echo "⚡ Running Performance Test..."
    
    # k6 load test
    k6 run /tests/performance-test.js \
      --vus 50 \
      --duration 1m
    
    echo "✅ Performance Test Passed"
```

### Paso 2: Definir Post-Sync Hooks en la Application

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: payment-service-dev
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://github.com/my-company/payment-service-config.git
    targetRevision: HEAD
    path: charts/payment-service
    helm:
      values: |
        image:
          tag: "sha-abc123"
  
  destination:
    server: https://kubernetes.default.svc
    namespace: payment-service
  
  syncPolicy:
    automated:
      prune: true
      selfHeal: true
    syncOptions:
      - CreateNamespace=true
  
  # 🎯 POST-SYNC HOOKS: Ejecutar pruebas después del deploy
  syncHooks:
    - name: integration-tests
      type: Helm
      phases:
        - PostSync
      # El hook BLOQUEA: Si falla, la aplicación se marca como Degraded
      failurePolicy: abort
      
      template: |
        apiVersion: batch/v1
        kind: Job
        metadata:
          name: integration-tests-{{ randAlphaNum 5 | lower }}
          namespace: payment-service
        spec:
          ttlSecondsAfterFinished: 300  # Limpiar job después de 5 minutos
          backoffLimit: 0  # No reintentar
          template:
            spec:
              serviceAccountName: test-runner
              containers:
              - name: tests
                image: curlimages/curl:latest
                command:
                  - /bin/sh
                  - -c
                  - |
                    set -e
                    echo "🧪 Integration Tests..."
                    
                    # Esperar a que esté listo
                    for i in {1..30}; do
                      if curl -f http://payment-service.payment-service.svc.cluster.local:8080/health; then
                        echo "✅ Service is ready"
                        break
                      fi
                      echo "Waiting... ($i/30)"
                      sleep 2
                    done
                    
                    # Test básico
                    curl -f http://payment-service.payment-service.svc.cluster.local:8080/api/payments || exit 1
                    
                    echo "✅ All tests passed"
              restartPolicy: Never
    
    - name: security-scan
      type: Helm
      phases:
        - PostSync
      failurePolicy: abort  # CRÍTICO: Si falla, bloquea la aplicación
      
      template: |
        apiVersion: batch/v1
        kind: Job
        metadata:
          name: security-scan-{{ randAlphaNum 5 | lower }}
          namespace: payment-service
        spec:
          ttlSecondsAfterFinished: 300
          backoffLimit: 0
          template:
            spec:
              serviceAccountName: test-runner
              containers:
              - name: trivy
                image: aquasec/trivy:latest
                command:
                  - trivy
                  - image
                  - "--severity"
                  - "HIGH,CRITICAL"
                  - "$(kubectl get deployment payment-service -o jsonpath='{.spec.template.spec.containers[0].image}')"
              restartPolicy: Never
```

### Paso 3: ServiceAccount para ejecutar tests

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: test-runner
  namespace: payment-service

---
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: test-runner
rules:
- apiGroups: [""]
  resources: ["pods", "pods/log"]
  verbs: ["get", "list", "watch"]
- apiGroups: ["batch"]
  resources: ["jobs"]
  verbs: ["get", "list", "watch"]

---
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRoleBinding
metadata:
  name: test-runner
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: test-runner
subjects:
- kind: ServiceAccount
  name: test-runner
  namespace: payment-service
```

---

## 🔄 Flujo Completo Simplificado

```mermaid
graph TD
    Commit["Developer commits to main"]
    CI["GitHub Actions: Build + Push"]
    UpdateConfig["Update version.yaml in config repo"]
    ArgoDet["ArgoCD detects change"]
    Deploy["ArgoCD Sync: Deploy pods"]
    PostSync["Post-Sync Hook 1: Integration Tests"]
    IfTests{"Tests pass?"}
    Success["✅ App marked HEALTHY"]
    Failed["❌ App marked DEGRADED<br/>Bloquea promoción"]
    Promote["Post-Sync Hook 2: Auto-promote to staging<br/>(opcional)"]
    
    Commit --> CI
    CI --> UpdateConfig
    UpdateConfig --> ArgoDet
    ArgoDet --> Deploy
    Deploy --> PostSync
    PostSync --> IfTests
    IfTests -->|YES| Success
    IfTests -->|NO| Failed
    Success --> Promote
    
    style PostSync fill:#FFE4B5
    style Success fill:#90EE90
    style Failed fill:#FF6B6B
```

---

## 🎯 Ventajas de Este Enfoque

| Aspecto | Workflows (GitHub Actions) | Post-Sync Hooks (ArgoCD) |
|--------|---------------------------|-------------------------|
| **Acoplamiento** | Desacoplado (múltiples sistemas) | Acoplado (Todo en ArgoCD) |
| **Trazabilidad** | Requiere mirar 2+ dashboards | Todo visible en ArgoCD UI |
| **Gatekeeping** | Manual o requiere lógica extra | Automático (Hook bloquea si falla) |
| **Tiempo** | El workflow se ejecuta después (delay) | Inmediato post-sync |
| **Cancelación** | Si falla, tienes que intervenir | Auto-marcado como Degraded |
| **Costo** | Ejecutores de GitHub Actions | Jobs de Kubernetes (local, más barato) |

---

## ⚠️ Consideraciones

1. **Post-Sync Hook vs Pre-Sync Hook**:
   - `PostSync`: Ejecuta DESPUÉS del deploy (para tests de aplicación viva)
   - `PreSync`: Ejecuta ANTES del deploy (para validaciones de manifiestos)

2. **failurePolicy**:
   - `abort`: Si falla, marca la app como Degraded ✅ (Recomendado)
   - `ignore`: Continúa aunque falle ❌ (Evita)

3. **Limpieza automática**:
   - `ttlSecondsAfterFinished: 300`: Kubernetes borra los Jobs después de 5 minutos

4. **Para Staging/Prod** con tests más complejos:
   - Puedes usar la misma idea pero con Jobs más robustos
   - O mantener workflows de GitHub Actions para tests muy pesados (PenTest, DAST) que corren en paralelo

---

## 🚀 Próximo Paso: Auto-Promoción con Hooks

Incluso podrías automatizar completamente la promoción con un segundo Post-Sync Hook que, si los tests pasan, automáticamente actualiza la próxima rama:

```yaml
- name: auto-promote-to-staging
  type: Helm
  phases:
    - PostSync
  failurePolicy: ignore  # No bloquea si falla (la promoción es opcional)
  
  template: |
    apiVersion: batch/v1
    kind: Job
    metadata:
      name: auto-promote-{{ randAlphaNum 5 | lower }}
    spec:
      template:
        spec:
          containers:
          - name: promote
            image: alpine/git:latest
            env:
            - name: GIT_TOKEN
              valueFrom:
                secretKeyRef:
                  name: github-token
                  key: token
            command:
              - /bin/sh
              - -c
              - |
                git clone https://github.com/my-company/payment-service-config.git
                cd payment-service-config
                cp environments/dev/version.yaml environments/staging/version.yaml
                git add environments/staging/version.yaml
                git commit -m "chore: auto-promote to staging"
                git push
          restartPolicy: Never
```

Esto es posible porque los tests validaron que todo funciona.
