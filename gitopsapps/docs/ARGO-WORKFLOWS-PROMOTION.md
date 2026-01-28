# Estrategia de Promoción GitOps con Argo Workflows

## 📋 Tabla de Contenidos

1. [Arquitectura](#arquitectura)
2. [¿Por qué Argo Workflows?](#por-qué-argo-workflows)
3. [Configuración Paso a Paso](#configuración-paso-a-paso)
4. [Workflows de Promoción](#workflows-de-promoción)
5. [Ejemplos Completos](#ejemplos-completos)

---

## Arquitectura

![Argo Workflows Promotion Flow](../../generated-diagrams/argo-workflows-promotion-flow.png)

### Componentes Clave

1. **Argo Workflows**: Orquestador de promociones
2. **Argo Events**: Detecta cambios en Git
3. **ArgoCD**: Continuous Deployment
4. **Git Repository**: Source of truth
5. **Testing Steps**: Validación en cada etapa

---

## ¿Por qué Argo Workflows?

### Ventajas sobre CI/CD tradicional

| Característica | CI/CD Tradicional | Argo Workflows |
|----------------|-------------------|----------------|
| **Ejecución** | Fuera del cluster | Dentro de K8s |
| **Visibilidad** | Logs externos | UI nativa de K8s |
| **Recursos** | VMs dedicadas | Pods efímeros |
| **Escalabilidad** | Limitada | Auto-scaling K8s |
| **Costo** | Runners dedicados | Pay-per-use |
| **GitOps Native** | Integración externa | Nativo |


### Casos de Uso Ideales

- ✅ Promociones complejas con múltiples pasos
- ✅ Testing gates integrados
- ✅ Rollbacks automáticos
- ✅ Multi-cluster deployments
- ✅ Parallel promotions
- ✅ Conditional workflows

---

## Configuración Paso a Paso

### Paso 1: Instalar Argo Workflows

```bash
# 1. Crear namespace
kubectl create namespace argo

# 2. Instalar Argo Workflows
kubectl apply -n argo -f https://github.com/argoproj/argo-workflows/releases/latest/download/install.yaml

# 3. Verificar instalación
kubectl get pods -n argo

# 4. Acceder a la UI
kubectl -n argo port-forward deployment/argo-server 2746:2746

# UI disponible en: https://localhost:2746
```

### Paso 2: Instalar Argo Events

```bash
# 1. Instalar Argo Events
kubectl create namespace argo-events
kubectl apply -f https://raw.githubusercontent.com/argoproj/argo-events/stable/manifests/install.yaml

# 2. Instalar Event Bus
kubectl apply -n argo-events -f https://raw.githubusercontent.com/argoproj/argo-events/stable/examples/eventbus/native.yaml

# 3. Verificar
kubectl get pods -n argo-events
```

### Paso 3: Configurar RBAC

```yaml
# argo-workflows-rbac.yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: argo-workflow-sa
  namespace: argo
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: argo-workflow-role
  namespace: argo
rules:
  - apiGroups: [""]
    resources: ["pods", "pods/log"]
    verbs: ["get", "watch", "list"]
  - apiGroups: [""]
    resources: ["secrets", "configmaps"]
    verbs: ["get", "list"]
  - apiGroups: ["argoproj.io"]
    resources: ["workflows", "workflowtemplates"]
    verbs: ["get", "list", "create", "update", "patch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: argo-workflow-binding
  namespace: argo
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: argo-workflow-role
subjects:
  - kind: ServiceAccount
    name: argo-workflow-sa
    namespace: argo
---
# Permisos para acceder a ArgoCD
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: argo-workflow-argocd-role
rules:
  - apiGroups: ["argoproj.io"]
    resources: ["applications"]
    verbs: ["get", "list", "patch", "update"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRoleBinding
metadata:
  name: argo-workflow-argocd-binding
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: argo-workflow-argocd-role
subjects:
  - kind: ServiceAccount
    name: argo-workflow-sa
    namespace: argo
```

```bash
kubectl apply -f argo-workflows-rbac.yaml
```

### Paso 4: Configurar Git Credentials

```bash
# Crear secret con credenciales de Git
kubectl create secret generic git-creds \
  --from-literal=username=your-username \
  --from-literal=password=your-token \
  -n argo

# O usar SSH key
kubectl create secret generic git-ssh-key \
  --from-file=ssh-privatekey=/path/to/key \
  -n argo
```

---

## Workflows de Promoción

### Workflow 1: Promoción Simple (Dev → Staging)

```yaml
# workflows/promote-to-staging.yaml
apiVersion: argoproj.io/v1alpha1
kind: WorkflowTemplate
metadata:
  name: promote-to-staging
  namespace: argo
spec:
  serviceAccountName: argo-workflow-sa
  
  entrypoint: promote
  
  arguments:
    parameters:
      - name: app-name
        value: "my-app"
      - name: image-tag
        value: "latest"
  
  templates:
    # Main workflow
    - name: promote
      steps:
        # Step 1: Validate dev deployment
        - - name: validate-dev
            template: validate-deployment
            arguments:
              parameters:
                - name: environment
                  value: "dev"
                - name: app-name
                  value: "{{workflow.parameters.app-name}}"
        
        # Step 2: Run smoke tests
        - - name: smoke-tests
            template: run-smoke-tests
            arguments:
              parameters:
                - name: url
                  value: "https://{{workflow.parameters.app-name}}-dev.example.com"
        
        # Step 3: Copy files to staging
        - - name: copy-to-staging
            template: git-copy-files
            arguments:
              parameters:
                - name: app-name
                  value: "{{workflow.parameters.app-name}}"
                - name: source-env
                  value: "dev"
                - name: target-env
                  value: "staging"
        
        # Step 4: Create PR
        - - name: create-pr
            template: create-pull-request
            arguments:
              parameters:
                - name: app-name
                  value: "{{workflow.parameters.app-name}}"
                - name: target-env
                  value: "staging"
        
        # Step 5: Wait for ArgoCD sync
        - - name: wait-sync
            template: wait-for-argocd
            arguments:
              parameters:
                - name: app-name
                  value: "{{workflow.parameters.app-name}}-staging"
        
        # Step 6: Run E2E tests
        - - name: e2e-tests
            template: run-e2e-tests
            arguments:
              parameters:
                - name: url
                  value: "https://{{workflow.parameters.app-name}}-staging.example.com"
        
        # Step 7: Notify success
        - - name: notify
            template: send-notification
            arguments:
              parameters:
                - name: message
                  value: "✅ {{workflow.parameters.app-name}} promoted to staging"
    
    # Template: Validate deployment
    - name: validate-deployment
      inputs:
        parameters:
          - name: environment
          - name: app-name
      container:
        image: bitnami/kubectl:latest
        command: [sh, -c]
        args:
          - |
            kubectl get deployment {{inputs.parameters.app-name}} \
              -n {{inputs.parameters.environment}} \
              -o jsonpath='{.status.conditions[?(@.type=="Available")].status}' | \
              grep -q "True" || exit 1
            echo "✅ Deployment is healthy"
    
    # Template: Run smoke tests
    - name: run-smoke-tests
      inputs:
        parameters:
          - name: url
      container:
        image: curlimages/curl:latest
        command: [sh, -c]
        args:
          - |
            echo "Running smoke tests against {{inputs.parameters.url}}"
            curl -f {{inputs.parameters.url}}/health || exit 1
            echo "✅ Smoke tests passed"
    
    # Template: Copy files in Git
    - name: git-copy-files
      inputs:
        parameters:
          - name: app-name
          - name: source-env
          - name: target-env
      container:
        image: alpine/git:latest
        command: [sh, -c]
        args:
          - |
            # Clone repo
            git clone https://github.com/bcocbo/gitops-apps /workspace
            cd /workspace
            
            # Configure git
            git config user.email "argo-workflows@example.com"
            git config user.name "Argo Workflows"
            
            # Copy files
            cp values/{{inputs.parameters.source-env}}/{{inputs.parameters.app-name}}/version.yaml \
               values/{{inputs.parameters.target-env}}/{{inputs.parameters.app-name}}/
            
            cp values/{{inputs.parameters.source-env}}/{{inputs.parameters.app-name}}/settings.yaml \
               values/{{inputs.parameters.target-env}}/{{inputs.parameters.app-name}}/
            
            # Commit and push
            git add values/{{inputs.parameters.target-env}}/
            git commit -m "Promote {{inputs.parameters.app-name}} to {{inputs.parameters.target-env}}"
            git push origin main
            
            echo "✅ Files copied to {{inputs.parameters.target-env}}"
        env:
          - name: GIT_USERNAME
            valueFrom:
              secretKeyRef:
                name: git-creds
                key: username
          - name: GIT_PASSWORD
            valueFrom:
              secretKeyRef:
                name: git-creds
                key: password
    
    # Template: Create PR
    - name: create-pull-request
      inputs:
        parameters:
          - name: app-name
          - name: target-env
      container:
        image: ghcr.io/cli/cli:latest
        command: [sh, -c]
        args:
          - |
            gh pr create \
              --repo bcocbo/gitops-apps \
              --title "Promote {{inputs.parameters.app-name}} to {{inputs.parameters.target-env}}" \
              --body "Automated promotion by Argo Workflows" \
              --base main \
              --head promote-{{inputs.parameters.app-name}}-{{inputs.parameters.target-env}}
        env:
          - name: GITHUB_TOKEN
            valueFrom:
              secretKeyRef:
                name: git-creds
                key: password
    
    # Template: Wait for ArgoCD sync
    - name: wait-for-argocd
      inputs:
        parameters:
          - name: app-name
      container:
        image: argoproj/argocd:latest
        command: [sh, -c]
        args:
          - |
            argocd app wait {{inputs.parameters.app-name}} \
              --health \
              --timeout 300
            echo "✅ ArgoCD sync completed"
        env:
          - name: ARGOCD_SERVER
            value: "argocd-server.argocd.svc.cluster.local"
          - name: ARGOCD_AUTH_TOKEN
            valueFrom:
              secretKeyRef:
                name: argocd-token
                key: token
    
    # Template: Run E2E tests
    - name: run-e2e-tests
      inputs:
        parameters:
          - name: url
      container:
        image: mcr.microsoft.com/playwright:latest
        command: [sh, -c]
        args:
          - |
            npm install
            npx playwright test --config=playwright.config.js
        env:
          - name: BASE_URL
            value: "{{inputs.parameters.url}}"
    
    # Template: Send notification
    - name: send-notification
      inputs:
        parameters:
          - name: message
      container:
        image: curlimages/curl:latest
        command: [sh, -c]
        args:
          - |
            curl -X POST $SLACK_WEBHOOK \
              -H 'Content-Type: application/json' \
              -d '{"text": "{{inputs.parameters.message}}"}'
        env:
          - name: SLACK_WEBHOOK
            valueFrom:
              secretKeyRef:
                name: slack-webhook
                key: url
```

### Workflow 2: Promoción con Rollback Automático


```yaml
# workflows/promote-with-rollback.yaml
apiVersion: argoproj.io/v1alpha1
kind: WorkflowTemplate
metadata:
  name: promote-with-rollback
  namespace: argo
spec:
  serviceAccountName: argo-workflow-sa
  entrypoint: promote-safe
  
  arguments:
    parameters:
      - name: app-name
      - name: image-tag
      - name: target-env
  
  templates:
    - name: promote-safe
      steps:
        # Save current state
        - - name: backup-current
            template: save-current-version
        
        # Promote
        - - name: do-promotion
            template: promote-app
        
        # Test
        - - name: run-tests
            template: test-deployment
        
        # Rollback if tests fail
        - - name: rollback
            template: rollback-deployment
            when: "{{steps.run-tests.status}} != Succeeded"
    
    - name: save-current-version
      container:
        image: alpine/git:latest
        command: [sh, -c]
        args:
          - |
            git clone https://github.com/bcocbo/gitops-apps /workspace
            cd /workspace
            
            # Save current version
            CURRENT_TAG=$(cat values/{{workflow.parameters.target-env}}/{{workflow.parameters.app-name}}/version.yaml | grep tag | awk '{print $2}')
            echo $CURRENT_TAG > /tmp/previous-version.txt
            
            echo "✅ Saved current version: $CURRENT_TAG"
        volumeMounts:
          - name: workdir
            mountPath: /tmp
      volumes:
        - name: workdir
          emptyDir: {}
    
    - name: promote-app
      container:
        image: alpine/git:latest
        command: [sh, -c]
        args:
          - |
            git clone https://github.com/bcocbo/gitops-apps /workspace
            cd /workspace
            
            # Update version
            cat > values/{{workflow.parameters.target-env}}/{{workflow.parameters.app-name}}/version.yaml <<EOF
            image:
              tag: "{{workflow.parameters.image-tag}}"
            EOF
            
            git add values/
            git commit -m "Promote {{workflow.parameters.app-name}} to {{workflow.parameters.image-tag}}"
            git push origin main
    
    - name: test-deployment
      container:
        image: curlimages/curl:latest
        command: [sh, -c]
        args:
          - |
            sleep 30  # Wait for deployment
            
            # Run health checks
            for i in {1..10}; do
              if curl -f https://{{workflow.parameters.app-name}}-{{workflow.parameters.target-env}}.example.com/health; then
                echo "✅ Health check passed"
                exit 0
              fi
              echo "Retry $i/10..."
              sleep 10
            done
            
            echo "❌ Health checks failed"
            exit 1
    
    - name: rollback-deployment
      container:
        image: alpine/git:latest
        command: [sh, -c]
        args:
          - |
            PREVIOUS_VERSION=$(cat /tmp/previous-version.txt)
            
            git clone https://github.com/bcocbo/gitops-apps /workspace
            cd /workspace
            
            # Rollback to previous version
            cat > values/{{workflow.parameters.target-env}}/{{workflow.parameters.app-name}}/version.yaml <<EOF
            image:
              tag: "$PREVIOUS_VERSION"
            EOF
            
            git add values/
            git commit -m "ROLLBACK {{workflow.parameters.app-name}} to $PREVIOUS_VERSION"
            git push origin main
            
            echo "🔄 Rolled back to $PREVIOUS_VERSION"
        volumeMounts:
          - name: workdir
            mountPath: /tmp
```

### Workflow 3: Promoción Multi-Ambiente Paralela

```yaml
# workflows/multi-env-promotion.yaml
apiVersion: argoproj.io/v1alpha1
kind: WorkflowTemplate
metadata:
  name: multi-env-promotion
  namespace: argo
spec:
  serviceAccountName: argo-workflow-sa
  entrypoint: promote-multi
  
  arguments:
    parameters:
      - name: app-name
      - name: image-tag
  
  templates:
    - name: promote-multi
      steps:
        # Promote to all staging regions in parallel
        - - name: promote-staging-us
            template: promote-to-env
            arguments:
              parameters:
                - name: environment
                  value: "staging-us"
          
          - name: promote-staging-eu
            template: promote-to-env
            arguments:
              parameters:
                - name: environment
                  value: "staging-eu"
          
          - name: promote-staging-asia
            template: promote-to-env
            arguments:
              parameters:
                - name: environment
                  value: "staging-asia"
        
        # Wait for all to be healthy
        - - name: verify-all
            template: verify-deployments
        
        # If all staging OK, promote to prod regions
        - - name: promote-prod-us
            template: promote-to-env
            arguments:
              parameters:
                - name: environment
                  value: "prod-us"
          
          - name: promote-prod-eu
            template: promote-to-env
            arguments:
              parameters:
                - name: environment
                  value: "prod-eu"
          
          - name: promote-prod-asia
            template: promote-to-env
            arguments:
              parameters:
                - name: environment
                  value: "prod-asia"
    
    - name: promote-to-env
      inputs:
        parameters:
          - name: environment
      container:
        image: alpine/git:latest
        command: [sh, -c]
        args:
          - |
            git clone https://github.com/bcocbo/gitops-apps /workspace
            cd /workspace
            
            cat > values/{{inputs.parameters.environment}}/{{workflow.parameters.app-name}}/version.yaml <<EOF
            image:
              tag: "{{workflow.parameters.image-tag}}"
            EOF
            
            git add values/
            git commit -m "Promote {{workflow.parameters.app-name}} to {{inputs.parameters.environment}}"
            git push origin main
            
            echo "✅ Promoted to {{inputs.parameters.environment}}"
    
    - name: verify-deployments
      container:
        image: bitnami/kubectl:latest
        command: [sh, -c]
        args:
          - |
            for env in staging-us staging-eu staging-asia; do
              kubectl wait --for=condition=available \
                deployment/{{workflow.parameters.app-name}} \
                -n $env \
                --timeout=300s
            done
            echo "✅ All deployments healthy"
```

---

## Argo Events: Trigger Automático

### Event Source: Git Webhook

```yaml
# event-sources/git-webhook.yaml
apiVersion: argoproj.io/v1alpha1
kind: EventSource
metadata:
  name: git-webhook
  namespace: argo-events
spec:
  service:
    ports:
      - port: 12000
        targetPort: 12000
  
  webhook:
    gitops-push:
      port: "12000"
      endpoint: /push
      method: POST
```

### Sensor: Detectar cambios en Dev

```yaml
# sensors/dev-promotion-sensor.yaml
apiVersion: argoproj.io/v1alpha1
kind: Sensor
metadata:
  name: dev-promotion-sensor
  namespace: argo-events
spec:
  dependencies:
    - name: git-push
      eventSourceName: git-webhook
      eventName: gitops-push
      filters:
        data:
          - path: body.ref
            type: string
            value:
              - "refs/heads/main"
          - path: body.commits.#.modified.#
            type: string
            value:
              - "values/dev/*/version.yaml"
  
  triggers:
    - template:
        name: trigger-promotion
        k8s:
          operation: create
          source:
            resource:
              apiVersion: argoproj.io/v1alpha1
              kind: Workflow
              metadata:
                generateName: promote-to-staging-
                namespace: argo
              spec:
                workflowTemplateRef:
                  name: promote-to-staging
                arguments:
                  parameters:
                    - name: app-name
                      value: "my-app"
                    - name: image-tag
                      value: "latest"
```

### Configurar Webhook en GitHub

```bash
# URL del webhook
https://your-cluster.com/argo-events/git-webhook/push

# Payload URL: https://your-cluster.com/argo-events/git-webhook/push
# Content type: application/json
# Events: Push events
```

---

## Workflow con Aprobación Manual

```yaml
# workflows/promote-with-approval.yaml
apiVersion: argoproj.io/v1alpha1
kind: WorkflowTemplate
metadata:
  name: promote-with-approval
  namespace: argo
spec:
  serviceAccountName: argo-workflow-sa
  entrypoint: promote-prod
  
  arguments:
    parameters:
      - name: app-name
      - name: image-tag
  
  templates:
    - name: promote-prod
      steps:
        # Run pre-checks
        - - name: pre-checks
            template: run-pre-checks
        
        # Manual approval
        - - name: approval
            template: manual-approval
        
        # Promote after approval
        - - name: promote
            template: do-promotion
        
        # Post-deployment verification
        - - name: verify
            template: verify-prod
    
    - name: manual-approval
      suspend: {}  # Pauses workflow until manually resumed
    
    - name: run-pre-checks
      container:
        image: curlimages/curl:latest
        command: [sh, -c]
        args:
          - |
            echo "Running pre-deployment checks..."
            # Check staging is healthy
            curl -f https://{{workflow.parameters.app-name}}-staging.example.com/health
            echo "✅ Pre-checks passed"
    
    - name: do-promotion
      container:
        image: alpine/git:latest
        command: [sh, -c]
        args:
          - |
            git clone https://github.com/bcocbo/gitops-apps /workspace
            cd /workspace
            
            cat > values/prod/{{workflow.parameters.app-name}}/version.yaml <<EOF
            image:
              tag: "{{workflow.parameters.image-tag}}"
            EOF
            
            git add values/
            git commit -m "Promote {{workflow.parameters.app-name}} to production"
            git push origin main
    
    - name: verify-prod
      container:
        image: curlimages/curl:latest
        command: [sh, -c]
        args:
          - |
            sleep 60  # Wait for deployment
            curl -f https://{{workflow.parameters.app-name}}.example.com/health
            echo "✅ Production deployment verified"
```

### Aprobar Workflow Manualmente

```bash
# Listar workflows en pausa
kubectl get workflows -n argo | grep Suspended

# Aprobar workflow
kubectl patch workflow promote-prod-abc123 -n argo \
  --type merge \
  -p '{"spec":{"suspend":null}}'

# O usar la UI de Argo Workflows
# https://localhost:2746 → Click en "Resume"
```

---

## Comandos Útiles

```bash
# Listar workflows
kubectl get workflows -n argo

# Ver detalles de un workflow
kubectl describe workflow promote-to-staging-abc123 -n argo

# Ver logs de un workflow
kubectl logs -n argo -l workflows.argoproj.io/workflow=promote-to-staging-abc123

# Ejecutar workflow manualmente
argo submit -n argo workflows/promote-to-staging.yaml \
  --parameter app-name=my-app \
  --parameter image-tag=v1.2.3

# Ver workflow en la UI
argo get promote-to-staging-abc123 -n argo

# Detener workflow
argo stop promote-to-staging-abc123 -n argo

# Eliminar workflow
argo delete promote-to-staging-abc123 -n argo

# Ver logs en tiempo real
argo logs -n argo promote-to-staging-abc123 -f

# Resubmit workflow fallido
argo resubmit promote-to-staging-abc123 -n argo
```

---

## Monitoring & Observability

### Prometheus Metrics

```yaml
# servicemonitor.yaml
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: argo-workflows
  namespace: argo
spec:
  selector:
    matchLabels:
      app: argo-server
  endpoints:
    - port: metrics
      interval: 30s
```

### Grafana Dashboard

```json
{
  "dashboard": {
    "title": "Argo Workflows Promotions",
    "panels": [
      {
        "title": "Workflow Success Rate",
        "targets": [
          {
            "expr": "sum(rate(argo_workflow_status_phase{phase='Succeeded'}[5m])) / sum(rate(argo_workflow_status_phase[5m]))"
          }
        ]
      },
      {
        "title": "Promotion Duration",
        "targets": [
          {
            "expr": "histogram_quantile(0.95, rate(argo_workflow_duration_seconds_bucket[5m]))"
          }
        ]
      }
    ]
  }
}
```

---

## Best Practices

1. **Usa WorkflowTemplates** para reutilización
2. **Implementa retry logic** en pasos críticos
3. **Usa artifacts** para compartir datos entre pasos
4. **Implementa timeouts** en cada paso
5. **Usa suspend** para aprobaciones manuales
6. **Monitorea con Prometheus** y Grafana
7. **Implementa rollback automático** en caso de fallo
8. **Usa secrets** para credenciales
9. **Implementa notifications** (Slack, email)
10. **Documenta workflows** con annotations

---

## Troubleshooting

### Workflow falla en git push

```bash
# Verificar secret
kubectl get secret git-creds -n argo -o yaml

# Ver logs del paso
argo logs promote-to-staging-abc123 -n argo git-copy-files

# Verificar permisos
kubectl auth can-i create workflows --as=system:serviceaccount:argo:argo-workflow-sa
```

### Workflow se queda en pending

```bash
# Ver eventos
kubectl get events -n argo --sort-by='.lastTimestamp'

# Verificar recursos
kubectl top pods -n argo

# Ver workflow status
kubectl get workflow promote-to-staging-abc123 -n argo -o yaml
```

---

## Comparación: Azure DevOps vs Argo Workflows

| Aspecto | Azure DevOps | Argo Workflows |
|---------|--------------|----------------|
| **Hosting** | SaaS/Self-hosted | Self-hosted en K8s |
| **Costo** | Pago por pipeline | Gratis (infra K8s) |
| **Escalabilidad** | Limitada por runners | Auto-scaling K8s |
| **GitOps Native** | No | Sí |
| **UI** | Completa | Básica pero funcional |
| **Integración K8s** | Externa | Nativa |
| **Complejidad** | Media | Alta |
| **Curva de aprendizaje** | Baja | Alta |
| **Flexibilidad** | Media | Muy alta |

---

## Referencias

- [Argo Workflows Documentation](https://argoproj.github.io/argo-workflows/)
- [Argo Events Documentation](https://argoproj.github.io/argo-events/)
- [Workflow Examples](https://github.com/argoproj/argo-workflows/tree/master/examples)
- [Best Practices](https://argoproj.github.io/argo-workflows/best-practices/)
