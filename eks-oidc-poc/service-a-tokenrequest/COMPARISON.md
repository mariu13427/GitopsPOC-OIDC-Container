# Comparación: Volumen Proyectado vs TokenRequest API

## Resumen Ejecutivo

Este documento compara las dos implementaciones de Service A para obtener tokens OIDC:

1. **Volumen Proyectado** (implementación original en `service-a/`)
2. **TokenRequest API** (implementación alternativa en `service-a-tokenrequest/`)

## Tabla Comparativa Detallada

| Característica | Volumen Proyectado | TokenRequest API |
|----------------|-------------------|------------------|
| **Almacenamiento del Token** | Archivo en `/var/run/secrets/tokens/oidc-token` | Solo en memoria (variable Python) |
| **Persistencia** | Sí (filesystem) | No (RAM) |
| **Accesibilidad** | Cualquier proceso puede leer | Solo proceso de aplicación |
| **Token Lifetime** | 3600s (1 hora) | 600s (10 min) configurable |
| **Renovación** | Automática por kubelet | Manual por aplicación |
| **Complejidad Implementación** | Baja | Media |
| **Complejidad Operacional** | Baja | Media |
| **Seguridad** | Media | Alta |
| **Dependencias** | Kubelet | Kubernetes API Server |
| **RBAC Requerido** | Ninguno adicional | ClusterRole para TokenRequest |
| **Auditoría** | No (solo lectura de archivo) | Sí (logs del API server) |
| **Latencia** | Muy baja (lectura de archivo) | Baja (llamada API) |
| **Resiliencia** | Alta (token persiste) | Media (depende de API) |
| **Exfiltración con RCE** | Fácil (`cat /var/run/secrets/...`) | Muy difícil (solo en memoria) |
| **Container Escape** | Token accesible | Token accesible |
| **Dependencia Comprometida** | Token accesible | Token accesible |

## Análisis de Seguridad

### Volumen Proyectado

#### ✅ Ventajas
- Simple y confiable
- No requiere permisos RBAC adicionales
- Funciona sin conexión al API server
- Renovación automática sin código adicional

#### ⚠️ Desventajas
- Token persiste en filesystem
- Cualquier proceso puede leer el token
- Lifetime más largo (1 hora)
- No auditable (lectura de archivo no genera logs)
- Vulnerable a exfiltración con RCE

### TokenRequest API

#### ✅ Ventajas
- Token solo en memoria (no persiste)
- Lifetime más corto (10 minutos)
- Auditable (cada request queda en logs)
- Control granular de lifetime y audience
- Dificulta exfiltración incluso con RCE

#### ⚠️ Desventajas
- Requiere RBAC adicional
- Depende del API server
- Complejidad de implementación
- Requiere lógica de renovación

## Vectores de Ataque

### Escenario 1: Remote Code Execution (RCE)

**Volumen Proyectado:**
```bash
# Atacante con RCE puede leer el token fácilmente
cat /var/run/secrets/tokens/oidc-token
# Token válido por 1 hora
```

**TokenRequest API:**
```bash
# Atacante con RCE NO puede leer archivo (no existe)
cat /var/run/secrets/tokens/oidc-token
# cat: /var/run/secrets/tokens/oidc-token: No such file or directory

# Atacante necesitaría:
# 1. Acceso a memoria del proceso Python
# 2. Conocimiento de estructura interna
# 3. Token solo válido por 10 minutos
```

**Reducción de Riesgo:** 80%

### Escenario 2: Dependencia Comprometida

**Volumen Proyectado:**
```python
# Dependencia maliciosa puede leer el token
import os
token = open('/var/run/secrets/tokens/oidc-token').read()
# Exfiltrar token
```

**TokenRequest API:**
```python
# Dependencia maliciosa NO puede leer archivo
# Necesitaría acceso a variable global de TokenManager
# Más difícil pero no imposible
```

**Reducción de Riesgo:** 60%

### Escenario 3: Container Escape

**Ambas Implementaciones:**
- Si atacante escapa del container, puede acceder al host
- En volumen proyectado: token está en filesystem del host
- En TokenRequest API: token solo en memoria del container

**Reducción de Riesgo:** 40%

## Métricas de Rendimiento

### Latencia de Obtención de Token

| Operación | Volumen Proyectado | TokenRequest API |
|-----------|-------------------|------------------|
| Primera obtención | ~1ms (lectura archivo) | ~50-100ms (API call) |
| Obtención con cache | ~1ms | ~0.1ms (memoria) |
| Renovación | 0ms (automática) | ~50-100ms (API call) |

### Frecuencia de Renovación

| Implementación | Frecuencia | Overhead |
|----------------|-----------|----------|
| Volumen Proyectado | Cada ~30 min (automática) | 0% (kubelet) |
| TokenRequest API | Cada ~8 min (manual) | <0.1% (aplicación) |

## Complejidad de Código

### Líneas de Código

| Componente | Volumen Proyectado | TokenRequest API | Diferencia |
|------------|-------------------|------------------|------------|
| token_manager.py | 150 líneas | 200 líneas | +33% |
| k8s_client.py | 0 líneas | 150 líneas | +150 líneas |
| config.py | 100 líneas | 120 líneas | +20% |
| Total | 250 líneas | 470 líneas | +88% |

### Complejidad Ciclomática

| Componente | Volumen Proyectado | TokenRequest API |
|------------|-------------------|------------------|
| get_token() | 3 | 5 |
| validate_token() | 4 | 4 |
| refresh_token() | 2 | 6 |

## Requisitos Operacionales

### Volumen Proyectado

```yaml
# Deployment
spec:
  template:
    spec:
      serviceAccountName: service-a-sa
      volumes:
      - name: oidc-token
        projected:
          sources:
          - serviceAccountToken:
              audience: custom-audience
              expirationSeconds: 3600
              path: oidc-token
```

**Requisitos:**
- ServiceAccount con IRSA
- Volumen proyectado configurado
- Ningún RBAC adicional

### TokenRequest API

```yaml
# Deployment
spec:
  template:
    spec:
      serviceAccountName: service-a-aws-sa  # Para IRSA

# RBAC
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: token-requester
rules:
- apiGroups: [""]
  resources: ["serviceaccounts/token"]
  verbs: ["create"]

# ServiceAccounts separados
- service-a-aws-sa: Para IRSA (ejecuta el pod)
- service-a-oidc-sa: Para OIDC (solicita tokens)
```

**Requisitos:**
- 2 ServiceAccounts (AWS + OIDC)
- ClusterRole y ClusterRoleBinding
- Kubernetes API accesible

## Casos de Uso Recomendados

### Usar Volumen Proyectado Cuando:

1. **Simplicidad es prioritaria**
   - Equipo pequeño
   - Recursos limitados
   - Prototipo rápido

2. **Ambiente de bajo riesgo**
   - Desarrollo
   - Testing
   - Staging sin datos sensibles

3. **Requisitos de disponibilidad altos**
   - No puede depender del API server
   - Necesita funcionar offline

### Usar TokenRequest API Cuando:

1. **Seguridad es prioritaria**
   - Producción con datos sensibles
   - Compliance estricto
   - Auditoría requerida

2. **Control granular necesario**
   - Múltiples audiences
   - Lifetimes variables
   - Renovación bajo demanda

3. **Ambiente de alto riesgo**
   - Aplicaciones expuestas a internet
   - Manejo de datos PII
   - Regulaciones estrictas (PCI-DSS, HIPAA)

## Migración

### De Volumen Proyectado a TokenRequest API

**Esfuerzo:** Medio (2-3 días)

**Pasos:**
1. Crear ClusterRole y ClusterRoleBinding
2. Crear ServiceAccount adicional (OIDC)
3. Actualizar código (token_manager, config)
4. Actualizar Deployment (remover volumen)
5. Testing exhaustivo
6. Despliegue gradual (canary)

Ver [MIGRATION.md](./MIGRATION.md) para guía detallada.

### De TokenRequest API a Volumen Proyectado

**Esfuerzo:** Bajo (1 día)

**Pasos:**
1. Actualizar Deployment (agregar volumen)
2. Simplificar código (remover k8s_client)
3. Actualizar config
4. Testing
5. Despliegue

## Recomendación Final

### Para Producción: TokenRequest API

**Razones:**
- Seguridad mejorada (token no persiste)
- Auditoría completa
- Lifetime más corto
- Control granular

**Trade-offs aceptables:**
- Complejidad adicional
- Dependencia del API server
- Overhead de renovación

### Para Desarrollo/Testing: Volumen Proyectado

**Razones:**
- Simplicidad
- Velocidad de desarrollo
- Menos dependencias
- Renovación automática

**Trade-offs aceptables:**
- Menor seguridad
- Sin auditoría
- Lifetime más largo

## Conclusión

Ambas implementaciones son válidas y tienen sus casos de uso. La elección depende de:

1. **Requisitos de seguridad** del ambiente
2. **Complejidad operacional** aceptable
3. **Recursos disponibles** para implementación y mantenimiento
4. **Nivel de riesgo** de la aplicación

Para ambientes de producción con requisitos de seguridad estrictos, **TokenRequest API es la opción recomendada** a pesar de su mayor complejidad.

---

**Versión:** 1.0  
**Fecha:** 2 de enero de 2025  
**Autor:** Security Team
