# GitOps Apps Repository

Repositorio centralizado para la configuración de despliegue de aplicaciones usando GitOps con ArgoCD.

![GitOps Strategies Comparison](generated-diagrams/gitops-strategies-comparison.png)

## 🚀 Quick Start

```bash
# Opción 1: ApplicationSet (Recomendado para empezar)
kubectl apply -f argocd/bootstrap/root-app-example.yaml

# Opción 2: Ver comparación completa
cat docs/PROMOTION-STRATEGIES.md

# Opción 3: Referencia rápida
cat docs/QUICK-REFERENCE.md
```

## 📖 Índice de Documentación

### 🎯 Para Empezar
1. **[Comparación de Estrategias](docs/PROMOTION-STRATEGIES.md)** - Elige la mejor estrategia
2. **[Referencia Rápida](docs/QUICK-REFERENCE.md)** - Comandos y decisiones rápidas

### 📚 Guías por Estrategia
3. **[ApplicationSet Guide](docs/APPLICATIONSET-GUIDE.md)** - Gestión declarativa (Simple)
4. **[Azure DevOps Promotion](docs/AZURE-DEVOPS-PROMOTION.md)** - CI/CD empresarial
5. **[Argo Workflows Promotion](docs/ARGO-WORKFLOWS-PROMOTION.md)** - Orquestación flexible
6. **[Estrategia Híbrida](docs/HYBRID-STRATEGY.md)** - Lo mejor de los 3 mundos

### 🏢 Enterprise (3000+ devs, 1000+ apps)
7. **[Enterprise Scale Hybrid](docs/ENTERPRISE-SCALE-HYBRID.md)** - Arquitectura para escala
8. **[Executive Summary](docs/EXECUTIVE-SUMMARY.md)** - Resumen ejecutivo y ROI

## 📁 Estructura

```
gitops-apps/
├── argocd/
│   ├── applicationsets/       # ⭐ ApplicationSets (recomendado)
│   │   └── all-apps-example.yaml
│   ├── bootstrap/             # Bootstrap inicial
│   │   └── root-app-example.yaml
│   ├── projects/              # Proyectos de ArgoCD por entorno
│   │   ├── dev-project.yaml
│   │   ├── staging-project.yaml
│   │   └── prod-project.yaml
│   └── applications/          # [Deprecated] App of Apps
├── values/                    # Valores por aplicación y entorno
│   ├── dev/
│   │   └── {app-name}/
│   │       ├── version.yaml   # Solo versión de imagen
│   │       ├── replicas.yaml  # Solo réplicas
│   │       └── settings.yaml  # Settings promovibles
│   ├── staging/
│   └── prod/
├── base/                      # Configuración común
│   └── common-values.yaml
├── docs/                      # 📚 Documentación completa
│   ├── PROMOTION-STRATEGIES.md      # Comparación de estrategias
│   ├── APPLICATIONSET-GUIDE.md      # Guía de ApplicationSet
│   ├── AZURE-DEVOPS-PROMOTION.md    # Guía de Azure DevOps
│   └── ARGO-WORKFLOWS-PROMOTION.md  # Guía de Argo Workflows
└── README.md
```

## 📚 Documentación

### Guías Completas

1. **[Comparación de Estrategias](docs/PROMOTION-STRATEGIES.md)** - Elige la mejor estrategia
2. **[ApplicationSet Guide](docs/APPLICATIONSET-GUIDE.md)** - Gestión declarativa (Recomendado)
3. **[Azure DevOps Promotion](docs/AZURE-DEVOPS-PROMOTION.md)** - CI/CD con Azure
4. **[Argo Workflows Promotion](docs/ARGO-WORKFLOWS-PROMOTION.md)** - Orquestación K8s nativa

### Diagramas Visuales

Todos los diagramas están en `generated-diagrams/`:
- `gitops-applicationset-architecture.png`
- `azure-devops-promotion-flow.png`
- `argo-workflows-promotion-flow.png`

---

## 🎯 Estrategias de Promoción

### Opción 1: ApplicationSet (⭐ Recomendado)

**Ventajas:**
- ✅ Simple y declarativo
- ✅ Gestión automática de apps
- ✅ Multi-cluster nativo
- ✅ Sin costo adicional

**Cuándo usar:**
- Muchas aplicaciones similares
- Despliegues multi-ambiente
- Equipos que conocen ArgoCD

**Quick Start:**
```bash
kubectl apply -f argocd/bootstrap/root-app-example.yaml
```

[Ver guía completa →](docs/APPLICATIONSET-GUIDE.md)

---

### Opción 2: Azure DevOps

**Ventajas:**
- ✅ UI completa y familiar
- ✅ Testing gates integrados
- ✅ Aprobaciones empresariales
- ✅ Integración con Azure

**Cuándo usar:**
- Organizaciones con Azure
- Equipos no familiarizados con K8s
- Compliance estricto

[Ver guía completa →](docs/AZURE-DEVOPS-PROMOTION.md)

---

### Opción 3: Argo Workflows

**Ventajas:**
- ✅ Máxima flexibilidad
- ✅ Rollback automático
- ✅ Testing gates complejos
- ✅ Todo en Kubernetes

**Cuándo usar:**
- Promociones complejas
- Rollback automático
- Equipos que dominan K8s

[Ver guía completa →](docs/ARGO-WORKFLOWS-PROMOTION.md)

---

## 🔄 Flujo de Promoción

### Con ApplicationSet

```bash
# 1. Actualizar dev
echo 'image: {tag: "v1.2.3"}' > values/dev/my-app/version.yaml
git commit -m "Update dev" && git push

# 2. Promover a staging (manual)
cp values/dev/my-app/version.yaml values/staging/my-app/
git commit -m "Promote to staging" && git push

# 3. Promover a prod (manual)
cp values/staging/my-app/version.yaml values/prod/my-app/
git commit -m "Promote to prod" && git push
```

### Con Azure DevOps

```bash
# 1. Push code → CI pipeline auto-builds
git push origin main

# 2. CD pipeline auto-deploys to dev
# 3. Smoke tests pass → Auto-creates PR to staging
# 4. E2E tests pass → Manual approval → Merge
# 5. Performance tests → Senior approval → Deploy to prod
```

### Con Argo Workflows

```bash
# 1. Push to dev triggers Argo Events
git push origin main

# 2. Workflow auto-executes:
#    - Validate dev
#    - Run smoke tests
#    - Promote to staging
#    - Run E2E tests
#    - Wait for approval
#    - Promote to prod
#    - Rollback if fails
```

---

## 📊 Comparación Rápida

| Característica | ApplicationSet | Azure DevOps | Argo Workflows |
|----------------|----------------|--------------|----------------|
| **Complejidad** | 🟢 Baja | 🟡 Media | 🔴 Alta |
| **Costo** | 🟢 Gratis | 🔴 Pago | 🟢 Gratis |
| **Testing Gates** | 🔴 Limitado | 🟢 Completo | 🟢 Completo |
| **Rollback Auto** | 🔴 No | 🟢 Sí | 🟢 Sí |
| **Multi-cluster** | 🟢 Nativo | 🟡 Complejo | 🟢 Nativo |
| **GitOps Native** | 🟢 Sí | 🔴 No | 🟢 Sí |

[Ver comparación completa →](docs/PROMOTION-STRATEGIES.md)

---

## Entornos

### Development (dev)
- **Namespace**: `dev`
- **Sync Policy**: Automático con self-heal
- **Recursos**: Límites bajos para desarrollo

### Staging (staging)
- **Namespace**: `staging`
- **Sync Policy**: Automático con self-heal
- **Recursos**: Similares a producción

### Production (prod)
- **Namespace**: `prod`
- **Sync Policy**: Manual o con aprobaciones
- **Recursos**: Configuración optimizada para producción

## Chart Transversal

Todas las aplicaciones usan el chart base:
- **Repositorio**: https://github.com/bcocbo/eks_baseline_chart_Helm
- **Path**: `.`

El chart proporciona:
- Deployment con security best practices
- Service, Ingress, HPA
- ConfigMap y Secret support
- Probes configurables

## Ejemplo de Values

```yaml
# values/dev/my-app/values.yaml
replicaCount: 2

image:
  repository: ghcr.io/bcocbo/my-app
  tag: "sha-abc123"
  pullPolicy: Always

service:
  type: ClusterIP
  port: 80
  targetPort: 3000

ingress:
  enabled: true
  className: nginx
  hosts:
    - host: my-app-dev.example.com
      paths:
        - path: /
          pathType: Prefix

resources:
  limits:
    cpu: 500m
    memory: 512Mi
  requests:
    cpu: 100m
    memory: 128Mi
```

## Ejemplo de ArgoCD Application

```yaml
# argocd/applications/dev/my-app.yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: my-app
  namespace: argocd
spec:
  project: dev
  source:
    repoURL: https://github.com/bcocbo/eks_baseline_chart_Helm
    targetRevision: HEAD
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

## Mantenimiento

### Actualizar Chart Transversal

Para actualizar todas las apps a una nueva versión del chart:

1. Actualizar `targetRevision` en las Applications
2. Commit y push
3. ArgoCD sincronizará automáticamente

### Rollback

Para hacer rollback de una aplicación:

```bash
# Revertir el commit que cambió el imageTag
git revert <commit-hash>
git push origin main

# O manualmente editar values.yaml con el tag anterior
```

## Seguridad

- ✅ Repositorio público para configuración (sin secretos)
- ✅ Secretos manejados por Kubernetes Secrets o External Secrets Operator
- ✅ Revisión de PRs requerida antes de merge
- ✅ Protección de branch `main`

## Soporte y Recursos

### 📖 Documentación
- [Comparación de Estrategias](docs/PROMOTION-STRATEGIES.md)
- [ApplicationSet Guide](docs/APPLICATIONSET-GUIDE.md)
- [Azure DevOps Guide](docs/AZURE-DEVOPS-PROMOTION.md)
- [Argo Workflows Guide](docs/ARGO-WORKFLOWS-PROMOTION.md)

### 🎨 Diagramas
- Ver carpeta `generated-diagrams/` para arquitecturas visuales

### 💬 Contacto
- Slack: #platform-team
- Email: platform-team@example.com

### 🔗 Referencias
- [ArgoCD Documentation](https://argo-cd.readthedocs.io/)
- [ApplicationSet Documentation](https://argocd-applicationset.readthedocs.io/)
- [Argo Workflows Documentation](https://argoproj.github.io/argo-workflows/)
- [Azure DevOps Documentation](https://docs.microsoft.com/en-us/azure/devops/)
- [Codefresh GitOps Best Practices](https://codefresh.io/learn/argo-cd/)
