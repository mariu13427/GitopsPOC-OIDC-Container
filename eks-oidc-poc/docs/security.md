# Lineamientos de Seguridad: Autenticación OIDC Service-to-Service en EKS

## Objetivo

Este documento establece los lineamientos de seguridad para equipos que implementen autenticación service-to-service utilizando tokens OIDC de EKS con validación via Istio. Los lineamientos se derivan de la POC de integración cross-account OIDC y buscan estandarizar las prácticas de seguridad para consumos internos entre servicios.

## Tabla de Contenidos

1. [Contexto](#contexto)
2. [Lineamientos Obligatorios](#lineamientos-obligatorios)
3. [Recomendaciones de Implementación](#recomendaciones-de-implementación)
4. [Checklist para Equipos](#checklist-para-equipos)

---

## Contexto

La POC validó el uso de tokens OIDC proyectados por Kubernetes para autenticación entre servicios desplegados en EKS, con Istio como capa de validación JWT. Cada equipo es responsable de implementar esta autenticación en sus servicios siguiendo estos lineamientos.

### Arquitectura de Referencia

```
Service A (consumidor)              Service B (proveedor)
┌──────────────────────┐           ┌──────────────────────┐
│ Token OIDC proyectado│           │ Istio sidecar        │
│ (audience específica)│──Bearer──→│ RequestAuthentication │
│                      │           │ AuthorizationPolicy   │
└──────────────────────┘           └──────────────────────┘
```

---

## Lineamientos Obligatorios

Estos lineamientos deben ser cumplidos por todos los equipos que implementen autenticación OIDC service-to-service.

### 1. Diferenciación de Audience entre OIDC e IRSA

El token OIDC proyectado para autenticación entre servicios debe usar una audience diferente a la de IRSA (`sts.amazonaws.com`). Esto garantiza que un token OIDC no pueda ser utilizado para asumir roles IAM de AWS.

```yaml
# Token OIDC para consumo entre servicios
volumes:
- name: oidc-token
  projected:
    sources:
    - serviceAccountToken:
        audience: "mi-servicio-destino.namespace.svc"  # Audience específica del servicio destino
        path: oidc-token
        expirationSeconds: 600
```

La IAM Trust Policy del rol IRSA debe validar explícitamente la audience `sts.amazonaws.com`:

```json
{
  "Condition": {
    "StringEquals": {
      "oidc.eks...:aud": "sts.amazonaws.com"
    }
  }
}
```

| Token | Audience | Acceso AWS | Acceso Service Destino |
|-------|----------|-----------|----------------------|
| Token default K8s | `sts.amazonaws.com` | ✅ Sí | ❌ No |
| Token proyectado OIDC | `servicio-destino.ns.svc` | ❌ No | ✅ Sí |

### 2. Token Lifetime Reducido

El tiempo de expiración del token OIDC debe ser máximo 600 segundos (10 minutos). Esto reduce la ventana de exposición en caso de que un token sea comprometido.

```yaml
- serviceAccountToken:
    expirationSeconds: 600  # Máximo 10 minutos
```

La aplicación debe implementar renovación automática del token antes de su expiración. Kubernetes renueva el token cuando queda al 80% de su lifetime.

### 3. Security Context Restrictivo en Pods

Todos los pods que manejen tokens OIDC deben implementar el siguiente security context:

```yaml
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 1000
    runAsGroup: 1000
    fsGroup: 1000
    seccompProfile:
      type: RuntimeDefault
  containers:
  - name: mi-servicio
    securityContext:
      allowPrivilegeEscalation: false
      readOnlyRootFilesystem: true
      runAsNonRoot: true
      runAsUser: 1000
      capabilities:
        drop:
        - ALL
```

Esto previene:
- Escalación a root
- Modificación del filesystem (instalación de herramientas de ataque)
- Uso de capabilities peligrosas
- Exfiltración simplificada del token

Si la aplicación requiere escritura en disco, usar volúmenes `emptyDir` para directorios específicos (`/tmp`, cache, etc.).

### 4. Validación JWT con Istio

El servicio destino (proveedor) debe configurar RequestAuthentication y AuthorizationPolicy:

```yaml
# RequestAuthentication - Valida firma y claims del JWT
apiVersion: security.istio.io/v1
kind: RequestAuthentication
metadata:
  name: mi-servicio-jwt
  namespace: mi-namespace
spec:
  selector:
    matchLabels:
      app: mi-servicio
  jwtRules:
  - issuer: "https://oidc.eks.REGION.amazonaws.com/id/CLUSTER_ID"
    jwksUri: "https://oidc.eks.REGION.amazonaws.com/id/CLUSTER_ID/keys"
    audiences:
    - "mi-servicio.mi-namespace.svc"
    forwardOriginalToken: true
```

```yaml
# AuthorizationPolicy - Controla quién puede acceder
apiVersion: security.istio.io/v1
kind: AuthorizationPolicy
metadata:
  name: mi-servicio-authz
  namespace: mi-namespace
spec:
  selector:
    matchLabels:
      app: mi-servicio
  rules:
  - from:
    - source:
        requestPrincipals:
        - "https://oidc.eks...:sub/system:serviceaccount:NAMESPACE_ORIGEN:SA_ORIGEN"
    to:
    - operation:
        paths: ["/api/*"]    # Solo rutas protegidas
        methods: ["GET", "POST"]
  # Healthchecks sin autenticación
  - to:
    - operation:
        paths: ["/health", "/ready"]
```

### 5. Dockerfile con Usuario No-Root

La imagen del contenedor debe ejecutar como usuario no-root con UID/GID que coincida con el security context de Kubernetes:

```dockerfile
RUN groupadd -r appuser -g 1000 && \
    useradd -r -g appuser -u 1000 appuser
USER 1000
```

---

## Recomendaciones de Implementación

Estas recomendaciones fortalecen la postura de seguridad y resiliencia. No son obligatorias pero se sugiere su adopción progresiva.

### mTLS entre Servicios

Habilitar mTLS estricto en los namespaces donde se ejecutan los servicios para cifrar el tráfico interno y agregar autenticación mutua a nivel TLS:

```yaml
apiVersion: security.istio.io/v1
kind: PeerAuthentication
metadata:
  name: default
  namespace: mi-namespace
spec:
  mtls:
    mode: STRICT
```

Nota: mTLS no es viable en escenarios cross-account donde cada cluster tiene su propia CA de Istio. En ese caso, usar TLS unidireccional (ALB con certificado ACM) + JWT.

### Circuit Breakers

Configurar circuit breakers en el servicio consumidor para proteger contra fallos en cascada y degradar gracefully cuando el servicio destino no responde:

```yaml
apiVersion: networking.istio.io/v1beta1
kind: DestinationRule
metadata:
  name: servicio-destino-cb
spec:
  host: servicio-destino.namespace.svc.cluster.local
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
      maxEjectionPercent: 50
```

### Rate Limiting

Proteger servicios expuestos internamente contra abuso o token replay masivo mediante rate limiting con Istio:

```yaml
apiVersion: networking.istio.io/v1alpha3
kind: EnvoyFilter
metadata:
  name: servicio-ratelimit
spec:
  workloadSelector:
    labels:
      app: mi-servicio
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

### Logging y Observabilidad

Configurar logging de decisiones de autenticación/autorización para facilitar troubleshooting y detección de incidentes:

```yaml
apiVersion: telemetry.istio.io/v1alpha1
kind: Telemetry
metadata:
  name: access-logging
spec:
  accessLogging:
  - providers:
    - name: envoy
    filter:
      expression: response.code >= 400
```

Alertas sugeridas:
- Múltiples 401/403 del mismo origen en ventana corta
- Spike inusual de requests entre servicios
- Tokens expirados recurrentes (indica problema de renovación)

### Monitoreo Runtime

Para ambientes productivos, considerar Falco para detectar accesos anómalos al token:

```yaml
- rule: Suspicious OIDC Token Access
  condition: open_read and fd.name contains "oidc-token" and not proc.name in (python, java, node)
  output: "Acceso sospechoso al token OIDC (user=%user.name command=%proc.cmdline file=%fd.name)"
  priority: WARNING
```

### Gestión de Secretos

No almacenar secretos en ConfigMaps ni variables de entorno en manifiestos. Usar External Secrets Operator con AWS Secrets Manager:

```yaml
apiVersion: external-secrets.io/v1beta1
kind: ExternalSecret
metadata:
  name: mi-servicio-secrets
spec:
  secretStoreRef:
    name: aws-secrets-manager
  target:
    name: mi-servicio-secrets
  data:
  - secretKey: api-key
    remoteRef:
      key: /prod/mi-servicio/api-key
```

---

## Checklist para Equipos

### Antes del Despliegue

- [ ] Token OIDC con audience específica del servicio destino (diferente a `sts.amazonaws.com`)
- [ ] Token lifetime configurado a ≤ 600 segundos
- [ ] Security context restrictivo aplicado (runAsNonRoot, readOnlyRootFilesystem, drop ALL capabilities)
- [ ] Dockerfile con usuario no-root (UID 1000)
- [ ] RequestAuthentication configurado en servicio destino
- [ ] AuthorizationPolicy con reglas específicas (namespace, ServiceAccount, paths)
- [ ] Healthchecks excluidos de autenticación
- [ ] IAM Trust Policy valida audience `sts.amazonaws.com` exclusivamente

### Después del Despliegue

- [ ] Verificar que pods ejecutan como UID 1000
- [ ] Verificar que filesystem raíz es read-only
- [ ] Probar autenticación exitosa entre servicios
- [ ] Probar que requests sin token son rechazados (401)
- [ ] Probar que requests con token de otro servicio son rechazados (403)
- [ ] Verificar que token OIDC no puede asumir roles AWS

### Recomendaciones Progresivas

- [ ] mTLS habilitado en namespace
- [ ] Circuit breakers configurados
- [ ] Rate limiting aplicado
- [ ] Logging de eventos de seguridad activo
- [ ] Alertas configuradas para 401/403 recurrentes

---

**Documento generado**: Marzo 2026
**Basado en**: POC OIDC Cross-Account EKS (eks-oidc-poc)
**Audiencia**: Equipos de desarrollo que implementen autenticación OIDC service-to-service
