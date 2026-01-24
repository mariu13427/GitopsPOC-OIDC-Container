# Guía de Migración: Volumen Proyectado → TokenRequest API

## Descripción General

Esta guía proporciona instrucciones paso a paso para migrar Service A desde la implementación con volumen proyectado a la implementación con TokenRequest API.

**Tiempo estimado:** 2-3 días  
**Nivel de dificultad:** Medio  
**Riesgo:** Medio (requiere cambios en código y configuración)

## Pre-requisitos

### Conocimientos Requeridos
- Kubernetes RBAC
- Python (Flask, decoradores, async)
- Kubernetes API
- JWT tokens

### Herramientas Necesarias
- kubectl configurado
- Acceso al cluster de Kubernetes
- Permisos para crear ClusterRoles
- Acceso al repositorio de código
- Docker para build de imágenes

### Verificaciones Previas

```bash
# 1. Verificar versión de Kubernetes (requiere 1.20+)
kubectl version --short
# Client Version: v1.28.x
# Server Version: v1.28.x

# 2. Verificar que TokenRequest API está disponible
kubectl api-resources | grep tokenrequest
# tokenrequests    authentication.k8s.io/v1    false    TokenRequest

# 3. Verificar ServiceAccount actual
kubectl get sa -n servicea service-a-sa -o yaml

# 4. Verificar deployment actual
kubectl get deployment -n servicea service-a -o yaml
```

## Fase 1: Preparación (Día 1 - Mañana)

### 1.1 Backup de Configuración Actual

```bash
# Crear directorio de backup
mkdir -p migration-backup/$(date +%Y%m%d)

# Backup de recursos actuales
kubectl get deployment -n servicea service-a -o yaml > migration-backup/$(date +%Y%m%d)/deployment.yaml
kubectl get sa -n servicea service-a-sa -o yaml > migration-backup/$(date +%Y%m%d)/serviceaccount.yaml
kubectl get configmap -n servicea service-a-config -o yaml > migration-backup/$(date +%Y%m%d)/configmap.yaml
kubectl get svc -n servicea service-a -o yaml > migration-backup/$(date +%Y%m%d)/service.yaml
```

### 1.2 Crear RBAC para TokenRequest

```bash
# Aplicar ClusterRole
kubectl apply -f - <<EOF
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: token-requester
rules:
- apiGroups: [""]
  resources: ["serviceaccounts/token"]
  verbs: ["create"]
EOF

# Aplicar ClusterRoleBinding
kubectl apply -f - <<EOF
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
EOF

# Verificar
kubectl get clusterrole token-requester
kubectl get clusterrolebinding service-a-token-requester
```

### 1.3 Crear ServiceAccount Adicional

```bash
# Crear ServiceAccount para OIDC (sin IRSA)
kubectl apply -f - <<EOF
apiVersion: v1
kind: ServiceAccount
metadata:
  name: service-a-oidc-sa
  namespace: servicea
  labels:
    app: service-a
    purpose: oidc-token
EOF

# Renombrar ServiceAccount actual a service-a-aws-sa (si es necesario)
# NOTA: Esto puede requerir recrear el ServiceAccount con IRSA
kubectl get sa -n servicea service-a-sa -o yaml | \
  sed 's/name: service-a-sa/name: service-a-aws-sa/' | \
  kubectl apply -f -

# Verificar
kubectl get sa -n servicea
```

## Fase 2: Desarrollo y Testing (Día 1 - Tarde)

### 2.1 Actualizar Código

```bash
# Clonar o actualizar repositorio
cd /path/to/repo

# Copiar archivos de service-a-tokenrequest a service-a
# O trabajar directamente en service-a-tokenrequest

# Archivos a actualizar:
# - app.py (usar TokenManagerAPI)
# - config.py (agregar configuración de TokenRequest)
# - token_manager_api.py (nuevo)
# - k8s_client.py (nuevo)
# - exceptions.py (agregar TokenRequestError, K8sConfigError)
# - requirements.txt (agregar kubernetes==28.1.0)
```

### 2.2 Build de Nueva Imagen

```bash
# Build de imagen
cd eks-oidc-poc/service-a-tokenrequest
docker build -t 226633502530.dkr.ecr.us-east-1.amazonaws.com/servicea:tokenrequest-v1 .

# Login a ECR
aws ecr get-login-password --region us-east-1 | \
  docker login --username AWS --password-stdin 226633502530.dkr.ecr.us-east-1.amazonaws.com

# Push de imagen
docker push 226633502530.dkr.ecr.us-east-1.amazonaws.com/servicea:tokenrequest-v1

# Verificar
aws ecr describe-images --repository-name servicea --region us-east-1
```

### 2.3 Testing Local (Opcional)

```bash
# Crear cluster local con kind
kind create cluster --name tokenrequest-test

# Desplegar Service A con TokenRequest
kubectl apply -f k8s/

# Port-forward para testing
kubectl port-forward -n servicea svc/service-a 8080:80

# Test endpoints
curl http://localhost:8080/health
curl http://localhost:8080/hello
```

## Fase 3: Despliegue en Staging (Día 2 - Mañana)

### 3.1 Actualizar ConfigMap

```bash
# Actualizar ConfigMap con nuevas variables
kubectl apply -f - <<EOF
apiVersion: v1
kind: ConfigMap
metadata:
  name: service-a-config
  namespace: servicea
  labels:
    app: service-a
    version: tokenrequest
data:
  SERVICE_B_URL: "https://serviceb.pocarqnube.com"
  OIDC_AUDIENCE: "custom-audience"
  OIDC_SERVICE_ACCOUNT_NAME: "service-a-oidc-sa"
  NAMESPACE: "servicea"
  LOG_LEVEL: "INFO"
  TOKEN_EXPIRATION_SECONDS: "600"
  TOKEN_REFRESH_THRESHOLD: "120"
  HTTP_TIMEOUT: "10"
  PORT: "8080"
EOF

# Verificar
kubectl get configmap -n servicea service-a-config -o yaml
```

### 3.2 Actualizar Deployment

```bash
# Actualizar Deployment (remover volumen proyectado)
kubectl apply -f - <<EOF
apiVersion: apps/v1
kind: Deployment
metadata:
  name: service-a
  namespace: servicea
  labels:
    app: service-a
    version: tokenrequest
spec:
  replicas: 2
  selector:
    matchLabels:
      app: service-a
  template:
    metadata:
      labels:
        app: service-a
        version: tokenrequest
    spec:
      serviceAccountName: service-a-aws-sa  # ServiceAccount con IRSA
      securityContext:
        runAsNonRoot: true
        runAsUser: 1000
        fsGroup: 1000
        seccompProfile:
          type: RuntimeDefault
      containers:
      - name: service-a
        image: 226633502530.dkr.ecr.us-east-1.amazonaws.com/servicea:tokenrequest-v1
        ports:
        - containerPort: 8080
          name: http
        envFrom:
        - configMapRef:
            name: service-a-config
        securityContext:
          allowPrivilegeEscalation: false
          readOnlyRootFilesystem: true
          capabilities:
            drop:
            - ALL
        volumeMounts:
        - name: tmp
          mountPath: /tmp
        - name: cache
          mountPath: /home/appuser/.cache
        livenessProbe:
          httpGet:
            path: /health
            port: 8080
          initialDelaySeconds: 10
          periodSeconds: 30
        readinessProbe:
          httpGet:
            path: /health
            port: 8080
          initialDelaySeconds: 5
          periodSeconds: 10
        resources:
          requests:
            memory: "128Mi"
            cpu: "100m"
          limits:
            memory: "256Mi"
            cpu: "200m"
      volumes:
      - name: tmp
        emptyDir: {}
      - name: cache
        emptyDir: {}
      # NOTA: NO hay volumen proyectado aquí
EOF
```

### 3.3 Verificar Despliegue

```bash
# Verificar pods
kubectl get pods -n servicea -l app=service-a

# Verificar logs
kubectl logs -n servicea -l app=service-a --tail=50

# Buscar mensajes clave:
# - "Kubernetes client initialized successfully"
# - "TokenManagerAPI initialized successfully"
# - "Token obtained successfully via TokenRequest API"

# Verificar que NO hay volumen proyectado
kubectl get pod -n servicea <pod-name> -o yaml | grep -A 10 volumes
# No debe aparecer "projected" con serviceAccountToken
```

### 3.4 Testing Funcional

```bash
# Test 1: Health check
kubectl exec -n servicea deployment/service-a -- \
  curl -s http://localhost:8080/health | jq

# Verificar:
# - status: "healthy"
# - checks.k8s_client.status: "healthy"
# - checks.token_manager.status: "healthy"

# Test 2: Hello endpoint
kubectl exec -n servicea deployment/service-a -- \
  curl -s http://localhost:8080/hello | jq

# Verificar:
# - message: "Hello World (TokenRequest API)"
# - token_info.source: "kubernetes_tokenrequest_api"
# - token_info.expires_in: ~600 segundos

# Test 3: Call Service B
kubectl exec -n servicea deployment/service-a -- \
  curl -s http://localhost:8080/call-service-b | jq

# Verificar:
# - status: "success"
# - request_metadata.token_source: "kubernetes_tokenrequest_api"

# Test 4: Verificar renovación de token
# Esperar 8-9 minutos y verificar logs
kubectl logs -n servicea -l app=service-a -f | grep "token_refresh"
# Debe aparecer: "Token refreshed successfully"
```

## Fase 4: Monitoreo y Validación (Día 2 - Tarde)

### 4.1 Configurar Alertas

```bash
# Crear ServiceMonitor para Prometheus (si aplica)
kubectl apply -f - <<EOF
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: service-a-tokenrequest
  namespace: servicea
spec:
  selector:
    matchLabels:
      app: service-a
  endpoints:
  - port: http
    path: /metrics
    interval: 30s
EOF
```

### 4.2 Validación de Seguridad

```bash
# Script de validación
cat > validate-tokenrequest.sh <<'EOF'
#!/bin/bash
set -e

echo "=== Validación de TokenRequest API ==="

# 1. Verificar que NO hay volumen proyectado
echo "1. Verificando ausencia de volumen proyectado..."
POD=$(kubectl get pod -n servicea -l app=service-a -o jsonpath='{.items[0].metadata.name}')
PROJECTED_COUNT=$(kubectl get pod -n servicea $POD -o yaml | grep -c "projected" || true)
if [ "$PROJECTED_COUNT" -eq 0 ]; then
  echo "   ✅ No hay volumen proyectado"
else
  echo "   ❌ FALLO: Volumen proyectado encontrado"
  exit 1
fi

# 2. Verificar que NO hay archivo de token
echo "2. Verificando ausencia de archivo de token..."
kubectl exec -n servicea $POD -- ls -la /var/run/secrets/tokens/ 2>&1 | grep -q "No such file" && \
  echo "   ✅ No hay archivo de token" || \
  echo "   ❌ FALLO: Archivo de token encontrado"

# 3. Verificar RBAC
echo "3. Verificando permisos RBAC..."
kubectl auth can-i create serviceaccounts/token \
  --as=system:serviceaccount:servicea:service-a-aws-sa && \
  echo "   ✅ RBAC configurado correctamente" || \
  echo "   ❌ FALLO: RBAC no configurado"

# 4. Verificar health endpoint
echo "4. Verificando health endpoint..."
HEALTH=$(kubectl exec -n servicea $POD -- curl -s http://localhost:8080/health)
echo "$HEALTH" | jq -e '.status == "healthy"' > /dev/null && \
  echo "   ✅ Health check OK" || \
  echo "   ❌ FALLO: Health check failed"

# 5. Verificar token source
echo "5. Verificando token source..."
HELLO=$(kubectl exec -n servicea $POD -- curl -s http://localhost:8080/hello)
echo "$HELLO" | jq -e '.token_info.source == "kubernetes_tokenrequest_api"' > /dev/null && \
  echo "   ✅ Token source correcto" || \
  echo "   ❌ FALLO: Token source incorrecto"

echo ""
echo "=== Validación completada ==="
EOF

chmod +x validate-tokenrequest.sh
./validate-tokenrequest.sh
```

### 4.3 Pruebas de Carga

```bash
# Instalar hey (HTTP load generator)
# macOS: brew install hey
# Linux: go install github.com/rakyll/hey@latest

# Port-forward
kubectl port-forward -n servicea svc/service-a 8080:80 &

# Prueba de carga
hey -n 1000 -c 10 -m GET http://localhost:8080/hello

# Verificar:
# - Success rate: 100%
# - Average latency: < 100ms
# - No errores en logs

# Detener port-forward
pkill -f "port-forward.*service-a"
```

## Fase 5: Despliegue en Producción (Día 3)

### 5.1 Estrategia de Despliegue: Canary

```bash
# Crear deployment canary (10% del tráfico)
kubectl apply -f - <<EOF
apiVersion: apps/v1
kind: Deployment
metadata:
  name: service-a-canary
  namespace: servicea
spec:
  replicas: 1  # 10% del tráfico (1 de 10 pods)
  selector:
    matchLabels:
      app: service-a
      version: tokenrequest
  template:
    # ... mismo spec que deployment principal ...
EOF

# Monitorear por 1 hora
kubectl logs -n servicea -l version=tokenrequest -f

# Si todo OK, escalar canary y reducir original
kubectl scale deployment service-a -n servicea --replicas=5
kubectl scale deployment service-a-canary -n servicea --replicas=5

# Monitorear por 2 horas más

# Si todo OK, migrar completamente
kubectl delete deployment service-a -n servicea
kubectl apply -f k8s/deployment.yaml  # Deployment con TokenRequest
```

### 5.2 Rollback Plan

```bash
# Si algo falla, rollback inmediato:

# 1. Restaurar deployment original
kubectl apply -f migration-backup/$(date +%Y%m%d)/deployment.yaml

# 2. Verificar pods
kubectl get pods -n servicea -l app=service-a

# 3. Verificar funcionalidad
kubectl exec -n servicea deployment/service-a -- \
  curl -s http://localhost:8080/health

# 4. Eliminar recursos de TokenRequest (opcional)
kubectl delete clusterrolebinding service-a-token-requester
kubectl delete clusterrole token-requester
kubectl delete sa -n servicea service-a-oidc-sa
```

## Fase 6: Post-Migración

### 6.1 Limpieza

```bash
# Eliminar recursos antiguos (después de 1 semana en producción)
kubectl delete deployment service-a-canary -n servicea  # Si existe

# Eliminar imágenes antiguas de ECR
aws ecr batch-delete-image \
  --repository-name servicea \
  --region us-east-1 \
  --image-ids imageTag=old-version
```

### 6.2 Documentación

```bash
# Actualizar documentación
# - README.md
# - Runbooks
# - Diagramas de arquitectura
# - Procedimientos de troubleshooting
```

### 6.3 Training

- Capacitar al equipo en:
  - TokenRequest API
  - Troubleshooting de RBAC
  - Monitoreo de renovación de tokens
  - Procedimientos de rollback

## Troubleshooting

### Problema: "Forbidden: User cannot create resource serviceaccounts/token"

**Causa:** RBAC no configurado correctamente

**Solución:**
```bash
# Verificar ClusterRoleBinding
kubectl get clusterrolebinding service-a-token-requester -o yaml

# Verificar que el subject es correcto
# subjects:
# - kind: ServiceAccount
#   name: service-a-aws-sa  # Debe coincidir con serviceAccountName del pod
#   namespace: servicea

# Re-aplicar si es necesario
kubectl apply -f k8s/rbac.yaml
kubectl rollout restart deployment/service-a -n servicea
```

### Problema: "Failed to load kube config"

**Causa:** Aplicación no puede acceder a Kubernetes API

**Solución:**
```bash
# Verificar que el pod tiene acceso al API server
kubectl exec -n servicea <pod> -- \
  curl -k https://kubernetes.default.svc/api/v1/namespaces/servicea

# Verificar ServiceAccount token
kubectl exec -n servicea <pod> -- \
  cat /var/run/secrets/kubernetes.io/serviceaccount/token

# Verificar que se usa in-cluster config en código
# k8s_client.py debe tener:
# config.load_incluster_config()  # NO load_kube_config()
```

### Problema: Token expira antes de renovarse

**Causa:** TOKEN_REFRESH_THRESHOLD muy bajo

**Solución:**
```bash
# Actualizar ConfigMap
kubectl patch configmap service-a-config -n servicea \
  --type merge \
  -p '{"data":{"TOKEN_REFRESH_THRESHOLD":"120"}}'

# Reiniciar pods
kubectl rollout restart deployment/service-a -n servicea
```

## Checklist de Migración

- [ ] Backup de configuración actual
- [ ] RBAC creado (ClusterRole + ClusterRoleBinding)
- [ ] ServiceAccount adicional creado (service-a-oidc-sa)
- [ ] Código actualizado y testeado localmente
- [ ] Imagen Docker buildeada y pusheada
- [ ] ConfigMap actualizado
- [ ] Deployment actualizado (sin volumen proyectado)
- [ ] Testing funcional completo
- [ ] Validación de seguridad
- [ ] Pruebas de carga
- [ ] Despliegue canary en producción
- [ ] Monitoreo por 24 horas
- [ ] Migración completa
- [ ] Limpieza de recursos antiguos
- [ ] Documentación actualizada
- [ ] Training del equipo

## Contactos

- **Equipo de Seguridad:** security@example.com
- **Equipo de Plataforma:** platform@example.com
- **On-call:** oncall@example.com

---

**Versión:** 1.0  
**Fecha:** 2 de enero de 2025  
**Última actualización:** 2 de enero de 2025
