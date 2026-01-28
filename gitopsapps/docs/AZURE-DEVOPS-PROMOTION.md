# Estrategia de Promoción GitOps con Azure DevOps

## 📋 Tabla de Contenidos

1. [Arquitectura](#arquitectura)
2. [Flujo de Promoción](#flujo-de-promoción)
3. [Configuración Paso a Paso](#configuración-paso-a-paso)
4. [Pipelines de Azure DevOps](#pipelines-de-azure-devops)
5. [Testing Gates](#testing-gates)
6. [Ejemplos Completos](#ejemplos-completos)

---

## Arquitectura

![Azure DevOps Promotion Flow](../../generated-diagrams/azure-devops-promotion-flow.png)

### Componentes Clave

1. **Azure Repos**: Repositorio de código fuente
2. **Azure Pipelines**: CI/CD pipelines
3. **Azure Repos (GitOps)**: Repositorio gitops-apps
4. **ArgoCD**: Continuous Deployment a Kubernetes
5. **Testing Gates**: Smoke, E2E, Performance tests

---

## Flujo de Promoción

### Flujo Completo: Dev → Staging → Prod

```
┌─────────────────────────────────────────────────────────────────┐
│ 1. DEVELOPER PUSH                                               │
│    Developer → Azure Repos (source code)                        │
└─────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────┐
│ 2. CI PIPELINE (Build & Test)                                   │
│    • Build Docker image                                         │
│    • Run unit tests                                             │
│    • Push image to ACR                                          │
│    • Tag: sha-abc123                                            │
└─────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────┐
│ 3. CD PIPELINE - DEV (Auto)                                     │
│    • Update values/dev/app/version.yaml                         │
│    • Commit to gitops-apps                                      │
│    • ArgoCD auto-sync → Deploy to Dev                           │
└─────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────┐
│ 4. SMOKE TESTS (Gate)                                           │
│    • Run smoke tests against Dev                                │
│    • ✅ Pass → Continue                                         │
│    • ❌ Fail → Stop pipeline                                    │
└─────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────┐
│ 5. CREATE PR TO STAGING                                         │
│    • Copy version.yaml: dev → staging                           │
│    • Copy settings.yaml: dev → staging                          │
│    • Create Pull Request                                        │
│    • Assign reviewers                                           │
└─────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────┐
│ 6. E2E TESTS (Gate)                                             │
│    • Run E2E tests against Staging                              │
│    • Run integration tests                                      │
│    • ✅ Pass → Enable PR approval                               │
│    • ❌ Fail → Block PR                                         │
└─────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────┐
│ 7. MANUAL APPROVAL                                              │
│    • Platform team reviews PR                                   │
│    • Approve → Merge PR                                         │
│    • ArgoCD auto-sync → Deploy to Staging                       │
└─────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────┐
│ 8. CREATE PR TO PROD                                            │
│    • Copy version.yaml: staging → prod                          │
│    • Copy settings.yaml: staging → prod                         │
│    • Create Pull Request                                        │
│    • Assign senior reviewers                                    │
└─────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────┐
│ 9. PERFORMANCE TESTS (Gate)                                     │
│    • Run performance tests                                      │
│    • Run security scans                                         │
│    • ✅ Pass → Enable PR approval                               │
│    • ❌ Fail → Block PR                                         │
└─────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────┐
│ 10. MANUAL APPROVAL + CHANGE WINDOW                             │
│    • Senior team reviews PR                                     │
│    • Check change window                                        │
│    • Approve → Merge PR                                         │
│    • ArgoCD MANUAL sync → Deploy to Prod                        │
└─────────────────────────────────────────────────────────────────┘
```

---

## Configuración Paso a Paso

### Paso 1: Estructura de Repositorios

Necesitas 2 repositorios en Azure Repos:

```
1. source-app (Código fuente)
   ├── src/
   ├── Dockerfile
   ├── azure-pipelines-ci.yml
   └── tests/

2. gitops-apps (Configuración GitOps)
   ├── values/
   │   ├── dev/
   │   ├── staging/
   │   └── prod/
   ├── argocd/
   └── azure-pipelines/
       ├── promote-to-staging.yml
       └── promote-to-prod.yml
```

### Paso 2: Configurar Service Connections

En Azure DevOps → Project Settings → Service Connections:

1. **Azure Container Registry**
   - Name: `ACR-Connection`
   - Registry: `myregistry.azurecr.io`

2. **GitHub/Azure Repos (GitOps)**
   - Name: `GitOps-Repo`
   - Repository: `gitops-apps`

3. **Kubernetes (ArgoCD)**
   - Name: `K8s-Dev`
   - Cluster: Dev cluster

### Paso 3: Crear Variable Groups

En Azure DevOps → Pipelines → Library:

```yaml
# Variable Group: "GitOps-Config"
GITOPS_REPO: "https://dev.azure.com/org/project/_git/gitops-apps"
GITOPS_BRANCH: "main"
ARGOCD_SERVER: "argocd.example.com"

# Variable Group: "ACR-Config"
ACR_NAME: "myregistry"
ACR_URL: "myregistry.azurecr.io"

# Variable Group: "Test-Config"
SMOKE_TEST_URL: "https://dev.example.com"
E2E_TEST_URL: "https://staging.example.com"
```

---

## Pipelines de Azure DevOps

### Pipeline 1: CI - Build & Push

`azure-pipelines-ci.yml` (en repo source-app):

```yaml
trigger:
  branches:
    include:
      - main
      - develop

variables:
  - group: ACR-Config
  - name: imageRepository
    value: 'my-app'
  - name: dockerfilePath
    value: '$(Build.SourcesDirectory)/Dockerfile'
  - name: tag
    value: 'sha-$(Build.SourceVersion)'

stages:
  - stage: Build
    displayName: 'Build and Test'
    jobs:
      - job: Build
        displayName: 'Build Docker Image'
        pool:
          vmImage: 'ubuntu-latest'
        
        steps:
          # 1. Checkout code
          - checkout: self
          
          # 2. Run unit tests
          - task: Bash@3
            displayName: 'Run Unit Tests'
            inputs:
              targetType: 'inline'
              script: |
                npm install
                npm run test:unit
          
          # 3. Build Docker image
          - task: Docker@2
            displayName: 'Build Docker Image'
            inputs:
              command: build
              repository: $(imageRepository)
              dockerfile: $(dockerfilePath)
              containerRegistry: 'ACR-Connection'
              tags: |
                $(tag)
                latest
          
          # 4. Scan image for vulnerabilities
          - task: Bash@3
            displayName: 'Scan Image'
            inputs:
              targetType: 'inline'
              script: |
                docker run --rm \
                  -v /var/run/docker.sock:/var/run/docker.sock \
                  aquasec/trivy image \
                  $(ACR_URL)/$(imageRepository):$(tag)
          
          # 5. Push to ACR
          - task: Docker@2
            displayName: 'Push to ACR'
            inputs:
              command: push
              repository: $(imageRepository)
              containerRegistry: 'ACR-Connection'
              tags: |
                $(tag)
                latest
          
          # 6. Publish image tag as artifact
          - task: PublishPipelineArtifact@1
            inputs:
              targetPath: '$(Pipeline.Workspace)'
              artifact: 'image-tag'
              publishLocation: 'pipeline'
            displayName: 'Publish Image Tag'
          
          # 7. Trigger CD pipeline for Dev
          - task: TriggerPipeline@1
            displayName: 'Trigger Deploy to Dev'
            inputs:
              serviceConnection: 'GitOps-Repo'
              project: '$(System.TeamProject)'
              Pipeline: 'CD-Deploy-Dev'
              Branch: 'main'
              Parameters: |
                {
                  "imageTag": "$(tag)",
                  "appName": "$(imageRepository)"
                }
```

### Pipeline 2: CD - Deploy to Dev

`azure-pipelines/deploy-dev.yml` (en repo gitops-apps):

```yaml
trigger: none  # Triggered by CI pipeline

parameters:
  - name: imageTag
    type: string
  - name: appName
    type: string

variables:
  - group: GitOps-Config
  - group: Test-Config

stages:
  - stage: UpdateGitOps
    displayName: 'Update GitOps Repo'
    jobs:
      - job: UpdateDev
        displayName: 'Update Dev Environment'
        pool:
          vmImage: 'ubuntu-latest'
        
        steps:
          # 1. Checkout gitops repo
          - checkout: self
            persistCredentials: true
          
          # 2. Update version.yaml
          - task: Bash@3
            displayName: 'Update version.yaml'
            inputs:
              targetType: 'inline'
              script: |
                APP_NAME="${{ parameters.appName }}"
                IMAGE_TAG="${{ parameters.imageTag }}"
                
                # Update dev version
                cat > values/dev/$APP_NAME/version.yaml <<EOF
                image:
                  repository: $(ACR_URL)/$APP_NAME
                  tag: "$IMAGE_TAG"
                  pullPolicy: Always
                EOF
                
                echo "Updated dev version to $IMAGE_TAG"
          
          # 3. Commit and push
          - task: Bash@3
            displayName: 'Commit Changes'
            inputs:
              targetType: 'inline'
              script: |
                git config user.email "azure-pipelines@example.com"
                git config user.name "Azure Pipelines"
                git add values/dev/${{ parameters.appName }}/version.yaml
                git commit -m "Deploy ${{ parameters.appName }}:${{ parameters.imageTag }} to dev"
                git push origin main
  
  - stage: SmokeTests
    displayName: 'Run Smoke Tests'
    dependsOn: UpdateGitOps
    jobs:
      - job: WaitForSync
        displayName: 'Wait for ArgoCD Sync'
        pool:
          vmImage: 'ubuntu-latest'
        steps:
          - task: Bash@3
            displayName: 'Wait for Deployment'
            inputs:
              targetType: 'inline'
              script: |
                echo "Waiting 60s for ArgoCD to sync..."
                sleep 60
      
      - job: RunSmokeTests
        displayName: 'Run Smoke Tests'
        dependsOn: WaitForSync
        pool:
          vmImage: 'ubuntu-latest'
        steps:
          - task: Bash@3
            displayName: 'Smoke Tests'
            inputs:
              targetType: 'inline'
              script: |
                # Health check
                curl -f $(SMOKE_TEST_URL)/health || exit 1
                
                # Basic functionality test
                npm run test:smoke -- --url=$(SMOKE_TEST_URL)
  
  - stage: PromoteToStaging
    displayName: 'Create PR to Staging'
    dependsOn: SmokeTests
    condition: succeeded()
    jobs:
      - job: CreatePR
        displayName: 'Create Pull Request'
        pool:
          vmImage: 'ubuntu-latest'
        steps:
          - checkout: self
            persistCredentials: true
          
          - task: Bash@3
            displayName: 'Create Promotion Branch'
            inputs:
              targetType: 'inline'
              script: |
                APP_NAME="${{ parameters.appName }}"
                IMAGE_TAG="${{ parameters.imageTag }}"
                BRANCH_NAME="promote-$APP_NAME-staging-$IMAGE_TAG"
                
                # Create branch
                git checkout -b $BRANCH_NAME
                
                # Copy files from dev to staging
                cp values/dev/$APP_NAME/version.yaml values/staging/$APP_NAME/
                cp values/dev/$APP_NAME/settings.yaml values/staging/$APP_NAME/
                
                # Commit
                git add values/staging/$APP_NAME/
                git commit -m "Promote $APP_NAME:$IMAGE_TAG to staging"
                git push origin $BRANCH_NAME
                
                # Create PR using Azure DevOps CLI
                az repos pr create \
                  --repository gitops-apps \
                  --source-branch $BRANCH_NAME \
                  --target-branch main \
                  --title "🚀 Promote $APP_NAME to Staging" \
                  --description "Promoting $APP_NAME:$IMAGE_TAG to staging after successful smoke tests" \
                  --reviewers "platform-team@example.com"
            env:
              AZURE_DEVOPS_EXT_PAT: $(System.AccessToken)
```

### Pipeline 3: PR Validation - Staging

`azure-pipelines/pr-validation-staging.yml`:

```yaml
# Triggered on PR to main that modifies staging/
trigger: none

pr:
  branches:
    include:
      - main
  paths:
    include:
      - values/staging/**

variables:
  - group: Test-Config

stages:
  - stage: E2ETests
    displayName: 'E2E Tests'
    jobs:
      - job: RunE2E
        displayName: 'Run E2E Test Suite'
        pool:
          vmImage: 'ubuntu-latest'
        timeoutInMinutes: 30
        
        steps:
          - task: NodeTool@0
            inputs:
              versionSpec: '18.x'
          
          - task: Bash@3
            displayName: 'Install Dependencies'
            inputs:
              targetType: 'inline'
              script: |
                npm install
                npx playwright install
          
          - task: Bash@3
            displayName: 'Run E2E Tests'
            inputs:
              targetType: 'inline'
              script: |
                npm run test:e2e -- --url=$(E2E_TEST_URL)
          
          - task: PublishTestResults@2
            condition: always()
            inputs:
              testResultsFormat: 'JUnit'
              testResultsFiles: '**/test-results/*.xml'
  
  - stage: IntegrationTests
    displayName: 'Integration Tests'
    dependsOn: E2ETests
    jobs:
      - job: RunIntegration
        displayName: 'Run Integration Tests'
        pool:
          vmImage: 'ubuntu-latest'
        steps:
          - task: Bash@3
            displayName: 'Integration Tests'
            inputs:
              targetType: 'inline'
              script: |
                npm run test:integration -- --url=$(E2E_TEST_URL)
  
  - stage: ApprovalGate
    displayName: 'Approval Gate'
    dependsOn: IntegrationTests
    jobs:
      - job: waitForValidation
        displayName: 'Wait for Manual Approval'
        pool: server
        timeoutInMinutes: 4320  # 3 days
        steps:
          - task: ManualValidation@0
            inputs:
              notifyUsers: 'platform-team@example.com'
              instructions: 'Please review the PR and test results before approving'
```

### Pipeline 4: Promote to Production

`azure-pipelines/promote-to-prod.yml`:

```yaml
# Triggered manually or after staging deployment
trigger: none

parameters:
  - name: appName
    type: string
  - name: imageTag
    type: string

variables:
  - group: GitOps-Config

stages:
  - stage: CreatePRToProd
    displayName: 'Create PR to Production'
    jobs:
      - job: CreatePR
        displayName: 'Create Production PR'
        pool:
          vmImage: 'ubuntu-latest'
        steps:
          - checkout: self
            persistCredentials: true
          
          - task: Bash@3
            displayName: 'Create Production Branch'
            inputs:
              targetType: 'inline'
              script: |
                APP_NAME="${{ parameters.appName }}"
                IMAGE_TAG="${{ parameters.imageTag }}"
                BRANCH_NAME="promote-$APP_NAME-prod-$IMAGE_TAG"
                
                git checkout -b $BRANCH_NAME
                
                # Copy from staging to prod
                cp values/staging/$APP_NAME/version.yaml values/prod/$APP_NAME/
                cp values/staging/$APP_NAME/settings.yaml values/prod/$APP_NAME/
                
                git add values/prod/$APP_NAME/
                git commit -m "Promote $APP_NAME:$IMAGE_TAG to production"
                git push origin $BRANCH_NAME
                
                # Create PR with production label
                az repos pr create \
                  --repository gitops-apps \
                  --source-branch $BRANCH_NAME \
                  --target-branch main \
                  --title "🚀🔥 PRODUCTION: Promote $APP_NAME" \
                  --description "Promoting $APP_NAME:$IMAGE_TAG to PRODUCTION" \
                  --reviewers "senior-team@example.com" \
                  --labels "production" "requires-approval"
            env:
              AZURE_DEVOPS_EXT_PAT: $(System.AccessToken)
  
  - stage: PerformanceTests
    displayName: 'Performance & Security Tests'
    dependsOn: CreatePRToProd
    jobs:
      - job: LoadTests
        displayName: 'Run Load Tests'
        pool:
          vmImage: 'ubuntu-latest'
        steps:
          - task: Bash@3
            displayName: 'Load Testing'
            inputs:
              targetType: 'inline'
              script: |
                # Run k6 load tests
                docker run --rm -i grafana/k6 run - <load-test.js
      
      - job: SecurityScan
        displayName: 'Security Scan'
        pool:
          vmImage: 'ubuntu-latest'
        steps:
          - task: Bash@3
            displayName: 'OWASP ZAP Scan'
            inputs:
              targetType: 'inline'
              script: |
                docker run --rm \
                  -v $(pwd):/zap/wrk/:rw \
                  -t owasp/zap2docker-stable \
                  zap-baseline.py \
                  -t https://staging.example.com \
                  -r zap-report.html
  
  - stage: ProductionApproval
    displayName: 'Production Approval'
    dependsOn: PerformanceTests
    jobs:
      - job: waitForApproval
        displayName: 'Wait for Senior Team Approval'
        pool: server
        timeoutInMinutes: 10080  # 7 days
        steps:
          - task: ManualValidation@0
            inputs:
              notifyUsers: 'senior-team@example.com,cto@example.com'
              instructions: |
                ⚠️ PRODUCTION DEPLOYMENT
                
                Please review:
                1. All test results
                2. Change window compliance
                3. Rollback plan
                4. On-call schedule
                
                Approve only if all checks pass.
```

---

## Testing Gates

### Gate 1: Smoke Tests (Dev)

```javascript
// tests/smoke.test.js
const axios = require('axios');

describe('Smoke Tests', () => {
  const baseURL = process.env.TEST_URL;
  
  test('Health endpoint responds', async () => {
    const response = await axios.get(`${baseURL}/health`);
    expect(response.status).toBe(200);
    expect(response.data.status).toBe('healthy');
  });
  
  test('API responds within 2s', async () => {
    const start = Date.now();
    await axios.get(`${baseURL}/api/v1/status`);
    const duration = Date.now() - start;
    expect(duration).toBeLessThan(2000);
  });
  
  test('Database connection works', async () => {
    const response = await axios.get(`${baseURL}/health/db`);
    expect(response.data.database).toBe('connected');
  });
});
```

### Gate 2: E2E Tests (Staging)

```javascript
// tests/e2e.test.js
const { test, expect } = require('@playwright/test');

test.describe('E2E Tests', () => {
  test('User can complete full workflow', async ({ page }) => {
    await page.goto(process.env.TEST_URL);
    
    // Login
    await page.fill('#username', 'testuser');
    await page.fill('#password', 'testpass');
    await page.click('#login-button');
    
    // Navigate
    await expect(page).toHaveURL(/.*dashboard/);
    
    // Perform action
    await page.click('#create-item');
    await page.fill('#item-name', 'Test Item');
    await page.click('#save');
    
    // Verify
    await expect(page.locator('.item-list')).toContainText('Test Item');
  });
  
  test('API integration works', async ({ request }) => {
    const response = await request.post(`${process.env.TEST_URL}/api/items`, {
      data: { name: 'API Test Item' }
    });
    expect(response.status()).toBe(201);
  });
});
```

### Gate 3: Performance Tests (Prod)

```javascript
// tests/load-test.js (k6)
import http from 'k6/http';
import { check, sleep } from 'k6';

export const options = {
  stages: [
    { duration: '2m', target: 100 },  // Ramp up
    { duration: '5m', target: 100 },  // Stay at 100 users
    { duration: '2m', target: 200 },  // Ramp to 200
    { duration: '5m', target: 200 },  // Stay at 200
    { duration: '2m', target: 0 },    // Ramp down
  ],
  thresholds: {
    http_req_duration: ['p(95)<500'],  // 95% under 500ms
    http_req_failed: ['rate<0.01'],    // Error rate < 1%
  },
};

export default function () {
  const response = http.get('https://staging.example.com/api/items');
  
  check(response, {
    'status is 200': (r) => r.status === 200,
    'response time < 500ms': (r) => r.timings.duration < 500,
  });
  
  sleep(1);
}
```

---

## Branch Protection Rules

En Azure Repos → Branch Policies para `main`:

```yaml
Branch: main

Policies:
  - Require a minimum number of reviewers: 2
  - Check for linked work items: Required
  - Check for comment resolution: Required
  
  Build Validation:
    - PR Validation Pipeline (staging)
    - Security Scan
    - Code Quality Check
  
  Status Checks:
    - E2E Tests: Required
    - Integration Tests: Required
    - Performance Tests: Required (for prod changes)
  
  Automatically included reviewers:
    - values/staging/**: platform-team
    - values/prod/**: senior-team, security-team
```

---

## Comandos Útiles

```bash
# Trigger manual promotion to staging
az pipelines run \
  --name "Promote-To-Staging" \
  --parameters appName=my-app imageTag=sha-abc123

# Check pipeline status
az pipelines runs list --pipeline-ids 123

# Approve manual validation
az pipelines runs approve \
  --run-id 456 \
  --stage-id "ProductionApproval"

# View PR status
az repos pr list --status active

# Merge PR
az repos pr update --id 789 --status completed
```

---

## Rollback Strategy

### Rollback en Dev/Staging (Automático)

```bash
# Revert commit en gitops-apps
git revert HEAD
git push origin main

# ArgoCD detecta y revierte automáticamente
```

### Rollback en Prod (Manual)

```yaml
# azure-pipelines/rollback-prod.yml
trigger: none

parameters:
  - name: appName
    type: string
  - name: previousTag
    type: string

stages:
  - stage: Rollback
    jobs:
      - job: RollbackProd
        steps:
          - checkout: self
            persistCredentials: true
          
          - task: Bash@3
            inputs:
              targetType: 'inline'
              script: |
                # Update to previous version
                cat > values/prod/${{ parameters.appName }}/version.yaml <<EOF
                image:
                  tag: "${{ parameters.previousTag }}"
                EOF
                
                git add values/prod/${{ parameters.appName }}/version.yaml
                git commit -m "ROLLBACK: ${{ parameters.appName }} to ${{ parameters.previousTag }}"
                git push origin main
                
                # Manual sync in ArgoCD
                argocd app sync ${{ parameters.appName }}-prod
```

---

## Monitoring & Notifications

### Azure DevOps Notifications

```yaml
# Configure in Azure DevOps → Project Settings → Notifications

Subscriptions:
  - Pipeline Failed:
      Recipients: platform-team@example.com
      Pipelines: All
  
  - PR Created (Production):
      Recipients: senior-team@example.com, cto@example.com
      Path: values/prod/**
  
  - Deployment Completed:
      Recipients: team-channel@slack
      Environments: Production
```

### Integration con Slack

```yaml
# Add to pipeline
- task: Bash@3
  displayName: 'Notify Slack'
  inputs:
    targetType: 'inline'
    script: |
      curl -X POST $(SLACK_WEBHOOK_URL) \
        -H 'Content-Type: application/json' \
        -d '{
          "text": "🚀 Deployed ${{ parameters.appName }}:${{ parameters.imageTag }} to Production",
          "channel": "#deployments"
        }'
```

---

## Best Practices

1. **Usa Variable Groups** para configuración compartida
2. **Implementa Branch Protection** en main
3. **Requiere aprobaciones** para staging y prod
4. **Automatiza testing gates** en cada ambiente
5. **Usa Service Connections** para credenciales
6. **Implementa rollback automático** en caso de fallo
7. **Monitorea pipelines** con Azure Monitor
8. **Documenta change windows** para producción
9. **Usa work items** para tracking
10. **Implementa progressive rollout** en prod

---

## Troubleshooting

### Pipeline falla en smoke tests

```bash
# Ver logs del pipeline
az pipelines runs show --id <run-id>

# Ver logs de ArgoCD
kubectl logs -n argocd -l app.kubernetes.io/name=argocd-application-controller

# Verificar deployment
kubectl get pods -n dev -l app=my-app
```

### PR no se crea automáticamente

```bash
# Verificar permisos del PAT
az devops security permission show

# Verificar service connection
az devops service-endpoint list
```

---

## Referencias

- [Azure Pipelines Documentation](https://docs.microsoft.com/en-us/azure/devops/pipelines/)
- [Azure Repos PR Policies](https://docs.microsoft.com/en-us/azure/devops/repos/git/branch-policies)
- [ArgoCD with Azure DevOps](https://argo-cd.readthedocs.io/en/stable/user-guide/ci_automation/)
