# Payment Service - Configuration Repository

## 📋 Overview

This repository contains all Kubernetes configuration for the **payment-service** across all environments (dev, staging, prod).

**Related Repositories**:
- **Source Code**: [payment-service-source](https://github.com/my-company/payment-service-source)
- **Config** (this repo): [payment-service-config](https://github.com/my-company/payment-service-config)
- **GitOps**: [gitops-apps](https://github.com/my-company/gitops-apps)

---

## 🏗️ Repository Structure

```
payment-service-config/
├── metadata.yaml                    # App metadata (for ApplicationSet discovery)
├── base/
│   └── common.yaml                 # Common values for all environments
├── environments/
│   ├── dev/
│   │   ├── version.yaml           # Image version (updated by CI)
│   │   └── settings.yaml          # Dev-specific configuration
│   ├── staging/
│   │   ├── version.yaml
│   │   └── settings.yaml
│   └── prod/
│       ├── version.yaml
│       └── settings.yaml
├── .github/
│   └── workflows/
│       └── validate.yaml          # YAML validation
├── scripts/
│   └── validate-resources.py     # Resource validation
└── README.md                       # This file
```

---

## 📝 File Descriptions

### metadata.yaml
Contains app metadata used by ArgoCD ApplicationSet for discovery:
- App name, BU, tier
- Ownership and contact information
- Links to documentation and monitoring
- SLA and compliance requirements

### base/common.yaml
Values shared across all environments:
- Service configuration
- Security policies
- Network policies
- Common labels and annotations
- Prometheus alerts

### environments/{env}/version.yaml
Image version and deployment configuration:
- Docker image tag (updated by CI/CD)
- Replica count
- Resource limits
- Health checks
- Autoscaling settings

**⚠️ This file is automatically updated by CI/CD pipeline**

### environments/{env}/settings.yaml
Environment-specific application configuration:
- Feature flags
- Database connections
- External service URLs
- Logging and monitoring
- Security settings

**✏️ This file is manually managed by the team**

---

## 🔄 Workflows

### 1. Code Change (Version Update)

```mermaid
sequenceDiagram
    participant Dev as Developer
    participant Source as payment-service-source
    participant CI as GitHub Actions
    participant ECR as ECR Registry
    participant Config as payment-service-config
    participant ArgoCD as ArgoCD
    participant K8s as Kubernetes

    Dev->>Source: git push (code change)
    Source->>CI: Trigger CI
    CI->>CI: Build & Test
    CI->>ECR: Push image (v1.2.4)
    CI->>Config: Update version.yaml
    Config->>ArgoCD: Webhook
    ArgoCD->>K8s: Deploy new version
```

### 2. Configuration Change (Settings Update)

```mermaid
sequenceDiagram
    participant Dev as Developer
    participant Config as payment-service-config
    participant ArgoCD as ArgoCD
    participant K8s as Kubernetes

    Dev->>Config: Create PR (settings.yaml)
    Config->>Config: Run validation
    Dev->>Config: Merge PR
    Config->>ArgoCD: Webhook
    ArgoCD->>K8s: Apply new config
```

---

## 🚀 Making Changes

### Updating Configuration (settings.yaml)

1. **Create a branch**:
   ```bash
   git checkout -b feature/add-redis-cache
   ```

2. **Edit configuration**:
   ```bash
   vim environments/dev/settings.yaml
   ```

3. **Validate locally**:
   ```bash
   make validate
   ```

4. **Commit and push**:
   ```bash
   git add environments/dev/settings.yaml
   git commit -m "feat(dev): add Redis cache configuration"
   git push origin feature/add-redis-cache
   ```

5. **Create Pull Request**:
   - Go to GitHub
   - Create PR from your branch to `main`
   - Wait for validation checks to pass
   - Request review from team member

6. **Merge and Deploy**:
   - After approval, merge PR
   - ArgoCD will automatically detect the change
   - For dev/staging: Auto-sync enabled
   - For prod: Manual sync required

### Updating Image Version (version.yaml)

**⚠️ This is done automatically by CI/CD. Manual updates are rare.**

If you need to manually update:

1. **Create a branch**:
   ```bash
   git checkout -b hotfix/rollback-to-v1.2.2
   ```

2. **Edit version.yaml**:
   ```bash
   vim environments/prod/version.yaml
   # Change image.tag to desired version
   ```

3. **Follow same PR process as above**

---

## ✅ Validation

### Automatic Validation (CI)

Every PR triggers automatic validation:
- ✅ YAML syntax check
- ✅ Schema validation
- ✅ Resource limits check
- ✅ Secret scanning
- ✅ Security policy check

### Manual Validation

```bash
# Validate all YAML files
make validate

# Validate specific environment
make validate-dev
make validate-staging
make validate-prod

# Check for secrets
make check-secrets

# Validate resource limits
make validate-resources
```

---

## 🔐 Security

### Secrets Management

**❌ NEVER commit secrets to this repository**

Use External Secrets Operator instead:

```yaml
# ❌ DON'T DO THIS
config:
  database:
    password: "supersecret123"

# ✅ DO THIS
config:
  database:
    passwordSecretName: payment-service-db-credentials
    passwordSecretKey: password

externalSecrets:
  - name: payment-service-db-credentials
    backend: aws-secrets-manager
    data:
      - key: dev/payment-service/database
        property: password
```

### Branch Protection

- **main** branch:
  - Requires 1 approval
  - Requires passing CI checks
  - No force push
  - No deletion

- **prod/** branches:
  - Requires 2 approvals
  - Requires passing CI checks
  - Requires security scan
  - No force push
  - No deletion

---

## 🔄 Rollback

### Rollback Configuration

```bash
# 1. Find the commit to rollback to
git log --oneline environments/prod/settings.yaml

# 2. Revert to previous version
git revert abc123

# 3. Push
git push origin main

# 4. ArgoCD will sync automatically (or manually for prod)
```

### Rollback Image Version

```bash
# 1. Find previous version
git log --oneline environments/prod/version.yaml

# 2. Check what version it was
git show abc123:environments/prod/version.yaml | grep tag

# 3. Update to previous version
git checkout -b hotfix/rollback-image
vim environments/prod/version.yaml  # Change tag
git commit -m "hotfix(prod): rollback to v1.2.2"
git push origin hotfix/rollback-image

# 4. Create PR and merge
```

---

## 📊 Monitoring

### ArgoCD Application

View deployment status:
```bash
# Get application status
argocd app get payment-service-dev
argocd app get payment-service-staging
argocd app get payment-service-prod

# View sync history
argocd app history payment-service-prod

# View diff
argocd app diff payment-service-prod
```

### Kubernetes Resources

```bash
# Check deployment
kubectl get deployment payment-service -n bu1-prod

# Check pods
kubectl get pods -n bu1-prod -l app=payment-service

# Check logs
kubectl logs -n bu1-prod -l app=payment-service --tail=100

# Check events
kubectl get events -n bu1-prod --field-selector involvedObject.name=payment-service
```

---

## 🆘 Troubleshooting

### Configuration not syncing

**Symptom**: Changes merged but not deployed

**Solution**:
```bash
# 1. Check ArgoCD application status
argocd app get payment-service-dev

# 2. Check for sync errors
argocd app get payment-service-dev -o yaml | grep -A 10 status

# 3. Force refresh
argocd app get payment-service-dev --refresh

# 4. Manual sync (if auto-sync disabled)
argocd app sync payment-service-dev
```

### Invalid YAML

**Symptom**: PR validation fails

**Solution**:
```bash
# 1. Validate locally
make validate

# 2. Check specific file
yamllint environments/dev/settings.yaml

# 3. Fix syntax errors
# 4. Commit and push again
```

### Resource limits too low

**Symptom**: Pods being OOMKilled or throttled

**Solution**:
```bash
# 1. Check current usage
kubectl top pods -n bu1-dev -l app=payment-service

# 2. Update version.yaml
vim environments/dev/version.yaml
# Increase resources.limits.memory

# 3. Create PR and merge
```

---

## 📚 Documentation

- **Service Documentation**: https://docs.company.com/services/payment-service
- **Runbook**: https://runbooks.company.com/payment-service
- **Architecture**: https://docs.company.com/architecture/payment-service
- **API Documentation**: https://api-docs.company.com/payment-service

---

## 👥 Team

- **Team**: Payments Engineering
- **Slack**: [#team-payments](https://company.slack.com/archives/team-payments)
- **Email**: payments@company.com
- **On-Call**: payments-oncall@company.com
- **PagerDuty**: https://company.pagerduty.com/services/PXXXXXX

---

## � Promotion Strategy (New)

We have implemented a **Trunk-Based Promotion** strategy using the files in `.github/workflows` and `scripts/`.

### Automation Scripts

- **`scripts/promote.sh`**:
  - **Function**: Copies `version.yaml` or `settings.yaml` from Source Env -> Target Env.
  - **Usage**: `./scripts/promote.sh [source] [target] [type]`
  - **Logic**: 
    - Validates paths.
    - Copies content.
    - Shows diff.
    - Advises on PR creation for Production.

### GitHub Workflows

1. **Manual Promotion (`promote-dispatch.yaml`)**
   - **Trigger**: Manual "Run Workflow" button.
   - **Parameters**: `target_env` (staging/prod), `change_type` (version/settings).
   - **Behavior**:
     - **To Staging**: Direct commit/push to `main` (Fast-Track).
     - **To Prod**: Creates a **Pull Request** for governance approval.

2. **Validation (`validate.yaml`)**
   - **Trigger**: On Pull Request to `environments/**`.
   - **Behavior**: Runs `yamllint` and custom policy checks (e.g., no 'latest' tag in prod).

---

## �📝 Changelog

### v2.1.0 (2026-01-20)
- Added Redis cache configuration
- Updated resource limits for prod
- Added new feature flags

### v2.0.0 (2026-01-15)
- Migrated to multi-repo strategy
- Separated version.yaml and settings.yaml
- Added External Secrets Operator integration

### v1.0.0 (2025-12-01)
- Initial configuration repository

---

## 🔗 Related Links

- [Multi-Repo Strategy Documentation](https://docs.company.com/gitops/multi-repo)
- [ApplicationSet Guide](https://docs.company.com/argocd/applicationset)
- [External Secrets Operator](https://external-secrets.io/)
- [Helm Chart Documentation](https://github.com/my-company/eks_baseline_chart_Helm)

---

**Last Updated**: 2026-01-20  
**Maintained By**: Payments Engineering Team
