# Project Structure

## Monorepo Layout

This is a Yarn workspaces monorepo with Backstage packages and additional GitOps/POC components.

## Core Directories

### `/packages`
Backstage application packages following the standard Backstage structure:

- **`packages/app/`** - Frontend React application
  - `src/components/` - Custom React components (Root, EntityPage, SearchPage)
  - `src/apis.ts` - API client configurations
  - `public/` - Static assets and HTML template
  
- **`packages/backend/`** - Backend Node.js application
  - `src/index.ts` - Backend entry point
  - Plugins configured via dependencies in package.json

### `/plugins`
Custom Backstage plugins (currently empty, ready for custom plugin development)

### `/examples`
Software templates and example configurations:

- **`examples/argocd-template/`** - ArgoCD deployment template
  - `template.yaml` - Backstage template definition
  - `content/` - Application skeleton (Dockerfile, README, catalog-info.yaml)
  - `content-nodejs/` - Node.js application example
  - `content-python/` - Python application example
  - `gitops-values/` - GitOps repository structure with ArgoCD applications and Helm values
  
- **`examples/hybrid-enterprise-template/`** - Enterprise-scale template
  - `template.yaml` - Template for business unit/tier-based deployments
  - `gitops-structure/` - ApplicationSet-based GitOps structure
  - `workflows/` - Argo Workflows for promotion
  - `docs/` - Comparison and migration guides
  
- **`examples/template/`** - Basic template example
- **`examples/app-config-repo-structure/`** - Multi-environment config structure
- **`examples/entities.yaml`** - Sample catalog entities
- **`examples/org.yaml`** - Sample organizational structure

### `/gitops-apps`
Separate Git repository for GitOps configurations (can be split into its own repo):

- **`argocd/`** - ArgoCD configurations
  - `applicationsets/` - ApplicationSet definitions for multi-app management
  - `applications/` - Individual Application manifests per environment (dev/staging/prod)
  - `bootstrap/` - Root app-of-apps for bootstrapping
  - `projects/` - ArgoCD Project definitions per environment
  
- **`values/`** - Helm values per application and environment
  - `dev/{app-name}/` - Development values
  - `staging/{app-name}/` - Staging values
  - `prod/{app-name}/` - Production values
  
- **`workflows/`** - Argo Workflows for promotion pipelines
- **`azure-pipelines/`** - Azure DevOps CI/CD pipelines
- **`docs/`** - Comprehensive GitOps strategy documentation and HTML dashboards

### `/eks-oidc-poc`
Proof of concept for cross-account EKS authentication:

- **`service-a/`** - Python Flask service (source cluster)
  - `app.py`, `token_manager.py`, `service_b_client.py` - Application code
  - `k8s/` - Kubernetes manifests with OIDC token projection
  - `tests/` - Unit tests
  
- **`service-a-tokenrequest/`** - Alternative implementation using TokenRequest API
  - `k8s_client.py`, `token_manager_api.py` - Kubernetes API integration
  - `k8s/` - Manifests with RBAC for TokenRequest
  
- **`service-b/`** - Python Flask service (target cluster)
  - `app.py` - Simple authenticated endpoint
  - `k8s/` - Kubernetes manifests
  - `istio/` - RequestAuthentication and AuthorizationPolicy for JWT validation
  
- **`docs/`** - Deployment guides, security analysis, testing procedures
- **`scripts/`** - Utility scripts for token validation

### `/charts`
Helm charts:

- **`charts/eks_baseline_chart_Helm/`** - Base Helm chart for EKS deployments
  - `templates/` - Kubernetes resource templates (Deployment, Service, Ingress, HPA, etc.)
  - `values.yaml` - Default values
  
- **`charts/eks_baseline_chart-Helm-1/`** - Variant with Istio support

### `/docs`
Generated documentation and dashboards:
- `index.html`, `index-visual.html` - Documentation portals
- `sections/` - Documentation sections

### `/generated-diagrams`
Architecture diagrams (PNG format) generated from Python code:
- GitOps architecture diagrams
- Promotion flow diagrams
- Multi-repo and hybrid strategy visualizations

### `/test-app-creation`
Test application for validating scaffolder templates

## Configuration Files (Root)

- **`app-config.yaml`** - Main Backstage configuration (development)
- **`app-config.production.yaml`** - Production overrides
- **`.env`** - Environment variables (not committed)
- **`.env.example`** - Environment variable template
- **`backstage.json`** - Backstage version
- **`catalog-info.yaml`** - Backstage catalog entry for this repo
- **`Dockerfile`** - Multi-stage build for Backstage
- **`package.json`** - Root package with workspace configuration
- **`tsconfig.json`** - TypeScript configuration
- **`playwright.config.ts`** - E2E test configuration

## Python Scripts (Root)

- **`generate-docs.py`** - Documentation generator
- **`generate-gitops-dashboard.py`** - GitOps dashboard generator

## Naming Conventions

- **Backstage packages**: Follow Backstage conventions (`packages/app`, `packages/backend`)
- **Templates**: Descriptive names with `-template` suffix
- **Kubernetes manifests**: Standard K8s resource names (lowercase, hyphenated)
- **Python files**: Snake_case for modules, PascalCase for classes
- **TypeScript/React**: PascalCase for components, camelCase for functions/variables

## File Organization Patterns

- **Kubernetes manifests**: Grouped by service in `k8s/` subdirectories
- **Istio configs**: Separate `istio/` subdirectories within services
- **Documentation**: `docs/` subdirectories with markdown files
- **Tests**: Co-located with source code or in `tests/` subdirectories
- **GitOps values**: Organized by environment, then application name

## Important Notes

- The `gitops-apps/` directory can be split into a separate repository for production use
- Templates use variable substitution with `${{ values.variableName }}` syntax
- Catalog entities use `catalog-info.yaml` naming convention
- ArgoCD applications reference external Helm charts and values files via URLs
