# Argo Rollouts vs Flagger: Análisis Comparativo

## Tabla de Contenidos

1. [Introducción](#introducción)
2. [¿Qué es Cada Herramienta?](#qué-es-cada-herramienta)
3. [Diferencia Arquitectónica Fundamental](#diferencia-arquitectónica-fundamental)
4. [Tabla Comparativa Detallada](#tabla-comparativa-detallada)
5. [Estrategias de Despliegue Soportadas](#estrategias-de-despliegue-soportadas)
6. [Integraciones con Service Mesh e Ingress](#integraciones-con-service-mesh-e-ingress)
7. [Análisis de Métricas](#análisis-de-métricas)
8. [Pros y Contras](#pros-y-contras)
9. [Ecosistema GitOps](#ecosistema-gitops)
10. [Escenarios: ¿Cuándo Usar Cada Una?](#escenarios-cuándo-usar-cada-una)
11. [Recomendación para la Plataforma](#recomendación-para-la-plataforma)

---

## Introducción

Argo Rollouts y Flagger son las dos herramientas líderes de **progressive delivery** en Kubernetes. Ambas permiten canary deployments, blue-green deployments y análisis automatizado de métricas, pero toman enfoques arquitectónicos fundamentalmente diferentes.

Este documento analiza en profundidad las diferencias, ventajas y desventajas de cada herramienta para ayudar a tomar una decisión informada sobre cuál adoptar en la plataforma.

---

## ¿Qué es Cada Herramienta?

### Argo Rollouts

Creado en 2019 por el equipo detrás de Argo CD. Es un controlador de Kubernetes que **reemplaza** el recurso Deployment estándar con un recurso personalizado llamado `Rollout`. Proporciona control granular sobre el proceso de progressive delivery.

- **Proyecto**: Argo (CNCF Graduated)
- **Repositorio**: [argoproj/argo-rollouts](https://github.com/argoproj/argo-rollouts)
- **Licencia**: Apache 2.0
- **Versión actual**: v1.7.x

### Flagger

Creado en 2018 por la comunidad de Flux CD (originalmente por Weaveworks). Es un operador de Kubernetes que **envuelve** los Deployments existentes sin cambiar el tipo de recurso. Gestiona automáticamente la creación de deployments canary y el traffic splitting.

- **Proyecto**: Flux (CNCF Graduated)
- **Repositorio**: [fluxcd/flagger](https://github.com/fluxcd/flagger)
- **Licencia**: Apache 2.0
- **Versión actual**: v1.37.x

---

## Diferencia Arquitectónica Fundamental

Esta es la diferencia más importante entre ambas herramientas y la que define todo lo demás:

```
ARGO ROLLOUTS: Reemplaza el Deployment
─────────────────────────────────────────
Git Repo → Rollout (CRD nuevo) → Argo Rollouts Controller → ReplicaSets
                                                           → Traffic Routing
                                                           → Analysis

El developer cambia de "kind: Deployment" a "kind: Rollout"
El Rollout ES el recurso que gestiona los pods directamente.


FLAGGER: Envuelve el Deployment existente
─────────────────────────────────────────
Git Repo → Deployment (estándar K8s) → Flagger Controller → Primary Deployment
         → Canary (CRD de Flagger)                        → Canary Deployment
                                                           → Traffic Routing
                                                           → Analysis

El developer mantiene su Deployment normal.
Flagger crea un recurso "Canary" que OBSERVA el Deployment.
Cuando detecta un cambio, crea automáticamente el canary.
```

### Implicaciones de esta diferencia

| Aspecto | Argo Rollouts (reemplaza) | Flagger (envuelve) |
|---------|--------------------------|-------------------|
| Cambio en manifiestos existentes | Sí, cambiar `kind: Deployment` a `kind: Rollout` | No, Deployment se mantiene igual |
| Invasividad | Mayor (nuevo tipo de recurso) | Menor (recurso adicional, no reemplaza) |
| Control granular | Mayor (steps explícitos) | Menor (configuración declarativa) |
| Compatibilidad con herramientas existentes | Requiere adaptación (HPA, PDB, etc. apuntan a Rollout) | Mayor compatibilidad (Deployment estándar) |
| Rollback a Deployment normal | Requiere migración de vuelta | Solo eliminar el recurso Canary |
| Curva de aprendizaje | Media-Alta | Media |

---

## Tabla Comparativa Detallada

| Dimensión | Argo Rollouts | Flagger |
|-----------|--------------|---------|
| **Recurso principal** | `Rollout` (CRD propio, reemplaza Deployment) | `Canary` (CRD que observa un Deployment existente) |
| **Estrategia Canary** | ✅ Completa con steps explícitos | ✅ Completa con incremento automático |
| **Estrategia Blue-Green** | ✅ Nativa con preview service | ✅ Nativa |
| **A/B Testing** | ✅ Mediante `Experiment` CRD | ✅ Mediante header-based routing |
| **Mirroring (Shadow Traffic)** | ❌ No nativo | ✅ Soportado |
| **Control de steps** | Manual y explícito (cada step definido) | Automático (stepWeight + maxWeight) |
| **Pausas manuales** | ✅ En cualquier step | ✅ Mediante webhooks |
| **Análisis de métricas** | ✅ AnalysisTemplate / AnalysisRun (CRDs) | ✅ MetricTemplate integrado en Canary |
| **Rollback automático** | ✅ Basado en analysis | ✅ Basado en threshold de fallos |
| **Webhooks** | ❌ No nativo (usa Analysis con Job provider) | ✅ Nativos (pre-rollout, post-rollout, confirm, etc.) |
| **Conformance testing** | Mediante Analysis con Job provider | ✅ Webhooks de tipo confirm-rollout |
| **UI / Dashboard** | ✅ Argo Rollouts Dashboard (web) + kubectl plugin | ❌ No tiene UI propia (usa Grafana) |
| **CLI dedicado** | ✅ `kubectl argo rollouts` (plugin) | ❌ No tiene CLI dedicado |
| **Notificaciones** | ✅ Argo Notifications (integrado) | ✅ Alertas via alertmanager/webhooks |
| **Multi-cluster** | ❌ No nativo | ❌ No nativo |
| **Compatibilidad con HPA** | ✅ HPA apunta al Rollout | ✅ HPA apunta al Deployment (más natural) |
| **Compatibilidad con PDB** | ✅ Apunta al Rollout | ✅ Apunta al Deployment |
| **GitOps nativo** | ✅ Integración profunda con Argo CD | ✅ Integración profunda con Flux CD |
| **Funciona sin GitOps** | ✅ Sí | ✅ Sí |
| **Comunidad** | Grande (ecosistema Argo, CNCF Graduated) | Grande (ecosistema Flux, CNCF Graduated) |
| **Madurez** | Alta (desde 2019) | Alta (desde 2018) |

---

## Estrategias de Despliegue Soportadas

### Canary Deployment

**Argo Rollouts**: Define steps explícitos con control total sobre cada fase.

```
Steps definidos manualmente:
  1. setWeight: 10 → pause 30s → analysis
  2. setWeight: 25 → pause 30s → analysis
  3. setWeight: 50 → pause 60s → analysis
  4. setWeight: 75 → pause 30s
  5. setWeight: 100

Ventaja: Control granular de cada step
Desventaja: Más configuración manual
```

**Flagger**: Define incremento y máximo, la progresión es automática.

```
Configuración declarativa:
  stepWeight: 10      # Incrementar 10% cada vez
  maxWeight: 50       # Máximo 50% antes de promote
  interval: 60s       # Evaluar cada 60 segundos
  threshold: 5        # Máximo 5 fallos antes de rollback

Progresión automática: 10% → 20% → 30% → 40% → 50% → promote
Ventaja: Configuración simple
Desventaja: Menos control sobre steps individuales
```

### Blue-Green Deployment

**Argo Rollouts**: Gestiona active y preview services directamente.

```
- Preview service accesible para testing
- Pre-promotion analysis antes del switch
- Post-promotion analysis después del switch
- autoPromotionSeconds configurable
- scaleDownDelaySeconds para rollback rápido
```

**Flagger**: Crea primary y canary deployments automáticamente.

```
- Flagger crea el deployment canary automáticamente
- Webhooks para validación pre/post
- Promotion automática basada en métricas
- Rollback automático si métricas fallan
```

### A/B Testing

**Argo Rollouts**: Usa el CRD `Experiment` para ejecutar múltiples variantes simultáneamente con análisis comparativo.

**Flagger**: Usa header-based routing nativo. Permite enrutar tráfico basado en headers HTTP, cookies o query parameters a la versión canary.

### Mirroring (Shadow Traffic)

**Argo Rollouts**: No soportado nativamente.

**Flagger**: ✅ Soportado. Permite enviar una copia del tráfico de producción a la versión canary sin afectar las respuestas al usuario. Útil para validar con tráfico real sin riesgo.

```
Flujo de mirroring:
  Request → v1 (responde al usuario)
         → v2 (recibe copia, respuesta descartada)
  
  Métricas de v2 se analizan sin impacto al usuario
```

---

## Integraciones con Service Mesh e Ingress

| Proveedor | Argo Rollouts | Flagger |
|-----------|:------------:|:-------:|
| **Istio** | ✅ | ✅ |
| **Linkerd** | ❌ | ✅ |
| **AWS App Mesh** | ✅ | ✅ |
| **NGINX Ingress** | ✅ | ✅ |
| **Traefik** | ✅ | ✅ |
| **Contour** | ❌ | ✅ |
| **Gloo Edge** | ✅ | ✅ |
| **Apache APISIX** | ✅ | ✅ |
| **AWS ALB** | ✅ | ❌ |
| **Ambassador/Emissary** | ✅ | ❌ |
| **Kong** | ❌ | ✅ |
| **Kuma** | ❌ | ✅ |
| **Open Service Mesh** | ❌ | ✅ |
| **Gateway API** | ✅ | ✅ |

**Observación clave**: Flagger tiene mayor variedad de integraciones con service meshes (especialmente Linkerd y Contour). Argo Rollouts tiene mejor soporte para AWS ALB y Ambassador.

Para la plataforma actual que usa **Istio**, ambas herramientas tienen soporte completo.

---

## Análisis de Métricas

### Argo Rollouts

Usa CRDs dedicados: `AnalysisTemplate` y `AnalysisRun`.

**Providers soportados**:
- Prometheus
- Datadog
- New Relic
- Wavefront
- Kayenta (Netflix)
- CloudWatch
- Graphite
- InfluxDB
- Apache SkyWalking
- Job (ejecutar cualquier container como análisis)
- Web (llamar a cualquier endpoint HTTP)
- Plugin system (extensible)

**Características**:
- Análisis en background (durante todo el rollout)
- Análisis inline (en steps específicos)
- Múltiples métricas con condiciones de éxito/fallo independientes
- Zona gris (inconclusive) entre éxito y fallo
- Dry-run mode para testing de templates
- Reutilización de templates entre rollouts

### Flagger

Métricas integradas directamente en el recurso Canary.

**Providers soportados**:
- Prometheus
- Datadog
- New Relic
- CloudWatch
- Graphite
- InfluxDB
- Dynatrace

**Características**:
- Métricas built-in para request success rate y duration (no requieren configuración)
- Custom metrics con queries PromQL
- Threshold simple (min/max)
- Webhooks para validación custom (conformance testing, load testing, integration testing)
- Alerting nativo via alertmanager

**Diferencia clave en análisis**:

```
Argo Rollouts:
  - Más flexible (Job provider permite ejecutar cualquier lógica)
  - Más complejo de configurar
  - CRDs separados (AnalysisTemplate reutilizable)
  - Zona gris (inconclusive) para decisiones ambiguas

Flagger:
  - Más simple (métricas built-in para HTTP)
  - Webhooks nativos para testing
  - Configuración inline en el Canary
  - Threshold directo (pass/fail, sin zona gris)
```

---

## Pros y Contras

### Argo Rollouts

#### Pros

1. **Control granular sobre steps**: Cada paso del rollout se define explícitamente, permitiendo pausas, análisis y pesos específicos en cada fase
2. **UI y CLI dedicados**: Dashboard web para visualizar rollouts en tiempo real y plugin kubectl para gestión desde terminal
3. **Integración profunda con Argo CD**: Sincronización nativa, health checks de rollouts en Argo CD, notificaciones integradas
4. **Experiment CRD**: Recurso dedicado para A/B testing con múltiples variantes simultáneas
5. **Analysis flexible**: Job provider permite ejecutar cualquier container como análisis (smoke tests, load tests, custom validation)
6. **Zona gris en análisis**: Permite estado "inconclusive" entre éxito y fallo, evitando decisiones prematuras
7. **Historial de revisiones**: Mantiene historial completo de versiones con capacidad de undo a cualquier revisión
8. **Notificaciones nativas**: Integración con Slack, Teams, email, webhooks via Argo Notifications
9. **Ecosistema Argo maduro**: Parte de un ecosistema cohesivo (Argo CD, Workflows, Events)
10. **Soporte AWS ALB**: Integración nativa con AWS Application Load Balancer para traffic splitting

#### Contras

1. **Requiere cambiar Deployment a Rollout**: Migración invasiva que afecta manifiestos, HPA, PDB y cualquier recurso que referencie el Deployment
2. **Vendor lock-in al CRD Rollout**: Si se decide dejar de usar Argo Rollouts, hay que migrar de vuelta a Deployments
3. **Configuración más verbosa**: Steps explícitos requieren más líneas de configuración
4. **No soporta mirroring**: No puede enviar shadow traffic a la versión canary
5. **Menos integraciones con service mesh**: No soporta Linkerd, Contour, Kong o Kuma nativamente
6. **Drift inevitable en GitOps**: Argo Rollouts modifica weights del VirtualService en runtime, causando drift que Argo CD no puede reconciliar limpiamente
7. **Complejidad de CRDs**: Múltiples CRDs (Rollout, AnalysisTemplate, AnalysisRun, Experiment) aumentan la complejidad operacional

### Flagger

#### Pros

1. **No invasivo**: Trabaja con Deployments estándar de Kubernetes, sin cambiar el tipo de recurso
2. **Fácil adopción y rollback**: Agregar o quitar Flagger no requiere modificar los manifiestos de la aplicación
3. **Mirroring (Shadow Traffic)**: Permite validar con tráfico real sin afectar usuarios
4. **Webhooks nativos**: Pre-rollout, post-rollout, confirm-rollout, rollback webhooks para integración con testing
5. **Métricas built-in**: Success rate y latency funcionan out-of-the-box sin configuración adicional para HTTP
6. **Mayor variedad de integraciones**: Soporta Linkerd, Contour, Kong, Kuma, Open Service Mesh además de Istio
7. **Configuración declarativa simple**: stepWeight + maxWeight + interval es más conciso que steps explícitos
8. **Compatibilidad natural con HPA/PDB**: Como usa Deployments estándar, HPA y PDB no requieren cambios
9. **Conformance testing**: Webhooks de tipo confirm-rollout permiten ejecutar tests de integración antes de promote
10. **Alerting nativo**: Integración directa con alertmanager para notificaciones

#### Contras

1. **Menos control granular**: No se puede definir comportamiento específico por step (ej: análisis diferente en step 3 vs step 7)
2. **Sin UI dedicada**: No tiene dashboard propio, depende de Grafana o herramientas externas para visualización
3. **Sin CLI dedicado**: No tiene plugin kubectl, gestión via kubectl estándar
4. **Experiment/A/B Testing limitado**: A/B testing basado en headers es menos flexible que el CRD Experiment de Argo Rollouts
5. **Menos providers de análisis**: No soporta Kayenta (Netflix), Apache SkyWalking ni plugin system extensible
6. **Gestión de recursos automática**: Flagger crea y elimina deployments automáticamente, lo que puede ser confuso para debugging
7. **Integración con Argo CD requiere configuración extra**: Funciona mejor con Flux CD; con Argo CD necesita ajustes para evitar conflictos
8. **Sin historial de revisiones**: No mantiene historial de versiones anteriores como Argo Rollouts
9. **Sin zona gris en análisis**: Decisiones binarias (pass/fail), sin estado inconclusive

---

## Ecosistema GitOps

### Argo Rollouts + Argo CD

```
Integración nativa:
  - Argo CD reconoce el CRD Rollout como recurso gestionado
  - Health checks de Rollout en Argo CD UI
  - Argo Notifications para alertas de rollout
  - Argo Workflows para pipelines complejos
  - Argo Events para triggers basados en eventos

Consideración:
  - Argo Rollouts modifica VirtualService weights en runtime
  - Esto causa drift que Argo CD detecta
  - Requiere configurar ignoreDifferences en Argo CD Application
```

### Flagger + Flux CD

```
Integración nativa:
  - Flagger es parte del ecosistema Flux
  - Flux Kustomize controller gestiona manifiestos
  - Flagger observa cambios en Deployments gestionados por Flux
  - Alerting integrado con Flux notification controller

Consideración:
  - Flagger también funciona con Argo CD
  - Pero la integración es menos fluida que con Flux
  - Requiere configuración adicional para evitar conflictos
```

### Compatibilidad cruzada

| Combinación | Compatibilidad | Notas |
|-------------|:--------------:|-------|
| Argo Rollouts + Argo CD | ✅ Nativa | Mejor experiencia, integración profunda |
| Argo Rollouts + Flux CD | 🟡 Posible | Funciona pero sin integración especial |
| Flagger + Flux CD | ✅ Nativa | Mejor experiencia, mismo ecosistema |
| Flagger + Argo CD | 🟡 Posible | Funciona con configuración adicional |

---

## Escenarios: ¿Cuándo Usar Cada Una?

### Usar Argo Rollouts cuando

- Ya se usa **Argo CD** como herramienta GitOps
- Se necesita **control granular** sobre cada step del rollout (pausas específicas, análisis diferentes por step)
- Se requiere **UI y CLI dedicados** para gestión de rollouts
- Se necesita el CRD **Experiment** para A/B testing con múltiples variantes
- Se usa **AWS ALB** para traffic splitting
- Se requiere **historial de revisiones** y capacidad de undo
- El equipo está dispuesto a migrar de Deployment a Rollout
- Se necesita **análisis avanzado** con Job provider o plugin system

### Usar Flagger cuando

- Ya se usa **Flux CD** como herramienta GitOps
- Se prefiere **no modificar** los manifiestos de Deployment existentes
- Se necesita **mirroring** (shadow traffic) para validación sin riesgo
- Se usa **Linkerd** como service mesh
- Se requieren **webhooks nativos** para conformance testing
- Se busca **configuración más simple** y declarativa
- Se necesita **fácil rollback** de la herramienta misma (quitar Flagger sin migración)
- El equipo prefiere menor invasividad en el stack existente

---

## Recomendación para la Plataforma

### Contexto de la Plataforma

- GitOps: **Argo CD** (ya implementado)
- Service Mesh: **Istio** (ya implementado)
- Monitoreo: **Prometheus / Thanos** (ya implementado)
- Escala: 1000+ aplicaciones objetivo
- Equipo: Platform Engineering con experiencia en ecosistema Argo

### Recomendación: Argo Rollouts

Para la plataforma actual, **Argo Rollouts es la opción recomendada** por las siguientes razones:

| Factor | Peso | Argo Rollouts | Flagger |
|--------|:----:|:------------:|:-------:|
| Integración con Argo CD | Alto | ✅ Nativa | 🟡 Requiere config extra |
| Soporte Istio | Alto | ✅ | ✅ |
| Control granular de steps | Alto | ✅ | ❌ |
| UI/CLI para operaciones | Medio | ✅ | ❌ |
| Historial de revisiones | Medio | ✅ | ❌ |
| Ecosistema Argo cohesivo | Alto | ✅ | ❌ |
| Análisis avanzado | Medio | ✅ | 🟡 |
| No requiere migración de Deployments | Bajo | ❌ | ✅ |
| Mirroring | Bajo | ❌ | ✅ |

### Justificación

1. **Ecosistema existente**: La plataforma ya opera con Argo CD, lo que hace que Argo Rollouts sea la extensión natural. La integración es nativa y no requiere configuración adicional para evitar conflictos.

2. **Control operacional**: El dashboard web y el plugin kubectl de Argo Rollouts proporcionan visibilidad y control que Flagger no ofrece, lo cual es crítico para operaciones a escala enterprise.

3. **Flexibilidad de análisis**: El Job provider y el plugin system de Argo Rollouts permiten implementar cualquier tipo de validación custom, lo cual es importante para aplicaciones con requisitos de análisis específicos.

4. **Consistencia de stack**: Mantener todo el ecosistema en Argo (CD + Rollouts + Workflows + Events) reduce la complejidad operacional y la curva de aprendizaje.

### Cuándo considerar Flagger como alternativa

- Si en el futuro se migra de Argo CD a Flux CD
- Si se adopta Linkerd como service mesh alternativo
- Para equipos que prefieren menor invasividad y no quieren migrar de Deployment a Rollout
- Si se requiere mirroring como estrategia principal de validación

---

## Referencias

- [Argo Rollouts Documentation](https://argoproj.github.io/argo-rollouts/)
- [Flagger Documentation](https://flagger.app/)
- [Flagger GitHub - fluxcd/flagger](https://github.com/fluxcd/flagger)
- [CNCF Blog: Flagger vs Argo Rollouts vs Service Meshes](https://cncf.io/blog/2024/02/27/flagger-vs-argo-rollouts-vs-service-meshes-a-guide-to-progressive-delivery-in-kubernetes) - Content was rephrased for compliance with licensing restrictions
- [ArgoCD + Argo Rollouts vs Flagger - OneUptime](https://oneuptime.com/blog/post/2026-02-26-argocd-rollouts-vs-flagger/view) - Content was rephrased for compliance with licensing restrictions
- [ArgoCD Rollout vs Flagger - Bluelight](https://bluelight.co/blog/argocd-rollout-vs-flagger) - Content was rephrased for compliance with licensing restrictions
- [POC Documentation](./POC-DOCUMENTATION.md)
