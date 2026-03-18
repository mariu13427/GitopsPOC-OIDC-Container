# Resumen Ejecutivo: PoC Canary Deployment y A/B Testing con Argo Rollouts e Istio

## Contexto

En el marco de la evolución de la plataforma hacia un modelo cloud native resiliente, se desarrolló esta Prueba de Concepto (PoC) para validar la viabilidad técnica y operativa de **Canary Deployment** y **A/B Testing** como estrategias de progressive delivery, utilizando Argo Rollouts integrado con Istio Service Mesh y Argo CD.

La iniciativa se alinea con el KR de la plataforma orientado a garantizar despliegues resilientes y continuidad del servicio.

---

## Problema que Resuelve

Los despliegues tradicionales (all-at-once) presentan limitaciones significativas:

- Todos los usuarios son afectados simultáneamente ante problemas
- No existe validación progresiva antes del rollout completo
- El rollback afecta a toda la base de usuarios
- No es posible evaluar variantes funcionales en producción

---

## Estrategias Evaluadas

### Canary Deployment
Libera una nueva versión a un subconjunto reducido de usuarios (10%) y aumenta progresivamente el tráfico en función de métricas técnicas. Su objetivo principal es reducir el blast radius ante fallos mediante validación incremental.

### A/B Testing
Enruta tráfico de forma simultánea hacia dos o más variantes de una aplicación para comparar comportamientos funcionales, experiencia de usuario o métricas de negocio. No existe una promoción obligatoria; ambas variantes coexisten para comparación estadística.

### Blue-Green Deployment
Cambio completo de entorno con preview disponible para testing interno antes del switch, con rollback instantáneo disponible.

---

## Stack Tecnológico

| Componente | Tecnología | Propósito |
|------------|-----------|-----------|
| Orquestación | Kubernetes (EKS) | Plataforma de contenedores |
| GitOps | Argo CD | Continuous Deployment |
| Progressive Delivery | Argo Rollouts v1.7.2 | Canary / Blue-Green / A/B Testing |
| Service Mesh | Istio | Traffic Management |
| Métricas | Prometheus + Thanos | Recolección y queries federadas |
| Visualización | Grafana + Kiali | Dashboards y service mesh visualization |
| Aplicaciones Demo | Python / Flask | Servicios de demostración |

---

## Arquitectura de la Solución

La arquitectura se compone de:

1. **Repositorio GitOps**: Manifiestos de Rollout, Analysis Templates y configuraciones Istio como fuente de verdad
2. **Argo CD**: Sincronización automática desde Git al cluster
3. **Argo Rollouts Controller**: Gestión del ciclo de vida de despliegues progresivos
4. **Istio Service Mesh**: Traffic splitting preciso a nivel de red (independiente del número de réplicas)
5. **Stack de Monitoreo**: Prometheus/Thanos para métricas, Grafana para visualización, Kiali para topología de servicios

### Flujo de Despliegue Canary

1. Developer pushea cambio de versión a Git
2. Argo CD detecta cambio y aplica nuevo Rollout
3. Argo Rollouts crea nuevo ReplicaSet (canary)
4. Istio configura VirtualService para 10% tráfico a canary
5. Analysis ejecuta queries Prometheus/Thanos
6. Si métricas OK → progresión automática (10% → 25% → 50% → 75% → 100%)
7. Si métricas degradan → rollback automático

---

## Componentes Implementados

1. **Controlador Argo Rollouts**: Namespace dedicado, CRDs, RBAC, ServiceMonitor, scripts de instalación y validación
2. **Aplicación Demo Canary**: App Flask con endpoints de negocio, health checks, métricas Prometheus, inyección de fallos configurable y estrategia canary de 10 pasos
3. **Aplicación Demo A/B Testing**: Dos variantes (control vs treatment) con métricas de conversión, CTR, tiempo en página y revenue por visitante
4. **Analysis Templates**: Validación automatizada de success rate, error rate, latencia p95/p99 contra Prometheus y Thanos
5. **Helm Charts Transversales**: Templates reutilizables para adopción enterprise-wide con estrategia configurable por entorno
6. **Configuraciones Istio**: VirtualService, DestinationRule, Gateway y header-based routing
7. **Stack de Monitoreo**: Scripts de instalación para Prometheus Operator, Grafana, Thanos y Kiali

---

## Escenarios Evaluados

| Escenario | Descripción | Resultado |
|-----------|-------------|-----------|
| Canary Exitoso | Progresión automática 10% → 100% con métricas saludables | ✅ Rollout completo sin intervención manual |
| Canary con Rollback Automático | Versión canary con 15% error rate simulado | ✅ Rollback automático, 90% usuarios no afectados |
| Canary con Pausa Manual | Aprobación manual requerida al 50% de tráfico | ✅ Control manual en punto crítico |
| A/B Testing | Comparación 50/50 de dos variantes de producto | ✅ Decisión basada en datos reales de producción |
| Blue-Green | Cambio completo de entorno con pre-promotion analysis | ✅ Zero-downtime con rollback instantáneo disponible |

---

## Resultados

### Métricas de Éxito

| Métrica | Objetivo | Resultado |
|---------|----------|-----------|
| Blast Radius Reduction | < 10% usuarios afectados por bugs | ✅ 10% en primer step |
| Rollback Time | < 2 minutos | ✅ ~30 segundos automático |
| Zero Downtime | 100% uptime durante rollout | ✅ Logrado |
| Analysis Accuracy | Detección de degradación | ✅ 100% de casos detectados |
| Automation Level | Mínima intervención manual | ✅ Totalmente automatizado |

### Beneficios Cuantificables

- 90% reducción en usuarios afectados por bugs en despliegues
- < 1 minuto tiempo de rollback automático
- 100% uptime durante rollouts
- Decisiones de producto basadas en datos reales de producción

### Beneficios Cualitativos

- Mayor confianza de equipos en proceso de despliegue
- Cultura de experimentación habilitada
- Reducción de estrés en deployments a producción
- Mejora continua basada en métricas objetivas

---

## Comparativa de Enfoques de Traffic Splitting

| Aspecto | Solo Réplicas (sin mesh) | Solo Istio | Argo Rollouts + Istio |
|---------|--------------------------|-----------|----------------------|
| Precisión de Traffic Split | Aproximada (depende de réplicas) | Exacta | Exacta |
| Progresión de Tráfico | Automática | Manual | Automática |
| Análisis de Métricas | Automatizado | Manual | Automatizado |
| Rollback Automático | Basado en métricas | Manual | Basado en métricas |
| Enrutamiento por Headers | No | Sí | Sí |
| A/B Testing | No | Posible (manual) | Con Experiments |
| Riesgo de Error Humano | Bajo | Alto | Bajo |

**Recomendación**: Argo Rollouts + Istio es la opción recomendada dado que Istio ya está disponible en la infraestructura EKS, la automatización es crítica para escalar a 1000+ aplicaciones, y el rollback automático reduce el MTTR de minutos a segundos.

---

## Desafíos Críticos Identificados

| Desafío | Severidad | Mitigación Principal |
|---------|-----------|---------------------|
| Umbrales Incorrectos (false positives/negatives) | Alta | Baseline de métricas + zona gris + múltiples métricas |
| Métricas Insuficientes (bugs funcionales no detectados) | Alta | Pirámide de métricas (infra + app + negocio) |
| Correlación de Métricas (errores de dependencias externas) | Alta | Comparación canary vs stable en tiempo real |
| Configuración Istio Incorrecta | Alta | Validación pre-deploy + naming conventions estrictas |
| Rollback Incompleto (cambios de schema/config) | Alta | Backward compatibility obligatoria + feature flags |
| Dependencia de Monitoreo | Alta | Fallbacks + alta disponibilidad + manual override |
| Tamaño de Muestra Insuficiente | Media | Duración dinámica basada en tráfico |
| Latencia en Detección | Media | Intervalos reducidos + circuit breakers |
| Overhead de Recursos | Media | Rollouts selectivos por tier + autoscaling |
| Sesgo en A/B Testing | Media | Randomización verdadera + stratified sampling |
| Costo de Infraestructura | Media | Clasificación por criticidad + optimización |
| Complejidad Organizacional | Media | Adopción incremental + templates listos para usar |

---

## Lecciones Aprendidas

### Aspectos Positivos
- Canary deployment limita el impacto de bugs a un subconjunto pequeño de usuarios
- A/B testing permite comparar variantes con métricas objetivas, eliminando decisiones basadas en suposiciones
- Argo Rollouts se integra naturalmente con el stack GitOps existente
- La curva de aprendizaje es moderada para equipos con experiencia en Kubernetes

### Aspectos a Mejorar
- La configuración inicial requiere entendimiento profundo de Kubernetes, Istio y Argo Rollouts
- Los analysis templates necesitan ajuste fino de umbrales por aplicación
- La calidad de las decisiones automatizadas depende directamente de la calidad de las métricas

---

## Operaciones de Control y Rollback con ArgoCD

### Cómo Interactúan Argo CD y Argo Rollouts

Argo CD sincroniza el estado declarativo de Git con el cluster (aplica el recurso Rollout). Argo Rollouts gestiona la progresión del despliegue: controla ReplicaSets, pesos de tráfico en Istio y ejecución de análisis. Durante la progresión, ArgoCD ve el recurso como "Synced" porque compara el `.spec` contra Git, no el `.status`.

```
Git Push → Argo CD (sync auto) → Argo Rollouts (progresión canary)
                                        │
                                  ┌─────┴─────┐
                                  │           │
                            Métricas OK   Métricas Malas
                            Progresa      Abort automático
                            al 100%       → stable
```

### Operaciones Disponibles

| Operación | Efecto | Estado Final | Modifica Git | Velocidad |
|-----------|--------|-------------|-------------|-----------|
| **promote** | Avanza 1 paso en la progresión | Progressing / Paused | No | Gradual |
| **promote --full** | Completa rollout al 100% inmediatamente | Healthy | No | Inmediato |
| **abort** | Cancela y regresa 100% tráfico a stable | Degraded | No | Inmediato |
| **undo** | Revierte spec a revisión anterior | Progressing | ⚠️ Sí (drift) | Inmediato |
| **retry** | Reintenta rollout en estado degraded | Progressing | No | Gradual |

### Detalle de Operaciones

- **Promote**: Avanza un paso a la vez. Si el rollout está pausado en 10%, promote lo lleva a 25% y se detiene en la siguiente pausa. Ideal para control manual paso a paso.
- **Promote Full**: Salta todos los pasos restantes y va directo al 100%. La versión canary se convierte en stable. Útil cuando ya se validó que la versión es estable.
- **Abort**: Operación de emergencia. Pone el canary a 0%, stable a 100%, elimina pods canary. El rollout queda en estado "Degraded" hasta un nuevo despliegue o `retry`.

### ⚠️ Por Qué NO Usar `undo` con ArgoCD Auto-Sync

El comando `undo` modifica el `.spec` del Rollout directamente en el cluster, creando drift con Git:

```
Git dice:     imagen: app:v2.0.0  (versión nueva)
Cluster dice: imagen: app:v1.0.0  (después del undo)

ArgoCD detecta: OutOfSync ⚠️
→ Si auto-sync habilitado: re-aplica v2.0.0 (la versión mala) 💥
→ Se crea un loop: undo → sync → undo → sync...
```

### ✅ Flujo Correcto de Rollback con GitOps

```
1. Argo Rollouts detecta métricas malas → ABORT automático (tráfico regresa a stable)
2. El equipo investiga el problema (logs, métricas, dashboards)
3. Revertir en Git: git revert HEAD && git push
4. ArgoCD detecta cambio en Git → sincroniza automáticamente
5. Git y cluster quedan consistentes ✅
```

### Estrategias de Rollback por Escenario

| Escenario | Acción Recomendada | Comando |
|-----------|-------------------|---------|
| Emergencia inmediata (durante canary) | Abort del rollout | `kubectl argo rollouts abort <name>` |
| Rollback automático (métricas malas) | Configurar AnalysisTemplate | Automático por Argo Rollouts |
| Rollback definitivo | Revertir commit en Git | `git revert HEAD && git push` |
| Rollback rápido (sin auto-sync) | Undo + sync manual después | `kubectl argo rollouts undo <name>` |

### Mejores Prácticas de Rollback

1. **Siempre usar abort, nunca undo** cuando ArgoCD tiene auto-sync habilitado
2. **Configurar análisis automáticos** en cada paso del canary para detección temprana
3. **Revertir en Git** después de un abort para mantener consistencia GitOps
4. **Mantener backward compatibility** en todas las versiones para que el abort sea limpio
5. **Documentar runbooks** con los pasos exactos de rollback para cada servicio
6. **Probar rollbacks regularmente** en ambientes de staging

### HPA y PDB con Argo Rollouts

#### Cómo Apuntan al Rollout

| Recurso | Apunta a | Mecanismo |
|---------|----------|-----------|
| HPA | Rollout | `scaleTargetRef` con `kind: Rollout` (implementa scale subresource) |
| PDB | Pods del Rollout | `selector.matchLabels` (labels de los pods) |

#### Comportamiento del HPA por Estrategia

**Blue-Green**: El HPA escala usando métricas del RS activo (stable). Prioriza escalar el RS activo primero, luego el preview para prepararse para el switch.

**Canary sin Istio (ReplicaSet-based)**: El HPA usa métricas de todos los RS combinados. Como no controla el Service, asume que todos reciben tráfico. Riesgo: el % de tráfico al canary se distorsiona al escalar.

**Canary con Istio (nuestro caso)**: El traffic splitting lo controla el VirtualService, no la proporción de réplicas. El HPA puede escalar libremente sin afectar la distribución de tráfico.

#### Riesgos

| Riesgo | Con Istio | Sin Istio |
|--------|-----------|-----------|
| Distorsión de % de tráfico canary | ❌ No aplica | ⚠️ Sí |
| Conflicto de réplicas (HPA vs Rollouts) | Bajo | Medio |
| Scale-down prematuro de pods canary | Bajo | Alto |
| Métricas de análisis distorsionadas | Medio | Medio |

#### Recomendaciones

- Usar `spec.replicas: null` para que el HPA controle el conteo de réplicas
- Pausas ≥60s entre steps para que el HPA se estabilice
- Usar Istio para desacoplar escalamiento de distribución de tráfico
- Configurar `scaleDownDelaySeconds` para evitar scale-down prematuro

### Comandos de Referencia Rápida

```bash
# Promover al siguiente paso
kubectl argo rollouts promote canary-demo -n canary-demo

# Promover directo al 100%
kubectl argo rollouts promote --full canary-demo -n canary-demo

# Abortar rollout (regresa a stable)
kubectl argo rollouts abort canary-demo -n canary-demo

# Reintentar rollout degradado
kubectl argo rollouts retry canary-demo -n canary-demo

# Ver estado del rollout
kubectl argo rollouts get rollout canary-demo -n canary-demo --watch

# Ver historial de revisiones
kubectl argo rollouts history canary-demo -n canary-demo
```

---

## Plan de Adopción Recomendado

### Fase 1: Consolidación (Corto Plazo)
- Completar dashboards Grafana para rollouts
- Documentar runbooks de troubleshooting
- Crear templates Backstage para apps con Argo Rollouts
- Capacitar equipos de desarrollo en uso básico

### Fase 2: Expansión (Mediano Plazo)
- Desplegar en aplicaciones piloto de producción
- Integrar con pipelines CI/CD existentes
- Implementar análisis avanzados (ML-based anomaly detection)
- Crear biblioteca de analysis templates por tipo de aplicación

### Fase 3: Adopción Masiva (Largo Plazo)
- Rollout a todas las aplicaciones de la plataforma
- Automatización completa de decisiones de rollout
- Integración con incident management
- Métricas de negocio en todos los despliegues

---

## Recomendación Final

**Se recomienda proceder con la adopción de Argo Rollouts en la plataforma**, con las siguientes consideraciones:

1. **Invertir en baseline de métricas**: Dedicar 2-4 semanas a establecer baselines antes de rollouts automatizados
2. **Empezar conservador**: Usar micro-canary (1%) y análisis estricto en primeras adopciones
3. **Priorizar observabilidad**: Asegurar stack de monitoreo robusto y en alta disponibilidad antes de adopción masiva
4. **Backward compatibility**: Establecer como política obligatoria para todos los cambios
5. **Training continuo**: Invertir en capacitación y documentación de equipos

La inversión en progressive delivery se justifica por la reducción significativa de riesgo (90% menos usuarios afectados), la mejora en la experiencia de usuario, y la habilitación de una cultura de experimentación basada en datos. Sin embargo, requiere madurez operacional y compromiso organizacional para mitigar los riesgos identificados.

---

## Links de Interés

| Recurso | Enlace |
|---------|--------|
| Documentación DevOps - Argo Rollouts | [Wiki: Uso de Argo Rollouts](https://grupobancolombia.visualstudio.com/Vicepresidencia%20Servicios%20de%20Tecnolog%C3%ADa/_wiki/wikis/Vicepresidencia%20Servicios%20de%20Tecnolog%C3%ADa.wiki/453881/Uso-de-Argo-Rollouts) |
| Documentación DevOps - Flagger | [Wiki: Uso de Flagger](https://grupobancolombia.visualstudio.com/Vicepresidencia%20Servicios%20de%20Tecnolog%C3%ADa/_wiki/wikis/Vicepresidencia%20Servicios%20de%20Tecnolog%C3%ADa.wiki/386847/Uso-de-Flagger) |
| Resultados de la PoC en el canal | [Wiki: Resultado Prueba de Concepto](https://grupobancolombia.visualstudio.com/Vicepresidencia%20Servicios%20de%20Tecnolog%C3%ADa/_wiki/wikis/Vicepresidencia%20Servicios%20de%20Tecnolog%C3%ADa.wiki/476581/Resultado-Prueba-de-Concepto) |
| Documentación técnica completa | [POC-DOCUMENTATION.md](./POC-DOCUMENTATION.md) |
| Comparativa Argo Rollouts vs Flagger | [ArgoRolloutvsFlagger.md](./ArgoRolloutvsFlagger.md) |
| Feature Flags vs Argo Rollouts | [FFlagsvsRollout.md](./FFlagsvsRollout.md) |

---

**Versión del Documento**: 1.1
**Fuente**: [POC-DOCUMENTATION.md](./POC-DOCUMENTATION.md)
**Estado**: PoC Completada – Recomendada para Adopción
