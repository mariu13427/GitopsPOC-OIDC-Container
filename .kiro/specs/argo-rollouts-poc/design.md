# Documento de Diseño: POC Argo Rollouts

## Resumen

Este diseño describe la implementación de una Prueba de Concepto (POC) de Argo Rollouts que demuestra estrategias de despliegue progresivo dentro de la plataforma existente Backstage + GitOps. La POC mostrará capacidades de despliegue canary y blue-green usando Argo Rollouts, integrado perfectamente con la infraestructura actual de ArgoCD y el entorno EKS.

La implementación sigue los patrones de estructura de proyecto existentes, colocando la POC en el directorio `/pocargorollout` junto a otras implementaciones de prueba de concepto como `/eks-oidc-poc`. El diseño aprovecha los flujos de trabajo GitOps establecidos, la integración del service mesh Istio, y la infraestructura de monitoreo para proporcionar una demostración integral de las capacidades de entrega progresiva.

Principios clave de diseño:
- **GitOps-First**: Todas las configuraciones almacenadas en Git y gestionadas declarativamente
- **Enfocado en Integración**: Operación perfecta con el stack existente de ArgoCD, Istio y monitoreo
- **Educativo**: Ejemplos claros y documentación para aprender conceptos de entrega progresiva
- **Patrones Listos para Producción**: Demostrar mejores prácticas adecuadas para adopción empresarial

## Arquitectura

La arquitectura de la POC de Argo Rollouts consiste en varios componentes interconectados que trabajan juntos para proporcionar capacidades de despliegue progresivo:

```mermaid
graph TB
    subgraph "GitOps Repository"
        GR[Git Repository]
        RM[Rollout Manifests]
        AT[Analysis Templates]
        VS[VirtualServices]
        DR[DestinationRules]
    end
    
    subgraph "ArgoCD"
        AC[ArgoCD Controller]
        APP[Applications]
    end
    
    subgraph "EKS Cluster"
        subgraph "Argo Rollouts"
            RC[Rollouts Controller]
            RO[Rollout Resources]
            AR[AnalysisRuns]
        end
        
        subgraph "Sample Applications"
            SA1[Demo App 1 - Canary]
            SA2[Demo App 2 - Blue-Green]
            RS1[ReplicaSets]
            RS2[ReplicaSets]
        end
        
        subgraph "Istio Service Mesh"
            IST[Istio Control Plane]
            VSR[VirtualService Resources]
            DRR[DestinationRule Resources]
        end
        
        subgraph "Monitoring"
            PROM[Prometheus]
            GRAF[Grafana]
            ALERT[AlertManager]
        end
    end
    
    subgraph "External"
        DEV[Developer]
        OPS[Operations Team]
    end
    
    GR --> AC
    AC --> APP
    APP --> RO
    RC --> RO
    RC --> AR
    RC --> VSR
    RC --> DRR
    RO --> RS1
    RO --> RS2
    VSR --> SA1
    VSR --> SA2
    DRR --> SA1
    DRR --> SA2
    AR --> PROM
    PROM --> GRAF
    DEV --> GR
    OPS --> GRAF
```

### Componentes Principales

1. **Controlador Argo Rollouts**: Controlador de Kubernetes que gestiona despliegues progresivos
2. **Recursos Rollout**: Recursos personalizados que definen estrategias y configuraciones de despliegue
3. **Plantillas de Análisis**: Plantillas reutilizables que definen métricas de éxito y condiciones de falla
4. **Aplicaciones de Ejemplo**: Servicios de demostración que muestran diferentes estrategias de rollout
5. **Integración Istio**: Componentes de service mesh para gestión y división de tráfico
6. **Stack de Monitoreo**: Prometheus, Grafana y AlertManager para observabilidad

### Puntos de Integración

- **Integración ArgoCD**: Configuraciones de rollout gestionadas a través de flujos de trabajo GitOps existentes
- **Service Mesh Istio**: División y enrutamiento de tráfico gestionado a través de VirtualServices y DestinationRules
- **Monitoreo Prometheus**: Recolección de métricas y análisis para decisiones automatizadas de rollout
- **Infraestructura Existente**: Aprovecha las configuraciones actuales de EKS, networking y seguridad

## Componentes e Interfaces

### Argo Rollouts Controller

The Argo Rollouts controller is the central component that orchestrates progressive deployments. It extends Kubernetes Deployment functionality with advanced strategies.

**Key Responsibilities:**
- Monitor Rollout custom resources for configuration changes
- Manage ReplicaSet creation and scaling during deployments
- Coordinate with traffic management systems (Istio) for traffic splitting
- Execute analysis runs to determine rollout success or failure
- Perform automatic rollbacks when failure conditions are met

**Configuration:**
- Deployed as a Kubernetes Deployment in the `argo-rollouts` namespace
- RBAC permissions for managing Rollouts, ReplicaSets, Services, and Istio resources
- Integration with existing monitoring and logging infrastructure

### Rollout Custom Resources

Rollout resources define the deployment strategy and configuration for each application.

**Canary Strategy Configuration:**
```yaml
apiVersion: argoproj.io/v1alpha1
kind: Rollout
metadata:
  name: demo-app-canary
spec:
  strategy:
    canary:
      steps:
      - setWeight: 10
      - pause: {duration: 30s}
      - analysis:
          templates:
          - templateName: success-rate-analysis
      - setWeight: 50
      - pause: {duration: 60s}
      - analysis:
          templates:
          - templateName: success-rate-analysis
      trafficRouting:
        istio:
          virtualService:
            name: demo-app-vsvc
```

**Blue-Green Strategy Configuration:**
```yaml
apiVersion: argoproj.io/v1alpha1
kind: Rollout
metadata:
  name: demo-app-bluegreen
spec:
  strategy:
    blueGreen:
      activeService: demo-app-active
      previewService: demo-app-preview
      prePromotionAnalysis:
        templates:
        - templateName: success-rate-analysis
      postPromotionAnalysis:
        templates:
        - templateName: success-rate-analysis
```

### Analysis Templates

Analysis templates define reusable success criteria for automated rollout progression.

**Prometheus-based Analysis:**
```yaml
apiVersion: argoproj.io/v1alpha1
kind: AnalysisTemplate
metadata:
  name: success-rate-analysis
spec:
  metrics:
  - name: success-rate
    provider:
      prometheus:
        address: http://prometheus.monitoring.svc.cluster.local:9090
        query: |
          sum(rate(http_requests_total{job="demo-app",code!~"5.."}[2m])) /
          sum(rate(http_requests_total{job="demo-app"}[2m])) * 100
    successCondition: result[0] >= 95
    failureCondition: result[0] < 90
    interval: 30s
    count: 5
```

### Sample Applications

Two demonstration applications showcase different rollout strategies:

**Demo App 1 - Canary Deployment:**
- Simple HTTP service with configurable response behavior
- Metrics endpoint for Prometheus scraping
- Configurable failure injection for testing rollback scenarios
- Multiple versions with visual indicators of current deployment

**Demo App 2 - Blue-Green Deployment:**
- Stateless web application with database connectivity
- Health check endpoints for readiness and liveness probes
- Environment-specific configuration management
- Clear visual distinction between blue and green versions

### Istio Integration Components

**VirtualService Management:**
- Automatic traffic weight adjustment during canary deployments
- Header-based routing for testing specific versions
- Fault injection capabilities for failure scenario testing

**DestinationRule Configuration:**
- Subset definitions for canary and stable versions
- Load balancing and circuit breaker configurations
- TLS and security policy enforcement

### Monitoring and Observability

**Prometheus Metrics:**
- Rollout status and progression metrics
- Application-specific business metrics (success rate, latency)
- Infrastructure metrics (CPU, memory, network)

**Grafana Dashboards:**
- Real-time rollout progression visualization
- Traffic distribution and success rate monitoring
- Historical rollout performance and trends

**AlertManager Rules:**
- Failed rollout notifications
- Prolonged rollout duration alerts
- Application health degradation warnings

## Modelos de Datos

### Rollout Configuration Model

```typescript
interface RolloutConfig {
  metadata: {
    name: string;
    namespace: string;
    labels: Record<string, string>;
  };
  spec: {
    replicas: number;
    strategy: CanaryStrategy | BlueGreenStrategy;
    selector: LabelSelector;
    template: PodTemplateSpec;
    trafficRouting?: TrafficRouting;
    analysis?: AnalysisConfig;
  };
  status: {
    phase: 'Progressing' | 'Paused' | 'Healthy' | 'Degraded';
    currentStepIndex: number;
    canaryWeight: number;
    stableRS: string;
    canaryRS: string;
  };
}
```

### Analysis Template Model

```typescript
interface AnalysisTemplate {
  metadata: {
    name: string;
    namespace: string;
  };
  spec: {
    metrics: AnalysisMetric[];
    args?: AnalysisArgument[];
  };
}

interface AnalysisMetric {
  name: string;
  provider: {
    prometheus?: PrometheusProvider;
    datadog?: DatadogProvider;
    newrelic?: NewRelicProvider;
  };
  successCondition: string;
  failureCondition?: string;
  interval: string;
  count: number;
  failureLimit?: number;
}
```

### Traffic Routing Model

```typescript
interface TrafficRouting {
  istio?: {
    virtualService: {
      name: string;
      routes: string[];
    };
    destinationRule?: {
      name: string;
      canarySubsetName: string;
      stableSubsetName: string;
    };
  };
  nginx?: NginxTrafficRouting;
  alb?: ALBTrafficRouting;
}
```

### Application State Model

```typescript
interface ApplicationState {
  name: string;
  namespace: string;
  currentVersion: string;
  targetVersion: string;
  rolloutStatus: {
    phase: string;
    message: string;
    updatedReplicas: number;
    readyReplicas: number;
    availableReplicas: number;
  };
  trafficSplit: {
    stable: number;
    canary: number;
  };
  analysisResults: AnalysisResult[];
}
```

## Manejo de Errores

### Rollout Failure Scenarios

**Automatic Rollback Triggers:**
- Analysis metric thresholds exceeded (error rate, latency)
- Health check failures in new version
- Resource constraints (insufficient cluster capacity)
- Timeout conditions (rollout taking too long)

**Manual Intervention Points:**
- Pause steps requiring explicit approval
- Emergency rollback commands
- Analysis template override capabilities

**Error Recovery Strategies:**
- Automatic revert to last known good version
- Gradual traffic reduction before full rollback
- Preservation of rollout history for debugging
- Integration with incident response workflows

### Monitoring and Alerting

**Alert Conditions:**
- Rollout stuck in progressing state beyond threshold
- Analysis failures exceeding configured limits
- Traffic routing inconsistencies
- Controller health and availability issues

**Notification Channels:**
- Slack/Teams integration for real-time alerts
- Email notifications for critical failures
- PagerDuty integration for on-call escalation
- Dashboard annotations for visual indicators

### Troubleshooting Support

**Diagnostic Information:**
- Detailed rollout event logs
- Analysis run results and metric queries
- Traffic routing configuration validation
- Resource status and health checks

**Debug Capabilities:**
- Rollout step-by-step execution tracing
- Metric query validation and testing
- Traffic split verification tools
- Configuration drift detection

## Estrategia de Pruebas

La estrategia de pruebas emplea un enfoque dual combinando pruebas unitarias para escenarios específicos y pruebas basadas en propiedades para validación integral de comportamientos de rollout.

### Enfoque de Pruebas Unitarias

**Pruebas a Nivel de Componente:**
- Validación de configuración de rollout
- Evaluación de métricas de plantillas de análisis
- Generación de reglas de enrutamiento de tráfico
- Manejo de condiciones de error

**Pruebas de Integración:**
- Flujo de trabajo ArgoCD a Argo Rollouts
- Integración de gestión de tráfico Istio
- Recolección y análisis de métricas Prometheus
- Escenarios de rollout de extremo a extremo

**Escenarios de Prueba Específicos:**
- Progresión exitosa de despliegue canary
- Cambio de entorno blue-green
- Rollback automático por falla de métricas
- Ejecución de rollback manual
- Validación de precisión de división de tráfico

### Configuración de Pruebas Basadas en Propiedades

Las pruebas basadas en propiedades usarán **fast-check** (JavaScript/TypeScript) para validar propiedades universales a través de entradas aleatorias. Cada prueba ejecutará un mínimo de 100 iteraciones para asegurar cobertura integral.

**Configuración de Pruebas:**
- Librería: pytest para componentes Python, fast-check para componentes TypeScript/JavaScript
- Iteraciones: 100 mínimo por prueba de propiedad
- Etiquetado: Cada prueba etiquetada con nombre de característica y referencia de propiedad
- Integración: Framework pytest para aplicaciones Python, Jest para componentes TypeScript

**Categorías de Pruebas de Propiedades:**
- Propiedades de consistencia de estado de rollout
- Propiedades de precisión de distribución de tráfico
- Propiedades de corrección de evaluación de análisis
- Propiedades de validación de configuración
- Propiedades de comportamiento de integración

## Propiedades de Corrección

*Una propiedad es una característica o comportamiento que debe mantenerse verdadero a través de todas las ejecuciones válidas de un sistema—esencialmente, una declaración formal sobre lo que el sistema debe hacer. Las propiedades sirven como puente entre especificaciones legibles por humanos y garantías de corrección verificables por máquina.*

Basado en el análisis de trabajo previo y reflexión de propiedades para eliminar redundancia, las siguientes propiedades validan los comportamientos centrales de la POC de Argo Rollouts:

### Propiedad 1: Precisión de Distribución de Tráfico
*Para cualquier* configuración de rollout con pesos de tráfico especificados, la distribución real de tráfico debe coincidir con los porcentajes configurados dentro de tolerancias aceptables (±2%)
**Valida: Requisitos 1.1, 2.2, 7.2**

### Propiedad 2: Consistencia de Entorno Blue-Green
*Para cualquier* despliegue blue-green, tanto los entornos activo como de vista previa deben permanecer saludables y disponibles hasta que se complete el cambio de tráfico
**Valida: Requisitos 1.2, 2.3**

### Propiedad 3: Progresión Dirigida por Análisis
*Para cualquier* rollout con plantillas de análisis, las evaluaciones exitosas de métricas deben avanzar el rollout al siguiente paso, mientras que las evaluaciones fallidas deben detener la progresión
**Valida: Requisitos 1.3, 1.4, 8.2, 8.4**

### Propiedad 4: Flujo de Trabajo de Aprobación Manual
*Para cualquier* configuración de rollout con pasos de aprobación manual, el rollout debe pausar en los puntos especificados y solo proceder después de que se proporcione aprobación explícita
**Valida: Requisitos 1.5, 9.5**

### Propiedad 5: Cumplimiento de Configuración GitOps
*Para cualquier* configuración de rollout, debe almacenarse en Git siguiendo patrones GitOps establecidos y activar operaciones apropiadas de Argo Rollouts cuando cambie
**Valida: Requisitos 3.1, 3.2, 3.5, 9.4**

### Propiedad 6: Soporte Multi-Entorno
*Para cualquier* entorno (dev, staging, prod), las configuraciones de rollout deben soportar parámetros específicos del entorno, estrategias y plantillas de análisis
**Valida: Requisitos 3.4, 9.1, 9.2, 9.3**

### Propiedad 7: Consistencia de Integración ArgoCD
*Para cualquier* cambio de estado de rollout, las actualizaciones deben reflejarse apropiadamente en el dashboard de ArgoCD y mantener sincronización
**Valida: Requisitos 3.3**

### Propiedad 8: Validación de Manifiesto Kubernetes
*Para cualquier* manifiesto de rollout generado, debe seguir las mejores prácticas de Kubernetes, incluir permisos RBAC apropiados y pasar validación de sintaxis
**Valida: Requisitos 4.1, 4.2, 4.5**

### Propiedad 9: Integración de Service Mesh
*Para cualquier* rollout usando Istio, el sistema debe gestionar apropiadamente las configuraciones VirtualService y DestinationRule mientras mantiene las políticas de seguridad
**Valida: Requisitos 4.3, 7.1, 7.3, 7.4, 7.5**

### Propiedad 10: Personalización Específica del Entorno
*Para cualquier* configuración de rollout, debe soportar personalización a través de valores Helm o Kustomize para diferentes entornos de despliegue
**Valida: Requisitos 4.4**

### Propiedad 11: Integración de Métricas y Monitoreo
*Para cualquier* rollout activo, el sistema debe exponer métricas precisas sobre el estado del despliegue y distribución de tráfico a la infraestructura de monitoreo
**Valida: Requisitos 5.1, 5.2, 5.4**

### Propiedad 12: Ejecución de Plantilla de Análisis
*Para cualquier* plantilla de análisis configurada, el sistema debe evaluar correctamente las métricas de éxito desde datos de monitoreo y tomar decisiones apropiadas de progresión
**Valida: Requisitos 5.3, 8.1, 8.3, 8.5**

### Propiedad 13: Alertas Dirigidas por Eventos
*Para cualquier* evento significativo de rollout (falla, completación, rollback), el sistema debe generar alertas y notificaciones apropiadas
**Valida: Requisitos 5.5**

### Propiedad 14: Consistencia de Rollback
*Para cualquier* operación de rollback (automática o manual), el sistema debe revertir a la versión estable anterior dentro de límites de tiempo configurados mientras preserva el historial de rollout
**Valida: Requisitos 6.1, 6.2, 6.3, 6.5**

### Propiedad 15: Demostración de Escenarios de Falla
*Para cualquier* aplicación demo, debe soportar inyección de falla realista que active comportamiento apropiado de rollback
**Valida: Requisitos 2.4**

### Propiedad 16: Integración de Plantillas
*Para cualquier* configuración de ejemplo, debe demostrar integración correcta con plantillas Backstage existentes y flujos de trabajo GitOps
**Valida: Requisitos 10.2, 10.4**