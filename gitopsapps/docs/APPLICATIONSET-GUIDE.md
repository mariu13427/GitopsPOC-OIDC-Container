# Guía de ApplicationSet para GitOps

## 📋 Tabla de Contenidos

1. [¿Qué es ApplicationSet?](#qué-es-applicationset)
2. [ApplicationSet vs App of Apps](#applicationset-vs-app-of-apps)
3. [Arquitectura](#arquitectura)
4. [Generadores Disponibles](#generadores-disponibles)
5. [Implementación Paso a Paso](#implementación-paso-a-paso)
6. [Ejemplos Prácticos](#ejemplos-prácticos)

---

## ¿Qué es ApplicationSet?

ApplicationSet es un controlador de ArgoCD que **genera automáticamente múltiples Applications** basándose en plantillas y generadores. Es la evolución del patrón "App of Apps".

### Ventajas sobre App of Apps

| Característica | App of Apps | ApplicationSet |
|----------------|-------------|----------------|
| **Escalabilidad** | Manual - una app por ambiente | Automático - genera apps dinámicamente |
| **Mantenimiento** | Alto - muchos archivos YAML | Bajo - una sola definición |
| **Multi-cluster** | Complejo | Nativo |
| **Multi-tenant** | Manual | Automático con generadores |
| **DRY Principle** | ❌ Repetición | ✅ Plantilla única |

---

## Arquitectura

![ApplicationSet Architecture](../../generated-diagrams/gitops-applicationset-architecture.png)

### Flujo de Trabajo

```
Developer Push → Git Repo → ApplicationSet Controller → Generate Apps → Deploy to K8s
```

**Componentes:**

1. **ApplicationSet Controller**: Observa cambios y genera Applications
2. **Generators**: Definen cómo descubrir aplicaciones/ambientes
3. **Template**: Plantilla para generar cada Application
4. **Applications**: Generadas automáticamente por el controller

---

## Generadores Disponibles

### 1. List Generator
Genera apps desde una lista estática.

```yaml
generators:
  - list:
      elements:
        - env: dev
          cluster: in-cluster
        - env: staging
          cluster: in-cluster
        - env: prod
          cluster: prod-cluster
```

### 2. Git Directory Generator
Descubre apps automáticamente desde carpetas en Git.

```yaml
generators:
  - git:
      repoURL: https://github.com/bcocbo/gitops-apps
      revision: HEAD
      directories:
        - path: values/*
```

### 3. Git File Generator
Genera apps desde archivos de configuración.

```yaml
generators:
  - git:
      repoURL: https://github.com/bcocbo/gitops-apps
      revision: HEAD
      files:
        - path: "values/*/config.json"
```

### 4. Cluster Generator
Genera apps para cada cluster registrado en ArgoCD.

```yaml
generators:
  - clusters:
      selector:
        matchLabels:
          environment: production
```

### 5. Matrix Generator
Combina múltiples generadores (apps × ambientes).

```yaml
generators:
  - matrix:
      generators:
        - git:
            directories:
              - path: values/*
        - list:
            elements:
              - env: dev
              - env: staging
              - env: prod
```

---

## Implementación Paso a Paso

### Paso 1: Estructura de Carpetas

Reorganiza tu repo para ApplicationSet:

```
gitops-apps/
├── argocd/
│   ├── applicationsets/
│   │   ├── all-apps.yaml           # ⭐ ApplicationSet principal
│   │   └── prod-apps.yaml          # ApplicationSet solo para prod
│   ├── projects/
│   │   ├── dev-project.yaml
│   │   ├── staging-project.yaml
│   │   └── prod-project.yaml
│   └── bootstrap/
│       └── root-applicationset.yaml # Bootstrap inicial
├── values/
│   ├── dev/
│   │   ├── app1/
│   │   │   ├── version.yaml
│   │   │   ├── replicas.yaml
│   │   │   └── settings.yaml
│   │   └── app2/
│   ├── staging/
│   └── prod/
└── base/
    └── common-values.yaml
```

### Paso 2: Crear ApplicationSet Principal


Crea `argocd/applicationsets/all-apps.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: all-applications
  namespace: argocd
spec:
  # Generador: descubre apps desde carpetas en Git
  generators:
    - matrix:
        generators:
          # Generator 1: Descubre aplicaciones
          - git:
              repoURL: https://github.com/bcocbo/gitops-apps
              revision: HEAD
              directories:
                - path: values/dev/*
                - path: values/staging/*
                - path: values/prod/*
          
          # Generator 2: Metadata por ambiente
          - list:
              elements:
                - env: dev
                  project: dev
                  syncPolicy: auto
                  selfHeal: "true"
                - env: staging
                  project: staging
                  syncPolicy: auto
                  selfHeal: "false"
                - env: prod
                  project: prod
                  syncPolicy: manual
                  selfHeal: "false"
  
  # Plantilla para generar cada Application
  template:
    metadata:
      name: '{{path.basename}}-{{env}}'
      labels:
        app: '{{path.basename}}'
        environment: '{{env}}'
    spec:
      project: '{{project}}'
      
      source:
        repoURL: https://github.com/bcocbo/eks_baseline_chart_Helm
        targetRevision: HEAD
        path: .
        helm:
          valueFiles:
            - https://raw.githubusercontent.com/bcocbo/gitops-apps/main/{{path}}/version.yaml
            - https://raw.githubusercontent.com/bcocbo/gitops-apps/main/{{path}}/replicas.yaml
            - https://raw.githubusercontent.com/bcocbo/gitops-apps/main/{{path}}/settings.yaml
      
      destination:
        server: https://kubernetes.default.svc
        namespace: '{{env}}'
      
      syncPolicy:
        automated:
          prune: true
          selfHeal: {{selfHeal}}
        syncOptions:
          - CreateNamespace=true
```

### Paso 3: Bootstrap del ApplicationSet

Crea `argocd/bootstrap/root-applicationset.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: applicationsets
  namespace: argocd
  finalizers:
    - resources-finalizer.argocd.argoproj.io
spec:
  project: default
  source:
    repoURL: https://github.com/bcocbo/gitops-apps
    targetRevision: HEAD
    path: argocd/applicationsets
  destination:
    server: https://kubernetes.default.svc
    namespace: argocd
  syncPolicy:
    automated:
      prune: true
      selfHeal: true
```

### Paso 4: Aplicar el Bootstrap

```bash
# 1. Aplicar el bootstrap
kubectl apply -f argocd/bootstrap/root-applicationset.yaml

# 2. Verificar que el ApplicationSet se creó
kubectl get applicationset -n argocd

# 3. Ver las Applications generadas
kubectl get applications -n argocd

# Deberías ver algo como:
# app1-dev
# app1-staging
# app1-prod
# app2-dev
# app2-staging
# app2-prod
```

### Paso 5: Agregar Nueva Aplicación

Para agregar una nueva app, solo crea la carpeta:

```bash
# Crear estructura para nueva app
mkdir -p values/dev/app3
mkdir -p values/staging/app3
mkdir -p values/prod/app3

# Crear archivos de configuración
cat > values/dev/app3/version.yaml <<EOF
image:
  repository: ghcr.io/bcocbo/app3
  tag: "v1.0.0"
EOF

cat > values/dev/app3/replicas.yaml <<EOF
replicaCount: 2
EOF

cat > values/dev/app3/settings.yaml <<EOF
env:
  - name: FEATURE_X
    value: "enabled"
EOF

# Commit y push
git add values/
git commit -m "Add app3"
git push

# ✨ ApplicationSet detecta automáticamente y crea las 3 Applications
# (app3-dev, app3-staging, app3-prod)
```

---

## Ejemplos Prácticos

### Ejemplo 1: ApplicationSet por Ambiente

Crea ApplicationSets separados para cada ambiente:

```yaml
# argocd/applicationsets/dev-apps.yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: dev-applications
  namespace: argocd
spec:
  generators:
    - git:
        repoURL: https://github.com/bcocbo/gitops-apps
        revision: HEAD
        directories:
          - path: values/dev/*
  
  template:
    metadata:
      name: '{{path.basename}}-dev'
    spec:
      project: dev
      source:
        repoURL: https://github.com/bcocbo/eks_baseline_chart_Helm
        targetRevision: HEAD
        path: .
        helm:
          valueFiles:
            - https://raw.githubusercontent.com/bcocbo/gitops-apps/main/{{path}}/version.yaml
      destination:
        server: https://kubernetes.default.svc
        namespace: dev
      syncPolicy:
        automated:
          prune: true
          selfHeal: true
```

### Ejemplo 2: ApplicationSet Multi-Cluster

Para desplegar en múltiples clusters:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: multi-cluster-apps
  namespace: argocd
spec:
  generators:
    - matrix:
        generators:
          # Apps desde Git
          - git:
              repoURL: https://github.com/bcocbo/gitops-apps
              revision: HEAD
              directories:
                - path: values/prod/*
          
          # Clusters desde ArgoCD
          - clusters:
              selector:
                matchLabels:
                  environment: production
  
  template:
    metadata:
      name: '{{path.basename}}-{{name}}'
    spec:
      project: prod
      source:
        repoURL: https://github.com/bcocbo/eks_baseline_chart_Helm
        targetRevision: HEAD
        path: .
        helm:
          valueFiles:
            - https://raw.githubusercontent.com/bcocbo/gitops-apps/main/{{path}}/version.yaml
      destination:
        server: '{{server}}'  # URL del cluster
        namespace: prod
      syncPolicy:
        automated:
          prune: true
          selfHeal: false
```

### Ejemplo 3: ApplicationSet con Pull Request Generator

Para preview environments:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: pr-preview-apps
  namespace: argocd
spec:
  generators:
    - pullRequest:
        github:
          owner: bcocbo
          repo: my-app
          tokenRef:
            secretName: github-token
            key: token
        requeueAfterSeconds: 60
  
  template:
    metadata:
      name: 'pr-{{number}}-{{branch}}'
    spec:
      project: preview
      source:
        repoURL: https://github.com/bcocbo/eks_baseline_chart_Helm
        targetRevision: HEAD
        path: .
        helm:
          parameters:
            - name: image.tag
              value: 'pr-{{number}}'
      destination:
        server: https://kubernetes.default.svc
        namespace: 'preview-pr-{{number}}'
      syncPolicy:
        automated:
          prune: true
          selfHeal: true
```

### Ejemplo 4: ApplicationSet con Merge Generator

Combina configuración de múltiples fuentes:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: merged-config-apps
  namespace: argocd
spec:
  generators:
    - merge:
        mergeKeys:
          - name
        generators:
          # Base config desde Git
          - git:
              repoURL: https://github.com/bcocbo/gitops-apps
              revision: HEAD
              files:
                - path: "values/*/config.json"
          
          # Override desde cluster labels
          - clusters:
              selector:
                matchLabels:
                  environment: production
              values:
                syncPolicy: manual
                replicas: 3
  
  template:
    metadata:
      name: '{{name}}'
    spec:
      project: '{{project}}'
      source:
        repoURL: https://github.com/bcocbo/eks_baseline_chart_Helm
        targetRevision: HEAD
        path: .
        helm:
          parameters:
            - name: replicaCount
              value: '{{replicas}}'
      destination:
        server: '{{server}}'
        namespace: '{{namespace}}'
      syncPolicy:
        automated:
          prune: true
```

---

## Comparación: App of Apps vs ApplicationSet

### Escenario: 3 apps × 3 ambientes = 9 Applications

**Con App of Apps:**

```
argocd/
├── app-of-apps.yaml              # 1 archivo
└── applications/
    ├── dev/
    │   ├── app1.yaml             # 9 archivos
    │   ├── app2.yaml
    │   └── app3.yaml
    ├── staging/
    │   ├── app1.yaml
    │   ├── app2.yaml
    │   └── app3.yaml
    └── prod/
        ├── app1.yaml
        ├── app2.yaml
        └── app3.yaml
```

**Total: 10 archivos YAML**

**Con ApplicationSet:**

```
argocd/
├── bootstrap/
│   └── root-applicationset.yaml  # 1 archivo
└── applicationsets/
    └── all-apps.yaml             # 1 archivo
```

**Total: 2 archivos YAML** ✨

---

## Comandos Útiles

```bash
# Ver ApplicationSets
kubectl get applicationset -n argocd

# Ver detalles de un ApplicationSet
kubectl describe applicationset all-applications -n argocd

# Ver Applications generadas
kubectl get applications -n argocd -l app=my-app

# Ver logs del controller
kubectl logs -n argocd -l app.kubernetes.io/name=argocd-applicationset-controller

# Forzar refresh de un ApplicationSet
kubectl patch applicationset all-applications -n argocd \
  --type merge -p '{"metadata":{"annotations":{"argocd.argoproj.io/refresh":"hard"}}}'

# Eliminar ApplicationSet (elimina todas las apps generadas)
kubectl delete applicationset all-applications -n argocd
```

---

## Troubleshooting

### Problema: Applications no se generan

```bash
# 1. Verificar logs del controller
kubectl logs -n argocd -l app.kubernetes.io/name=argocd-applicationset-controller

# 2. Verificar que el generador encuentra recursos
kubectl get applicationset all-applications -n argocd -o yaml

# 3. Verificar permisos del ServiceAccount
kubectl get clusterrole argocd-applicationset-controller -o yaml
```

### Problema: Applications se crean pero no sincronizan

```bash
# Verificar la Application generada
kubectl get application app1-dev -n argocd -o yaml

# Ver eventos
kubectl get events -n argocd --field-selector involvedObject.name=app1-dev
```

---

## Migración desde App of Apps

### Paso 1: Backup

```bash
# Exportar todas las Applications actuales
kubectl get applications -n argocd -o yaml > backup-applications.yaml
```

### Paso 2: Crear ApplicationSet

```bash
# Aplicar el nuevo ApplicationSet
kubectl apply -f argocd/applicationsets/all-apps.yaml
```

### Paso 3: Eliminar App of Apps

```bash
# Eliminar el App of Apps (sin eliminar las apps hijas)
kubectl delete application app-of-apps -n argocd --cascade=false
```

### Paso 4: Limpiar Applications antiguas

```bash
# Las Applications antiguas seguirán existiendo
# El ApplicationSet creará nuevas con nombres diferentes
# Elimina las antiguas manualmente después de verificar
kubectl delete application old-app1-dev -n argocd
```

---

## Best Practices

1. **Usa Matrix Generator** para combinar apps × ambientes
2. **Separa ApplicationSets** por criticidad (dev vs prod)
3. **Usa labels** para filtrar y organizar Applications
4. **Implementa Progressive Sync** para producción
5. **Usa Git File Generator** para configuración dinámica
6. **Implementa RBAC** por ApplicationSet
7. **Monitorea el controller** con Prometheus/Grafana

---

## Referencias

- [ArgoCD ApplicationSet Documentation](https://argo-cd.readthedocs.io/en/stable/user-guide/application-set/)
- [ApplicationSet Generators](https://argocd-applicationset.readthedocs.io/en/stable/Generators/)
- [Best Practices](https://argo-cd.readthedocs.io/en/stable/user-guide/best_practices/)
