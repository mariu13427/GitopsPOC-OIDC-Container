# Estrategia de Gestión de Artefactos (ECR)

## Pregunta Clave
**¿Deberíamos tener un repo ECR por ambiente (dev/staging/prod) o un solo repo compartido?**

## 🏆 Estándar de la Industria: "Build Once, Deploy Anywhere"

La práctica recomendada y más extendida es utilizar **UN SOLO Repositorio ECR por Aplicación**, compartido por todos los ambientes, alojado generalmente en una cuenta central de "Shared Services" o "Tooling".

### ¿Por qué? (Inmutabilidad del Artefacto)

El principio fundamental de DevOps seguro es que **lo que pruebas es lo que despliegas**. 

Si tienes repositorios separados (ej. `dev-ecr`, `prod-ecr`) y reconstruyes la imagen para Producción:
1.  Podrían instalarse versiones diferentes de librerías del sistema (`apt-get update`) o dependencias (`npm install`) si no están perfectamente "pinned".
2.  El binario en Prod **no es bit-a-bit idéntico** al que pasó las pruebas de QA.

### El Flujo Recomendado

1.  **CI (Build)**: Compila el código **una sola vez**.
2.  **Push**: Sube la imagen a `123456789.dkr.ecr.../payment-service`.
    *   Tag: `git-sha-a1b2c3d` (Inmutable).
3.  **Deploy Dev**: ArgoCD baja `payment-service:git-sha-a1b2c3d`.
4.  **Promoción**: Si QA aprueba, **la misma imagen** se despliega en Staging.
    *   *No se reconstruye.*
    *   *No se mueve de repo.*
    *   Simplemente ArgoCD en Staging apunta al mismo TAG.

---

## 🏗 Arquitectura de Cuentas (Cross-Account)

En entornos empresariales con múltiples cuentas AWS, el patrón se ve así:

```mermaid
graph LR
    subgraph Tooling Account
        CI[GitHub Actions / Jenkins]
        ECR[ECR: payment-service]
    end

    subgraph Dev Account EKS
        DevNode[Worker Node] -->|Pull| ECR
    end

    subgraph Prod Account EKS
        ProdNode[Worker Node] -->|Pull| ECR
    end

    CI -->|Push Build| ECR
```

### Requisitos de Seguridad
Para que esto funcione, se usa una **ECR Repository Policy** que permite a las cuentas de Dev y Prod hacer `ecr:GetDownloadUrlForLayer`, `ecr:BatchGetImage`, etc.

---

## 🏷 Estrategia de Tagging

En lugar de mover imágenes entre repos, usamos Tags semánticos en el mismo repo:

| Tipo de Tag | Ejemplo | Uso |
|---|---|---|
| **Immutable (CI)** | `sha-7b3f1a2` | Identificador único del commit. **Es lo que se debe desplegar.** |
| **Semver (Release)**| `v1.2.0` | Alias creado al hacer un Release oficial. Útil para rollbacks. |
| **Mutable (Evitar)**| `dev`, `latest` | **Mala práctica**. No sabes qué versión exacta está corriendo. |

## ❌ El "Anti-Patrón": Repositorios por Ambiente

Solo se justifica separar repositorios ECR (físicamente copiar la imagen de `dev-ecr` a `prod-ecr`) en casos muy específicos:
1.  **Air-gapped Environments**: Producción no tiene internet ni acceso a la cuenta de Tooling.
2.  **Compliance Extremo**: Regulaciones que exigen que los artefactos de Prod vivan en un almacenamiento encriptado con llaves diferentes bajo custodia legal distinta.

Para el 99% de las empresas, **Un Repo Central** es lo correcto.

---

## 📁 Archivos de Ejemplo Incluidos

- **`ci-build-push-ecr.yaml`**: GitHub Actions real que construye la imagen (una sola vez) y pushea a ECR centralizado.
- **`ecr-cross-account-policy.json`**: Política JSON que permite que cuentas Dev/Prod hagan pull.
- **`k8s-image-pull-secret.yaml`**: Cómo configurar Kubernetes para autenticarse contra ECR de otra cuenta.
- **`ECR-ONE-VS-MANY.md`**: Comparación visual y económica entre ambos modelos.
