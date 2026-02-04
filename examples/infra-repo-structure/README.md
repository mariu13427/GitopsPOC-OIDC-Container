# Infrastructure as Code (IaC) Strategy with Terraform

Este repositorio demuestra cómo integrar **Terraform** en la estrategia GitOps existente.
El objetivo es complementar el despliegue de aplicaciones (ArgoCD) con el aprovisionamiento de infraestructura (Terraform).

## 🔄 El "Eslabón Perdido": GitOps + IaC

Para evitar acoplamiento fuerte, utilizamos **AWS Secrets Manager / SSM Parameter Store** como capa de integración.

1. **Terraform (Infra)**: Crea recursos (RDS, ElastiCache) y escribe sus endpoints/credenciales en Secrets Manager.
2. **GitOps (App)**: La aplicación usa `ExternalSecrets` (configurado en `settings.yaml`) para leer esos valores en tiempo de ejecución.

### Flujo de Trabajo

```mermaid
graph LR
    subgraph Infrastructure Repo
        TF[Terraform Code] -->|Plan/Apply| AWS[AWS Cloud]
        AWS -->|Creates| RDS[(RDS Database)]
        AWS -->|Writes| SM[Secrets Manager]
    end

    subgraph App Config Repo
        Manifests[K8s Manifests] -->|Sync| ArgoCD
    end

    subgraph Kubernetes Cluster
        ArgoCD -->|Deploy| ESO[External Secrets Op]
        ESO -.->|Fetch| SM
        ESO -->|Create| K8sSecret[K8s Secret]
        Pod[App Pod] -->|Mount| K8sSecret
        Pod -->|Connect| RDS
    end
```

## 📂 Estructura del Repositorio

```
infra-repo-structure/
├── modules/
│   └── database/           # Módulos reutilizables
├── environments/
│   ├── dev/
│   │   ├── main.tf        # Instanciación de módulos
│   │   ├── provider.tf
│   │   └── backend.tf
│   └── prod/
└── .github/
    └── workflows/
        └── terraform.yaml  # CI/CD para Infraestructura
```

## 🛠 Integración con `settings.yaml`

En tu repositorio de GitOps (`app-config`), defines el `ExternalSecret` que coincide con lo que Terraform creó:

**Terraform (`modules/database/main.tf`):**
```hcl
resource "aws_secretsmanager_secret" "db_creds" {
  name = "${var.environment}/payment-service/database"
}
```

**GitOps (`settings.yaml`):**
```yaml
externalSecrets:
  - name: payment-service-db-credentials
    backend: aws-secrets-manager
    data:
      - key: dev/payment-service/database  # <-- Coincide con nombre en Terraform
        property: password
```
