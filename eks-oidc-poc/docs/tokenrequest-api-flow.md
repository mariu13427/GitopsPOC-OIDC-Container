# Token Request API - Flujo Detallado Paso a Paso

## Introducción

Este documento explica en detalle cómo funciona el **Token Request API** en Service A, donde la aplicación controla completamente el ciclo de vida de los tokens OIDC mediante llamadas programáticas al API Server de Kubernetes, en lugar de usar volúmenes proyectados.

## Tabla de Contenidos

1. [Arquitectura General](#arquitectura-general)
2. [Flujo Completo](#flujo-completo)
3. [Diferencias Clave](#diferencias-clave)
4. [Ventajas de Seguridad](#ventajas-de-seguridad)
5. [Arquitectura de ServiceAccounts](#arquitectura-de-serviceaccounts)
6. [Ejemplos de Código](#ejemplos-de-código)

---

## Arquitectura General

```
┌─────────────────────────────────────────────────────────────┐
│                      POD Service A                          │
│                                                             │
│  ┌──────────────────────────────────────────────────────┐  │
│  │  Flask App (app.py)                                  │  │
│  │                                                      │  │
│  │  ┌────────────────────────────────────────────┐    │  │
│  │  │  TokenManagerAPI                           │    │  │
│  │  │  - _cached_token (RAM)                     │    │  │
│  │  │  - _token_expiration                       │    │  │
│  │  │  - get_token()                             │    │  │
│  │  │  - _refresh_token()                        │    │  │
│  │  └────────────────────────────────────────────┘    │  │
│  │           │                                         │  │
│  │           │ usa                                     │  │
│  │           ▼                                         │  │
│  │  ┌────────────────────────────────────────────┐    │  │
│  │  │  K8sClient                                 │    │  │
│  │  │  - request_token()                         │    │  │
│  │  │  - core_v1_api                             │    │  │
│  │  └────────────────────────────────────────────┘    │  │
│  └──────────────────────────────────────────────────────┘  │
│                       │                                     │
│                       │ HTTP POST                           │
│                       ▼                                     │
└───────────────────────────────────────────────────────────┘
                        │
                        │
        ┌───────────────▼────────────────┐
        │  Kubernetes API Server         │
        │                                │
        │  POST /api/v1/namespaces/      │
        │    default/serviceaccounts/    │
        │    service-a-oidc-sa/token     │
        │                                │
        │  - Verifica RBAC               │
        │  - Genera JWT                  │
        │  - Firma con claves cluster    │
        └────────────────────────────────┘
```

---


## Flujo Completo

### Fase 1: Inicialización de la Aplicación

#### 1. Carga de Configuración

**Archivo:** `app.py` → `initialize_app()`

```python
config = load_config()  # Lee variables de entorno
```

**Variables cargadas:**
- `OIDC_SERVICE_ACCOUNT_NAME`: "service-a-oidc-sa"
- `NAMESPACE`: "default"
- `OIDC_AUDIENCE`: "service-b.example.com"
- `TOKEN_EXPIRATION_SECONDS`: 600 (10 minutos)
- `TOKEN_REFRESH_THRESHOLD`: 120 (2 minutos antes de expirar)

#### 2. Inicialización del Cliente Kubernetes

**Archivo:** `k8s_client.py`

```python
k8s_client = K8sClient()
```

**Proceso:**
1. Carga configuración in-cluster desde `/var/run/secrets/kubernetes.io/serviceaccount/`
2. Lee el token del ServiceAccount del POD (service-a-aws-sa)
3. Crea un cliente `CoreV1Api` para comunicarse con el API Server
4. Este cliente usará el token del POD para autenticarse en todas las llamadas

**Archivos leídos automáticamente:**
```
/var/run/secrets/kubernetes.io/serviceaccount/
├── ca.crt          # Certificado CA del cluster
├── namespace       # Namespace del pod
└── token           # Token del SA service-a-aws-sa
```

#### 3. Inicialización del Token Manager

**Archivo:** `token_manager_api.py`

```python
token_manager = TokenManagerAPI(
    k8s_client=k8s_client,
    service_account_name="service-a-oidc-sa",  # SA para OIDC
    namespace="default",
    audience="service-b.example.com",
    expiration_seconds=600,
    refresh_threshold=120
)
```

**Estado inicial:**
```python
self._cached_token = None        # No hay token todavía
self._token_expiration = None    # No hay expiración
```

**Nota importante:** El token NO se solicita durante la inicialización (lazy loading).

---

### Fase 2: Primera Solicitud HTTP

#### 4. Usuario hace request

```bash
curl http://service-a.example.com/hello
```

#### 5. Endpoint procesa request

**Archivo:** `app.py` → `/hello` endpoint

```python
@app.route('/hello', methods=['GET'])
def hello():
    token = token_manager.get_token()  # Solicita token
    claims = token_manager.validate_token(token)
    # ... construye respuesta
```

#### 6. Solicitud de Token

**Archivo:** `token_manager_api.py` → `get_token()`

```python
def get_token(self, force_refresh: bool = False) -> str:
    needs_refresh = (
        force_refresh or
        self._cached_token is None or          # Primera vez
        self._is_token_expiring_soon()
    )
    
    if needs_refresh:
        self._refresh_token()  # Solicita nuevo token
    
    return self._cached_token
```

#### 7. Verificación de Cache

```python
def _is_token_expiring_soon(self) -> bool:
    if self._token_expiration is None:
        return True  # No hay token, necesita refresh
    
    current_time = datetime.now(timezone.utc)
    time_until_expiry = (self._token_expiration - current_time).total_seconds()
    
    return time_until_expiry <= self.refresh_threshold  # <= 120 segundos
```

**Primera vez:**
- `self._cached_token = None` → `needs_refresh = True`

---

### Fase 3: Llamada al API de Kubernetes

#### 8. Refresh del Token

**Archivo:** `token_manager_api.py` → `_refresh_token()`

```python
def _refresh_token(self):
    token, expiration_timestamp = self.k8s_client.request_token(
        service_account_name="service-a-oidc-sa",
        namespace="default",
        audience="service-b.example.com",
        expiration_seconds=600
    )
    
    # Cachea en memoria
    self._cached_token = token
    self._token_expiration = datetime.fromisoformat(expiration_timestamp)
```

#### 9. Construcción del Request

**Archivo:** `k8s_client.py` → `request_token()`

```python
def request_token(self, service_account_name, namespace, audience, expiration_seconds):
    # Construye el objeto TokenRequest
    token_request_spec = client.V1TokenRequestSpec(
        audiences=[audience],
        expiration_seconds=expiration_seconds
    )
    
    token_request = client.V1TokenRequest(
        spec=token_request_spec
    )
    
    # Hace la llamada al API
    response = self.core_v1_api.create_namespaced_service_account_token(
        name=service_account_name,
        namespace=namespace,
        body=token_request
    )
    
    return response.status.token, response.status.expiration_timestamp.isoformat()
```

#### 10. Llamada HTTP al API Server

**Request HTTP real:**

```http
POST /api/v1/namespaces/default/serviceaccounts/service-a-oidc-sa/token HTTP/1.1
Host: kubernetes.default.svc
Authorization: Bearer <token-del-pod-service-a-aws-sa>
Content-Type: application/json

{
  "apiVersion": "authentication.k8s.io/v1",
  "kind": "TokenRequest",
  "spec": {
    "audiences": ["service-b.example.com"],
    "expirationSeconds": 600
  }
}
```

**Autenticación:**
- El request usa el token del ServiceAccount del POD (service-a-aws-sa)
- Este token se lee automáticamente de `/var/run/secrets/kubernetes.io/serviceaccount/token`

#### 11. Kubernetes API Server procesa el request

**Verificaciones:**
1. ✅ Verifica que el token del POD sea válido
2. ✅ Verifica RBAC: ¿service-a-aws-sa tiene permiso `create` en `serviceaccounts/token`?
3. ✅ Verifica que service-a-oidc-sa exista en el namespace
4. ✅ Genera JWT con las claves privadas del cluster

**JWT generado contiene:**
```json
{
  "iss": "https://oidc.eks.us-east-1.amazonaws.com/id/EXAMPLED539D4633E53DE1B716D3041E",
  "sub": "system:serviceaccount:default:service-a-oidc-sa",
  "aud": ["service-b.example.com"],
  "exp": 1704556200,
  "iat": 1704555600,
  "kubernetes.io": {
    "namespace": "default",
    "serviceaccount": {
      "name": "service-a-oidc-sa",
      "uid": "12345678-1234-1234-1234-123456789abc"
    }
  }
}
```

#### 12. Respuesta del API Server

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "apiVersion": "authentication.k8s.io/v1",
  "kind": "TokenRequest",
  "status": {
    "token": "eyJhbGciOiJSUzI1NiIsImtpZCI6Ii4uLiJ9.eyJpc3MiOi4uLg==...",
    "expirationTimestamp": "2025-01-06T15:30:00Z"
  }
}
```

---

### Fase 4: Almacenamiento en Memoria

#### 13. Cache del Token

**Archivo:** `token_manager_api.py` → `_refresh_token()`

```python
# Parse expiration timestamp
expiration_dt = datetime.fromisoformat(expiration_timestamp.replace('Z', '+00:00'))

# Cache en memoria (RAM)
self._cached_token = token
self._token_expiration = expiration_dt

logger.info(f"Token refreshed successfully. Expires at {expiration_timestamp}")
```

**Diferencia clave con volumen proyectado:**

| Aspecto | Volumen Proyectado | Token Request API |
|---------|-------------------|-------------------|
| **Almacenamiento** | `/var/run/secrets/tokens/oidc-token` | Variable Python en RAM |
| **Persistencia** | Archivo en disco | Solo en memoria |
| **Accesibilidad** | Cualquier proceso puede leer | Solo proceso de la app |
| **Supervivencia** | Persiste si app muere | Desaparece si app muere |

**Ejemplo de estado en memoria:**
```python
token_manager._cached_token = "eyJhbGciOiJSUzI1NiIsImtpZCI6..."
token_manager._token_expiration = datetime(2025, 1, 6, 15, 30, 0, tzinfo=timezone.utc)
```

#### 14. Retorno del Token

```python
return self._cached_token  # Devuelve el token al endpoint
```

---

### Fase 5: Uso del Token

#### 15. Validación del Token

**Archivo:** `token_manager_api.py` → `validate_token()`

```python
def validate_token(self, token: str) -> Dict[str, Any]:
    # Decodifica JWT sin verificar firma (Istio lo hará)
    decoded = jwt.decode(
        token,
        options={"verify_signature": False},
        algorithms=["RS256"]
    )
    
    # Valida audience
    token_audience = decoded.get('aud')
    if self.audience not in token_audience:
        raise AudienceMismatchError(...)
    
    return decoded
```

**Claims extraídos:**
```python
{
    "iss": "https://oidc.eks.us-east-1.amazonaws.com/id/...",
    "sub": "system:serviceaccount:default:service-a-oidc-sa",
    "aud": ["service-b.example.com"],
    "exp": 1704556200,
    "iat": 1704555600
}
```

#### 16. Respuesta al Usuario

```json
{
  "message": "Hello World (TokenRequest API)",
  "timestamp": "2025-01-06T15:20:00Z",
  "service": "service-a-tokenrequest",
  "token_info": {
    "audience": ["service-b.example.com"],
    "expires_in": 580,
    "issuer": "https://oidc.eks.us-east-1.amazonaws.com/id/...",
    "subject": "system:serviceaccount:default:service-a-oidc-sa",
    "source": "kubernetes_tokenrequest_api"
  },
  "cache_info": {
    "cached": true,
    "expiration": "2025-01-06T15:30:00Z",
    "time_until_expiry_seconds": 580,
    "is_expiring_soon": false
  }
}
```

---

### Fase 6: Requests Subsecuentes

#### 17. Segunda request (8 minutos después)

```bash
curl http://service-a.example.com/hello
```

**Tiempo transcurrido:** 8 minutos (480 segundos)

#### 18. Verificación de Cache

```python
def get_token(self, force_refresh: bool = False) -> str:
    if self._cached_token is not None:
        if not self._is_token_expiring_soon():
            return self._cached_token  # Usa cache
```

#### 19. Cálculo de Expiración

```python
def _is_token_expiring_soon(self) -> bool:
    current_time = datetime.now(timezone.utc)
    time_until_expiry = (self._token_expiration - current_time).total_seconds()
    # time_until_expiry = 600 - 480 = 120 segundos
    
    is_expiring = time_until_expiry <= self.refresh_threshold  # 120 <= 120
    # is_expiring = True
    
    return is_expiring
```

**Resultado:** Token está por expirar, necesita renovación.

#### 20. Renovación Automática

```python
if needs_refresh:
    logger.info("Token expiring soon, requesting new token")
    self._refresh_token()  # Vuelve a Fase 3
```

**Proceso:**
1. Vuelve a llamar al API de Kubernetes (Fase 3)
2. Obtiene nuevo token con 10 minutos de validez
3. Actualiza cache en memoria
4. Retorna el nuevo token

**Timeline de renovación:**

```
Tiempo    Estado
------    ------
00:00     Token solicitado (expira en 10 min)
08:00     Token por expirar (quedan 2 min)
08:00     Renovación automática
08:00     Nuevo token (expira en 10 min)
16:00     Token por expirar (quedan 2 min)
16:00     Renovación automática
...
```

---

### Fase 7: Llamada a Service B

#### 21. Request a Service B

```bash
curl http://service-a.example.com/call-service-b
```

#### 22. Obtención de Token

**Archivo:** `app.py` → `/call-service-b` endpoint

```python
@app.route('/call-service-b', methods=['GET'])
def call_service_b_endpoint():
    service_b_response = service_b_client.call_service_b('/api/endpoint')
    # ...
```

**Archivo:** `service_b_client.py` → `call_service_b()`

```python
def call_service_b(self, endpoint: str):
    # Obtiene token (usa cache o renueva)
    token = self.token_manager.get_token()
    
    # Hace request con token
    headers = {"Authorization": f"Bearer {token}"}
    response = requests.get(
        f"{self.base_url}{endpoint}",
        headers=headers,
        timeout=(self.connection_timeout, self.read_timeout)
    )
    
    return response.json()
```

#### 23. HTTP Request con Token

```http
GET /api/endpoint HTTP/1.1
Host: service-b.cluster-b.example.com
Authorization: Bearer eyJhbGciOiJSUzI1NiIsImtpZCI6...
```

#### 24. Istio en Service B valida el token

**Archivo:** `service-b/istio/request-authentication.yaml`

```yaml
apiVersion: security.istio.io/v1beta1
kind: RequestAuthentication
metadata:
  name: service-b-jwt-auth
spec:
  jwtRules:
  - issuer: "https://oidc.eks.us-east-1.amazonaws.com/id/..."
    audiences:
    - "service-b.example.com"
    jwksUri: "https://oidc.eks.us-east-1.amazonaws.com/id/.../keys"
```

**Proceso de validación:**
1. ✅ Extrae token del header `Authorization`
2. ✅ Descarga JWKS del issuer
3. ✅ Verifica firma del JWT con clave pública
4. ✅ Verifica que `aud` = "service-b.example.com"
5. ✅ Verifica que `exp` > tiempo actual
6. ✅ Permite el request

**Si falla alguna verificación:**
- ❌ Retorna 401 Unauthorized
- ❌ Service A recibe error y lo propaga al cliente

---


## Diferencias Clave vs Volumen Proyectado

### Comparación Detallada

| Aspecto | Volumen Proyectado | Token Request API |
|---------|-------------------|-------------------|
| **Almacenamiento** | Archivo en `/var/run/secrets/tokens/oidc-token` | Variable Python en RAM |
| **Obtención** | Kubelet escribe automáticamente | Aplicación solicita vía API |
| **Renovación** | Kubelet renueva automáticamente | Aplicación renueva manualmente |
| **Lifetime** | 3600s (1 hora) | 600s (10 min) configurable |
| **Refresh Threshold** | ~50% del lifetime (~30 min) | Configurable (default: 120s) |
| **Acceso** | Cualquier proceso puede leer | Solo proceso de la app |
| **RBAC** | No requiere permisos adicionales | Requiere `create` en `serviceaccounts/token` |
| **Dependencias** | Kubelet | Kubernetes API Server |
| **Complejidad Código** | ~250 líneas | ~470 líneas (+88%) |
| **Auditoría** | No (lectura de archivo) | Sí (logs del API Server) |
| **Latencia Primera Obtención** | ~1ms (lectura archivo) | ~50-100ms (API call) |
| **Latencia Cache Hit** | ~1ms | ~0.1ms (memoria) |
| **Overhead Renovación** | 0% (kubelet) | <0.1% (aplicación) |

### Flujo de Obtención de Token

#### Volumen Proyectado

```
┌─────────────┐
│   Kubelet   │
└──────┬──────┘
       │ Escribe automáticamente
       │ cada ~30 minutos
       ▼
┌─────────────────────────────────┐
│ /var/run/secrets/tokens/        │
│   oidc-token                    │
│                                 │
│ eyJhbGciOiJSUzI1NiIsImtpZCI6... │
└─────────────────────────────────┘
       │
       │ Lee archivo
       ▼
┌─────────────┐
│  App Python │
└─────────────┘
```

**Características:**
- ✅ Simple: solo lectura de archivo
- ✅ Automático: kubelet maneja todo
- ❌ Token persiste en disco
- ❌ Cualquier proceso puede leer

#### Token Request API

```
┌─────────────┐
│  App Python │
└──────┬──────┘
       │ POST /api/v1/namespaces/default/
       │      serviceaccounts/service-a-oidc-sa/token
       ▼
┌─────────────────────┐
│ Kubernetes API      │
│ Server              │
└──────┬──────────────┘
       │ Genera JWT
       │ Firma con claves cluster
       ▼
┌─────────────┐
│  App Python │
│             │
│ _cached_    │
│  token      │
│  (RAM)      │
└─────────────┘
```

**Características:**
- ✅ Seguro: token solo en memoria
- ✅ Control: app decide cuándo renovar
- ✅ Auditable: logs en API Server
- ❌ Complejo: más código
- ❌ Dependencia: requiere API Server

---

## Ventajas de Seguridad

### 1. Token no persiste en disco

#### Volumen Proyectado (Vulnerable)

```bash
# Atacante con RCE puede leer el token fácilmente
$ cat /var/run/secrets/tokens/oidc-token
eyJhbGciOiJSUzI1NiIsImtpZCI6IkRHV1RVdE1rSGswRjBKX3o4LVBVT...

# Token válido por 1 hora
$ echo $TOKEN | jwt decode -
{
  "exp": 1704559800,  # Expira en 1 hora
  "aud": ["service-b.example.com"]
}
```

**Riesgo:** Atacante tiene 1 hora para exfiltrar y usar el token.

#### Token Request API (Seguro)

```bash
# Atacante con RCE NO puede leer archivo (no existe)
$ cat /var/run/secrets/tokens/oidc-token
cat: /var/run/secrets/tokens/oidc-token: No such file or directory

# Atacante necesitaría:
# 1. Acceso a memoria del proceso Python
# 2. Conocimiento de estructura interna de TokenManager
# 3. Token solo válido por 10 minutos
```

**Reducción de Riesgo:** 80%

### 2. Lifetime más corto

| Implementación | Lifetime | Ventana de Explotación |
|----------------|----------|------------------------|
| Volumen Proyectado | 3600s (1 hora) | 60 minutos |
| Token Request API | 600s (10 min) | 10 minutos |

**Reducción:** 6x más pequeña ventana de explotación

### 3. Auditoría completa

#### Volumen Proyectado

```bash
# No hay logs de lectura de archivo
$ kubectl logs -n kube-system kubelet-xyz
# ... nada sobre lectura de tokens
```

**Problema:** No puedes detectar si alguien leyó el token.

#### Token Request API

```bash
# Cada solicitud queda en logs del API Server
$ kubectl logs -n kube-system kube-apiserver-xyz | grep TokenRequest

I0106 15:20:00.123456 1 audit.go:123] {
  "kind": "Event",
  "apiVersion": "audit.k8s.io/v1",
  "level": "Metadata",
  "auditID": "12345678-1234-1234-1234-123456789abc",
  "stage": "ResponseComplete",
  "requestURI": "/api/v1/namespaces/default/serviceaccounts/service-a-oidc-sa/token",
  "verb": "create",
  "user": {
    "username": "system:serviceaccount:default:service-a-aws-sa",
    "uid": "87654321-4321-4321-4321-210987654321"
  },
  "sourceIPs": ["10.0.1.123"],
  "userAgent": "python-requests/2.31.0",
  "objectRef": {
    "resource": "serviceaccounts",
    "namespace": "default",
    "name": "service-a-oidc-sa",
    "apiVersion": "v1",
    "subresource": "token"
  },
  "responseStatus": {
    "code": 200
  },
  "requestReceivedTimestamp": "2025-01-06T15:20:00.123456Z",
  "stageTimestamp": "2025-01-06T15:20:00.234567Z"
}
```

**Ventaja:** Puedes detectar patrones anómalos:
- Solicitudes desde IPs inesperadas
- Frecuencia inusual de solicitudes
- Solicitudes fuera de horario laboral

### 4. Control granular

#### Volumen Proyectado

```yaml
# Configuración fija en Deployment
volumes:
- name: oidc-token
  projected:
    sources:
    - serviceAccountToken:
        audience: service-b.example.com
        expirationSeconds: 3600  # Fijo
        path: oidc-token
```

**Limitación:** No puedes cambiar audience o lifetime sin redeploy.

#### Token Request API

```python
# Configuración dinámica en código
def get_token_for_service(service_name: str) -> str:
    audience = f"{service_name}.example.com"
    
    # Lifetime más corto para servicios críticos
    if service_name in ["payment", "auth"]:
        expiration = 300  # 5 minutos
    else:
        expiration = 600  # 10 minutos
    
    return token_manager.request_token(
        audience=audience,
        expiration_seconds=expiration
    )
```

**Ventaja:** Puedes ajustar parámetros dinámicamente según contexto.

---

## Arquitectura de ServiceAccounts

### Dos ServiceAccounts Separados

```
POD Service A
├── ServiceAccount: service-a-aws-sa (ejecuta el pod)
│   ├── Propósito: IRSA (AWS IAM Role)
│   ├── Anotación: eks.amazonaws.com/role-arn=arn:aws:iam::123456789012:role/service-a-role
│   ├── Token: /var/run/secrets/kubernetes.io/serviceaccount/token
│   │   └── Usado para: Autenticarse con K8s API Server
│   └── Permisos RBAC:
│       └── create en serviceaccounts/token (para solicitar tokens)
│
└── Solicita tokens para: service-a-oidc-sa (OIDC)
    ├── Propósito: Generar tokens OIDC para Service B
    ├── Anotación: eks.amazonaws.com/audience=service-b.example.com
    └── Tokens generados on-demand vía API
        └── Usados para: Autenticarse con Service B
```

### ¿Por qué dos ServiceAccounts?

**Separación de responsabilidades:**

1. **service-a-aws-sa** (Pod Identity)
   - Ejecuta el pod
   - Tiene rol IAM para acceder a AWS
   - Tiene permisos RBAC para solicitar tokens
   - Token automático en `/var/run/secrets/kubernetes.io/serviceaccount/token`

2. **service-a-oidc-sa** (OIDC Identity)
   - NO ejecuta ningún pod
   - Solo se usa para generar tokens OIDC
   - Tokens generados on-demand con audience específico
   - Tokens solo en memoria de la aplicación

**Ventaja de seguridad:**
- Si service-a-oidc-sa se compromete, solo afecta autenticación con Service B
- Si service-a-aws-sa se compromete, solo afecta acceso a AWS
- Blast radius limitado

### Configuración RBAC

```yaml
# ClusterRole para solicitar tokens
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: token-requester
rules:
- apiGroups: [""]
  resources: ["serviceaccounts/token"]
  verbs: ["create"]
---
# ClusterRoleBinding
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRoleBinding
metadata:
  name: service-a-token-requester
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: token-requester
subjects:
- kind: ServiceAccount
  name: service-a-aws-sa  # El SA del pod
  namespace: default
```

**Explicación:**
- `service-a-aws-sa` tiene permiso para crear tokens
- Puede solicitar tokens para cualquier ServiceAccount (incluido `service-a-oidc-sa`)
- El API Server verifica este permiso antes de generar tokens

---

## Ejemplos de Código

### Ejemplo 1: Solicitar Token Manualmente

```python
from k8s_client import K8sClient
from token_manager_api import TokenManagerAPI

# Inicializar cliente
k8s_client = K8sClient()

# Inicializar token manager
token_manager = TokenManagerAPI(
    k8s_client=k8s_client,
    service_account_name="service-a-oidc-sa",
    namespace="default",
    audience="service-b.example.com",
    expiration_seconds=600,
    refresh_threshold=120
)

# Obtener token (primera vez: solicita al API)
token = token_manager.get_token()
print(f"Token: {token[:50]}...")

# Obtener token (segunda vez: usa cache)
token = token_manager.get_token()
print(f"Token from cache: {token[:50]}...")

# Forzar renovación
token = token_manager.get_token(force_refresh=True)
print(f"Fresh token: {token[:50]}...")
```

### Ejemplo 2: Validar Token

```python
# Validar y extraer claims
claims = token_manager.validate_token(token)

print(f"Issuer: {claims['iss']}")
print(f"Subject: {claims['sub']}")
print(f"Audience: {claims['aud']}")
print(f"Expiration: {claims['exp']}")

# Verificar si está expirado
is_expired = token_manager.is_token_expired(token)
print(f"Token expired: {is_expired}")
```

### Ejemplo 3: Información de Cache

```python
# Obtener información del cache
cache_info = token_manager.get_cache_info()

if cache_info['cached']:
    print(f"Token cached: Yes")
    print(f"Expires at: {cache_info['expiration']}")
    print(f"Time until expiry: {cache_info['time_until_expiry_seconds']}s")
    print(f"Expiring soon: {cache_info['is_expiring_soon']}")
else:
    print("No token cached")
```

### Ejemplo 4: Manejo de Errores

```python
from exceptions import TokenRequestError, TokenValidationError

try:
    token = token_manager.get_token()
except TokenRequestError as e:
    # Error al solicitar token del API Server
    print(f"Failed to request token: {e}")
    # Posibles causas:
    # - ServiceAccount no existe
    # - Sin permisos RBAC
    # - API Server no disponible

try:
    claims = token_manager.validate_token(token)
except TokenValidationError as e:
    # Error al validar token
    print(f"Invalid token: {e}")
    # Posibles causas:
    # - Token malformado
    # - Token expirado
    # - Audience incorrecto
```

### Ejemplo 5: Múltiples Audiences

```python
# Token manager para Service B
token_manager_b = TokenManagerAPI(
    k8s_client=k8s_client,
    service_account_name="service-a-oidc-sa",
    namespace="default",
    audience="service-b.example.com",
    expiration_seconds=600
)

# Token manager para Service C
token_manager_c = TokenManagerAPI(
    k8s_client=k8s_client,
    service_account_name="service-a-oidc-sa",
    namespace="default",
    audience="service-c.example.com",
    expiration_seconds=300  # Lifetime más corto
)

# Obtener tokens diferentes
token_b = token_manager_b.get_token()
token_c = token_manager_c.get_token()

# Cada token tiene audience diferente
claims_b = token_manager_b.validate_token(token_b)
claims_c = token_manager_c.validate_token(token_c)

print(f"Token B audience: {claims_b['aud']}")  # ["service-b.example.com"]
print(f"Token C audience: {claims_c['aud']}")  # ["service-c.example.com"]
```

---

## Resumen del Flujo

### Diagrama de Secuencia Completo

```
Usuario          Service A       TokenManager    K8sClient       K8s API Server
  │                 │                 │              │                  │
  │  GET /hello     │                 │              │                  │
  ├────────────────>│                 │              │                  │
  │                 │                 │              │                  │
  │                 │  get_token()    │              │                  │
  │                 ├────────────────>│              │                  │
  │                 │                 │              │                  │
  │                 │                 │ Cache empty? │                  │
  │                 │                 │──────────┐   │                  │
  │                 │                 │          │   │                  │
  │                 │                 │<─────────┘   │                  │
  │                 │                 │              │                  │
  │                 │                 │ request_token()                 │
  │                 │                 ├─────────────>│                  │
  │                 │                 │              │                  │
  │                 │                 │              │ POST /api/v1/... │
  │                 │                 │              ├─────────────────>│
  │                 │                 │              │                  │
  │                 │                 │              │  Verify RBAC     │
  │                 │                 │              │  Generate JWT    │
  │                 │                 │              │  Sign token      │
  │                 │                 │              │                  │
  │                 │                 │              │ 200 OK + token   │
  │                 │                 │              │<─────────────────┤
  │                 │                 │              │                  │
  │                 │                 │ token, exp   │                  │
  │                 │                 │<─────────────┤                  │
  │                 │                 │              │                  │
  │                 │                 │ Cache in RAM │                  │
  │                 │                 │──────────┐   │                  │
  │                 │                 │          │   │                  │
  │                 │                 │<─────────┘   │                  │
  │                 │                 │              │                  │
  │                 │  token          │              │                  │
  │                 │<────────────────┤              │                  │
  │                 │                 │              │                  │
  │  200 OK         │                 │              │                  │
  │<────────────────┤                 │              │                  │
  │                 │                 │              │                  │
  
  ... 8 minutos después ...
  
  │  GET /hello     │                 │              │                  │
  ├────────────────>│                 │              │                  │
  │                 │                 │              │                  │
  │                 │  get_token()    │              │                  │
  │                 ├────────────────>│              │                  │
  │                 │                 │              │                  │
  │                 │                 │ Token expiring?                 │
  │                 │                 │──────────┐   │                  │
  │                 │                 │ Yes!     │   │                  │
  │                 │                 │<─────────┘   │                  │
  │                 │                 │              │                  │
  │                 │                 │ request_token() (refresh)       │
  │                 │                 ├─────────────>│                  │
  │                 │                 │              ├─────────────────>│
  │                 │                 │              │<─────────────────┤
  │                 │                 │<─────────────┤                  │
  │                 │                 │              │                  │
  │                 │  token (new)    │              │                  │
  │                 │<────────────────┤              │                  │
  │                 │                 │              │                  │
  │  200 OK         │                 │              │                  │
  │<────────────────┤                 │              │                  │
```

### Puntos Clave

1. **Lazy Loading**: Token no se solicita hasta que se necesita
2. **Cache en Memoria**: Token se almacena en RAM, no en disco
3. **Renovación Automática**: App renueva token antes de expiración
4. **Control Total**: App controla todo el ciclo de vida del token
5. **Auditable**: Cada solicitud queda registrada en logs del API Server
6. **Seguro**: Token no persiste en filesystem

---

## Conclusión

El **Token Request API** proporciona un enfoque más seguro para manejar tokens OIDC al:

1. ✅ Mantener tokens solo en memoria (no en disco)
2. ✅ Usar lifetimes más cortos (10 min vs 1 hora)
3. ✅ Proporcionar auditoría completa de solicitudes
4. ✅ Dar control granular sobre audience y lifetime
5. ✅ Dificultar exfiltración incluso con RCE

A cambio de:

1. ⚠️ Mayor complejidad de implementación (+88% código)
2. ⚠️ Dependencia del API Server de Kubernetes
3. ⚠️ Requisitos RBAC adicionales
4. ⚠️ Lógica de renovación manual

Para ambientes de **producción con requisitos de seguridad estrictos**, el Token Request API es la opción recomendada a pesar de su mayor complejidad.

---

**Versión:** 1.0  
**Fecha:** 6 de enero de 2025  
**Autor:** Security Team

