# Referencia Rápida: GitOps Promotion Strategies

## 🎯 Decisión en 30 Segundos

```
¿Necesitas testing gates complejos?
├─ NO  → ApplicationSet ✅
└─ SÍ
   ├─ ¿Ya usas Azure?
   │  ├─ SÍ  → Azure DevOps ✅
   │  └─ NO  → Argo Workflows ✅
   └─ ¿Tu equipo domina K8s?
      ├─ SÍ  → Argo Workflows ✅
      └─ NO  → Azure DevOps ✅
```

---

## 📋 Cheat Sheets

### ApplicationSet

```bash
# Crear ApplicationSet
kubectl apply -f argocd/applicationsets/all-apps.yaml

# Ver apps generadas
kubectl get applications -n argocd

# Agregar nueva app
mkdir -p values/dev/new-app
echo 'image: {tag: "v1.0"}' > values/dev/new-app/version.yaml
git add . && git commit -m "Add app" && git push

# Promover dev → staging
cp values/dev/my-app/version.yaml values/staging/my-app/
git commit -m "Promote" && git push
```

### Azure DevOps

```bash
# Trigger CI
git push origin main

# Ver pipeline status
az pipelines runs list --pipeline-ids 123

# Aprobar PR
az repos pr update --id 789 --status completed

# Rollback
git revert HEAD && git push
```

### Argo Workflows

```bash
# Instalar
kubectl create ns argo
kubectl apply -n argo -f https://github.com/argoproj/argo-workflows/releases/latest/download/install.yaml

# Ejecutar workflow
argo submit -n argo workflows/promote.yaml \
  --parameter app-name=my-app \
  --parameter image-tag=v1.2.3

# Ver status
argo get promote-abc123 -n argo

# Ver logs
argo logs -n argo promote-abc123 -f

# Aprobar paso manual
kubectl patch workflow promote-abc123 -n argo \
  --type merge -p '{"spec":{"suspend":null}}'
```

---

## 🔄 Flujos de Promoción

### ApplicationSet (Simple)

```
Dev → Staging → Prod
 ↓       ↓        ↓
cp    commit   commit
```

**Tiempo:** ~5 minutos (manual)

### Azure DevOps (Automático con Gates)

```
Dev → [Smoke] → Staging → [E2E] → Prod
 ↓      ✓         ↓        ✓       ↓
auto   gate      PR      gate    PR
```

**Tiempo:** ~30-60 minutos (automático)

### Argo Workflows (Flexible)

```
Dev → [Tests] → Staging → [Approval] → Prod → [Rollback?]
 ↓      ✓         ↓          ✓          ↓         ✓
auto   gate      auto      manual     auto      auto
```

**Tiempo:** ~20-40 minutos (semi-automático)

---

## 📊 Matriz de Decisión

| Criterio | ApplicationSet | Azure DevOps | Argo Workflows |
|----------|----------------|--------------|----------------|
| **Setup Time** | 10 min | 2 hours | 1 hour |
| **Learning Curve** | 1 day | 3 days | 1 week |
| **Monthly Cost** | $0 | $40-200 | $0 |
| **Maintenance** | Low | Medium | Medium |
| **Flexibility** | Low | High | Very High |

---

## 🚀 Quick Start Commands

### Opción 1: ApplicationSet

```bash
# 1. Bootstrap
kubectl apply -f argocd/bootstrap/root-app-example.yaml

# 2. Verificar
kubectl get applicationset -n argocd
kubectl get applications -n argocd

# 3. Listo! ✅
```

### Opción 2: Azure DevOps

```bash
# 1. Crear pipelines en Azure DevOps UI
# 2. Configurar service connections
# 3. Push code
git push origin main

# 4. Listo! Pipeline auto-ejecuta ✅
```

### Opción 3: Argo Workflows

```bash
# 1. Instalar
kubectl create ns argo
kubectl apply -n argo -f https://github.com/argoproj/argo-workflows/releases/latest/download/install.yaml

# 2. Aplicar RBAC
kubectl apply -f workflows/rbac.yaml

# 3. Crear workflow
kubectl apply -f workflows/promote-to-staging.yaml

# 4. Ejecutar
argo submit -n argo workflows/promote-to-staging.yaml

# 5. Listo! ✅
```

---

## 🔧 Troubleshooting Rápido

### ApplicationSet no genera apps

```bash
# Ver logs
kubectl logs -n argocd -l app.kubernetes.io/name=argocd-applicationset-controller

# Forzar refresh
kubectl patch applicationset all-apps -n argocd \
  --type merge -p '{"metadata":{"annotations":{"argocd.argoproj.io/refresh":"hard"}}}'
```

### Azure DevOps pipeline falla

```bash
# Ver logs
az pipelines runs show --id <run-id>

# Re-run
az pipelines run --name "My-Pipeline"
```

### Argo Workflow stuck

```bash
# Ver status
kubectl get workflow -n argo

# Ver logs
argo logs -n argo <workflow-name>

# Terminar workflow
argo terminate -n argo <workflow-name>
```

---

## 📈 Métricas Clave

### Deployment Frequency

- **ApplicationSet**: Alta (minutos)
- **Azure DevOps**: Media (30-60 min)
- **Argo Workflows**: Alta (20-40 min)

### Lead Time for Changes

- **ApplicationSet**: Bajo (5 min)
- **Azure DevOps**: Medio (1-2 hours)
- **Argo Workflows**: Bajo (30 min)

### Mean Time to Recovery

- **ApplicationSet**: Medio (manual rollback)
- **Azure DevOps**: Bajo (automated rollback)
- **Argo Workflows**: Bajo (automated rollback)

---

## 🎓 Recursos de Aprendizaje

### Tutoriales (15 min cada uno)

1. **ApplicationSet**: [Ver guía](./APPLICATIONSET-GUIDE.md#implementación-paso-a-paso)
2. **Azure DevOps**: [Ver guía](./AZURE-DEVOPS-PROMOTION.md#configuración-paso-a-paso)
3. **Argo Workflows**: [Ver guía](./ARGO-WORKFLOWS-PROMOTION.md#configuración-paso-a-paso)

### Videos Recomendados

- [ArgoCD ApplicationSet Tutorial](https://www.youtube.com/watch?v=vpWQeoaiRM4)
- [Azure DevOps GitOps](https://www.youtube.com/watch?v=4JzIjmJfZ0o)
- [Argo Workflows Intro](https://www.youtube.com/watch?v=UMaivwrAyTA)

---

## 💡 Tips Pro

### ApplicationSet

```yaml
# Usa Matrix generator para apps × ambientes
generators:
  - matrix:
      generators:
        - git: {...}
        - list: {...}
```

### Azure DevOps

```yaml
# Usa templates para reutilizar pipelines
extends:
  template: templates/deploy.yml
  parameters:
    environment: staging
```

### Argo Workflows

```yaml
# Usa artifacts para compartir datos entre pasos
outputs:
  artifacts:
    - name: version
      path: /tmp/version.txt
```

---

## 🔗 Links Útiles

- [Comparación Completa](./PROMOTION-STRATEGIES.md)
- [ApplicationSet Docs](./APPLICATIONSET-GUIDE.md)
- [Azure DevOps Docs](./AZURE-DEVOPS-PROMOTION.md)
- [Argo Workflows Docs](./ARGO-WORKFLOWS-PROMOTION.md)
- [Diagramas](../generated-diagrams/)

---

## ❓ FAQ

**P: ¿Puedo combinar estrategias?**
R: Sí! Usa ApplicationSet para gestión + Argo Workflows para promoción.

**P: ¿Cuál es más barato?**
R: ApplicationSet y Argo Workflows son gratis (solo infra K8s).

**P: ¿Cuál es más fácil?**
R: ApplicationSet es el más simple para empezar.

**P: ¿Cuál es más potente?**
R: Argo Workflows ofrece máxima flexibilidad.

**P: ¿Necesito ArgoCD?**
R: Sí, todas las estrategias usan ArgoCD para CD.
