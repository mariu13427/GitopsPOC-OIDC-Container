# Argo Events vs Post Sync Hooks: Cuándo Usar Cada Uno

## 🎯 Quick Reference

| Aspecto | **Post Sync Hooks** | **Argo Events** |
|--------|---|---|
| **Cuándo dispara** | Después de sync de ArgoCD (bloqueante) | Cualquier evento (Webhook, Schedule, Sensor) |
| **Ejecución** | Síncrona (esperas respuesta) | Asíncrona (dispara y olvida) |
| **Bloquea deployment** | ✅ SÍ (puede detener el rollout) | ❌ NO (corre en paralelo) |
| **Acoplamiento** | 🔗 Fuerte (ligado a ArgoCD) | 🔓 Débil (independiente) |
| **Complejidad** | ⚡ Simple (YAML en Application) | 🔧 Media (EventSource + Trigger + Workflow) |
| **Mejor para** | Tests rápidos, health checks | Orquestación compleja, multi-evento |
| **Ejemplo** | "Ejecuta test en 30 sec" | "Dispara Slack, S3, Webhook si X sucede" |

---

## 🏗️ Arquitectura Conceptual

```mermaid
graph TD
    subgraph "Post Sync Hooks (Síncrono)"
        A["ArgoCD Sync<br/>Start"] --> B["Deploy K8s<br/>Resources"]
        B --> C{PostSync<br/>Hook?}
        C -->|Run Test| D["Health Check<br/>5-30 sec"]
        D -->|✅ PASS| E["Continue<br/>or Promote"]
        D -->|❌ FAIL| F["⚠️ STOP<br/>Rollback?"]
        F --> G["Deployment<br/>Blocked"]
    end
    
    subgraph "Argo Events (Asíncrono)"
        X["🎯 Event Source<br/>(Webhook, Timer,<br/>Metric Change)"]
        Y["📊 Sensor<br/>(Espera condiciones)"]
        Z["⚡ Trigger<br/>(EventSource match)"]
        W1["Argo Workflow"]
        W2["Slack Message"]
        W3["Lambda Function"]
        W4["Kafka Message"]
        
        X --> Y
        Y --> Z
        Z -->|Dispatch| W1
        Z -->|Dispatch| W2
        Z -->|Dispatch| W3
        Z -->|Dispatch| W4
    end
    
    style D fill:#FFE4B5
    style F fill:#FF6B6B
    style E fill:#C8E6C9
    style X fill:#B3E5FC
    style Y fill:#B3E5FC
    style Z fill:#B3E5FC
```

---

## 📋 Post Sync Hooks: El Patrón Simple

### Caso 1: Health Check Rápido (Lo Más Común)

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: payment-service-prod
spec:
  source:
    repoURL: https://github.com/mycompany/app-config.git
    path: environments/prod
  
  destination:
    server: https://kubernetes.default.svc
    namespace: default
  
  syncPolicy:
    automated:
      prune: true
      selfHeal: true
  
  # ✅ PostSync Hook: Ejecuta DESPUÉS de deploy
  syncHooks:
  - name: health-check
    type: Pod  # 👈 Job o Pod
    phases: [PostSync]  # 👈 SOLO ejecuta después de sync
    failurePolicy: abort  # 👈 Si falla: STOP todo
    
    # El contenedor que ejecuta la prueba
    template: |
      apiVersion: v1
      kind: Pod
      metadata:
        name: health-check-{{ .app.metadata.name }}
      spec:
        serviceAccountName: health-checker
        containers:
        - name: checker
          image: curlimages/curl:latest
          command:
            - /bin/sh
            - -c
            - |
              echo "🔍 Running health checks..."
              
              # Check 1: Service endpoint
              curl -f http://payment-service:8080/health || exit 1
              
              # Check 2: Database connectivity
              curl -f http://payment-service:8080/api/health/db || exit 1
              
              # Check 3: External API
              curl -f http://payment-service:8080/api/health/api || exit 1
              
              echo "✅ All health checks passed!"
              exit 0
        
        restartPolicy: Never
  
  # ❌ Si health check FALLA:
  # ArgoCD abortará el deployment
  # (NO se promociona a siguiente etapa)
```

**Flujo:**
```
ArgoCD detects change (version.yaml)
       ↓
Deploy pods/services/config
       ↓
PostSync Hook: Health check (30 sec)
       ↓
✅ PASS? → Deployment complete, ready for canary
❌ FAIL? → ABORT, rollback, Slack notification
```

---

### Caso 2: Integration Test Bloqueante (30 sec)

```yaml
syncHooks:
- name: integration-test
  type: Pod
  phases: [PostSync]
  failurePolicy: abort  # 👈 Bloquea si falla
  
  template: |
    apiVersion: batch/v1
    kind: Job
    metadata:
      name: integration-test-{{ .app.metadata.name }}
    spec:
      backoffLimit: 0  # No retry
      ttlSecondsAfterFinished: 300
      template:
        spec:
          serviceAccountName: test-runner
          containers:
          - name: test
            image: postman/newman:latest
            env:
            - name: SERVICE_URL
              value: "http://payment-service:8080"
            command:
              - /bin/sh
              - -c
              - |
                # Correr Postman collection (APIs)
                newman run /tests/collection.json \
                  --environment /tests/env.json \
                  --reporters cli,json \
                  --reporter-json-export results.json
                
                # Exit 1 si algún test falló
                grep -q '"failed": 0' results.json || exit 1
          
          restartPolicy: Never
```

---

### Caso 3: Multi-fase Testing (PostSync)

```yaml
syncHooks:
- name: phase-1-health-check
  type: Pod
  phases: [PostSync]
  failurePolicy: abort
  template: |
    apiVersion: v1
    kind: Pod
    metadata:
      name: phase-1-health
    spec:
      containers:
      - name: health
        image: curlimages/curl:latest
        command:
          - sh
          - -c
          - |
            for i in {1..10}; do
              curl -f http://payment-service:8080/health && exit 0
              sleep 3
            done
            exit 1
      restartPolicy: Never

- name: phase-2-integration-test
  type: Pod
  phases: [PostSync]  # 👈 También PostSync, pero en orden
  failurePolicy: abort
  template: |
    apiVersion: batch/v1
    kind: Job
    metadata:
      name: phase-2-integration
    spec:
      template:
        spec:
          containers:
          - name: test
            image: newman:latest
            command: ["/bin/sh", "-c", "newman run /tests/api-test.json"]
          restartPolicy: Never

- name: phase-3-acceptance-test
  type: Pod
  phases: [PostSync]
  failurePolicy: warn  # 👈 Advertencia pero no bloquea
  template: |
    apiVersion: batch/v1
    kind: Job
    metadata:
      name: phase-3-acceptance
    spec:
      template:
        spec:
          containers:
          - name: test
            image: behave:latest
            command: ["/bin/sh", "-c", "behave /tests/features/ --no-capture"]
          restartPolicy: Never
```

**Flujo con failurePolicy:**
```
Health Check (abort)      → MUST PASS
    ↓
Integration Test (abort)  → MUST PASS
    ↓
Acceptance Test (warn)    → Nice to have (notifica pero no bloquea)
    ↓
✅ Deployment marked as "Healthy"
```

---

## ⚡ Argo Events: El Patrón Reactivo

### Concepto Base

Argo Events es un **event-driven workflow engine**. No está ligado a ArgoCD.

```yaml
# 1️⃣ Primero: Define dónde vienen los eventos
apiVersion: argoproj.io/v1alpha1
kind: EventSource
metadata:
  name: github-events
spec:
  github:
    myrepo:
      owner: mycompany
      repo: payment-service
      webhook:
        endpoint: /push
        port: "12000"
      events:
      - push        # 👈 Dispara cuando alguien hace push
      - pull_request
      - release
  
  # También puedes escuchar webhooks genéricos
  webhook:
    generic:
      port: "13000"
      endpoint: /webhook

---

# 2️⃣ Segundo: Define qué esperas que pase
apiVersion: argoproj.io/v1alpha1
kind: Sensor
metadata:
  name: deployment-sensor
spec:
  dependencies:
  - name: github-push
    eventSourceName: github-events
    eventName: myrepo
  
  # Espera a que ocurra push Y branch sea main
  filter:
    expr: "event.push.ref == 'refs/heads/main'"
  
  triggers:
  # Trigger 1: Dispara Argo Workflow
  - template:
      name: trigger-e2e-tests
      argoWorkflow:
        group: argoproj.io
        version: v1alpha1
        resource: workflows
        operation: submit
        parameters:
          - src:
              dependencyName: github-push
              dataKey: body.repository.clone_url
            dest: spec.arguments.parameters.0.value
        metadata:
          generateName: e2e-test-
          namespace: argo
        spec:
          entrypoint: e2e
          arguments:
            parameters:
            - name: repo-url
              value: ""  # Será reemplazado arriba
          templates:
          - name: e2e
            container:
              image: e2e-tester:latest
              command: ["./run-e2e.sh"]
  
  # Trigger 2: Envía Slack
  - template:
      name: notify-slack
      slack:
        channel: "#deployments"
        message: "🚀 E2E tests triggered for main branch"
  
  # Trigger 3: Dispara Lambda
  - template:
      name: notify-lambda
      awsLambda:
        functionName: handle-deployment
        region: us-east-1
        payload:
        - src:
            dependencyName: github-push
            dataKey: body.pusher.name
          dest: deployer

---

# 3️⃣ Tercero: Las webhooks llegan aquí
# (Argo Events corre el EventSource como un servicio)
```

---

### Caso Real: Argo Events para Testing Async

```yaml
---
# EventSource: Escucha cambios en repo
apiVersion: argoproj.io/v1alpha1
kind: EventSource
metadata:
  name: payment-service-events
spec:
  webhook:
    # GitHub puede enviar webhooks aquí
    github:
      owner: mycompany
      repo: payment-service-config
      webhook:
        endpoint: /github
        port: "12000"
      events: [push]
      apiToken:
        secretKeyRef:
          name: github-secret
          key: token

---
# Sensor: Detecta cambios en prod folder
apiVersion: argoproj.io/v1alpha1
kind: Sensor
metadata:
  name: prod-deployment-sensor
spec:
  dependencies:
  - name: github-push
    eventSourceName: payment-service-events
    eventName: github
  
  # Solo si el push toca el folder /prod
  filter:
    expr: "contains(event.push.modified, 'prod/')"
  
  triggers:
  # Trigger 1: Dispara E2E tests (asíncrono)
  - template:
      name: run-e2e-tests
      argoWorkflow:
        operation: submit
        parameters:
        - src:
            dependencyName: github-push
            dataKey: body.head_commit.id  # SHA del commit
          dest: spec.arguments.parameters.0.value
        metadata:
          generateName: e2e-tests-prod-
          namespace: argo
        spec:
          entrypoint: e2e-suite
          arguments:
            parameters:
            - name: version-sha
              value: ""
          templates:
          - name: e2e-suite
            steps:
            - - name: e2e-tests
                template: run-playwright
              - name: perf-tests
                template: run-k6
              - name: security-scan
                template: run-trivy
          
          - name: run-playwright
            container:
              image: playwright:latest
              command:
              - sh
              - -c
              - |
                npm install
                npx playwright test --reporter=json
          
          - name: run-k6
            container:
              image: loadimpact/k6:latest
              command: ["k6", "run", "tests/perf.js"]
          
          - name: run-trivy
            container:
              image: aquasec/trivy:latest
              command: ["trivy", "image", "myrepo/payment:{{ workflow.parameters.version-sha }}"]
  
  # Trigger 2: Notifica Slack (sin esperar resultado)
  - template:
      name: notify-deployment
      slack:
        channel: "#operations"
        message: |
          🚀 Prod deployment detected
          Commit: {{ event.push.head_commit.id }}
          Author: {{ event.push.pusher.name }}
          
          Running E2E tests in background...

---
# ServiceAccount para que Sensor pueda crear Workflows
apiVersion: v1
kind: ServiceAccount
metadata:
  name: sensor-executor
---
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: sensor-executor
rules:
- apiGroups: ["argoproj.io"]
  resources: ["workflows"]
  verbs: ["create", "get", "list"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRoleBinding
metadata:
  name: sensor-executor
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: sensor-executor
subjects:
- kind: ServiceAccount
  name: sensor-executor
  namespace: argo-events
```

---

## 📊 Comparación Detallada

### 1. Post Sync: Cuándo Usarlo

**✅ Mejor para:**
- Health checks rápidos (< 1 min)
- Smoke tests
- Validation simple
- Bloquear deployment si algo está mal
- Tests que DEBEN pasar antes de promover

**❌ Evitar para:**
- Tests largos (> 5 min)
- Múltiples etapas complejas
- Workflows asíncronos
- Reaccionar a eventos externos (no sync)

**Ejemplo ideal:**
```yaml
syncHooks:
- name: quick-health-check
  type: Pod
  phases: [PostSync]
  failurePolicy: abort
  template: |
    apiVersion: v1
    kind: Pod
    metadata:
      name: health
    spec:
      containers:
      - name: check
        image: curl:latest
        command: ["curl", "-f", "http://service:8080/health"]
      restartPolicy: Never
```

---

### 2. Argo Events: Cuándo Usarlo

**✅ Mejor para:**
- Testing async (E2E, Performance, Security)
- Orquestación compleja (múltiples etapas)
- Reaccionar a múltiples eventos (GitHub, Slack, Timer)
- Disparar workflows sin bloquear deployment
- Notificaciones multi-destino
- Jobs paralelos (E2E + Perf + Security simultáneamente)

**❌ Evitar para:**
- Tests que DEBEN bloquear
- Quick feedback (necesitas resultado inmediato)
- Lógica simple (overkill)

**Ejemplo ideal:**
```yaml
# Cuando alguien hace push a prod, automáticamente:
# 1. Dispara E2E tests
# 2. Dispara security scan
# 3. Envía Slack notification
# 4. TODO en paralelo, sin bloquear
```

---

## 🎬 Flujos Reales: Post Sync vs Events

### Escenario A: Deployment de Config (MICRO change)

```
Version.yaml sin cambios (solo settings.yaml)

Post Sync Hooks:
  Deploy → [PostSync Hook: Health check 30sec]
          ✅ OK? → Deployment complete
          ❌ FAIL? → Abort
          
Argo Events:
  [No dispara (no hay cambios en version.yaml)]
  
→ Post Sync Hooks es lo correcto aquí
```

---

### Escenario B: Deployment de Código (MAJOR change)

```
Version.yaml: v1.2.0 → v2.0.0 (new release)

Post Sync Hooks:
  Deploy → [PostSync: Health check 30sec]
          ✅ OK → Proceed
          
Argo Events:
  EventSource detects new release tag
    ↓
  Sensor triggers workflow
    ↓
  [ASYNC] E2E tests + Perf tests + Security scan
    ↓
  Results → Slack notification
  
→ Ambos se pueden usar:
  - Post Sync: Quick gates (MUST pass)
  - Events: Async testing (nice to have)
```

---

### Escenario C: Complex Multi-Step (Netflix-style)

```
Post Sync Hooks (NO es suficiente):
  PostSync Phase 1: Health check [Blocking]
  PostSync Phase 2: Integration test [Blocking]
  PostSync Phase 3: E2E tests [30 min... TOO LONG]
  
  ❌ Problem: PostSync bloquea todo, usuario espera 30 min

Argo Events (Recomendado):
  Deploy → [PostSync: Health check 30sec] [Blocking]
          ✅ OK? → Deployment complete, notify user
  
  [ASYNC, en paralelo]
  EventSource detects deployment
    ↓
  Trigger Argo Workflow:
    ├─ E2E tests (parallel step 1)
    ├─ Performance tests (parallel step 2)
    ├─ Security scan (parallel step 3)
    └─ → Slack notification with results
  
  → User gets quick feedback (30 sec)
  → Tests run in background (no wait)
  → Can still promote to next stage if needed
```

---

## 🏆 Matriz de Decisión

```
¿Es un test que DEBO bloquear?
├─ SÍ, < 1 minuto? → Post Sync Hooks ✅
├─ SÍ, > 1 minuto? → Post Sync + Events ⚠️
└─ NO, puede ser async? → Argo Events ✅

¿Necesito reaccionar a múltiples fuentes?
├─ SÍ (GitHub, Slack, S3, Timer) → Argo Events ✅
└─ NO, solo ArgoCD sync → Post Sync Hooks ✅

¿Es lógica compleja (DAG, paralelo)?
├─ SÍ → Argo Events + Workflows ✅
└─ NO → Post Sync Hooks ✅
```

---

## 🚀 Implementación Recomendada (Netflix-style Híbrido)

```yaml
---
# LAYER 1: Post Sync Hooks (Rápido, Bloqueante)
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: payment-service-prod
spec:
  # ... (configuración base)
  
  syncHooks:
  - name: health-check
    type: Pod
    phases: [PostSync]
    failurePolicy: abort  # 👈 Bloquea si falla
    template: |
      apiVersion: v1
      kind: Pod
      spec:
        containers:
        - name: check
          image: curlimages/curl:latest
          command:
            - sh
            - -c
            - curl -f http://payment-service:8080/health || exit 1
        restartPolicy: Never

---
# LAYER 2: Argo Events (Async, No Bloquea)
apiVersion: argoproj.io/v1alpha1
kind: EventSource
metadata:
  name: payment-deployments
spec:
  webhook:
    argocd:
      port: "14000"
      endpoint: /argocd-sync

---
apiVersion: argoproj.io/v1alpha1
kind: Sensor
metadata:
  name: payment-deployment-sensor
spec:
  dependencies:
  - name: argocd-sync
    eventSourceName: payment-deployments
    eventName: argocd
  
  filter:
    expr: "event.metadata.application == 'payment-service-prod'"
  
  triggers:
  - template:
      name: async-testing
      argoWorkflow:
        operation: submit
        metadata:
          generateName: payment-e2e-
        spec:
          entrypoint: test-suite
          templates:
          - name: test-suite
            steps:
            - - name: e2e
                template: e2e-tests
              - name: perf
                template: perf-tests
              - name: security
                template: security-scan
          
          - name: e2e-tests
            container:
              image: playwright:latest
              command: ["npx", "playwright", "test"]
          
          - name: perf-tests
            container:
              image: k6:latest
              command: ["k6", "run", "test.js"]
          
          - name: security-scan
            container:
              image: trivy:latest
              command: ["trivy", "image", "myrepo/payment:latest"]
  
  - template:
      name: notify-slack
      slack:
        channel: "#deployments"
        message: |
          ✅ {{event.metadata.application}} deployed
          Running E2E + Perf + Security tests...
```

**Flujo:**
```
Developer commits code
    ↓
GitHub Actions: Build + Unit tests
    ↓
Push image: v2.0.0
    ↓
ArgoCD: Detect version.yaml change
    ↓
Deploy to prod
    ↓
[PostSync Hook: Health check 30sec] → BLOCKING
    ↓
✅ OK → Deployment complete, Slack notification
    ↓
[ASYNC] Argo Events triggers E2E + Perf + Security
    ↓
[5 min later] Results → Slack notification
    ↓
Done!

Tiempo para user: 30 sec
Tiempo total de testing: 5 min (en background)
```

---

## 📝 Tabla Rápida de Instalación

| Componente | Instalación |
|---|---|
| **Post Sync Hooks** | ✅ Built-in en ArgoCD (no install needed) |
| **Argo Workflows** | `kubectl apply -k github.com/argoproj/argo-workflows/manifests/quick-start` |
| **Argo Events** | `kubectl apply -k github.com/argoproj/argo-events/manifests/install` |
| **Argo Rollouts** | `kubectl apply -k github.com/argoproj/argo-rollouts/manifests/install` |
| **Flagger** | `helm install flagger flagger/flagger --namespace istio-system` |

---

## 🎯 Resumen

| Uso | Herramienta |
|---|---|
| Health check rápido (MICRO) | **Post Sync Hooks** ✅ |
| Bloquear si no pasa | **Post Sync Hooks** ✅ |
| Testing async (MAJOR) | **Argo Events + Workflows** ✅ |
| Canary deployment | **Argo Rollouts + Flagger** ✅ |
| Multi-evento (GitHub, Timer, etc) | **Argo Events** ✅ |
| DAG complejo | **Argo Workflows** ✅ |

**Tu setup Netflix-compatible:**
```
Post Sync Hooks (30 sec) → Bloquea si falla
    ↓
Argo Events (async) → E2E + Perf + Security (en background)
    ↓
Argo Rollouts (canary) → 5% → 25% → 100% con métricas
```
