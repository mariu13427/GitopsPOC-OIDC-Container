# Guía de Migración: POC → Hybrid Enterprise

## 🎯 Objetivo

Migrar desde el POC original (Individual Applications) hacia la estrategia Hybrid Enterprise (ApplicationSet + Argo Workflows) de forma gradual y sin downtime.

---

## 📊 Comparación de Arquitecturas

### POC Original

```
Backstage
    ↓
GitHub Actions (CI)
    ├─ Build & Push ECR
    └─ Create PR → gitops-apps/argocd/applications/{env}/{app}.yaml
    ↓
ArgoCD (Individual Application)
    └─ Sync to cluster
```

**Limitaciones**:
- ❌ No escala más allá de 50-100 apps
- ❌ Cada app requiere un archivo Application individual
- ❌ No hay testing gates automatizados
- ❌ Promoción manual entre ambientes
- ❌ Sin sharding por BU o tier

### Hybrid Enterprise

```
Backstage
    ↓
GitHub Actions (CI)
    ├─ Build & Push ECR
    ├─ Update metadata.yaml
    └─ Trigger Argo Workflow
    ↓
ApplicationSet (ArgoCD)
    ├─ Git generator lee metadata.yaml
    ├─ Crea Applications automáticamente
    └─ Sync to cluster
    ↓
Argo Workflow
    ├─ Smoke tests
    ├─ Promote to staging
    ├─ E2E tests
    └─ Promote to prod (if tier allows)
```

**Ventajas**:
- ✅ Escala a 1000+ apps
- ✅ ApplicationSet genera Applications automáticamente
- ✅ Testing gates automatizados
- ✅ Promoción automatizada con workflows
- ✅ Sharding por BU y tier

---

## 🚀 Plan de Migración (12 Semanas)

### Fase 1: Preparación (Semanas 1-2)

#### Semana 1: Instalación de Componentes

**1.1. Instalar ApplicationSet Controller**

```bash
# Verificar si ya está instalado
kubectl get deployment argocd-applicationset-controller -n argocd

# Si no está instalado, actualizar ArgoCD
kubectl apply -n argocd -f https://raw.githubusercontent.com/argoproj/argo-cd/stable/manifests/install.yaml
```

**1.2. Instalar Argo Workflows**

```bash
# Crear namespace
kubectl create namespace argo

# Instalar Argo Workflows
kubectl apply -n argo -f https://github.com/argoproj/argo-workflows/releases/latest/download/install.yaml

# Verificar instalación
kubectl get pods -n argo
```

**1.3. Configurar RBAC**

```bash
# Crear ServiceAccount para workflows
kubectl apply -f - <<EOF
apiVersion: v1
kind: ServiceAccount
metadata:
  name: argo-workflow-sa
  namespace: argo
---
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: argo-workflow-role
rules:
  - apiGroups: [""]
    resources: ["pods", "pods/log"]
    verbs: ["get", "watch", "list"]
  - apiGroups: ["apps"]
    resources: ["deployments"]
    verbs: ["get", "list", "watch"]
  - apiGroups: ["argoproj.io"]
    resources: ["applications"]
    verbs: ["get", "list", "watch", "patch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRoleBinding
metadata:
  name: argo-workflow-binding
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: argo-workflow-role
subjects:
  - kind: ServiceAccount
    name: argo-workflow-sa
    namespace: argo
EOF
```

**1.4. Configurar Secrets**

```bash
# Git credentials
kubectl create secret generic git-creds \
  --from-literal=username=YOUR_GITHUB_USERNAME \
  --from-literal=password=YOUR_GITHUB_TOKEN \
  -n argo

# ArgoCD credentials
kubectl create secret generic argocd-creds \
  --from-literal=server=argocd-server.argocd.svc.cluster.local \
  --from-literal=password=$(kubectl -n argocd get secret argocd-initial-admin-secret -o jsonpath="{.data.password}" | base64 -d) \
  -n argo

# Slack webhook
kubectl create secret generic slack-webhook \
  --from-literal=url=YOUR_SLACK_WEBHOOK_URL \
  -n argo
```

#### Semana 2: Estructura de Repositorio

**2.1. Crear estructura de sharding**

```bash
cd gitops-apps

# Crear directorios para ApplicationSets
mkdir -p argocd/applicationsets

# Crear directorios base para valores comunes
mkdir -p base

# Crear valores comunes por tier
cat > base/common-tier1.yaml <<EOF
# Common values for Tier 1 (Critical) applications
resources:
  requests:
    cpu: 1000m
    memory: 2Gi
  limits:
    cpu: 2000m
    memory: 4Gi

autoscaling:
  enabled: true
  minReplicas: 3
  maxReplicas: 10

podDisruptionBudget:
  enabled: true
  minAvailable: 2
EOF

cat > base/common-tier2.yaml <<EOF
# Common values for Tier 2 (Normal) applications
resources:
  requests:
    cpu: 500m
    memory: 1Gi
  limits:
    cpu: 1500m
    memory: 3Gi

autoscaling:
  enabled: true
  minReplicas: 2
  maxReplicas: 5
EOF

cat > base/common-tier3.yaml <<EOF
# Common values for Tier 3 (Low Priority) applications
resources:
  requests:
    cpu: 200m
    memory: 512Mi
  limits:
    cpu: 1000m
    memory: 2Gi

autoscaling:
  enabled: false
EOF
```

**2.2. Crear ApplicationSet inicial**

```bash
# Copiar template de ApplicationSet
cp examples/hybrid-enterprise-template/gitops-structure/argocd/applicationsets/bu1-tier2.yaml \
   argocd/applicationsets/bu1-tier2.yaml

# Aplicar ApplicationSet
kubectl apply -f argocd/applicationsets/bu1-tier2.yaml
```

---

### Fase 2: Migración Pilot (Semanas 3-4)

#### Semana 3: Migrar 1-2 Apps Pilot

**3.1. Seleccionar apps pilot**

Criterios:
- ✅ Apps no críticas (tier2 o tier3)
- ✅ Bajo tráfico
- ✅ Equipo disponible para testing

**3.2. Convertir Application → metadata.yaml**

**Antes (POC)**:
```yaml
# argocd/applications/dev/my-app.yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: my-app-dev
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://github.com/bcocbo/eks_baseline_chart_Helm
    path: .
    helm:
      valueFiles:
        - https://raw.githubusercontent.com/bcocbo/gitops-apps/main/values/dev/my-app/values.yaml
  destination:
    server: https://kubernetes.default.svc
    namespace: dev
  syncPolicy:
    automated:
      prune: true
      selfHeal: true
```

**Después (Hybrid Enterprise)**:
```yaml
# values/dev/my-app/metadata.yaml
app:
  name: my-app
  businessUnit: bu1
  tier: tier2
  owner: team-platform
  team: platform-engineering

deployment:
  replicas:
    dev: 1
    staging: 2
    prod: 3

syncPolicy:
  dev:
    automated: true
    selfHeal: true
    prune: true
```

**3.3. Pasos de migración**

```bash
# 1. Crear metadata.yaml
mkdir -p values/dev/my-app
cat > values/dev/my-app/metadata.yaml <<EOF
app:
  name: my-app
  businessUnit: bu1
  tier: tier2
  owner: team-platform
  team: platform-engineering

deployment:
  replicas:
    dev: 1
    staging: 2
    prod: 3

syncPolicy:
  dev:
    automated: true
    selfHeal: true
    prune: true
EOF

# 2. Mover values.yaml existente
mv values/dev/my-app/values.yaml values/dev/my-app/settings.yaml

# 3. Crear version.yaml
cat > values/dev/my-app/version.yaml <<EOF
image:
  repository: YOUR_ECR_REGISTRY/my-app
  tag: latest
  pullPolicy: IfNotPresent
EOF

# 4. Commit y push
git add values/dev/my-app/
git commit -m "Migrate my-app to hybrid enterprise structure"
git push origin main

# 5. Verificar que ApplicationSet crea la Application
kubectl get application my-app-dev -n argocd-bu1

# 6. Una vez verificado, eliminar Application antigua
kubectl delete -f argocd/applications/dev/my-app.yaml
rm argocd/applications/dev/my-app.yaml
```

#### Semana 4: Validación y Ajustes

**4.1. Verificar despliegue**

```bash
# Verificar Application creada por ApplicationSet
kubectl get application my-app-dev -n argocd-bu1 -o yaml

# Verificar sync status
kubectl get application my-app-dev -n argocd-bu1 -o jsonpath='{.status.sync.status}'

# Verificar health
kubectl get application my-app-dev -n argocd-bu1 -o jsonpath='{.status.health.status}'
```

**4.2. Probar Argo Workflow**

```bash
# Instalar Argo CLI
curl -sLO https://github.com/argoproj/argo-workflows/releases/latest/download/argo-linux-amd64.gz
gunzip argo-linux-amd64.gz
chmod +x argo-linux-amd64
sudo mv argo-linux-amd64 /usr/local/bin/argo

# Aplicar WorkflowTemplate
kubectl apply -f examples/hybrid-enterprise-template/workflows/promote-staging.yaml

# Ejecutar workflow manualmente
argo submit --from workflowtemplate/hybrid-promote-to-staging \
  --parameter app-name=my-app \
  --parameter business-unit=bu1 \
  --parameter tier=tier2 \
  --parameter image-tag=latest \
  --watch

# Verificar resultado
argo get @latest
```

**4.3. Actualizar CI/CD pipeline**

```bash
# Actualizar workflow de GitHub Actions
cp examples/hybrid-enterprise-template/content/.github/workflows/ci-hybrid.yaml \
   my-app/.github/workflows/ci.yaml

# Configurar secrets en GitHub
# - AWS_ROLE_ARN
# - GITOPS_TOKEN
# - ECR_REGISTRY
# - ARGO_SERVER
# - ARGO_TOKEN
```

---

### Fase 3: Scale-out (Semanas 5-8)

#### Semana 5-6: Migrar 20-30 Apps

**5.1. Script de migración masiva**

```bash
#!/bin/bash
# migrate-apps.sh

APPS_TO_MIGRATE=(
  "app1:bu1:tier2"
  "app2:bu1:tier2"
  "app3:bu2:tier3"
  # ... más apps
)

for app_config in "${APPS_TO_MIGRATE[@]}"; do
  IFS=':' read -r app bu tier <<< "$app_config"
  
  echo "Migrating $app ($bu, $tier)..."
  
  # Crear metadata.yaml
  mkdir -p values/dev/$app
  cat > values/dev/$app/metadata.yaml <<EOF
app:
  name: $app
  businessUnit: $bu
  tier: $tier
  owner: team-platform
  team: platform-engineering

deployment:
  replicas:
    dev: 1
    staging: 2
    prod: 3

syncPolicy:
  dev:
    automated: true
    selfHeal: true
    prune: true
EOF
  
  # Mover values existentes
  if [ -f "values/dev/$app/values.yaml" ]; then
    mv values/dev/$app/values.yaml values/dev/$app/settings.yaml
  fi
  
  # Crear version.yaml si no existe
  if [ ! -f "values/dev/$app/version.yaml" ]; then
    cat > values/dev/$app/version.yaml <<EOF
image:
  repository: YOUR_ECR_REGISTRY/$app
  tag: latest
  pullPolicy: IfNotPresent
EOF
  fi
  
  echo "✅ $app migrated"
done

# Commit todo
git add values/
git commit -m "Migrate batch of apps to hybrid enterprise"
git push origin main
```

#### Semana 7-8: Crear ApplicationSets adicionales

```bash
# Crear ApplicationSets para otros BUs y tiers
for bu in bu1 bu2 bu3; do
  for tier in tier1 tier2 tier3; do
    cat > argocd/applicationsets/${bu}-${tier}.yaml <<EOF
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: ${bu}-${tier}-applications
  namespace: argocd-${bu}
  labels:
    bu: ${bu}
    tier: ${tier}
spec:
  # ... (copiar template)
EOF
    
    kubectl apply -f argocd/applicationsets/${bu}-${tier}.yaml
  done
done
```

---

### Fase 4: Enterprise Completo (Semanas 9-12)

#### Semana 9-10: Migrar Apps Críticas (Tier 1)

**9.1. Preparación especial para Tier 1**

```bash
# Tier 1 requiere:
# - Manual sync en todos los ambientes
# - Performance tests
# - Manual approval para prod
# - PagerDuty integration

# Actualizar metadata.yaml para tier1
cat > values/dev/critical-app/metadata.yaml <<EOF
app:
  name: critical-app
  businessUnit: bu1
  tier: tier1
  owner: team-platform
  team: platform-engineering

deployment:
  replicas:
    dev: 2
    staging: 3
    prod: 5

syncPolicy:
  dev:
    automated: false  # Manual even in dev
    selfHeal: false
    prune: false
  staging:
    automated: false
    selfHeal: false
    prune: false
  prod:
    automated: false
    selfHeal: false
    prune: false

testing:
  enableSmokeTests: true
  enableE2ETests: true
  enablePerformanceTests: true

monitoring:
  sla:
    target: "99.99%"
  alerts:
    pagerduty:
      enabled: true
      severity: critical
EOF
```

#### Semana 11: Cleanup y Optimización

**11.1. Eliminar Applications antiguas**

```bash
# Listar Applications antiguas (no gestionadas por ApplicationSet)
kubectl get applications -n argocd -l managed-by!=applicationset

# Eliminar Applications antiguas (después de verificar)
kubectl delete applications -n argocd -l managed-by!=applicationset

# Eliminar archivos de Applications individuales
rm -rf argocd/applications/
git add argocd/applications/
git commit -m "Remove individual Application files (migrated to ApplicationSet)"
git push origin main
```

**11.2. Optimizar ApplicationSets**

```bash
# Ajustar replicas de ArgoCD controller para sharding
kubectl scale deployment argocd-application-controller -n argocd --replicas=5

# Configurar sharding
kubectl set env deployment/argocd-application-controller \
  -n argocd \
  ARGOCD_CONTROLLER_REPLICAS=5
```

#### Semana 12: Documentación y Training

**12.1. Documentar proceso**

- ✅ Actualizar README.md
- ✅ Crear runbooks
- ✅ Documentar troubleshooting común

**12.2. Training para equipos**

- ✅ Sesión 1: Conceptos de ApplicationSet
- ✅ Sesión 2: Argo Workflows
- ✅ Sesión 3: Troubleshooting
- ✅ Sesión 4: Best practices

---

## 🔍 Troubleshooting

### Problema 1: ApplicationSet no crea Applications

**Síntomas**:
```bash
kubectl get applicationset bu1-tier2 -n argocd-bu1
# Status: No applications generated
```

**Solución**:
```bash
# Verificar logs del ApplicationSet controller
kubectl logs -n argocd deployment/argocd-applicationset-controller

# Verificar que metadata.yaml existe y es válido
cat values/dev/my-app/metadata.yaml

# Verificar filtros en ApplicationSet
kubectl get applicationset bu1-tier2 -n argocd-bu1 -o yaml | grep -A 10 "generators"
```

### Problema 2: Argo Workflow falla en Git promotion

**Síntomas**:
```bash
argo get @latest
# Step: copy-to-staging - Failed
```

**Solución**:
```bash
# Verificar secrets
kubectl get secret git-creds -n argo -o yaml

# Verificar permisos del token
# Token debe tener: repo, workflow, write:packages

# Re-crear secret con token correcto
kubectl delete secret git-creds -n argo
kubectl create secret generic git-creds \
  --from-literal=username=YOUR_USERNAME \
  --from-literal=password=YOUR_NEW_TOKEN \
  -n argo
```

### Problema 3: Application stuck en "OutOfSync"

**Síntomas**:
```bash
kubectl get application my-app-dev -n argocd-bu1
# STATUS: OutOfSync
```

**Solución**:
```bash
# Verificar diff
argocd app diff my-app-dev --namespace argocd-bu1

# Forzar sync
argocd app sync my-app-dev --namespace argocd-bu1 --force

# Si persiste, verificar values files
curl https://raw.githubusercontent.com/bcocbo/gitops-apps/main/values/dev/my-app/version.yaml
```

---

## 📊 Métricas de Éxito

### KPIs a Monitorear

| Métrica | Antes (POC) | Después (Hybrid) | Target |
|---------|-------------|------------------|--------|
| **Apps Gestionadas** | 10-50 | 1000+ | 1000+ |
| **Tiempo de Deployment** | 15-30 min | 5-10 min | <10 min |
| **Deployment Frequency** | 1-2/día | 10-20/día | 20+/día |
| **Change Failure Rate** | 15-20% | <5% | <5% |
| **MTTR** | 2-4 horas | <30 min | <1 hora |
| **Lead Time** | 2-3 días | 4-8 horas | <1 día |

### Dashboards

```bash
# Importar dashboards de Grafana
kubectl apply -f monitoring/dashboards/gitops-overview.json
kubectl apply -f monitoring/dashboards/argo-workflows.json
kubectl apply -f monitoring/dashboards/argocd-applicationset.json
```

---

## ✅ Checklist de Migración

### Pre-Migración
- [ ] ApplicationSet controller instalado
- [ ] Argo Workflows instalado
- [ ] RBAC configurado
- [ ] Secrets creados
- [ ] Estructura de repositorio creada
- [ ] ApplicationSets creados

### Por App
- [ ] metadata.yaml creado
- [ ] values.yaml → settings.yaml
- [ ] version.yaml creado
- [ ] ApplicationSet detecta la app
- [ ] Application creada automáticamente
- [ ] Sync exitoso
- [ ] Workflow probado
- [ ] CI/CD actualizado
- [ ] Application antigua eliminada

### Post-Migración
- [ ] Todas las apps migradas
- [ ] Applications antiguas eliminadas
- [ ] Documentación actualizada
- [ ] Training completado
- [ ] Métricas monitoreadas
- [ ] Runbooks creados

---

## 🆘 Soporte

- 💬 Slack: #gitops-migration
- 📧 Email: platform-team@company.com
- 📚 Docs: https://docs.company.com/hybrid-enterprise/migration

---

## 📚 Referencias

- [ApplicationSet Documentation](https://argo-cd.readthedocs.io/en/stable/user-guide/application-set/)
- [Argo Workflows Documentation](https://argoproj.github.io/argo-workflows/)
- [GitOps Best Practices](https://www.gitops.tech/)
