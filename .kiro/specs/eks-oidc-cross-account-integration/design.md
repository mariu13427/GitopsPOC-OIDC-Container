# Design Document - EKS OIDC Cross-Account Integration POC

## Overview

Esta POC implementa una arquitectura de microservicios cross-account utilizando OIDC de EKS para autenticación entre servicios. El Servicio A (Python) en el Cluster EKS A obtiene un token OIDC con audiencia personalizada y lo envía al Servicio B en el Cluster EKS B (cuenta diferente), donde Istio valida el token antes de permitir el acceso.

### Flujo de Autenticación

```
┌─────────────────────────────────────────────────────────────────────────┐
│                         Cuenta AWS A - Cluster EKS A                     │
│                                                                           │
│  ┌──────────────────────────────────────────────────────────────────┐  │
│  │                         Pod Servicio A                            │  │
│  │                                                                    │  │
│  │  ┌─────────────────────────────────────────────────────────┐    │  │
│  │  │  Volumen Proyectado                                      │    │  │
│  │  │  /var/run/secrets/tokens/oidc-token                      │    │  │
│  │  │  - audience: "custom-audience"                           │    │  │
│  │  │  - expirationSeconds: 3600                               │    │  │
│  │  └─────────────────────────────────────────────────────────┘    │  │
│  │                           ↓                                       │  │
│  │  ┌─────────────────────────────────────────────────────────┐    │  │
│  │  │  Aplicación Python                                       │    │  │
│  │  │  1. Lee token del filesystem                             │    │  │
│  │  │  2. Decodifica y valida JWT                              │    │  │
│  │  │  3. Envía petición a Servicio B con token                │    │  │
│  │  └─────────────────────────────────────────────────────────┘    │  │
│  └──────────────────────────────────────────────────────────────────┘  │
│                                   ↓                                      │
│                    Ingress (ALB/NGINX) expone servicio                  │
└─────────────────────────────────────────────────────────────────────────┘
                                    ↓
                    HTTP Request con Authorization: Bearer <token>
                                    ↓
┌─────────────────────────────────────────────────────────────────────────┐
│                         Cuenta AWS B - Cluster EKS B                     │
│                                                                           │
│  ┌──────────────────────────────────────────────────────────────────┐  │
│  │                    Istio Service Mesh                             │  │
│  │                                                                    │  │
│  │  ┌─────────────────────────────────────────────────────────┐    │  │
│  │  │  RequestAuthentication                                   │    │  │
│  │  │  - jwksUri: https://oidc.eks.region.amazonaws.com/...   │    │  │
│  │  │  - audiences: ["custom-audience"]                        │    │  │
│  │  └─────────────────────────────────────────────────────────┘    │  │
│  │                           ↓                                       │  │
│  │  ┌─────────────────────────────────────────────────────────┐    │  │
│  │  │  AuthorizationPolicy                                     │    │  │
│  │  │  - Requiere JWT válido                                   │    │  │
│  │  │  - Valida claims (aud, exp, iss)                         │    │  │
│  │  └─────────────────────────────────────────────────────────┘    │  │
│  └──────────────────────────────────────────────────────────────────┘  │
│                                   ↓                                      │
│  ┌──────────────────────────────────────────────────────────────────┐  │
│  │                         Pod Servicio B                            │  │
│  │  - Recibe petición solo si token es válido                       │  │
│  │  - Procesa request y retorna respuesta                           │  │
│  └──────────────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────────────┘
```

### Decisiones de Diseño Clave

1. **Token Proyectado vs IRSA**: Usamos volúmenes proyectados de Kubernetes en lugar de IRSA porque no necesitamos asumir roles de IAM, solo autenticación OIDC pura.

2. **Validación en Istio**: La validación del token se hace en la capa de service mesh (Istio) en lugar de en la aplicación, siguiendo el principio de separación de responsabilidades.

3. **Audiencia Personalizada**: Usamos una audiencia personalizada (no `sts.amazonaws.com`) para que el token sea específico para esta integración y no pueda ser usado para otros propósitos.

4. **Sin Estado en Aplicación**: La aplicación no mantiene estado del token, simplemente lo lee del filesystem cuando lo necesita, aprovechando que Kubernetes lo rota automáticamente.

## Architecture

### Componentes del Sistema

#### Cluster EKS A (Servicio A - Emisor)

1. **Service Account**: Service Account estándar de Kubernetes
2. **Deployment con Volumen Proyectado**: Configura el token OIDC con audiencia personalizada
3. **Aplicación Python**: Flask app que lee el token y hace peticiones HTTP
4. **Service**: ClusterIP service para exponer el pod internamente
5. **Ingress**: Expone el servicio externamente (ALB o NGINX)

#### Cluster EKS B (Servicio B - Receptor)

1. **RequestAuthentication (Istio)**: Configura la validación JWT con JWKS del cluster A
2. **AuthorizationPolicy (Istio)**: Define políticas de acceso basadas en JWT
3. **Servicio B**: Aplicación que recibe peticiones autenticadas
4. **Service**: ClusterIP service
5. **VirtualService (Istio)**: Routing configuration

### Flujo de Datos

1. **Inicialización del Pod A**:
   - Kubernetes monta el volumen proyectado con el token OIDC
   - Token se genera con audiencia personalizada
   - Token se escribe en `/var/run/secrets/tokens/oidc-token`

2. **Petición desde Cliente Externo**:
   - Cliente → Ingress → Service A → Pod A
   - Pod A ejecuta endpoint `/hello`

3. **Servicio A llama a Servicio B**:
   - Aplicación lee token del filesystem
   - Valida que el token tenga la audiencia correcta
   - Hace HTTP request a Servicio B con header `Authorization: Bearer <token>`

4. **Validación en Istio (Cluster B)**:
   - Istio intercepta la petición
   - RequestAuthentication valida el JWT contra JWKS del cluster A
   - Verifica audiencia, issuer, y expiración
   - Si válido, permite el paso; si no, retorna 401/403

5. **Procesamiento en Servicio B**:
   - Servicio B recibe la petición ya autenticada
   - Procesa la lógica de negocio
   - Retorna respuesta

## Components and Interfaces

### 1. Aplicación Python (Servicio A)

#### Estructura de Módulos

```
service-a/
├── app.py                 # Aplicación Flask principal
├── token_manager.py       # Gestión de tokens OIDC
├── service_b_client.py    # Cliente HTTP para Servicio B
├── config.py              # Configuración y variables de entorno
├── requirements.txt       # Dependencias Python
└── Dockerfile            # Container image
```

#### Interfaces Principales

**TokenManager**
```python
class TokenManager:
    def __init__(self, token_path: str, expected_audience: str):
        """Inicializa el gestor de tokens"""
        
    def get_token(self) -> str:
        """Lee y retorna el token actual del filesystem
        
        Raises:
            TokenNotFoundError: Si el archivo de token no existe
        """
        
    def validate_token(self, token: str) -> dict:
        """Decodifica y valida el JWT, retorna claims
        
        Valida la audiencia contra expected_audience y verifica
        que el token no esté expirado.
        
        Raises:
            TokenValidationError: Si el token es inválido
            AudienceMismatchError: Si la audiencia no coincide
        """
        
    def is_token_expired(self, token: str) -> bool:
        """Verifica si el token está próximo a expirar (dentro de 5 minutos)"""
```

**ServiceBClient**
```python
class ServiceBClient:
    def __init__(self, base_url: str, token_manager: TokenManager):
        """Inicializa el cliente HTTP"""
        
    def call_service_b(self, endpoint: str) -> dict:
        """Hace petición autenticada al Servicio B"""
```

**Flask Application**
```python
@app.route('/hello', methods=['GET'])
def hello():
    """Endpoint principal que retorna Hello World
    
    Lee el token OIDC, valida la audiencia, y retorna información
    del token junto con el mensaje Hello World.
    
    Returns:
        JSON con message, timestamp, service, y token_info
    """
    
@app.route('/call-service-b', methods=['GET'])
def call_service_b():
    """Endpoint que demuestra la llamada al Servicio B
    
    Obtiene el token OIDC y hace una petición autenticada al Servicio B,
    retornando la respuesta junto con metadata de la petición.
    
    Returns:
        JSON con status, service_b_response, y request_metadata
    """
    
@app.route('/health', methods=['GET'])
def health():
    """Health check endpoint
    
    Verifica que el archivo de token existe y es accesible.
    
    Returns:
        200 si todo está OK, 503 si hay problemas
    """
```

### 2. Manifiestos de Kubernetes (Cluster A)

#### ServiceAccount
```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: service-a-sa
  namespace: default
```

#### Deployment
```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: service-a
spec:
  template:
    spec:
      serviceAccountName: service-a-sa
      containers:
      - name: service-a
        env:
        - name: SERVICE_B_URL
        - name: OIDC_AUDIENCE
        - name: TOKEN_PATH
        - name: LOG_LEVEL
        volumeMounts:
        - name: oidc-token
          mountPath: /var/run/secrets/tokens
          readOnly: true
      volumes:
      - name: oidc-token
        projected:
          sources:
          - serviceAccountToken:
              path: oidc-token
              expirationSeconds: 3600
              audience: "custom-audience"
```

#### Service
```yaml
apiVersion: v1
kind: Service
metadata:
  name: service-a
spec:
  type: ClusterIP
  ports:
  - port: 80
    targetPort: 8080
```

#### Ingress
```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: service-a-ingress
  annotations:
    # ALB o NGINX específicas
spec:
  rules:
  - host: service-a.example.com
    http:
      paths:
      - path: /
        pathType: Prefix
        backend:
          service:
            name: service-a
            port:
              number: 80
```

### 3. Manifiestos de Istio (Cluster B)

#### RequestAuthentication
```yaml
apiVersion: security.istio.io/v1beta1
kind: RequestAuthentication
metadata:
  name: service-b-jwt-auth
  namespace: default
spec:
  selector:
    matchLabels:
      app: service-b
  jwtRules:
  - issuer: "https://oidc.eks.region-a.amazonaws.com/id/CLUSTER_ID"
    jwksUri: "https://oidc.eks.region-a.amazonaws.com/id/CLUSTER_ID/keys"
    audiences:
    - "custom-audience"
```

#### AuthorizationPolicy
```yaml
apiVersion: security.istio.io/v1beta1
kind: AuthorizationPolicy
metadata:
  name: service-b-require-jwt
  namespace: default
spec:
  selector:
    matchLabels:
      app: service-b
  action: ALLOW
  rules:
  - from:
    - source:
        requestPrincipals: ["*"]
    when:
    - key: request.auth.claims[aud]
      values: ["custom-audience"]
```

## Data Models

### Token OIDC Structure

```json
{
  "aud": ["custom-audience"],
  "exp": 1735000000,
  "iat": 1734996400,
  "iss": "https://oidc.eks.region-a.amazonaws.com/id/CLUSTER_ID",
  "kubernetes.io": {
    "namespace": "default",
    "pod": {
      "name": "service-a-xxx",
      "uid": "xxx"
    },
    "serviceaccount": {
      "name": "service-a-sa",
      "uid": "xxx"
    }
  },
  "nbf": 1734996400,
  "sub": "system:serviceaccount:default:service-a-sa"
}
```

### API Response Models

**Hello Endpoint Response**
```json
{
  "message": "Hello World",
  "timestamp": "2024-12-22T10:30:00Z",
  "service": "service-a",
  "token_info": {
    "audience": "custom-audience",
    "expires_in": 3456
  }
}
```

**Service B Call Response**
```json
{
  "status": "success",
  "service_b_response": {
    "message": "Response from Service B",
    "received_at": "2024-12-22T10:30:01Z"
  },
  "request_metadata": {
    "url": "https://service-b.cluster-b.com/api/endpoint",
    "duration_ms": 234
  }
}
```

**Error Response**
```json
{
  "error": "token_validation_failed",
  "message": "Token audience mismatch",
  "details": {
    "expected": "custom-audience",
    "received": "other-audience"
  }
}
```

### Configuration Model

```python
@dataclass
class AppConfig:
    service_b_url: str
    oidc_audience: str
    token_path: str = "/var/run/secrets/tokens/oidc-token"
    log_level: str = "INFO"
    token_refresh_threshold: int = 300  # 5 minutos antes de expirar
    http_timeout: int = 10
    port: int = 8080
```

## Error Handling

### Categorías de Errores

1. **Token Errors**
   - `TokenNotFoundError`: Archivo de token no existe
   - `TokenValidationError`: Token inválido o expirado
   - `AudienceMismatchError`: Audiencia no coincide

2. **HTTP Errors**
   - `ServiceBConnectionError`: No se puede conectar al Servicio B
   - `ServiceBAuthError`: Servicio B rechaza el token (401/403)
   - `ServiceBTimeoutError`: Timeout en la petición

3. **Configuration Errors**
   - `MissingConfigError`: Variable de entorno requerida no está configurada
   - `InvalidConfigError`: Valor de configuración inválido

### Estrategias de Manejo

**Token Errors**
```python
try:
    token = token_manager.get_token()
except TokenNotFoundError as e:
    logger.error(f"Token file not found at {token_path}")
    # Retornar 503 Service Unavailable
    # Nota: No hay mecanismo de fallback - el token proyectado es requerido
    return {"error": "token_unavailable", "message": "OIDC token file not found"}, 503
except TokenValidationError as e:
    logger.error(f"Token validation failed: {e}")
    # Retornar 500 Internal Server Error
    return {"error": "token_invalid", "message": str(e)}, 500
except AudienceMismatchError as e:
    logger.error(f"Token audience mismatch: {e}")
    # Retornar 500 Internal Server Error
    return {"error": "audience_mismatch", "message": str(e)}, 500
```

**HTTP Errors**
```python
try:
    response = service_b_client.call_service_b("/endpoint")
except ServiceBAuthError as e:
    logger.error(f"Authentication failed with Service B: {e}")
    # Retornar 502 Bad Gateway
    return {"error": "service_b_auth_failed"}, 502
except ServiceBTimeoutError as e:
    logger.error(f"Timeout calling Service B: {e}")
    # Retornar 504 Gateway Timeout
    return {"error": "service_b_timeout"}, 504
```

### Retry Logic

```python
@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=2, max=10),
    retry=retry_if_exception_type(ServiceBConnectionError)
)
def call_service_b_with_retry(endpoint: str):
    return service_b_client.call_service_b(endpoint)
```

## Testing Strategy

### Unit Tests

**test_token_manager.py**
- Test lectura de token del filesystem
- Test validación de JWT con audiencia correcta
- Test validación de JWT con audiencia incorrecta
- Test detección de token expirado
- Test manejo de archivo no existente

**test_service_b_client.py**
- Test construcción de headers con token
- Test manejo de respuestas exitosas
- Test manejo de errores HTTP (401, 403, 500, 504)
- Test configuración de timeouts

**test_app.py**
- Test endpoint `/hello` retorna 200
- Test endpoint `/call-service-b` con token válido
- Test endpoint `/health` retorna 200
- Test logging de peticiones

### Integration Tests

**test_token_projection.py**
- Verificar que el volumen proyectado monta el token
- Verificar que el token tiene la audiencia correcta
- Verificar que el token se rota automáticamente

**test_istio_validation.py**
- Test petición con token válido es aceptada
- Test petición sin token es rechazada (401)
- Test petición con token inválido es rechazada (403)
- Test petición con audiencia incorrecta es rechazada

### End-to-End Tests

**test_cross_account_flow.py**
```python
def test_full_integration():
    # 1. Llamar al endpoint de Service A
    response = requests.get("https://service-a.example.com/call-service-b")
    
    # 2. Verificar que Service A obtuvo el token
    assert response.status_code == 200
    
    # 3. Verificar que Service B procesó la petición
    assert "service_b_response" in response.json()
    
    # 4. Verificar logs en ambos servicios
    assert_logs_contain("Token validated successfully")
```

### Manual Testing

**Verificación de Token**
```bash
# Exec en el pod de Service A
kubectl exec -it service-a-xxx -- cat /var/run/secrets/tokens/oidc-token

# Decodificar el JWT
echo "<token>" | base64 -d | jq .
```

**Test de Istio**
```bash
# Petición sin token (debe fallar)
curl -v https://service-b.cluster-b.com/api/endpoint

# Petición con token (debe funcionar)
TOKEN=$(kubectl exec service-a-xxx -- cat /var/run/secrets/tokens/oidc-token)
curl -v -H "Authorization: Bearer $TOKEN" https://service-b.cluster-b.com/api/endpoint
```

## Security Considerations

### Token Security

1. **Rotación Automática**: Kubernetes rota el token automáticamente antes de expirar (ver sección "Token Refresh Strategy" más abajo)
2. **Audiencia Específica**: El token solo es válido para la audiencia configurada
3. **Scope Limitado**: El token solo identifica el service account, no otorga permisos de AWS
4. **Transmisión Segura**: Usar HTTPS/TLS para todas las comunicaciones

### Token Refresh Strategy

**Decisión de Diseño**: La aplicación NO necesita implementar lógica de refresh de tokens porque Kubernetes maneja la rotación automáticamente a nivel de filesystem.

**Cómo Funciona**:

1. **Kubelet Gestiona la Rotación**: El kubelet en cada nodo es responsable de mantener el token actualizado en el volumen proyectado
2. **Actualización Transparente**: Cuando el token está próximo a expirar (aproximadamente 80% de su tiempo de vida), el kubelet solicita un nuevo token y actualiza el archivo
3. **Sin Reinicio Requerido**: El archivo en `/var/run/secrets/tokens/oidc-token` se actualiza in-place, sin necesidad de reiniciar el pod o la aplicación
4. **Lectura en Cada Petición**: La aplicación lee el token del filesystem en cada petición, garantizando que siempre usa la versión más reciente

**Implementación en la Aplicación**:

```python
def get_token(self) -> str:
    """Lee el token actual del filesystem
    
    Este método lee el archivo en cada invocación, lo que garantiza
    que siempre obtenemos el token más reciente. Kubernetes actualiza
    el archivo automáticamente antes de que expire.
    
    No se requiere caché ni lógica de refresh porque:
    - La lectura de archivo es una operación rápida (< 1ms)
    - Kubernetes mantiene el archivo actualizado automáticamente
    - Evitamos el riesgo de usar tokens expirados en caché
    """
    with open(self.token_path, 'r') as f:
        return f.read().strip()
```

**Configuración del Token Proyectado**:

```yaml
volumes:
- name: oidc-token
  projected:
    sources:
    - serviceAccountToken:
        path: oidc-token
        expirationSeconds: 3600  # Token válido por 1 hora
        audience: "custom-audience"
```

Con `expirationSeconds: 3600`, el token es válido por 1 hora, pero Kubernetes comenzará a rotarlo aproximadamente a los 48 minutos (80% del tiempo de vida).

**Ventajas de este Enfoque**:

- **Simplicidad**: No hay lógica compleja de refresh en la aplicación
- **Confiabilidad**: Kubernetes garantiza que el token siempre está actualizado
- **Sin Estado**: La aplicación no mantiene estado del token
- **Sin Downtime**: La rotación ocurre sin interrumpir el servicio
- **Seguridad**: Tokens de corta duración minimizan el riesgo de compromiso

### Network Security

1. **Istio mTLS**: Habilitar mTLS entre servicios en el mesh
2. **Network Policies**: Restringir tráfico entre namespaces
3. **Ingress TLS**: Configurar certificados TLS en el Ingress

### Least Privilege

1. **Service Account Permissions**: Mínimos permisos necesarios en Kubernetes RBAC
2. **Pod Security Standards**: Aplicar PSS restricted cuando sea posible
3. **Read-Only Filesystem**: Montar volúmenes como read-only

## Performance Considerations

### Token Caching

**Decisión de Diseño**: NO se implementa caché de tokens en memoria.

**Rationale**:
- El token se lee del filesystem en cada petición (operación muy rápida, < 1ms)
- No se cachea en memoria para garantizar que siempre usamos el token más reciente
- Kubernetes mantiene el archivo actualizado automáticamente mediante rotación transparente
- Evitamos el riesgo de usar tokens expirados que podrían estar en caché
- Simplifica la lógica de la aplicación eliminando la necesidad de detectar cuándo invalidar el caché

**Flujo de Lectura del Token**:
```
Petición → get_token() → Leer archivo → Validar audiencia → Usar token
                ↑
         Siempre lee del filesystem
         (Kubernetes lo mantiene actualizado)
```

### HTTP Connection Pooling

```python
# Usar sesión de requests para connection pooling
session = requests.Session()
adapter = HTTPAdapter(
    pool_connections=10,
    pool_maxsize=20,
    max_retries=3
)
session.mount('https://', adapter)
```

### Timeouts

- Connection timeout: 5 segundos
- Read timeout: 10 segundos
- Total timeout: 15 segundos

## Monitoring and Observability

### Métricas

**Application Metrics**
- `token_read_total`: Contador de lecturas de token
- `token_validation_errors_total`: Contador de errores de validación
- `service_b_requests_total`: Contador de peticiones al Servicio B
- `service_b_request_duration_seconds`: Histograma de latencia

**Istio Metrics**
- `istio_requests_total`: Peticiones totales con labels de autenticación
- `istio_request_duration_milliseconds`: Latencia de peticiones
- `istio_request_bytes`: Tamaño de peticiones

### Logs

**Structured Logging Format**
```json
{
  "timestamp": "2024-12-22T10:30:00Z",
  "level": "INFO",
  "service": "service-a",
  "event": "token_validated",
  "token_audience": "custom-audience",
  "token_expires_in": 3456,
  "request_id": "abc-123"
}
```

### Tracing

- Usar OpenTelemetry para distributed tracing
- Propagar trace context entre servicios
- Integrar con Jaeger o AWS X-Ray

## Deployment Strategy

### Prerequisites

**Cluster A**
- EKS cluster con OIDC provider configurado
- Ingress controller instalado (ALB o NGINX)
- kubectl configurado

**Cluster B**
- EKS cluster con Istio instalado
- OIDC provider del Cluster A accesible públicamente
- kubectl configurado

### Deployment Steps

1. **Deploy Service A (Cluster A)**
```bash
kubectl apply -f service-a/k8s/serviceaccount.yaml
kubectl apply -f service-a/k8s/deployment.yaml
kubectl apply -f service-a/k8s/service.yaml
kubectl apply -f service-a/k8s/ingress.yaml
```

2. **Configure Istio (Cluster B)**
```bash
kubectl apply -f service-b/istio/request-authentication.yaml
kubectl apply -f service-b/istio/authorization-policy.yaml
```

3. **Deploy Service B (Cluster B)**
```bash
kubectl apply -f service-b/k8s/deployment.yaml
kubectl apply -f service-b/k8s/service.yaml
```

4. **Verify Deployment**
```bash
# Verificar pods
kubectl get pods -n default

# Verificar token projection
kubectl exec service-a-xxx -- ls -la /var/run/secrets/tokens/

# Test end-to-end
curl https://service-a.example.com/call-service-b
```

## Configuration Management

### Environment Variables

**Service A**
```bash
SERVICE_B_URL=https://service-b.cluster-b.com
OIDC_AUDIENCE=custom-audience
TOKEN_PATH=/var/run/secrets/tokens/oidc-token
LOG_LEVEL=INFO
```

### ConfigMap Example

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: service-a-config
data:
  SERVICE_B_URL: "https://service-b.cluster-b.com"
  OIDC_AUDIENCE: "custom-audience"
  LOG_LEVEL: "INFO"
```

### Secrets Management

- No se requieren secrets para esta POC
- El token OIDC se monta automáticamente por Kubernetes
- Credenciales de Istio se gestionan por el service mesh

## Troubleshooting Guide

### Token no se genera

**Síntoma**: Archivo de token no existe en el pod

**Diagnóstico**:
```bash
kubectl describe pod service-a-xxx
kubectl logs service-a-xxx
```

**Solución**: Verificar que el volumen proyectado está configurado correctamente en el Deployment

**Nota sobre Fallback**: Esta POC no implementa un mecanismo de fallback cuando el token no existe. El token proyectado es un requisito fundamental para la autenticación OIDC. Si el token no está disponible, la aplicación registrará un error y retornará 503 Service Unavailable.

### Istio rechaza el token

**Síntoma**: Peticiones retornan 401 o 403

**Diagnóstico**:
```bash
# Ver logs de Istio
kubectl logs -n istio-system istio-ingressgateway-xxx

# Verificar RequestAuthentication
kubectl get requestauthentication -o yaml

# Decodificar token
TOKEN=$(kubectl exec service-a-xxx -- cat /var/run/secrets/tokens/oidc-token)
echo $TOKEN | cut -d'.' -f2 | base64 -d | jq .
```

**Solución**: Verificar que JWKS URI es accesible y audiencia coincide

### Service B no responde

**Síntoma**: Timeout o connection refused

**Diagnóstico**:
```bash
# Verificar conectividad
kubectl exec service-a-xxx -- curl -v https://service-b.cluster-b.com

# Verificar DNS
kubectl exec service-a-xxx -- nslookup service-b.cluster-b.com
```

**Solución**: Verificar network policies y configuración de DNS

## Documentation Structure

La POC incluye documentación completa organizada de la siguiente manera:

### README Principal (`eks-oidc-poc/README.md`)
- Descripción general de la arquitectura
- Diagrama de flujo de autenticación
- Lista de prerequisitos
- Enlaces a documentación detallada

### Deployment Guide (`eks-oidc-poc/docs/deployment-guide.md`)
- Pasos detallados para obtener OIDC issuer del cluster A
- Instrucciones de deployment para Service A en cluster A
- Instrucciones de deployment para configuraciones de Istio en cluster B
- Instrucciones de deployment para Service B en cluster B
- Comandos kubectl específicos para cada paso
- Verificación de deployment exitoso

### Testing Guide (`eks-oidc-poc/docs/testing-guide.md`)
- Comandos para verificar generación correcta del token
- Instrucciones para decodificar y validar JWT
- Ejemplos de pruebas con curl
- Casos de prueba: peticiones exitosas y fallidas
- Troubleshooting común y soluciones

### Istio Configuration Guide (`eks-oidc-poc/docs/istio-configuration.md`)
- Explicación detallada de RequestAuthentication
- Explicación detallada de AuthorizationPolicy
- Ejemplos de configuración avanzada
- Cómo Istio valida los tokens OIDC
- Mejores prácticas de seguridad

### Scripts de Utilidad
- `scripts/decode-token.sh`: Extrae y decodifica token del pod
- `scripts/test-integration.sh`: Prueba integración end-to-end
- `scripts/get-oidc-issuer.sh`: Obtiene OIDC issuer del cluster EKS

### Archivos de Configuración de Ejemplo
- `.env.example`: Variables de entorno con valores de ejemplo
- `k8s-values-example.yaml`: Valores de ejemplo para manifiestos
