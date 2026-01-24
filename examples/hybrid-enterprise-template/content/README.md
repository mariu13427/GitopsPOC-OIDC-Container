# ${{ values.name }}

${{ values.description }}

## 📋 Información

- **Business Unit**: ${{ values.businessUnit }}
- **Tier**: ${{ values.tier }}
- **Owner**: ${{ values.owner }}
- **Team**: ${{ values.team }}

## 🏗️ Arquitectura

Esta aplicación está desplegada usando la **Estrategia Híbrida Enterprise**:

- ✅ **Backstage** para scaffolding
- ✅ **GitHub Actions** para CI/CD
- ✅ **ApplicationSet** para gestión automática en ArgoCD
- ✅ **Argo Workflows** para promoción automatizada con testing gates
- ✅ **Sharding** por Business Unit y Tier

## 🚀 Deployment Flow

```
1. Push to main/develop
   ↓
2. GitHub Actions (CI)
   ├─ Build & Test
   ├─ Push to ECR
   └─ Update GitOps repo
   ↓
3. ApplicationSet (ArgoCD)
   ├─ Detecta cambios en metadata.yaml
   ├─ Crea/actualiza Application
   └─ Sync to dev
   ↓
{% if values.enableAutoPromotion %}
4. Argo Workflow (Auto)
   ├─ Smoke tests en dev
   ├─ Promote to staging
   ├─ E2E tests en staging
   {% if values.tier == 'tier1' %}
   ├─ Performance tests
   └─ Manual approval → prod
   {% else %}
   └─ Auto-promote to prod
   {% endif %}
{% else %}
4. Manual Promotion
   └─ Ejecutar workflow manualmente
{% endif %}
```

## 🔗 Links

- **ArgoCD**: https://argocd-${{ values.businessUnit }}.example.com
- **Argo Workflows**: https://argo-workflows.example.com
- **Grafana Dashboard**: https://grafana.example.com/d/${{ values.name }}
- **GitOps Repo**: https://github.com/bcocbo/gitops-apps

## 📁 Estructura GitOps

```
gitops-apps/
└── values/
    ├── dev/
    │   └── ${{ values.name }}/
    │       ├── metadata.yaml    # ⭐ Detectado por ApplicationSet
    │       ├── version.yaml     # Actualizado por CI/CD
    │       └── settings.yaml    # Configuración de la app
    ├── staging/
    │   └── ${{ values.name }}/
    └── prod/
        └── ${{ values.name }}/
```

## 🧪 Testing

### Unit Tests

```bash
pytest tests/ --cov=. --cov-report=term
```

### Smoke Tests (Automático en Workflow)

- Health endpoint: `/health`
- API status: `/api/status`
- Response time: <2s

{% if values.enableE2ETests %}
### E2E Tests (Automático en Workflow)

- Homepage loads
- Health endpoint returns 200
- API status endpoint returns 200
{% endif %}

{% if values.tier == 'tier1' %}
### Performance Tests (Automático en Workflow)

- Load test: 50 concurrent users for 3 minutes
- Threshold: p95 < 500ms
- Error rate: <1%
{% endif %}

## 🔄 Promoción Manual

Si la promoción automática está deshabilitada, puedes promover manualmente:

### Dev → Staging

```bash
argo submit --from workflowtemplate/hybrid-promote-to-staging \
  --parameter app-name=${{ values.name }} \
  --parameter business-unit=${{ values.businessUnit }} \
  --parameter tier=${{ values.tier }} \
  --parameter image-tag=YOUR_IMAGE_TAG \
  --watch
```

### Staging → Prod

```bash
argo submit --from workflowtemplate/hybrid-promote-to-prod \
  --parameter app-name=${{ values.name }} \
  --parameter business-unit=${{ values.businessUnit }} \
  --parameter tier=${{ values.tier }} \
  --parameter image-tag=YOUR_IMAGE_TAG \
  --watch
```

## 🔐 RBAC

### Permisos por Rol

| Rol | Dev | Staging | Prod |
|-----|-----|---------|------|
| **Developer** | View | View | View |
| **Operator** | Sync | Sync | View |
| **Admin** | Full | Full | Full |

{% if values.tier == 'tier1' %}
### Tier 1 - Restricciones Adicionales

- ⚠️  Sync manual en todos los ambientes
- ⚠️  Aprobación manual para producción
- ⚠️  PagerDuty alerting habilitado
{% endif %}

## 📊 Monitoring

### Métricas

- **Prometheus**: http://prometheus.example.com
- **Grafana**: https://grafana.example.com/d/${{ values.name }}

### Logs

- **Kibana**: https://kibana.example.com
- **Query**: `kubernetes.labels.app:"${{ values.name }}"`

### Alertas

- **Slack**: #${{ values.businessUnit }}-alerts
{% if values.tier == 'tier1' %}
- **PagerDuty**: Enabled (Critical)
{% endif %}

## 🐛 Troubleshooting

### Application OutOfSync

```bash
# Ver diff
argocd app diff ${{ values.name }}-dev --namespace argocd-${{ values.businessUnit }}

# Forzar sync
argocd app sync ${{ values.name }}-dev --namespace argocd-${{ values.businessUnit }} --force
```

### Workflow Failed

```bash
# Ver logs del workflow
argo logs @latest -n argo

# Re-ejecutar workflow
argo resubmit @latest -n argo
```

### Rollback

```bash
# Rollback en ArgoCD
argocd app rollback ${{ values.name }}-prod --namespace argocd-${{ values.businessUnit }}

# O ejecutar workflow de rollback
argo submit --from workflowtemplate/rollback \
  --parameter app-name=${{ values.name }} \
  --parameter environment=prod
```

## 📚 Documentación

- [Developer Guide](https://docs.company.com/hybrid-enterprise/developer-guide)
- [Operator Guide](https://docs.company.com/hybrid-enterprise/operator-guide)
- [Migration Guide](https://docs.company.com/hybrid-enterprise/migration)
- [Troubleshooting](https://docs.company.com/hybrid-enterprise/troubleshooting)

## 🆘 Soporte

- 💬 Slack: #gitops-support
- 📧 Email: platform-team@company.com
- 🎫 Jira: PLATFORM project

---

**Creado con**: Backstage Hybrid Enterprise Template v2.0.0
