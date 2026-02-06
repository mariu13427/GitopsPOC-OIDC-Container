# POC Argo Rollouts

Esta es una Prueba de Concepto (POC) de Argo Rollouts que demuestra estrategias de despliegue progresivo dentro de la plataforma existente Backstage + GitOps.

## Estructura del Proyecto

```
pocargorollout/
├── README.md                    # Este archivo
├── controller/                  # Configuración del controlador Argo Rollouts
│   ├── namespace.yaml          # Namespace para Argo Rollouts
│   ├── controller.yaml         # Deployment del controlador
│   ├── rbac.yaml              # Permisos RBAC
│   └── service.yaml           # Service del controlador
├── demo-apps/                  # Aplicaciones de demostración
│   ├── canary-app/            # App demo para despliegue canary
│   ├── bluegreen-app/         # App demo para despliegue blue-green
│   └── ab-testing-app/        # App demo para A/B Testing con Experiments
├── analysis-templates/         # Plantillas de análisis reutilizables
├── istio-configs/             # Configuraciones de Istio para gestión de tráfico
├── monitoring/                # Dashboards y alertas
├── gitops/                    # Configuraciones ArgoCD
└── docs/                      # Documentación específica de la POC
```

## Componentes Principales

- **Controlador Argo Rollouts**: Gestiona despliegues progresivos
- **Aplicaciones Demo**: 
  - Canary App: Despliegues canary con división gradual de tráfico
  - Blue-Green App: Despliegues blue-green con cambio completo de entorno
  - A/B Testing App: Experimentos A/B para optimización de conversiones
- **Plantillas de Análisis**: Criterios de éxito automatizados
- **Integración Istio**: Gestión de tráfico y división
- **Monitoreo**: Observabilidad y alertas

## Requisitos

- Cluster EKS con Istio instalado
- ArgoCD configurado
- Prometheus/Grafana para monitoreo
- Permisos RBAC apropiados

## Instalación

Ver `controller/` para la instalación del controlador Argo Rollouts.
Ver `docs/` para guías detalladas de implementación.