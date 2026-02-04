# Ambientes Efímeros con ArgoCD (Ephemeral Environments)

## ¿Cómo encaja esto en el modelo?

En el modelo que venimos definiendo, tenemos un flujo lineal de promoción (`Dev -> Staging -> Prod`) llamado **Trunk-Based Promotion**. Sin embargo, a veces los desarrolladores necesitan validar cambios *antes* de hacer merge (durante el Pull Request). Aquí entran los **Ambientes Efímeros**.

### Comparación de Flujos

| Característica | Flujo Principal (GitOps/Promotion) | Flujo Efímero (Preview) |
|---|---|---|
| **Disparador** | Merge a `main` o Promoción manual | Apertura de **Pull Request** |
| **Duración** | Permanente (hasta la siguiente versión) | Temporal (mientras dure el PR) |
| **Infraestructura** | Real (RDS, ElastiCache vía Terraform) | Ligera (Contenedores, Mocks, SQLite) |
| **Objetivo** | Estabilidad, Integración, Producción | Feedback rápido, UAT, Tests aislados |
| **Mecanismo** | ArgoCD Application (Fijo) | **ArgoCD ApplicationSet (Dinámico)** |

## 🏗 Arquitectura "Pull Request Generator"

ArgoCD tiene un controlador especial llamado **ApplicationSet** que puede "escanear" GitHub en busca de PRs abiertos y crear dinámicamente un entorno para cada uno.

### El Ciclo de Vida Automático

1.  **Dev abre PR #101**: Cambia texto en el frontend.
2.  **CI (GitHub Actions)**: Construye imagen Docker `myapp:sha-abc1234` y la sube al registry.
3.  **ArgoCD (AppSet Controller)**:
    *   Detecta el PR #101.
    *   Genera una `Application` llamada `myapp-pr-101`.
    *   Usa la imagen `sha-abc1234`.
    *   Crea una URL única: `pr-101.dev.mycompany.com`.
4.  **Dev/QA**: Valida la URL.
5.  **Dev hace Merge/Close**:
    *   ArgoCD detecta que el PR se cerró.
    *   **Elimina automáticamente** la aplicación y todos sus recursos (Limpieza total).

## ⚠️ Retos y Soluciones (Infraestructura)

El mayor desafío es: *"¿Qué hago con la Base de Datos en un ambiente que vive 1 hora?"*

No queremos usar Terraform para crear una RDS de AWS (tarda 15m y cobra por hora).

**Estrategias para Dependencias:**

1.  **Contenedores Efímeros (Recomendado)**:
    *   En lugar de conectarse a AWS RDS, el Chart de Helm despliega un contenedor pasajero de Postgres/Redis en el mismo Namespace.
    *   *Ventaja*: Rápido, barato, aislado.
    *   *Desventaja*: Datos vacíos (se deben poblar con seeds al inicio).

2.  **Namespace Compartido**:
    *   Todos los PRs apuntan a una BD de "Sandbox" compartida usando esquemas diferentes (`CREATE SCHEMA pr_101`).
    *   *Ventaja*: Datos pre-existentes.
    *   *Desventaja*: Riesgo de colisiones, gestión compleja de limpieza.

## Archivos de Ejemplo

- **`appset-pr-generator.yaml`**: La definición técnica para configurar esto en ArgoCD.
