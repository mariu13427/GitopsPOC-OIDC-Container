# Feature Flags (Unleash) vs Argo Rollouts: Análisis Comparativo

## Tabla de Contenidos

1. [Introducción](#introducción)
2. [Diferencia Fundamental: Nivel de Operación](#diferencia-fundamental-nivel-de-operación)
3. [¿Qué Controla Cada Uno?](#qué-controla-cada-uno)
4. [Tabla Comparativa Detallada](#tabla-comparativa-detallada)
5. [Escenarios: ¿Cuándo Usar Cada Uno?](#escenarios-cuándo-usar-cada-uno)
6. [El Escenario Ideal: Usar Ambos Juntos](#el-escenario-ideal-usar-ambos-juntos)
7. [Riesgos de Cada Enfoque](#riesgos-de-cada-enfoque)
8. [Recomendación para la Plataforma](#recomendación-para-la-plataforma)

---

## Introducción

Feature Flags y Argo Rollouts son herramientas **complementarias, no competidoras**. Resuelven problemas diferentes aunque a veces se confunden porque ambas permiten "controlar quién ve qué".

La plataforma cuenta con una herramienta interna para la gestión de feature flags, la cual es un fork de la herramienta Open Source **Unleash**, y permite la administración de feature flags segmentada por aplicaciones.

Este documento analiza en profundidad las diferencias, similitudes, escenarios de uso y cómo ambas herramientas pueden trabajar juntas para proporcionar una estrategia de progressive delivery robusta.

---

## Diferencia Fundamental: Nivel de Operación

Son herramientas que operan en capas completamente distintas del stack:

```
┌─────────────────────────────────────────────────────────┐
│                    USUARIO FINAL                         │
└─────────────────────────┬───────────────────────────────┘
                          │
┌─────────────────────────▼───────────────────────────────┐
│              CAPA DE RED / INFRAESTRUCTURA               │
│                                                          │
│   Argo Rollouts + Istio operan AQUÍ                     │
│   Controlan: A qué VERSIÓN del binario va el request    │
│   Mecanismo: Traffic splitting a nivel de red            │
│   Decisión: Antes de que el request llegue a la app     │
│                                                          │
│   Request → Istio Envoy → Pod v1.0 (90%)               │
│                         → Pod v2.0 (10%)                │
└─────────────────────────┬───────────────────────────────┘
                          │
┌─────────────────────────▼───────────────────────────────┐
│              CAPA DE APLICACIÓN / CÓDIGO                 │
│                                                          │
│   Feature Flags (Unleash) operan AQUÍ                   │
│   Controlan: Qué FUNCIONALIDAD se ejecuta dentro        │
│              de la MISMA versión desplegada              │
│   Mecanismo: Condicionales en código (if/else)          │
│   Decisión: Dentro de la app, en runtime                │
│                                                          │
│   if unleash.isEnabled("nuevo_checkout", user):         │
│       return nuevo_checkout()                            │
│   else:                                                  │
│       return checkout_actual()                           │
│                                                          │
└─────────────────────────────────────────────────────────┘
```


---

## ¿Qué Controla Cada Uno?

### Feature Flags (Unleash fork)

**Controla funcionalidades dentro de una misma versión desplegada**. El binario es el mismo para todos los usuarios, pero el comportamiento cambia según las flags.

```python
# Ejemplo: Una sola versión desplegada (v3.5.0)
# Todos los pods ejecutan el mismo código
# La diferencia está en qué paths de código se activan

from unleash_client import UnleashClient

unleash = UnleashClient(
    url="https://unleash-internal.company.com/api",
    app_name="app-pagos",
    instance_id="pod-xyz"
)

@app.route('/checkout')
def checkout(user):
    # Mismo pod, mismo binario, diferente comportamiento
    if unleash.is_enabled("nuevo_flujo_checkout", context={"userId": user.id}):
        # 20% de usuarios ven el nuevo flujo
        return nuevo_flujo_checkout(user)
    else:
        # 80% de usuarios ven el flujo actual
        return flujo_checkout_actual(user)

@app.route('/transferencias')
def transferencias(user):
    if unleash.is_enabled("transferencias_internacionales", context={
        "userId": user.id,
        "segmento": user.segmento,  # Premium, Gold, Standard
        "region": user.region        # Antioquia, Bogotá, etc.
    }):
        return transferencias_con_internacional(user)
    else:
        return transferencias_nacionales(user)
```

**Capacidades de Segmentación (Unleash)**:
- Por usuario específico (userId)
- Por porcentaje gradual (rollout %)
- Por segmento de negocio (Premium, Gold, Standard)
- Por región geográfica
- Por dispositivo (mobile, web, API)
- Por fecha/hora (activar en horario específico)
- Por custom context (cualquier atributo del request)
- Combinaciones de múltiples criterios

### Argo Rollouts

**Controla qué versión del binario recibe el tráfico**. Hay múltiples versiones corriendo simultáneamente, y el tráfico se divide a nivel de red.

```yaml
# Ejemplo: Dos versiones corriendo simultáneamente
# Pod v3.5.0 (stable) - código viejo
# Pod v3.6.0 (canary) - código nuevo

# Argo Rollouts decide A QUÉ POD va cada request
# No sabe ni le importa qué hace el código dentro

apiVersion: argoproj.io/v1alpha1
kind: Rollout
spec:
  strategy:
    canary:
      steps:
      - setWeight: 10    # 10% requests → v3.6.0
      - pause: {duration: 5m}
      - analysis:
          templates:
          - templateName: success-rate
      - setWeight: 50    # 50% requests → v3.6.0
      - setWeight: 100   # 100% requests → v3.6.0 (promote)
```


---

## Tabla Comparativa Detallada

| Dimensión | Feature Flags (Unleash) | Argo Rollouts |
|-----------|------------------------|---------------|
| **Capa de operación** | Código / Aplicación | Infraestructura / Kubernetes |
| **Qué controla** | Funcionalidades dentro de una versión | Qué versión del binario recibe tráfico |
| **Mecanismo** | Condicionales en código (SDK) | Traffic splitting a nivel de red |
| **Momento de decisión** | Runtime, dentro de la app | Antes de que el request llegue a la app |
| **Granularidad de usuario** | Muy alta (userId, segmento, región, device) | Baja (% aleatorio de requests) |
| **Requiere cambio de código** | Sí (agregar if/else con SDK) | No (solo cambiar imagen en manifest) |
| **Velocidad de activación** | Instantánea (toggle en UI) | Progresiva (minutos a horas) |
| **Velocidad de rollback** | Instantánea (desactivar flag) | Segundos-minutos (revert ReplicaSet) |
| **Análisis automatizado** | No nativo (requiere integración) | Sí (Analysis Templates + Prometheus) |
| **Rollback automático** | No nativo | Sí (basado en métricas) |
| **Persistencia de sesión** | Sí (mismo usuario = misma experiencia) | No garantizada (depende de Istio) |
| **Deuda técnica** | Alta (flags acumuladas en código) | Baja (no modifica código) |
| **Observabilidad** | Requiere instrumentación custom | Nativa (métricas de Istio + Prometheus) |
| **Independencia de deploy** | Total (activar sin deploy) | Requiere deploy de nueva versión |
| **Multi-servicio** | Sí (flag afecta múltiples servicios) | Por servicio individual |
| **Testing de negocio** | Excelente (segmentación fina) | Limitado (% aleatorio) |
| **Testing de infraestructura** | No aplica | Excelente (nueva versión completa) |
| **Complejidad operacional** | Media (servidor Unleash + SDKs) | Media (controller + Istio) |
| **Quién lo gestiona** | Desarrolladores / Producto | Platform Engineering / DevOps |

---

## Escenarios: ¿Cuándo Usar Cada Uno?

### Escenarios donde Feature Flags (Unleash) es la opción correcta

#### 1. Lanzamiento controlado de funcionalidad de negocio

```
Escenario: Nuevo flujo de crédito digital
- Activar solo para segmento Premium en Antioquia
- Luego expandir a Gold en todo el país
- Luego a todos los usuarios

Feature Flags: ✅ Perfecto
  - Segmentación por segmento + región
  - Activación instantánea sin deploy
  - Rollback instantáneo (desactivar flag)

Argo Rollouts: ❌ No aplica
  - No puede segmentar por atributos de negocio
  - Solo divide tráfico por % aleatorio
```

#### 2. Kill switch para funcionalidad problemática

```
Escenario: Feature de transferencias internacionales tiene bug en producción
- Necesidad: Desactivar inmediatamente sin deploy

Feature Flags: ✅ Perfecto
  - Toggle off en UI de Unleash → instantáneo
  - Sin deploy, sin pipeline, sin aprobaciones

Argo Rollouts: ❌ No aplica
  - Requiere deploy de versión anterior
  - Toma minutos, no segundos
```

#### 3. Experimentación de producto (A/B testing de negocio)

```
Escenario: Probar dos diseños de página de inversiones
- Variante A: Diseño actual
- Variante B: Nuevo diseño con calculadora
- Medir: Conversión, engagement, revenue

Feature Flags: ✅ Mejor opción
  - Mismo código, diferentes paths
  - Segmentación consistente (mismo usuario siempre ve lo mismo)
  - Métricas de negocio por variante
  - Duración flexible del experimento

Argo Rollouts: 🟡 Posible pero limitado
  - Requiere dos versiones del binario
  - Sin sticky sessions garantizadas
  - Menos control sobre segmentación
```

#### 4. Trunk-based development

```
Escenario: Equipo quiere hacer merge a main sin que feature incompleta sea visible
- Feature en desarrollo durante 3 sprints
- Código en main pero oculto detrás de flag

Feature Flags: ✅ Perfecto
  - Merge frecuente a main
  - Feature oculta hasta que esté lista
  - Activación gradual cuando esté completa

Argo Rollouts: ❌ No aplica
  - No resuelve el problema de código incompleto en main
```


### Escenarios donde Argo Rollouts es la opción correcta

#### 1. Despliegue de nueva versión completa

```
Escenario: Release v3.6.0 con 50 cambios, nuevas dependencias, actualización de framework
- Necesidad: Validar que la versión completa funciona en producción

Argo Rollouts: ✅ Perfecto
  - Despliega binario completo nuevo
  - Valida métricas de infraestructura (latency, errors, CPU)
  - Rollback automático si métricas degradan
  - No requiere cambios en código

Feature Flags: ❌ No aplica
  - No puede controlar qué versión del binario se ejecuta
  - No puede validar cambios de infraestructura
  - No puede detectar memory leaks, performance regressions
```

#### 2. Migración de infraestructura

```
Escenario: Migrar de Python 3.10 a 3.11, o de Java 17 a 21
- Necesidad: Validar que nueva runtime no introduce regresiones

Argo Rollouts: ✅ Perfecto
  - Dos versiones del binario con diferentes runtimes
  - Comparar métricas de performance
  - Rollback si nueva runtime tiene problemas

Feature Flags: ❌ No aplica
  - No puede cambiar la runtime de la aplicación
  - Cambio es a nivel de infraestructura, no de código
```

#### 3. Validación de cambios de configuración de infraestructura

```
Escenario: Cambiar connection pool size, timeout settings, cache configuration
- Necesidad: Validar impacto en producción progresivamente

Argo Rollouts: ✅ Perfecto
  - Nueva versión con configuración diferente
  - Métricas de latencia y throughput
  - Rollback automático si performance degrada

Feature Flags: ❌ No aplica
  - Configuración de infraestructura no se controla con flags
```

#### 4. Rollback automático basado en métricas técnicas

```
Escenario: Deploy automático en pipeline CI/CD
- Necesidad: Si error rate > 5% o latency p95 > 500ms → rollback automático

Argo Rollouts: ✅ Perfecto
  - Analysis Templates con queries Prometheus
  - Decisión automática basada en métricas
  - Sin intervención humana

Feature Flags: ❌ No nativo
  - Requiere integración custom con monitoreo
  - No tiene concepto de "rollback basado en métricas"
```

---

## El Escenario Ideal: Usar Ambos Juntos

La combinación más poderosa es usar **ambas herramientas en conjunto**, cada una en su capa:

```
┌─────────────────────────────────────────────────────────┐
│                    FLUJO COMBINADO                        │
│                                                          │
│  1. Developer desarrolla nueva feature                   │
│  2. Código va detrás de Feature Flag (Unleash)          │
│     → Flag desactivada por defecto                       │
│                                                          │
│  3. CI/CD build nueva imagen v3.6.0                     │
│  4. Argo Rollouts despliega v3.6.0 como canary          │
│     → 10% tráfico a v3.6.0                              │
│     → Analysis valida métricas técnicas                  │
│     → Si OK → promote a 100%                            │
│                                                          │
│  5. v3.6.0 está en 100% de pods                         │
│     → Pero feature flag sigue DESACTIVADA               │
│     → Usuarios no ven la nueva feature aún              │
│                                                          │
│  6. Producto activa Feature Flag gradualmente            │
│     → 5% usuarios Premium en Antioquia                  │
│     → Medir métricas de negocio                         │
│     → Si OK → 20% Premium nacional                      │
│     → Si OK → 100% todos los usuarios                   │
│                                                          │
│  RESULTADO:                                              │
│  - Argo Rollouts validó que el BINARIO es estable       │
│  - Feature Flags validó que la FUNCIONALIDAD es correcta│
│  - Dos capas de protección independientes               │
└─────────────────────────────────────────────────────────┘
```

### Ejemplo Concreto: Unleash + Argo Rollouts

```python
# app.py v3.6.0 - Desplegada por Argo Rollouts
# Feature flag gestionada por Unleash fork

from unleash_client import UnleashClient

unleash = UnleashClient(
    url="https://unleash-internal.company.com/api",
    app_name="app-pagos"
)

@app.route('/transferencias')
def transferencias(user):
    # Argo Rollouts ya validó que v3.6.0 es estable técnicamente
    # Ahora Unleash controla quién ve la nueva funcionalidad
    
    if unleash.is_enabled("transferencias_internacionales", context={
        "userId": user.id,
        "segmento": user.segmento,
        "region": user.region
    }):
        # Solo usuarios habilitados por Unleash ven esto
        return transferencias_con_internacional(user)
    else:
        return transferencias_nacionales(user)
```

```yaml
# Argo Rollouts despliega v3.6.0 (que incluye el código de la feature)
# Pero la feature está desactivada en Unleash
apiVersion: argoproj.io/v1alpha1
kind: Rollout
spec:
  template:
    spec:
      containers:
      - name: app-pagos
        image: app-pagos:v3.6.0  # Incluye código de transferencias intl
        env:
        - name: UNLEASH_URL
          value: "https://unleash-internal.company.com/api"
```



---

## Riesgos de Cada Enfoque

### Riesgos de Feature Flags (Unleash)

#### 1. Deuda Técnica Acumulada

```
RIESGO: Flags que nunca se eliminan del código
SEVERIDAD: Alta
IMPACTO: Código espagueti, complejidad creciente, bugs difíciles de reproducir

Ejemplo de código con deuda técnica:
```

```python
# ❌ Código con múltiples flags acumuladas (deuda técnica)
def procesar_pago(user, monto):
    if unleash.is_enabled("nuevo_motor_pagos"):
        if unleash.is_enabled("validacion_fraude_v2"):
            if unleash.is_enabled("limite_dinamico"):
                # ¿Qué combinación de flags está activa?
                # ¿Cómo se testea esto?
                return nuevo_motor_con_fraude_v2_limite_dinamico(user, monto)
            else:
                return nuevo_motor_con_fraude_v2(user, monto)
        else:
            return nuevo_motor_pagos(user, monto)
    else:
        if unleash.is_enabled("validacion_fraude_v2"):
            return motor_actual_con_fraude_v2(user, monto)
        else:
            return motor_actual(user, monto)
```

```
MITIGACIÓN:
- Política de lifecycle: Flag debe eliminarse máximo 30 días después de 100% rollout
- Alertas automáticas para flags > 60 días activas
- Code reviews que rechacen PRs con flags sin fecha de expiración
- Dashboard de "flags zombies" en Unleash
```

#### 2. Complejidad de Testing

```
RIESGO: Explosión combinatoria de escenarios de test
SEVERIDAD: Media-Alta
IMPACTO: Tests incompletos, bugs en combinaciones no testeadas

Con 5 feature flags binarias = 2^5 = 32 combinaciones posibles
Con 10 feature flags = 1024 combinaciones

MITIGACIÓN:
- Limitar flags activas simultáneamente por servicio (máx 5)
- Testing de combinaciones críticas documentadas
- Feature flags con scope limitado (no flags globales)
- Ambientes de test con configuración de flags específica
```

#### 3. Dependencia del Servidor Unleash

```
RIESGO: Si Unleash no está disponible, ¿qué comportamiento tiene la app?
SEVERIDAD: Alta
IMPACTO: Comportamiento impredecible, posible degradación de servicio

MITIGACIÓN:
```

```python
# ✅ Implementación resiliente con fallback
from unleash_client import UnleashClient
from unleash_client.errors import UnleashError

unleash = UnleashClient(
    url="https://unleash-internal.company.com/api",
    app_name="app-pagos",
    # Cache local para resiliencia
    cache_directory="/tmp/unleash-cache",
    # Refresh cada 15 segundos
    refresh_interval=15,
    # Métricas cada 60 segundos
    metrics_interval=60
)

def is_feature_enabled(flag_name, context, default=False):
    """Wrapper resiliente para feature flags"""
    try:
        return unleash.is_enabled(flag_name, context=context)
    except UnleashError as e:
        # Log del error
        logger.warning(f"Unleash unavailable, using default for {flag_name}: {e}")
        # Usar valor por defecto (generalmente False = comportamiento seguro)
        return default
```

```
MITIGACIÓN ADICIONAL:
- Unleash en alta disponibilidad (múltiples réplicas)
- Cache local en cada pod (SDK lo soporta)
- Fallback a valores por defecto seguros
- Circuit breaker para llamadas a Unleash
- Monitoreo de disponibilidad de Unleash
```

#### 4. Overhead de Performance

```
RIESGO: Evaluación de flags en cada request agrega latencia
SEVERIDAD: Baja-Media
IMPACTO: Latencia adicional, especialmente con muchas flags

MITIGACIÓN:
- SDK con cache local (no llama a servidor en cada evaluación)
- Evaluación lazy (solo evaluar flags que se necesitan)
- Precarga de flags al inicio del pod
- Monitoreo de latencia de evaluación de flags
```

#### 5. Inconsistencia entre Servicios

```
RIESGO: Flag activada en servicio A pero no en servicio B que depende de ella
SEVERIDAD: Media
IMPACTO: Comportamiento inconsistente, errores en flujos distribuidos

MITIGACIÓN:
- Naming convention clara (servicio-feature-version)
- Documentación de dependencias entre flags
- Flags compartidas con ownership claro
- Testing de integración con flags específicas
```

---

### Riesgos de Argo Rollouts

#### 1. Ceguera a Bugs Funcionales

```
RIESGO: Métricas técnicas OK pero funcionalidad rota
SEVERIDAD: Alta
IMPACTO: Bug funcional llega a 100% de usuarios

Ejemplo:
- Nueva versión tiene bug en cálculo de intereses
- Latencia OK, error rate OK, CPU OK
- Argo Rollouts promueve a 100%
- Bug afecta a todos los usuarios

MITIGACIÓN:
- Métricas de negocio en Analysis Templates (no solo técnicas)
- Smoke tests funcionales como parte del análisis
- Combinación con Feature Flags para rollout funcional gradual
- Alertas de negocio independientes del rollout
```

```yaml
# ✅ Analysis Template con métricas de negocio
apiVersion: argoproj.io/v1alpha1
kind: AnalysisTemplate
metadata:
  name: business-metrics
spec:
  metrics:
  - name: conversion-rate
    provider:
      prometheus:
        address: http://prometheus:9090
        query: |
          sum(rate(transactions_completed_total{version="{{args.canary-hash}}"}[5m])) /
          sum(rate(transactions_started_total{version="{{args.canary-hash}}"}[5m]))
    successCondition: result[0] >= 0.85  # Conversión >= 85%
  - name: error-rate-business
    provider:
      prometheus:
        address: http://prometheus:9090
        query: |
          sum(rate(business_errors_total{version="{{args.canary-hash}}"}[5m])) /
          sum(rate(requests_total{version="{{args.canary-hash}}"}[5m]))
    successCondition: result[0] <= 0.01  # Errores de negocio <= 1%
```

#### 2. Sin Segmentación de Usuarios

```
RIESGO: No se puede dirigir canary a usuarios específicos
SEVERIDAD: Media
IMPACTO: No se puede validar con usuarios beta, o excluir usuarios críticos

MITIGACIÓN:
- Usar Istio con header-based routing para usuarios específicos
- Combinar con Feature Flags para segmentación fina
- Ambientes de preview para usuarios beta
```

```yaml
# Workaround: Header-based routing en Istio
apiVersion: networking.istio.io/v1beta1
kind: VirtualService
spec:
  http:
  # Usuarios beta siempre van a canary
  - match:
    - headers:
        x-user-segment:
          exact: "beta-tester"
    route:
    - destination:
        host: my-service
        subset: canary
  # Resto sigue el peso normal
  - route:
    - destination:
        host: my-service
        subset: stable
      weight: 90
    - destination:
        host: my-service
        subset: canary
      weight: 10
```

#### 3. Overhead de Recursos

```
RIESGO: Durante canary, se ejecutan dos versiones simultáneamente
SEVERIDAD: Media
IMPACTO: Costo adicional de infraestructura, complejidad operacional

Ejemplo:
- Stable: 10 pods
- Canary: 2 pods (para 10% tráfico)
- Total durante rollout: 12 pods (20% más recursos)

MITIGACIÓN:
- Planificar capacidad considerando rollouts
- Usar HPA para escalar dinámicamente
- Rollouts en horarios de bajo tráfico
- Límites de tiempo para rollouts (no dejar canary indefinidamente)
```

#### 4. Complejidad de Troubleshooting

```
RIESGO: Difícil determinar qué versión causó un problema
SEVERIDAD: Media
IMPACTO: Mayor tiempo de resolución de incidentes

MITIGACIÓN:
- Labels claros en pods (version, rollout-hash)
- Dashboards separados por versión
- Logs con versión incluida
- Tracing distribuido con versión como tag
```

```yaml
# ✅ Labels para observabilidad
spec:
  template:
    metadata:
      labels:
        app: my-service
        version: "{{.Values.image.tag}}"
        rollout-hash: "{{.PodTemplateHash}}"
```

#### 5. Rollback Incompleto

```
RIESGO: Rollback revierte pods pero no datos/estado
SEVERIDAD: Alta
IMPACTO: Datos corruptos o inconsistentes después de rollback

Ejemplo:
- v2.0 cambia schema de base de datos
- Rollback a v1.0
- v1.0 no puede leer datos escritos por v2.0

MITIGACIÓN:
- Migraciones de DB separadas del deploy de app
- Backward compatibility obligatoria (v1 debe leer datos de v2)
- Feature flags para cambios de schema
- Rollback de datos como proceso separado
```

#### 6. Dependencia de Istio

```
RIESGO: Si Istio falla, traffic splitting no funciona
SEVERIDAD: Alta
IMPACTO: Todo el tráfico puede ir a una sola versión

MITIGACIÓN:
- Istio en alta disponibilidad
- Monitoreo de health de Istio
- Fallback a replica-based splitting si Istio falla
- Testing regular de failover de Istio
```

---

## Recomendación para la Plataforma

### Estrategia de Dos Capas

La recomendación es implementar una **estrategia de dos capas** que aproveche las fortalezas de cada herramienta:

```
┌─────────────────────────────────────────────────────────────────┐
│                 ESTRATEGIA DE DOS CAPAS                          │
│                                                                  │
│  ┌─────────────────────────────────────────────────────────┐    │
│  │           CAPA 1: INFRAESTRUCTURA                        │    │
│  │                  (Argo Rollouts)                         │    │
│  │                                                          │    │
│  │  Responsabilidad:                                        │    │
│  │  - Validar estabilidad TÉCNICA de nuevas versiones      │    │
│  │  - Rollback automático por métricas de infraestructura  │    │
│  │  - Despliegue progresivo del binario                    │    │
│  │                                                          │    │
│  │  Métricas:                                               │    │
│  │  - Error rate HTTP (5xx)                                │    │
│  │  - Latencia (p95, p99)                                  │    │
│  │  - CPU/Memory usage                                      │    │
│  │  - Pod restarts                                          │    │
│  │                                                          │    │
│  │  Ownership: Platform Engineering / SRE                   │    │
│  └─────────────────────────────────────────────────────────┘    │
│                              │                                   │
│                              ▼                                   │
│  ┌─────────────────────────────────────────────────────────┐    │
│  │           CAPA 2: FUNCIONALIDAD                          │    │
│  │              (Feature Flags - Unleash)                   │    │
│  │                                                          │    │
│  │  Responsabilidad:                                        │    │
│  │  - Controlar activación de FEATURES de negocio          │    │
│  │  - Segmentación por usuario/segmento/región             │    │
│  │  - A/B testing de producto                              │    │
│  │  - Kill switches para emergencias                        │    │
│  │                                                          │    │
│  │  Métricas:                                               │    │
│  │  - Conversión por variante                              │    │
│  │  - Engagement de usuarios                                │    │
│  │  - Errores de negocio                                   │    │
│  │  - Revenue por feature                                   │    │
│  │                                                          │    │
│  │  Ownership: Equipos de Desarrollo / Producto            │    │
│  └─────────────────────────────────────────────────────────┘    │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

### Flujo Recomendado para Nuevas Features

```
┌──────────────────────────────────────────────────────────────────┐
│                    FLUJO DE RELEASE RECOMENDADO                   │
└──────────────────────────────────────────────────────────────────┘

1. DESARROLLO
   └─→ Developer implementa feature detrás de Feature Flag
       └─→ Flag desactivada por defecto
       └─→ Código en main branch

2. BUILD
   └─→ CI/CD construye imagen v3.6.0
       └─→ Imagen incluye código de feature (pero flag OFF)

3. DEPLOY (Argo Rollouts)
   └─→ Canary deployment de v3.6.0
       └─→ 10% tráfico → validar métricas técnicas
       └─→ Analysis OK → 50% tráfico
       └─→ Analysis OK → 100% tráfico
       └─→ v3.6.0 es ahora stable
   
   ⚠️  En este punto:
       - 100% de pods ejecutan v3.6.0
       - Feature flag sigue DESACTIVADA
       - Usuarios NO ven la nueva feature

4. ACTIVACIÓN (Feature Flags - Unleash)
   └─→ Producto activa flag gradualmente
       └─→ 5% usuarios Premium en Antioquia
       └─→ Validar métricas de negocio
       └─→ 20% usuarios Premium nacional
       └─→ 50% todos los usuarios
       └─→ 100% todos los usuarios

5. CLEANUP
   └─→ Feature flag eliminada del código
       └─→ PR para remover condicional
       └─→ Nueva versión v3.7.0 sin flag
```

### Matriz de Decisión: ¿Qué Herramienta Usar?

| Escenario | Argo Rollouts | Feature Flags | Ambos |
|-----------|:-------------:|:-------------:|:-----:|
| Nueva versión con múltiples cambios | ✅ | ❌ | ✅ |
| Nueva feature de negocio | ❌ | ✅ | ✅ |
| Migración de runtime/framework | ✅ | ❌ | ❌ |
| A/B testing de producto | ❌ | ✅ | ❌ |
| Cambio de configuración de infra | ✅ | ❌ | ❌ |
| Kill switch de emergencia | ❌ | ✅ | ❌ |
| Rollout a segmento específico | ❌ | ✅ | ❌ |
| Validación de performance | ✅ | ❌ | ❌ |
| Trunk-based development | ❌ | ✅ | ❌ |
| Release de feature compleja | ❌ | ❌ | ✅ |

### Beneficios de la Estrategia Combinada

| Beneficio | Descripción |
|-----------|-------------|
| **Doble capa de protección** | Problemas técnicos detectados por Argo Rollouts, problemas funcionales controlados por Feature Flags |
| **Separación de responsabilidades** | Platform Engineering gestiona infraestructura, Desarrollo/Producto gestiona features |
| **Flexibilidad máxima** | Despliegue técnico independiente de activación funcional |
| **Rollback granular** | Rollback técnico (Argo) o funcional (Flag) según el problema |
| **Métricas completas** | Métricas técnicas + métricas de negocio |
| **Menor riesgo** | Validación en dos etapas reduce probabilidad de impacto a usuarios |

---

## Conclusión

Feature Flags (Unleash) y Argo Rollouts son herramientas **complementarias** que operan en capas diferentes:

- **Argo Rollouts** valida que el **binario** es técnicamente estable
- **Feature Flags** controla qué **funcionalidad** ven los usuarios

La recomendación para la plataforma es adoptar ambas herramientas en una **estrategia de dos capas**, donde:

1. Argo Rollouts gestiona el despliegue progresivo de versiones con rollback automático basado en métricas técnicas
2. Feature Flags (Unleash fork) gestiona la activación gradual de funcionalidades con segmentación de usuarios

Esta combinación proporciona el máximo nivel de control y seguridad para releases en producción, minimizando el riesgo tanto técnico como funcional.

---

## Referencias

- [Argo Rollouts Documentation](https://argoproj.github.io/argo-rollouts/)
- [Unleash Documentation](https://docs.getunleash.io/)
- [Istio Traffic Management](https://istio.io/latest/docs/concepts/traffic-management/)
- [Progressive Delivery](https://www.weave.works/blog/progressive-delivery)
- [POC Documentation](./POC-DOCUMENTATION.md)
