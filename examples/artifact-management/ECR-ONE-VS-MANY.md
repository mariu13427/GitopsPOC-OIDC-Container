# Comparación: 1 ECR vs N ECRs

## Opción A: UN ECR CENTRAL (Recomendado) ✅

```
┌─────────────────────────────────────────────────────────────┐
│ TOOLING ACCOUNT (Shared Services)                           │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│  ECR Repository: payment-service                           │
│  ├── payment-service:sha-a1b2c3d  (Built once)            │
│  ├── payment-service:v1.2.0                                │
│  └── payment-service:sha-x9y8z7w  (Previous SHA)          │
│                                                             │
└─────────────────────────────────────────────────────────────┘
         ↑                      ↑                      ↑
    Push (CI)              Pull (Dev)            Pull (Prod)
         │                      │                      │
    ┌────┴──┐            ┌──────┴──┐            ┌──────┴──┐
    │  CI   │            │   Dev   │            │  Prod   │
    │ Build │            │ Cluster │            │ Cluster │
    └───────┘            └─────────┘            └─────────┘
```

**Ventajas:**
- ✅ Una sola imagen: lo que pruebas es lo que despliegas
- ✅ Reducción de costos de almacenamiento (no hay duplicados)
- ✅ Más fácil de auditar y hacer compliance
- ✅ Patrón "Build Once, Deploy Anywhere" (estándar de industria)

**Requisitos:**
- Políticas de IAM cross-account en ECR (simple, una sola línea JSON)
- ImagePullSecrets en K8s para autenticación

---

## Opción B: ECR POR AMBIENTE (Mala práctica) ❌

```
┌────────────────────────┐  ┌────────────────────────┐  ┌────────────────────────┐
│ DEV ACCOUNT            │  │ STAGING ACCOUNT        │  │ PROD ACCOUNT           │
├────────────────────────┤  ├────────────────────────┤  ├────────────────────────┤
│ ECR: dev-ecr           │  │ ECR: staging-ecr       │  │ ECR: prod-ecr          │
│ payment-service:latest │  │ payment-service:latest │  │ payment-service:latest │
│ (Reconstruida aquí)    │  │ (Reconstruida aquí)    │  │ (Reconstruida aquí)    │
└────────────────────────┘  └────────────────────────┘  └────────────────────────┘
```

**Desventajas:**
- ❌ Cada ambiente **reconstruye** la imagen (Nightmare: git submodule actualizado en prod pero no en dev)
- ❌ La imagen de Prod es **diferente** bit-a-bit de la que se testeó
- ❌ Costos triplicados de almacenamiento
- ❌ Sincronización compleja: "¿Cuál es la versión oficial? ¿dev-ecr v1.2 o prod-ecr v1.2?"
- ❌ Más políticas de IAM, más complejidad operacional

**Casos de uso (raros):**
- Air-gapped environments (sin internet)
- Cumplimiento normativo extremo (banca, defensa)

---

## Comparación Económica (Números Reales)

| Métrica | 1 ECR Central | 3 ECRs Separados |
|---------|---------------|------------------|
| Tamaño imagen | 200 MB | 200 MB × 3 = 600 MB |
| Costo mensual almacenamiento* | ~$1 | ~$3 |
| Pulls por mes | 1000 | 1000 × 3 = 3000 |
| Costo pulls** | ~$0.10 | ~$0.30 |
| **Total mensual** | **~$1.10** | **~$3.30** |

*AWS ECR: $0.10 por GB/mes (datos en tránsito incluidos)

---

## La Tabla de la Verdad (Qué Hacer)

| Pregunta | Respuesta | Acción |
|----------|-----------|--------|
| ¿Tengo múltiples cuentas AWS? | Sí | Usa 1 ECR en cuenta central + Políticas cross-account |
| ¿Tengo Compliance muy estricto? | No (99% de casos) | Usa 1 ECR |
| ¿Tengo Compliance muy estricto? | Sí (Fintech/Defensa) | Consulta arquitecto, pero probablemente sigue siendo 1 ECR + políticas fuertes |
| ¿Mi imagen es >5 GB? | Sí | Considera optimizar en lugar de dividir repos |
