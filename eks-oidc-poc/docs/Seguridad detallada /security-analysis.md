# Análisis de Seguridad: POC OIDC Cross-Account Integration

## Tabla de Contenidos
1. [Resumen Ejecutivo](#resumen-ejecutivo)
2. [Principios Zero Trust Implementados](#principios-zero-trust-implementados)
3. [Análisis de Least Privilege](#análisis-de-least-privilege)
4. [Puntos Fuertes de Seguridad](#puntos-fuertes-de-seguridad)
5. [Vulnerabilidades y Puntos Débiles](#vulnerabilidades-y-puntos-débiles)
6. [Riesgo Crítico: ServiceAccount Dual-Purpose](#riesgo-crítico-serviceaccount-dual-purpose)
7. [Mejores Prácticas Recomendadas](#mejores-prácticas-recomendadas)
8. [Matriz de Riesgos](#matriz-de-riesgos)
9. [Plan de Remediación](#plan-de-remediación)

---

## Resumen Ejecutivo

### Estado Actual de Seguridad
- **Nivel de Madurez Zero Trust**: 🟡 **MEDIO** (6/10)
- **Cumplimiento Least Privilege**: 🟡 **PARCIAL** (5/10)
- **Riesgo General**: 🟠 **MEDIO-ALTO**

### Hallazgos Críticos
1. ⚠️ **CRÍTICO**: ServiceAccount con doble propósito (OIDC + IRSA AWS)
2. ⚠️ **ALTO**: Falta de separación de identidades
3. 🟡 **MEDIO**: Ausencia de rate limiting y circuit breakers
4. 🟡 **MEDIO**: Logs de auditoría limitados

---

## Principios Zero Trust Implementados

### ✅ Implementado Correctamente

#### 1. **Verify Explicitly (Verificar Explícitamente)**
```yaml
# RequestAuthentication valida cada request
- Validación criptográfica de firma JWT
- Verificación de issuer contra OIDC provider
- Validación de expiración del token
- Verificación de audience claim
```

**Implementación**:

- ✅ Istio RequestAuthentication valida JWT en cada request
- ✅ JWKS endpoint público para validación de firmas
- ✅ No se confía en headers sin validar
- ✅ Token con tiempo de expiración (1 hora)

#### 2. **Least Privilege Access (Acceso de Mínimo Privilegio)**
```yaml
# AuthorizationPolicy específica
requestPrincipals:
  - "https://oidc.eks.../sub/system:serviceaccount:servicea:service-a-sa"
```

**Implementación**:
- ✅ Solo Service A puede acceder a Service B
- ✅ Validación de namespace específico (servicea)
- ✅ Validación de ServiceAccount específico (service-a-sa)
- ✅ Audience específica (custom-audience)
- ⚠️ **PERO**: ServiceAccount tiene permisos AWS adicionales (IRSA)

#### 3. **Assume Breach (Asumir Compromiso)**
```yaml
# Defensa en profundidad
- Istio sidecar injection
- Network policies (implícitas por Istio)
- TLS en tránsito (ALB → Pods)
```

**Implementación**:
- ✅ Istio sidecar intercepta todo el tráfico
- ✅ Healthcheck endpoint público, API protegida
- ⚠️ Falta: Network Policies explícitas de Kubernetes
- ⚠️ Falta: mTLS entre Service A y Service B

---

## Análisis de Least Privilege

### Nivel de Aplicación

#### Service A (Cliente)
| Permiso | Necesario | Otorgado | Estado |
|---------|-----------|----------|--------|
| Leer token OIDC | ✅ Sí | ✅ Sí | ✅ Correcto |
| Llamar Service B | ✅ Sí | ✅ Sí | ✅ Correcto |
| Acceso AWS (IRSA) | ❓ Depende | ✅ Sí | ⚠️ **Revisar** |

#### Service B (Servidor)
| Permiso | Necesario | Otorgado | Estado |
|---------|-----------|----------|--------|
| Recibir requests autenticadas | ✅ Sí | ✅ Sí | ✅ Correcto |
| Validar JWT | ✅ Sí | ✅ Sí (Istio) | ✅ Correcto |
| Endpoint /health público | ✅ Sí | ✅ Sí | ✅ Correcto |
| Acceso AWS (IRSA) | ❓ Depende | ❓ Desconocido | ⚠️ **Revisar** |

### Nivel de Red

#### Tráfico Permitido
```
✅ ALB → Service A pods (puerto 8080)
✅ ALB → Service B pods (puerto 8080)
✅ Service A → Service B (HTTP interno)
⚠️ Service A → AWS APIs (si IRSA configurado)
❌ Internet → Pods directamente (bloqueado por ALB)
```



---

## Puntos Fuertes de Seguridad

### 1. **Autenticación Criptográfica Fuerte** 🟢
- JWT firmado con RS256 (RSA 2048-bit)
- Validación de firma contra JWKS público
- Issuer verificado contra EKS OIDC provider
- Token con expiración y renovación automática

### 2. **Autorización Granular** 🟢
- Validación de namespace de origen
- Validación de ServiceAccount específico
- Validación de audience claim
- Deny-by-default (solo reglas explícitas permitidas)

### 3. **Defensa en Profundidad** 🟡
- **Capa 1**: ALB con TLS termination
- **Capa 2**: Istio sidecar con JWT validation
- **Capa 3**: AuthorizationPolicy con reglas específicas
- **Capa 4**: Aplicación valida token internamente

### 4. **Separación de Concerns** 🟢
- Autenticación manejada por Istio (no por aplicación)
- Autorización declarativa (YAML, no código)
- Token management automático (Kubernetes)
- Rotación de claves manejada por EKS

### 5. **Auditoría y Observabilidad** 🟡
- Logs de Istio para decisiones de autenticación
- Logs de aplicación para requests
- Métricas de Istio para tráfico
- ⚠️ Falta: Logs centralizados de auditoría

---

## Vulnerabilidades y Puntos Débiles

### 🔴 CRÍTICO: Vulnerabilidades de Alta Severidad

#### 1. **ServiceAccount Dual-Purpose (OIDC + IRSA)**
**Descripción**: El mismo ServiceAccount se usa para:
- Generar tokens OIDC para autenticación service-to-service
- Asumir roles IAM de AWS (IRSA)

**Riesgo**:
```
Si Service A es comprometido:
1. Atacante obtiene token OIDC → Acceso a Service B ✅ (esperado)
2. Atacante usa mismo SA → Acceso a recursos AWS ⚠️ (NO esperado)
3. Escalación de privilegios en AWS
4. Movimiento lateral en la infraestructura
```

**Impacto**: 🔴 **CRÍTICO**
- Violación de principio de separación de privilegios
- Token OIDC de 1 hora = ventana de ataque extendida
- Compromiso de un servicio = compromiso de recursos AWS

**Probabilidad**: 🟠 **MEDIA**
- Requiere compromiso inicial del pod
- Pero el token está en filesystem (fácil de extraer)



#### 2. **Token en Filesystem sin Protección Adicional** ⚠️ PARCIALMENTE MITIGADO
**Descripción**: Token OIDC almacenado en `/var/run/secrets/tokens/oidc-token`

**Riesgo**:
- ⚠️ Token aún puede ser leído del filesystem (vulnerabilidad persiste)
- ✅ MITIGADO: Difícil exfiltrar token (sin curl/wget, filesystem read-only)
- ✅ MITIGADO: Difícil instalar herramientas de ataque
- ✅ MITIGADO: No se puede modificar filesystem para persistencia

**Mitigaciones Implementadas** (2025-01-02):
- ✅ `readOnlyRootFilesystem: true` - Previene modificaciones
- ✅ `runAsNonRoot: true` - Previene escalación a root
- ✅ `capabilities: drop ALL` - Elimina capabilities peligrosas
- ✅ `seccompProfile: RuntimeDefault` - Limita syscalls
- ✅ Usuario UID 1000 (no-root) en Dockerfile

**Impacto Residual**: 🟡 **MEDIO** (reducido de ALTO)
**Probabilidad**: 🟡 **MEDIA**
**Efectividad de Mitigación**: 60% (token aún legible pero difícil de explotar)

**Mitigaciones Adicionales Requeridas**:
1. Reducir token lifetime a 600 segundos (P0)
2. Implementar TokenRequest API (P1)
3. Monitoreo con Falco (P1)

Ver: `eks-oidc-poc/docs/security-hardening-implementation.md`

#### 3. **Ausencia de mTLS entre Service A y Service B**
**Descripción**: Comunicación HTTP sin cifrado mutuo

**Riesgo**:
- Tráfico interno en texto plano (aunque dentro del cluster)
- Posible MITM si atacante compromete red del cluster
- No hay validación de identidad del cliente a nivel TLS

**Impacto**: 🟡 **MEDIO**
**Probabilidad**: 🟢 **BAJA** (requiere acceso a red del cluster)

### 🟠 ALTO: Vulnerabilidades de Severidad Media-Alta

#### 4. **Falta de Rate Limiting**
**Descripción**: No hay límites de requests por cliente

**Riesgo**:
- Service A comprometido puede hacer DoS a Service B
- No hay protección contra token replay attacks masivos
- Agotamiento de recursos

**Impacto**: 🟡 **MEDIO**
**Probabilidad**: 🟠 **MEDIA**

#### 5. **Logs de Auditoría Insuficientes**
**Descripción**: No hay logging centralizado de eventos de seguridad

**Riesgo**:
- Difícil detectar ataques en progreso
- Difícil investigación post-incidente
- No hay alertas automáticas

**Impacto**: 🟡 **MEDIO**
**Probabilidad**: 🔴 **ALTA** (en caso de incidente)

#### 6. **Ausencia de Network Policies Explícitas**
**Descripción**: Solo se confía en Istio para control de red

**Riesgo**:
- Si Istio falla o es bypasseado → sin protección de red
- No hay defensa en profundidad a nivel de red
- Pods pueden comunicarse libremente si Istio no intercepta

**Impacto**: 🟡 **MEDIO**
**Probabilidad**: 🟢 **BAJA**

### 🟡 MEDIO: Vulnerabilidades de Severidad Media

#### 7. **Token Lifetime de 1 Hora**
**Descripción**: Token válido por 1 hora completa

**Riesgo**:
- Ventana de ataque extendida si token es robado
- No hay revocación inmediata posible
- Compromiso no detectado puede durar hasta 1 hora

**Impacto**: 🟡 **MEDIO**
**Probabilidad**: 🟡 **MEDIA**

#### 8. **Falta de Circuit Breakers**
**Descripción**: No hay protección contra cascading failures

**Riesgo**:
- Service B caído puede afectar Service A
- No hay degradación graceful
- Posible DoS en cadena

**Impacto**: 🟢 **BAJO-MEDIO**
**Probabilidad**: 🟡 **MEDIA**



---

## Riesgo Crítico: ServiceAccount Dual-Purpose

### Problema Detallado

#### Configuración Actual
```yaml
# Service A ServiceAccount
apiVersion: v1
kind: ServiceAccount
metadata:
  name: service-a-sa
  namespace: servicea
  annotations:
    eks.amazonaws.com/role-arn: arn:aws:iam::ACCOUNT:role/ServiceARole  # IRSA
---
# Deployment con token projection
volumes:
- name: oidc-token
  projected:
    sources:
    - serviceAccountToken:
        audience: "custom-audience"  # Para Service B
        path: oidc-token
```

#### El Problema
El mismo ServiceAccount (`service-a-sa`) tiene **DOS identidades**:

1. **Identidad OIDC** (para Service B):
   - Token proyectado en `/var/run/secrets/tokens/oidc-token`
   - Audience: `custom-audience`
   - Propósito: Autenticación service-to-service

2. **Identidad AWS** (para recursos AWS):
   - Token default en `/var/run/secrets/kubernetes.io/serviceaccount/token`
   - Audience: `sts.amazonaws.com`
   - Propósito: AssumeRoleWithWebIdentity para acceso AWS

### Escenario de Ataque

```
┌─────────────────────────────────────────────────────────────┐
│ PASO 1: Compromiso Inicial                                  │
│ Atacante explota vulnerabilidad en Service A                │
│ (ej: RCE, SSRF, container escape)                          │
└─────────────────────────────────────────────────────────────┘
                            ↓
┌─────────────────────────────────────────────────────────────┐
│ PASO 2: Extracción de Tokens                                │
│ cat /var/run/secrets/tokens/oidc-token                      │
│ cat /var/run/secrets/kubernetes.io/serviceaccount/token     │
└─────────────────────────────────────────────────────────────┘
                            ↓
┌─────────────────────────────────────────────────────────────┐
│ PASO 3: Acceso a Service B (Esperado)                       │
│ curl -H "Authorization: Bearer $OIDC_TOKEN" service-b       │
│ ✅ Esto es el comportamiento esperado del POC               │
└─────────────────────────────────────────────────────────────┘
                            ↓
┌─────────────────────────────────────────────────────────────┐
│ PASO 4: Acceso a AWS (NO Esperado) ⚠️                       │
│ aws sts assume-role-with-web-identity \                     │
│   --role-arn arn:aws:iam::ACCOUNT:role/ServiceARole \       │
│   --web-identity-token $K8S_TOKEN                           │
│                                                              │
│ Ahora el atacante tiene:                                    │
│ - Acceso a S3 buckets                                       │
│ - Acceso a DynamoDB tables                                  │
│ - Acceso a Secrets Manager                                  │
│ - Cualquier permiso del IAM Role                            │
└─────────────────────────────────────────────────────────────┘
```

### Impacto Real

Si el IAM Role `ServiceARole` tiene permisos como:
```json
{
  "Effect": "Allow",
  "Action": [
    "s3:GetObject",
    "s3:PutObject",
    "dynamodb:GetItem",
    "dynamodb:PutItem",
    "secretsmanager:GetSecretValue"
  ],
  "Resource": "*"
}
```

**Entonces el atacante puede**:
- Leer/escribir en S3 buckets
- Leer/escribir en DynamoDB
- Leer secretos de Secrets Manager
- Movimiento lateral a otros servicios AWS
- Exfiltración de datos
- Persistencia en la infraestructura



---

## Mejores Prácticas Recomendadas

### 🔴 PRIORIDAD CRÍTICA: Separación de Identidades

#### Solución 1: ServiceAccounts Separados (RECOMENDADO)

**Implementación**:
```yaml
# ServiceAccount SOLO para OIDC (sin IRSA)
apiVersion: v1
kind: ServiceAccount
metadata:
  name: service-a-oidc-sa
  namespace: servicea
  # NO annotations de IRSA
---
# ServiceAccount SOLO para AWS (con IRSA)
apiVersion: v1
kind: ServiceAccount
metadata:
  name: service-a-aws-sa
  namespace: servicea
  annotations:
    eks.amazonaws.com/role-arn: arn:aws:iam::ACCOUNT:role/ServiceARole
---
# Deployment usa ambos
apiVersion: apps/v1
kind: Deployment
spec:
  template:
    spec:
      serviceAccountName: service-a-aws-sa  # Para IRSA
      volumes:
      - name: oidc-token
        projected:
          sources:
          - serviceAccountToken:
              audience: "custom-audience"
              path: oidc-token
              # Usar service-a-oidc-sa para generar este token
              # Requiere TokenRequest API con serviceAccountName
```

**Ventajas**:
- ✅ Separación completa de privilegios
- ✅ Compromiso de token OIDC ≠ acceso AWS
- ✅ Auditoría clara de qué identidad hace qué
- ✅ Cumple principio de least privilege

**Desventajas**:
- ⚠️ Más complejo de configurar
- ⚠️ Requiere TokenRequest API (Kubernetes 1.20+)

#### Solución 2: Audience Diferenciada

**Implementación**:
```yaml
# Token OIDC con audience específica
- serviceAccountToken:
    audience: "service-b.serviceb.svc.cluster.local"  # MUY específica
    path: oidc-token
```

**Configurar IAM Trust Policy**:
```json
{
  "Version": "2012-10-17",
  "Statement": [{
    "Effect": "Allow",
    "Principal": {
      "Federated": "arn:aws:iam::ACCOUNT:oidc-provider/oidc.eks..."
    },
    "Action": "sts:AssumeRoleWithWebIdentity",
    "Condition": {
      "StringEquals": {
        "oidc.eks...:aud": "sts.amazonaws.com",  # Solo para AWS
        "oidc.eks...:sub": "system:serviceaccount:servicea:service-a-sa"
      }
    }
  }]
}
```

**Ventajas**:
- ✅ Más simple de implementar
- ✅ Token OIDC no puede usarse para AWS
- ✅ Un solo ServiceAccount

**Desventajas**:
- ⚠️ Aún comparte la misma identidad base
- ⚠️ Token default de K8s sigue siendo válido para AWS



### 🟠 PRIORIDAD ALTA: Mejoras de Seguridad

#### 1. Implementar mTLS con Istio

**Configuración**:
```yaml
# PeerAuthentication para mTLS estricto
apiVersion: security.istio.io/v1beta1
kind: PeerAuthentication
metadata:
  name: default
  namespace: serviceb
spec:
  mtls:
    mode: STRICT  # Requiere mTLS para todo el tráfico
```

**Beneficios**:
- ✅ Cifrado de tráfico interno
- ✅ Autenticación mutua a nivel TLS
- ✅ Protección contra MITM
- ✅ Validación de identidad del cliente

#### 2. Implementar Network Policies

**Configuración**:
```yaml
# NetworkPolicy para Service B
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: service-b-netpol
  namespace: serviceb
spec:
  podSelector:
    matchLabels:
      app: service-b
  policyTypes:
  - Ingress
  ingress:
  # Solo desde Service A
  - from:
    - namespaceSelector:
        matchLabels:
          name: servicea
      podSelector:
        matchLabels:
          app: service-a
    ports:
    - protocol: TCP
      port: 8080
  # Healthchecks desde ALB
  - from:
    - namespaceSelector:
        matchLabels:
          name: kube-system
    ports:
    - protocol: TCP
      port: 8080
```

**Beneficios**:
- ✅ Defensa en profundidad
- ✅ Protección si Istio falla
- ✅ Deny-by-default a nivel de red

#### 3. Rate Limiting con Istio

**Configuración**:
```yaml
# EnvoyFilter para rate limiting
apiVersion: networking.istio.io/v1alpha3
kind: EnvoyFilter
metadata:
  name: service-b-ratelimit
  namespace: serviceb
spec:
  workloadSelector:
    labels:
      app: service-b
  configPatches:
  - applyTo: HTTP_FILTER
    match:
      context: SIDECAR_INBOUND
    patch:
      operation: INSERT_BEFORE
      value:
        name: envoy.filters.http.local_ratelimit
        typed_config:
          "@type": type.googleapis.com/envoy.extensions.filters.http.local_ratelimit.v3.LocalRateLimit
          stat_prefix: http_local_rate_limiter
          token_bucket:
            max_tokens: 100
            tokens_per_fill: 100
            fill_interval: 60s
```

**Beneficios**:
- ✅ Protección contra DoS
- ✅ Protección contra token replay masivo
- ✅ Límite por cliente



#### 4. Reducir Token Lifetime

**Configuración**:
```yaml
# Token con expiración más corta
- serviceAccountToken:
    audience: "custom-audience"
    path: oidc-token
    expirationSeconds: 600  # 10 minutos en lugar de 1 hora
```

**Beneficios**:
- ✅ Ventana de ataque reducida
- ✅ Tokens robados expiran rápido
- ⚠️ Más carga en token refresh

#### 5. Logging y Auditoría Centralizada

**Implementación**:
```yaml
# Istio AccessLog
apiVersion: telemetry.istio.io/v1alpha1
kind: Telemetry
metadata:
  name: access-logging
  namespace: serviceb
spec:
  accessLogging:
  - providers:
    - name: envoy
    filter:
      expression: response.code >= 400  # Solo errores
```

**Enviar a CloudWatch/ELK**:
- Logs de Istio (autenticación/autorización)
- Logs de aplicación (requests)
- Métricas de seguridad
- Alertas automáticas

**Beneficios**:
- ✅ Detección de ataques
- ✅ Investigación post-incidente
- ✅ Cumplimiento regulatorio

#### 6. Secrets Management Seguro

**NO hacer**:
```yaml
# ❌ MAL: Secrets en ConfigMap
data:
  API_KEY: "my-secret-key"
```

**Hacer**:
```yaml
# ✅ BIEN: Usar AWS Secrets Manager + IRSA
env:
- name: API_KEY
  valueFrom:
    secretKeyRef:
      name: service-a-secrets
      key: api-key
---
# External Secrets Operator sincroniza desde AWS
apiVersion: external-secrets.io/v1beta1
kind: ExternalSecret
metadata:
  name: service-a-secrets
spec:
  secretStoreRef:
    name: aws-secrets-manager
  target:
    name: service-a-secrets
  data:
  - secretKey: api-key
    remoteRef:
      key: /prod/service-a/api-key
```

### 🟡 PRIORIDAD MEDIA: Mejoras Adicionales

#### 7. Implementar Circuit Breakers

```yaml
# DestinationRule con circuit breaker
apiVersion: networking.istio.io/v1beta1
kind: DestinationRule
metadata:
  name: service-b-circuit-breaker
  namespace: servicea
spec:
  host: service-b.serviceb.svc.cluster.local
  trafficPolicy:
    connectionPool:
      tcp:
        maxConnections: 100
      http:
        http1MaxPendingRequests: 50
        maxRequestsPerConnection: 2
    outlierDetection:
      consecutiveErrors: 5
      interval: 30s
      baseEjectionTime: 30s
```

#### 8. Pod Security Standards

```yaml
# PodSecurityPolicy / Pod Security Admission
apiVersion: v1
kind: Pod
metadata:
  name: service-a
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 1000
    fsGroup: 1000
    seccompProfile:
      type: RuntimeDefault
  containers:
  - name: service-a
    securityContext:
      allowPrivilegeEscalation: false
      readOnlyRootFilesystem: true
      capabilities:
        drop:
        - ALL
```



---

## Matriz de Riesgos

| # | Vulnerabilidad | Severidad | Probabilidad | Riesgo | Esfuerzo | Prioridad | Estado |
|---|----------------|-----------|--------------|--------|----------|-----------|--------|
| 1 | ServiceAccount dual-purpose | 🔴 Crítica | 🟠 Media | 🔴 Alto | 🟡 Medio | **P0** | ⏳ Pendiente |
| 2 | Token en filesystem sin protección | 🟡 Media | 🟡 Media | 🟡 Medio | 🟢 Bajo | **P1** | ⚠️ Parcial |
| 3 | Ausencia de mTLS | 🟡 Media | 🟢 Baja | 🟡 Medio | 🟡 Medio | **P2** | ⏳ Pendiente |
| 4 | Falta de rate limiting | 🟡 Media | 🟠 Media | 🟡 Medio | 🟢 Bajo | **P1** | ⏳ Pendiente |
| 5 | Logs de auditoría insuficientes | 🟡 Media | 🔴 Alta | 🟠 Alto | 🟡 Medio | **P1** | ⏳ Pendiente |
| 6 | Ausencia de Network Policies | 🟡 Media | 🟢 Baja | 🟡 Medio | 🟢 Bajo | **P2** | ⏳ Pendiente |
| 7 | Token lifetime largo (1h) | 🟡 Media | 🟡 Media | 🟡 Medio | 🟢 Bajo | **P2** | ⏳ Pendiente |
| 8 | Falta de circuit breakers | 🟢 Baja | 🟡 Media | 🟡 Medio | 🟢 Bajo | **P3** | ⏳ Pendiente |

### Leyenda
- **Severidad**: 🔴 Crítica | 🟠 Alta | 🟡 Media | 🟢 Baja
- **Probabilidad**: 🔴 Alta | 🟠 Media | 🟡 Media-Baja | 🟢 Baja
- **Riesgo**: 🔴 Alto | 🟠 Medio-Alto | 🟡 Medio | 🟢 Bajo
- **Esfuerzo**: 🔴 Alto | 🟠 Medio-Alto | 🟡 Medio | 🟢 Bajo
- **Prioridad**: P0 (Inmediato) | P1 (Corto plazo) | P2 (Medio plazo) | P3 (Largo plazo)
- **Estado**: ✅ Completo | ⚠️ Parcial | ⏳ Pendiente

---

## Plan de Remediación

### Fase 1: Crítico (Inmediato - 1 semana)

#### ✅ Acción 1.1: Separar ServiceAccounts
**Objetivo**: Eliminar riesgo de escalación de privilegios AWS

**Pasos**:
1. Crear `service-a-oidc-sa` sin annotations IRSA
2. Crear `service-a-aws-sa` con annotations IRSA
3. Modificar deployment para usar ambos
4. Validar que OIDC funciona con nuevo SA
5. Validar que IRSA funciona con SA separado
6. Desplegar en producción

**Validación**:
```bash
# Verificar que token OIDC no puede acceder AWS
TOKEN=$(kubectl exec -n servicea deployment/service-a -- cat /var/run/secrets/tokens/oidc-token)
aws sts assume-role-with-web-identity \
  --role-arn arn:aws:iam::ACCOUNT:role/ServiceARole \
  --web-identity-token $TOKEN
# Debe fallar con error de audience
```

**Criterio de éxito**: Token OIDC no puede asumir rol AWS

#### ✅ Acción 1.2: Reducir Token Lifetime
**Objetivo**: Reducir ventana de ataque

**Cambio**:
```yaml
expirationSeconds: 600  # 10 minutos
```

**Criterio de éxito**: Tokens expiran en 10 minutos

### Fase 2: Alto (Corto plazo - 2 semanas)

#### ✅ Acción 2.1: Implementar Rate Limiting
**Objetivo**: Proteger contra DoS y token replay

**Implementación**: Ver sección "Rate Limiting con Istio"

**Criterio de éxito**: Requests limitados a 100/min por cliente

#### ✅ Acción 2.2: Logging Centralizado
**Objetivo**: Detectar y responder a incidentes

**Implementación**:
1. Configurar Istio AccessLog
2. Enviar logs a CloudWatch Logs
3. Crear alarmas para:
   - Múltiples 401/403 del mismo cliente
   - Spike en requests
   - Acceso fuera de horario
4. Dashboard de seguridad

**Criterio de éxito**: Alertas funcionando, dashboard visible



### Fase 3: Medio (Medio plazo - 1 mes)

#### ✅ Acción 3.1: Implementar mTLS
**Objetivo**: Cifrar tráfico interno y autenticación mutua

**Implementación**: Ver sección "Implementar mTLS con Istio"

**Criterio de éxito**: Todo el tráfico usa mTLS STRICT

#### ✅ Acción 3.2: Network Policies
**Objetivo**: Defensa en profundidad a nivel de red

**Implementación**: Ver sección "Implementar Network Policies"

**Criterio de éxito**: Solo Service A puede conectar a Service B

#### ✅ Acción 3.3: Pod Security Standards
**Objetivo**: Hardening de pods

**Implementación**: Ver sección "Pod Security Standards"

**Criterio de éxito**: Pods cumplen restricted profile

### Fase 4: Bajo (Largo plazo - 3 meses)

#### ✅ Acción 4.1: Circuit Breakers
**Objetivo**: Resiliencia ante fallos

**Implementación**: Ver sección "Implementar Circuit Breakers"

**Criterio de éxito**: Service A degrada gracefully si Service B falla

#### ✅ Acción 4.2: Secrets Management
**Objetivo**: Gestión segura de secretos

**Implementación**: External Secrets Operator + AWS Secrets Manager

**Criterio de éxito**: No hay secretos en ConfigMaps/código

---

## Checklist de Seguridad para Producción

### Pre-Deployment

- [ ] ServiceAccounts separados (OIDC vs IRSA)
- [ ] Token lifetime reducido (≤ 15 minutos)
- [ ] Rate limiting configurado
- [ ] Logging centralizado activo
- [ ] Alertas de seguridad configuradas
- [ ] mTLS habilitado (STRICT mode)
- [ ] Network Policies aplicadas
- [ ] Pod Security Standards enforced
- [ ] Secrets en Secrets Manager (no ConfigMaps)
- [ ] IAM roles con least privilege
- [ ] Auditoría de permisos AWS completada

### Post-Deployment

- [ ] Pruebas de penetración realizadas
- [ ] Logs de auditoría revisados
- [ ] Métricas de seguridad monitoreadas
- [ ] Runbook de respuesta a incidentes
- [ ] Equipo entrenado en respuesta
- [ ] Backup y disaster recovery probados

### Monitoreo Continuo

- [ ] Dashboard de seguridad actualizado
- [ ] Alertas funcionando correctamente
- [ ] Revisión semanal de logs de seguridad
- [ ] Revisión mensual de permisos IAM
- [ ] Revisión trimestral de arquitectura
- [ ] Actualización de dependencias (CVEs)

---

## Comparación con Alternativas

### Alternativa 1: API Gateway + Lambda Authorizer

**Pros**:
- ✅ Separación clara de autenticación
- ✅ Centralización de políticas
- ✅ Integración nativa con AWS

**Contras**:
- ❌ Latencia adicional
- ❌ Costo adicional
- ❌ Complejidad operacional

### Alternativa 2: Service Mesh (Istio) - ACTUAL

**Pros**:
- ✅ Autenticación declarativa
- ✅ Baja latencia
- ✅ Observabilidad integrada

**Contras**:
- ❌ Complejidad de Istio
- ❌ Curva de aprendizaje
- ⚠️ Riesgo de ServiceAccount dual-purpose

### Alternativa 3: OAuth2 Proxy

**Pros**:
- ✅ Estándar OAuth2
- ✅ Integración con IdPs externos
- ✅ Separación de concerns

**Contras**:
- ❌ Componente adicional
- ❌ Latencia adicional
- ❌ Gestión de sesiones



---

## Recomendación Final

### Para POC/Desarrollo
**Estado Actual**: ✅ **ACEPTABLE**
- Suficiente para demostrar el concepto
- Riesgos controlados en ambiente no productivo
- Permite iteración rápida

### Para Producción
**Estado Actual**: ⚠️ **NO RECOMENDADO**

**Requisitos Mínimos**:
1. ✅ **CRÍTICO**: Separar ServiceAccounts (OIDC vs IRSA)
2. ✅ **CRÍTICO**: Reducir token lifetime (≤ 15 min)
3. ✅ **ALTO**: Implementar rate limiting
4. ✅ **ALTO**: Logging y alertas centralizadas
5. ✅ **MEDIO**: mTLS habilitado

**Después de implementar requisitos mínimos**:
- **Nivel de Madurez Zero Trust**: 🟢 **ALTO** (8/10)
- **Cumplimiento Least Privilege**: 🟢 **ALTO** (8/10)
- **Riesgo General**: 🟢 **BAJO-MEDIO**

---

## Referencias

### Documentación Oficial
- [EKS Best Practices - Security](https://aws.github.io/aws-eks-best-practices/security/docs/)
- [Istio Security Best Practices](https://istio.io/latest/docs/ops/best-practices/security/)
- [NIST Zero Trust Architecture](https://www.nist.gov/publications/zero-trust-architecture)
- [OWASP Kubernetes Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Kubernetes_Security_Cheat_Sheet.html)

### Herramientas de Auditoría
- [kube-bench](https://github.com/aquasecurity/kube-bench) - CIS Kubernetes Benchmark
- [kubescape](https://github.com/kubescape/kubescape) - Security posture management
- [trivy](https://github.com/aquasecurity/trivy) - Vulnerability scanner
- [falco](https://falco.org/) - Runtime security

### Compliance Frameworks
- CIS Kubernetes Benchmark
- PCI-DSS (si aplica)
- SOC 2 Type II
- ISO 27001

---

## Conclusión

La POC actual implementa correctamente los fundamentos de autenticación OIDC service-to-service, pero tiene **una vulnerabilidad crítica**: el uso dual del ServiceAccount para OIDC y IRSA.

**Riesgo Principal**: Compromiso de Service A → Acceso a recursos AWS

**Solución**: Separar identidades con ServiceAccounts dedicados

**Próximos Pasos**:
1. Implementar separación de ServiceAccounts (P0)
2. Reducir token lifetime (P0)
3. Configurar rate limiting y logging (P1)
4. Habilitar mTLS y Network Policies (P2)

Con estas mejoras, la arquitectura cumplirá con principios Zero Trust y Least Privilege para ambientes productivos.

---

**Documento creado**: 2025-01-02  
**Versión**: 1.0  
**Autor**: Security Analysis - EKS OIDC POC  
**Próxima revisión**: Después de implementar remediaciones P0
