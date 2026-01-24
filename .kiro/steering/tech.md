# Technology Stack

## Core Framework

- **Backstage**: v1.39.0 - Open-source developer portal platform
- **Node.js**: v20 or v22
- **TypeScript**: v5.8.0
- **Package Manager**: Yarn v4.4.1 (Berry)

## Frontend Stack

- **React**: v18.0.2
- **Material-UI**: v4.12.2
- **React Router**: v6.3.0
- **Backstage Plugins**:
  - Catalog, Scaffolder, TechDocs, Search
  - Kubernetes, ArgoCD (Roadie)
  - API Docs, User Settings

## Backend Stack

- **Database**: PostgreSQL (production) / SQLite (development)
- **Node.js Backend**: Backstage backend with Express
- **Backstage Backend Plugins**:
  - Catalog, Scaffolder, TechDocs, Search
  - Auth (GitHub, Guest), Kubernetes, Permissions
  - Proxy, ArgoCD backend

## Infrastructure & Deployment

- **Container Runtime**: Docker
- **Orchestration**: Kubernetes (EKS)
- **GitOps**: ArgoCD, ApplicationSets, Argo Workflows
- **Service Mesh**: Istio (for OIDC authentication)
- **CI/CD**: GitHub Actions, Azure DevOps
- **Helm**: Chart-based deployments

## Development Tools

- **Linting**: ESLint with Backstage config
- **Formatting**: Prettier
- **Testing**: Jest, Playwright (E2E)
- **Build Tool**: Backstage CLI

## Common Commands

### Development
```bash
# Start development server (frontend + backend)
yarn start

# Start backend only
yarn workspace backend start

# Start frontend only
yarn workspace app start
```

### Building
```bash
# Build all packages
yarn build:all

# Build backend only
yarn build:backend

# Build Docker image
yarn build-image
```

### Testing
```bash
# Run all tests
yarn test

# Run tests with coverage
yarn test:all

# Run E2E tests
yarn test:e2e
```

### Code Quality
```bash
# Lint changed files
yarn lint

# Lint all files
yarn lint:all

# Auto-fix issues
yarn fix

# Check formatting
yarn prettier:check

# Type check
yarn tsc
```

### Maintenance
```bash
# Clean build artifacts
yarn clean

# Create new Backstage component
yarn new
```

## Configuration Files

- `app-config.yaml` - Development configuration
- `app-config.production.yaml` - Production overrides
- `.env` - Environment variables (GitHub token, DB credentials)
- `backstage.json` - Backstage version lock
- `tsconfig.json` - TypeScript configuration
- `playwright.config.ts` - E2E test configuration

## Environment Variables

Required in `.env`:
- `GITHUB_TOKEN` - GitHub Personal Access Token
- `POSTGRES_HOST`, `POSTGRES_PORT`, `POSTGRES_USER`, `POSTGRES_PASSWORD` - Database credentials

## Python Components (EKS OIDC POC)

- **Framework**: Flask
- **Dependencies**: boto3, requests, PyJWT, kubernetes
- **Testing**: pytest
- **Container**: Python 3.x with Alpine/Debian base
