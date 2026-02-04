# Integración de Pruebas (Aceptación, Performance, E2E) con ArgoCD Post-Sync Hooks

## 🎯 Reto: Múltiples Tipos de Tests, Un Pipeline

No todos los tests son iguales:

| Tipo | Duración | Bloquea? | Requiere datos? | Falla si... |
|------|----------|----------|---|---|
| **Integration** | 30s | ✅ Sí | No | API no responde |
| **Acceptance/UAT** | 2-5m | ✅ Sí | Sí (BD con datos) | Flujo de negocio falla |
| **Performance** | 5-10m | ❓ Depende | Sí (load data) | Latencia > 2s |
| **E2E** | 10-20m | ❓ Depende | Sí (full setup) | Validaciones fallan |
| **Security Scan** | 5-15m | ✅ Sí | No | Vulns críticas encontradas |

---

## 🏗 Arquitectura: Fases de Testing Progresivas

```mermaid
graph TD
    Sync["🔄 ArgoCD Sync<br/>Deploy pods"]
    
    Phase1["Phase 1: FAST<br/>5-10 min"]
    Health["✓ Health check<br/>30s"]
    Integration["✓ Integration tests<br/>1m"]
    Security["✓ Security scan<br/>3m"]
    
    Phase2["Phase 2: MEDIUM<br/>10-15 min"]
    Acceptance["✓ Acceptance tests<br/>5m"]
    
    Phase3["Phase 3: SLOW<br/>20-30 min<br/>(Optional, solo prod)"]
    Performance["⚠ Performance tests<br/>10m"]
    E2E["⚠ E2E tests<br/>20m"]
    
    GateKeep["Todos pasan?"]
    Healthy["✅ App HEALTHY"]
    Degraded["❌ App DEGRADED"]
    
    Sync --> Phase1
    Phase1 --> Health
    Health --> Integration
    Integration --> Security
    Security --> Phase2
    Phase2 --> Acceptance
    Acceptance --> GateKeep
    
    GateKeep -->|YES| Healthy
    GateKeep -->|NO| Degraded
    
    Healthy --> Phase3
    Phase3 --> Performance
    Performance --> E2E
    
    style Phase1 fill:#C8E6C9
    style Phase2 fill:#FFE4B5
    style Phase3 fill:#FFCCBC
    style Healthy fill:#90EE90
    style Degraded fill:#FF6B6B
```

---

## 🔧 Implementación: Multi-Phase Post-Sync Hooks

### Estrategia: Hooks Ordenados con Dependencias

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: payment-service-staging
  namespace: argocd
spec:
  source:
    repoURL: https://github.com/my-company/payment-service-config.git
    path: environments/staging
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
  
  syncHooks:
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # PHASE 1: FAST GATES (Bloquean si fallan)
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    
    - name: health-check
      type: Helm
      phases: [PostSync]
      failurePolicy: abort  # BLOQUEA
      template: |
        apiVersion: batch/v1
        kind: Job
        metadata:
          name: health-check-{{ randAlphaNum 5 | lower }}
          namespace: payment-service
        spec:
          ttlSecondsAfterFinished: 300
          backoffLimit: 0
          template:
            spec:
              containers:
              - name: health
                image: curlimages/curl:latest
                command:
                  - /bin/sh
                  - -c
                  - |
                    set -e
                    echo "🏥 Health Check..."
                    
                    # Esperar a que esté listo (máximo 5 minutos)
                    for i in {1..30}; do
                      if curl -f --connect-timeout 2 \
                        http://payment-service.payment-service.svc.cluster.local:8080/health; then
                        echo "✅ Service is healthy"
                        exit 0
                      fi
                      echo "⏳ Waiting... ($i/30)"
                      sleep 10
                    done
                    
                    echo "❌ Service did not become healthy"
                    exit 1
              restartPolicy: Never

    - name: integration-tests
      type: Helm
      phases: [PostSync]
      failurePolicy: abort  # BLOQUEA
      template: |
        apiVersion: batch/v1
        kind: Job
        metadata:
          name: integration-tests-{{ randAlphaNum 5 | lower }}
          namespace: payment-service
        spec:
          ttlSecondsAfterFinished: 300
          backoffLimit: 0
          template:
            spec:
              containers:
              - name: tests
                image: postman/newman:latest
                env:
                - name: SERVICE_URL
                  value: "http://payment-service.payment-service.svc.cluster.local:8080"
                command:
                  - /bin/sh
                  - -c
                  - |
                    set -e
                    echo "🧪 Integration Tests..."
                    
                    # Clonar colección de tests
                    git clone --depth 1 \
                      https://github.com/my-company/payment-service-tests.git /tests
                    
                    # Ejecutar con Newman
                    newman run /tests/postman/integration.json \
                      --environment /tests/postman/staging.json \
                      --reporters cli,json \
                      --reporter-json-export /tmp/integration-results.json
                    
                    echo "✅ Integration Tests Passed"
              restartPolicy: Never

    - name: security-scan
      type: Helm
      phases: [PostSync]
      failurePolicy: abort  # BLOQUEA si hay CRITICAL/HIGH
      template: |
        apiVersion: batch/v1
        kind: Job
        metadata:
          name: security-scan-{{ randAlphaNum 5 | lower }}
          namespace: payment-service
        spec:
          ttlSecondsAfterFinished: 600
          backoffLimit: 0
          template:
            spec:
              containers:
              - name: trivy
                image: aquasec/trivy:latest
                command:
                  - /bin/sh
                  - -c
                  - |
                    set -e
                    echo "🔒 Security Scan..."
                    
                    # Obtener imagen del deployment
                    IMAGE=$(kubectl get deployment payment-service \
                      -o jsonpath='{.spec.template.spec.containers[0].image}')
                    
                    echo "Scanning image: $IMAGE"
                    
                    # Scan: falla si hay CRITICAL
                    trivy image \
                      --severity CRITICAL \
                      --exit-code 1 \
                      "$IMAGE"
                    
                    echo "✅ No critical vulnerabilities found"
              restartPolicy: Never
              serviceAccountName: security-scanner

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # PHASE 2: ACCEPTANCE TESTS (Bloquean si fallan)
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    
    - name: acceptance-tests
      type: Helm
      phases: [PostSync]
      failurePolicy: abort  # BLOQUEA
      template: |
        apiVersion: batch/v1
        kind: Job
        metadata:
          name: acceptance-tests-{{ randAlphaNum 5 | lower }}
          namespace: payment-service
        spec:
          ttlSecondsAfterFinished: 300
          activeDeadlineSeconds: 600  # Máximo 10 minutos
          backoffLimit: 0
          template:
            spec:
              containers:
              - name: acceptance
                image: python:3.11-slim
                env:
                - name: SERVICE_URL
                  value: "http://payment-service.payment-service.svc.cluster.local:8080"
                - name: DB_HOST
                  valueFrom:
                    configMapKeyRef:
                      name: test-config
                      key: db_host
                - name: TEST_USER
                  valueFrom:
                    secretKeyRef:
                      name: test-credentials
                      key: username
                command:
                  - /bin/sh
                  - -c
                  - |
                    set -e
                    echo "🎯 Acceptance Tests (BDD)..."
                    
                    # Instalar pytest + BDD
                    pip install pytest behave requests --quiet
                    
                    # Clonar tests
                    git clone --depth 1 \
                      https://github.com/my-company/payment-service-tests.git /tests
                    
                    # Ejecutar con Behave (Gherkin/BDD)
                    cd /tests
                    behave features/payment_flows.feature \
                      --tags=@smoke,@regression \
                      --format json \
                      --outfile /tmp/acceptance-results.json
                    
                    echo "✅ Acceptance Tests Passed"
              restartPolicy: Never
              serviceAccountName: test-runner

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # PHASE 3: PERFORMANCE & E2E (No bloquean, solo informan)
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    
    - name: performance-tests
      type: Helm
      phases: [PostSync]
      failurePolicy: ignore  # NO BLOQUEA (solo warning)
      template: |
        apiVersion: batch/v1
        kind: Job
        metadata:
          name: performance-tests-{{ randAlphaNum 5 | lower }}
          namespace: payment-service
        spec:
          ttlSecondsAfterFinished: 300
          activeDeadlineSeconds: 1200  # 20 minutos máximo
          backoffLimit: 0
          template:
            spec:
              containers:
              - name: k6
                image: loadimpact/k6:latest
                env:
                - name: SERVICE_URL
                  value: "http://payment-service.payment-service.svc.cluster.local:8080"
                command:
                  - /bin/sh
                  - -c
                  - |
                    echo "⚡ Performance Tests (k6)..."
                    
                    # Crear script de carga
                    cat > /tmp/perf-test.js << 'EOF'
                    import http from 'k6/http';
                    import { check } from 'k6';
                    
                    export let options = {
                      vus: 50,           // 50 virtual users
                      duration: '5m',    // 5 minutos
                      thresholds: {
                        'http_req_duration': ['p(99)<2000'],  // p99 < 2 segundos
                        'http_req_failed': ['rate<0.1'],      // error rate < 10%
                      },
                    };
                    
                    export default function() {
                      let res = http.get(`${__ENV.SERVICE_URL}/api/payments`);
                      check(res, {
                        'status is 200': (r) => r.status === 200,
                        'duration < 2s': (r) => r.timings.duration < 2000,
                      });
                    }
                    EOF
                    
                    # Ejecutar test
                    k6 run /tmp/perf-test.js
                    
                    echo "⚠️  Performance metrics logged (warnings don't block deployment)"
              restartPolicy: Never

    - name: e2e-tests
      type: Helm
      phases: [PostSync]
      failurePolicy: ignore  # NO BLOQUEA
      template: |
        apiVersion: batch/v1
        kind: Job
        metadata:
          name: e2e-tests-{{ randAlphaNum 5 | lower }}
          namespace: payment-service
        spec:
          ttlSecondsAfterFinished: 300
          activeDeadlineSeconds: 1800  # 30 minutos máximo
          backoffLimit: 0
          template:
            spec:
              containers:
              - name: playwright
                image: mcr.microsoft.com/playwright:v1.40.0-focal
                env:
                - name: SERVICE_URL
                  value: "http://payment-service.payment-service.svc.cluster.local:8080"
                command:
                  - /bin/sh
                  - -c
                  - |
                    set -e
                    echo "🎬 E2E Tests (Playwright)..."
                    
                    # Clonar tests
                    git clone --depth 1 \
                      https://github.com/my-company/payment-service-tests.git /tests
                    
                    cd /tests
                    
                    # Instalar dependencias
                    npm install --silent
                    
                    # Ejecutar tests (puede usar headless browser si es necesario)
                    npx playwright test e2e/payment-flows.spec.ts \
                      --reporter=json \
                      --reporter=list
                    
                    echo "⚠️  E2E tests completed (warnings don't block)"
              restartPolicy: Never
```

---

## 🎛 Configuración RBAC para Tests

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: test-runner
  namespace: payment-service

---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: security-scanner
  namespace: payment-service

---
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: test-runner
rules:
- apiGroups: [""]
  resources: ["pods", "pods/log", "services", "configmaps", "secrets"]
  verbs: ["get", "list", "watch"]
- apiGroups: ["batch"]
  resources: ["jobs"]
  verbs: ["get", "list", "watch", "create"]

---
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: security-scanner
rules:
- apiGroups: [""]
  resources: ["pods"]
  verbs: ["get", "list"]
- apiGroups: ["apps"]
  resources: ["deployments"]
  verbs: ["get", "list"]

---
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRoleBinding
metadata:
  name: test-runner-binding
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: test-runner
subjects:
- kind: ServiceAccount
  name: test-runner
  namespace: payment-service

---
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRoleBinding
metadata:
  name: security-scanner-binding
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: security-scanner
subjects:
- kind: ServiceAccount
  name: security-scanner
  namespace: payment-service
```

---

## 📊 ConfigMaps para Datos de Tests

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: test-config
  namespace: payment-service
data:
  db_host: "postgres-staging.payment-service.svc.cluster.local"
  db_port: "5432"
  api_timeout: "5000"
  test_environment: "staging"

---
apiVersion: v1
kind: Secret
metadata:
  name: test-credentials
  namespace: payment-service
type: Opaque
stringData:
  username: "test-user"
  password: "test-password"
  api_key: "test-api-key-12345"
```

---

## 🎯 Estrategia por Ambiente

### Dev (Rápido, todos los tests)
```yaml
failurePolicy: abort  # Todo bloquea
activeDeadlineSeconds: 900  # 15 min máximo
```
Objetivo: Feedback rápido

### Staging (Equilibrado)
```yaml
# Phase 1 + 2: failurePolicy: abort
# Phase 3: failurePolicy: ignore
activeDeadlineSeconds: 1200  # 20 min máximo
```
Objetivo: Validación integral sin retrasar

### Prod (Conservador)
```yaml
# Solo Phase 1 + 2: failurePolicy: abort
# Phase 3: NO EJECUTA (opcional en horario)
activeDeadlineSeconds: 600  # 10 min máximo
```
Objetivo: Velocidad + Seguridad

---

## 📈 Monitoreo y Reportes

### Exportar resultados a CloudWatch/Datadog

```yaml
- name: export-metrics
  type: Helm
  phases: [PostSync]
  failurePolicy: ignore  # No bloquea
  template: |
    apiVersion: batch/v1
    kind: Job
    metadata:
      name: export-metrics-{{ randAlphaNum 5 | lower }}
    spec:
      template:
        spec:
          containers:
          - name: export
            image: python:3.11-slim
            env:
            - name: CLOUDWATCH_NAMESPACE
              value: "PaymentService/Tests"
            - name: AWS_REGION
              value: "us-east-1"
            command:
              - /bin/sh
              - -c
              - |
                pip install boto3 --quiet
                
                # Leer resultados
                RESULTS=$(cat /tmp/acceptance-results.json)
                
                # Exportar a CloudWatch
                python3 << 'PYTHON'
                import boto3
                import json
                
                cloudwatch = boto3.client('cloudwatch')
                results = json.loads($RESULTS)
                
                cloudwatch.put_metric_data(
                    Namespace='PaymentService/Tests',
                    MetricData=[
                        {
                            'MetricName': 'AcceptanceTestsPassed',
                            'Value': results['passed_count'],
                        },
                        {
                            'MetricName': 'AcceptanceTestsFailed',
                            'Value': results['failed_count'],
                        },
                    ]
                )
                PYTHON
```

---

## ⚠️ Consideraciones Importantes

1. **Separar Fast vs Slow**:
   - Phase 1 (FAST): Bloquea el deploy si falla
   - Phase 2 (MEDIUM): Bloquea pero puede tolerar fallos no críticos
   - Phase 3 (SLOW): Solo informa, no bloquea

2. **Timeouts Realistas**:
   - No hagas `activeDeadlineSeconds` muy bajo
   - Déjalo ~20% más de lo que tarde en QA

3. **Limpieza Automática**:
   - `ttlSecondsAfterFinished: 300` borra logs después de 5m
   - Para análisis post-mortem: `3600` (1 hora)

4. **Datos de Prueba**:
   - USA ConfigMaps y Secrets, NO hardcodes
   - Para BD: Usa snapshots o migration scripts

5. **Reportes**:
   - Exporta a CloudWatch/Datadog para historial
   - Integra con Slack para notificaciones
