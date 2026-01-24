# Service A - TokenRequest API Implementation

## Descripción

Esta es una implementación alternativa de Service A que utiliza la **TokenRequest API de Kubernetes** en lugar de volúmenes proyectados para obtener tokens OIDC.

## Diferencias Clave vs Implementación Original

| Aspecto | Original (Volumen Proyectado) | TokenRequest API |
|---------|-------------------------------|------------------|
| **Token Storage** | Archivo en `/var/run/secrets/tokens/oidc-token` | Solo en memoria (RAM) |
| **Token Lifetime** | 3600s (1 hora) | 600s (10 minutos) configurable |
| **Renovación** | Automática por kubelet | Manual por aplicación |
| **Accesibilidad** | Cualquier proceso puede leer | Solo proceso de aplicación |
| **Persistencia** | Persiste en filesystem | No persiste |
| **Exfiltración** | Posible con RCE | Muy difícil (solo en memoria) |
| **Complejidad** | Baja | Media |
| **Seguridad** | Media | Alta |

## Ventajas de TokenRequest API

### ✅ Seguridad Mejorada

1. **Token no persiste en filesystem**
   - No hay archivo que leer con `cat`
   - Dificulta exfiltración incluso con RCE
   - Token solo existe en memoria de Python

2. **Lifetime más corto**
   - Tokens de 10 minutos vs 1 hora
   - Ventana de ataque reducida 6x
   - Renovación frecuente

3. **Auditable**
   - Cada solicitud de token queda en logs del API server
   - Trazabilidad completa
   - Detección de patrones anormales

### ✅ Control Granular

1. **Lifetime configurable por request**
   ```python
   token = get_token(expiration_seconds=300)  # 5 minutos
   ```

2. **Audience específica por uso**
   ```python
   token_service_b = get_token(audience="service-b")
   token_service_c = get_token(audience="service-c")
   ```

3. **Renovación bajo demanda**
   - Solo cuando se necesita
   - No hay tokens "idle" válidos

## Desventajas

### ⚠️ Complejidad Aumentada

1. **Gestión de renovación**
   - Aplicación debe implementar lógica de refresh
   - Manejo de errores de API
   - Cache en memoria

2. **Dependencia del API server**
   - Si API server no responde → sin tokens
   - Requiere retry logic
   - Posible latencia adicional

3. **Permisos RBAC adicionales**
   - ServiceAccount necesita permisos para TokenRequest
   - ClusterRole y ClusterRoleBinding requeridos

## Arquitectura

```
┌─────────────────────────────────────────────────────────────┐
│                     Service A Pod                            │
│                                                              │
│  ┌────────────────────────────────────────────────────────┐ │
│  │  Python Application                                     │ │
│  │                                                          │ │
│  │  ┌──────────────────────────────────────────────────┐  │ │
│  │  │  TokenManager (TokenRequest API)                  │  │ │
│  │  │                                                    │  │ │
│  │  │  1. Solicita token vía K8s API                   │  │ │
│  │  │  2. Recibe token en respuesta HTTP               │  │ │
│  │  │  3. Almacena en memoria (dict)                   │  │ │
│  │  │  4. Renueva antes de expiración                  │  │ │
│  │  └──────────────────────────────────────────────────┘  │ │
│  │                                                          │ │
│  │  Token: eyJhbGciOiJSUzI1NiIsInR5cCI6IkpXVCJ9...        │ │
│  │  (Solo en RAM, no en disco)                             │ │
│  └────────────────────────────────────────────────────────┘ │
│                          ↓ HTTP Request                     │
│                          ↓ Authorization: Bearer <token>    │
└─────────────────────────────────────────────────────────────┘
                           ↓
┌─────────────────────────────────────────────────────────────┐
│              Kubernetes API Server                           │
│                                                              │
│  POST /api/v1/namespaces/servicea/serviceaccounts/          │
│       service-a-oidc-sa/token                               │
│                                                              │
│  Body: {                                                     │
│    "spec": {                                                 │
│      "audiences": ["custom-audience"],                      │
│      "expirationSeconds": 600                               │
│    }                                                         │
│  }                                                           │
│                                                              │
│  Response: {                                                 │
│    "status": {                                               │
│      "token": "eyJhbGciOiJSUzI1NiIsInR5cCI6IkpXVCJ9...",   │
│      "expirationTimestamp": "2025-01-02T10:10:00Z"         │
│    }                                                         │
│  }                                                           │
└─────────────────────────────────────────────────────────────┘
```

## Archivos Incluidos

### Código Python

- `token_manager_api.py` - TokenManager con TokenRequest API
- `k8s_client.py` - Cliente de Kubernetes API
- `app.py` - Aplicación Flask (sin cambios)
- `service_b_client.py` - Cliente de Service B (sin cambios)
- `config.py` - Configuración actualizada
- `exceptions.py` - Excepciones (sin cambios)
- `requirements.txt` - Dependencias actualizadas

### Kubernetes Manifests

- `k8s/deployment.yaml` - Deployment SIN volumen proyectado
- `k8s/serviceaccount.yaml` - ServiceAccount para OIDC
- `k8s/rbac.yaml` - ClusterRole y ClusterRoleBinding para TokenRequest
- `k8s/configmap.yaml` - ConfigMap actualizado

### Documentación

- `README.md` - Este archivo
- `COMPARISON.md` - Comparación detallada con volumen proyectado
- `MIGRATION.md` - Guía de migración

## Requisitos

### Kubernetes

- Kubernetes 1.20+ (TokenRequest API GA)
- ServiceAccount con permisos para TokenRequest
- RBAC configurado correctamente

### Python

- Python 3.11+
- kubernetes==28.1.0 (cliente oficial de Kubernetes)
- Flask==3.0.0
- requests==2.31.0
- PyJWT==2.8.0

## Configuración

### Variables de Entorno

```bash
# Requeridas
SERVICE_B_URL=https://serviceb.pocarqnube.com
OIDC_AUDIENCE=custom-audience

# Opcionales
LOG_LEVEL=INFO
TOKEN_EXPIRATION_SECONDS=600        # 10 minutos
TOKEN_REFRESH_THRESHOLD=120         # Renovar 2 min antes
HTTP_TIMEOUT=10
PORT=8080
```

### RBAC

```yaml
# ClusterRole para TokenRequest
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: token-requester
rules:
- apiGroups: [""]
  resources: ["serviceaccounts/token"]
  verbs: ["create"]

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
  name: service-a-aws-sa
  namespace: servicea
```

## Despliegue

### Paso 1: Crear RBAC

```bash
kubectl apply -f k8s/rbac.yaml
```

### Paso 2: Build y Push Imagen

```bash
docker build -t 226633502530.dkr.ecr.us-east-1.amazonaws.com/servicea:tokenrequest .
docker push 226633502530.dkr.ecr.us-east-1.amazonaws.com/servicea:tokenrequest
```

### Paso 3: Desplegar

```bash
kubectl apply -f k8s/serviceaccount.yaml
kubectl apply -f k8s/configmap.yaml
kubectl apply -f k8s/deployment.yaml
```

### Paso 4: Verificar

```bash
# Verificar pods
kubectl get pods -n servicea

# Verificar logs
kubectl logs -n servicea -l app=service-a --tail=50

# Verificar que NO hay volumen proyectado
kubectl get pod -n servicea <pod-name> -o yaml | grep -A 10 volumes
# No debe aparecer "projected" con serviceAccountToken
```

## Testing

### Test de Obtención de Token

```bash
kubectl exec -n servicea deployment/service-a -- \
  python -c "
from k8s_client import K8sClient
from token_manager_api import TokenManagerAPI

k8s = K8sClient()
tm = TokenManagerAPI(
    k8s_client=k8s,
    service_account_name='service-a-oidc-sa',
    namespace='servicea',
    audience='custom-audience',
    expiration_seconds=600
)

token = tm.get_token()
print(f'Token obtenido: {token[:50]}...')
print(f'Longitud: {len(token)} caracteres')
"
```

### Test de Renovación

```bash
# Monitorear logs para ver renovaciones
kubectl logs -n servicea -l app=service-a -f | grep "token_refresh"
```

### Test de Llamada a Service B

```bash
kubectl exec -n servicea deployment/service-a -- \
  curl -s http://localhost:8080/call-service-b | jq
```

## Monitoreo

### Métricas Clave

1. **Token Request Latency**
   - Tiempo para obtener token del API server
   - Objetivo: < 100ms

2. **Token Refresh Rate**
   - Frecuencia de renovación
   - Esperado: Cada ~8 minutos (con threshold de 120s)

3. **Token Request Errors**
   - Fallos al solicitar tokens
   - Objetivo: 0 errores

### Logs Importantes

```python
# Token obtenido exitosamente
"Token obtained successfully via TokenRequest API"

# Token renovado
"Token refreshed successfully"

# Error al obtener token
"Failed to obtain token from Kubernetes API"

# Token cerca de expirar
"Token expiring soon, will refresh on next request"
```

## Troubleshooting

### Problema: "Forbidden: User cannot create resource serviceaccounts/token"

**Causa**: Falta RBAC para TokenRequest

**Solución**:
```bash
kubectl apply -f k8s/rbac.yaml
kubectl rollout restart deployment/service-a -n servicea
```

### Problema: "Failed to load kube config"

**Causa**: Aplicación no puede acceder a Kubernetes API

**Solución**:
```python
# Verificar que se usa in-cluster config
from kubernetes import config
config.load_incluster_config()  # No load_kube_config()
```

### Problema: Token expira antes de renovarse

**Causa**: `TOKEN_REFRESH_THRESHOLD` muy bajo

**Solución**:
```yaml
env:
- name: TOKEN_REFRESH_THRESHOLD
  value: "120"  # Renovar 2 minutos antes
```

## Seguridad

### Validación de Implementación

```bash
# 1. Verificar que NO hay volumen proyectado
kubectl get pod -n servicea <pod> -o yaml | grep -c "projected"
# Debe retornar 0

# 2. Verificar que NO hay archivo de token
kubectl exec -n servicea <pod> -- ls -la /var/run/secrets/tokens/
# Debe retornar "No such file or directory"

# 3. Verificar permisos RBAC
kubectl auth can-i create serviceaccounts/token \
  --as=system:serviceaccount:servicea:service-a-aws-sa
# Debe retornar "yes"
```

### Mejores Prácticas

1. **Token Lifetime Corto**
   - Usar 600s (10 min) o menos
   - Renovar frecuentemente

2. **Manejo de Errores Robusto**
   - Retry con backoff exponencial
   - Fallback a token cacheado si API falla

3. **Logging de Auditoría**
   - Log cada solicitud de token
   - Alertar en patrones anormales

4. **Monitoreo Activo**
   - Alertas si token request falla
   - Dashboard de métricas

## Referencias

- [Kubernetes TokenRequest API](https://kubernetes.io/docs/reference/kubernetes-api/authentication-resources/token-request-v1/)
- [Service Account Token Volume Projection](https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/#service-account-token-volume-projection)
- [Python Kubernetes Client](https://github.com/kubernetes-client/python)

---

**Versión**: 1.0  
**Fecha**: 2 de enero de 2025  
**Estado**: Implementación alternativa documentada
