# Guía de Implementación de Seguridad

## Implementación Paso a Paso: Separación de ServiceAccounts

### Problema Actual
```yaml
# ❌ INSEGURO: Un ServiceAccount para todo
apiVersion: v1
kind: ServiceAccount
metadata:
  name: service-a-sa
  annotations:
    eks.amazonaws.com/role-arn: arn:aws:iam::ACCOUNT:role/ServiceARole
---
volumes:
- name: oidc-token
  projected:
    sources:
    - serviceAccountToken:
        audience: "custom-audience"
        path: oidc-token
```

**Riesgo**: Token OIDC comprometido = Acceso a AWS

### Solución Recomendada

#### Paso 1: Crear ServiceAccounts Separados

```yaml
# ServiceAccount SOLO para comunicación OIDC service-to-service
apiVersion: v1
kind: ServiceAccount
metadata:
  name: service-a-oidc-sa
  namespace: servicea
  labels:
    app: service-a
    purpose: oidc-authentication
# NO tiene annotations de IRSA
---
# ServiceAccount SOLO para acceso a recursos AWS
apiVersion: v1
kind: ServiceAccount
metadata:
  name: service-a-aws-sa
  namespace: servicea
  labels:
    app: service-a
    purpose: aws-access
  annotations:
    eks.amazonaws.com/role-arn: arn:aws:iam::226633502530:role/ServiceARole
```

#### Paso 2: Modificar Deployment

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: service-a
  namespace: servicea
spec:
  template:
    spec:
      # Usar ServiceAccount de AWS como principal
      serviceAccountName: service-a-aws-sa
      
      volumes:
      # Token OIDC proyectado desde ServiceAccount dedicado
      - name: oidc-token
        projected:
          sources:
          - serviceAccountToken:
              audience: "custom-audience"
              path: oidc-token
              expirationSeconds: 600  # 10 minutos
```



#### Paso 3: Configurar RBAC para Token Projection

```yaml
# ClusterRole para permitir token projection
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: token-projector
rules:
- apiGroups: [""]
  resources: ["serviceaccounts/token"]
  verbs: ["create"]
---
# ClusterRoleBinding para service-a-aws-sa
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRoleBinding
metadata:
  name: service-a-token-projector
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: token-projector
subjects:
- kind: ServiceAccount
  name: service-a-aws-sa
  namespace: servicea
```

#### Paso 4: Actualizar IAM Trust Policy

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Federated": "arn:aws:iam::226633502530:oidc-provider/oidc.eks.us-east-1.amazonaws.com/id/0E7ED1F165100FA561091B93CACAAA2C"
      },
      "Action": "sts:AssumeRoleWithWebIdentity",
      "Condition": {
        "StringEquals": {
          "oidc.eks.us-east-1.amazonaws.com/id/0E7ED1F165100FA561091B93CACAAA2C:aud": "sts.amazonaws.com",
          "oidc.eks.us-east-1.amazonaws.com/id/0E7ED1F165100FA561091B93CACAAA2C:sub": "system:serviceaccount:servicea:service-a-aws-sa"
        }
      }
    }
  ]
}
```

**Nota**: El `sub` ahora apunta a `service-a-aws-sa`, no `service-a-oidc-sa`

#### Paso 5: Validación

```bash
# 1. Verificar que token OIDC NO puede acceder AWS
kubectl exec -n servicea deployment/service-a -- sh -c '
  TOKEN=$(cat /var/run/secrets/tokens/oidc-token)
  echo "Token OIDC audience:"
  echo $TOKEN | cut -d. -f2 | base64 -d | jq .aud
'
# Debe mostrar: ["custom-audience"]

# 2. Verificar que token AWS SÍ puede acceder AWS
kubectl exec -n servicea deployment/service-a -- sh -c '
  TOKEN=$(cat /var/run/secrets/kubernetes.io/serviceaccount/token)
  echo "Token AWS audience:"
  echo $TOKEN | cut -d. -f2 | base64 -d | jq .aud
'
# Debe mostrar: ["sts.amazonaws.com"]

# 3. Probar acceso a Service B con token OIDC
kubectl exec -n servicea deployment/service-a -- sh -c '
  TOKEN=$(cat /var/run/secrets/tokens/oidc-token)
  curl -H "Authorization: Bearer $TOKEN" http://service-b.serviceb.svc.cluster.local/api/endpoint
'
# Debe funcionar ✅

# 4. Intentar usar token OIDC para AWS (debe fallar)
TOKEN=$(kubectl exec -n servicea deployment/service-a -- cat /var/run/secrets/tokens/oidc-token)
aws sts assume-role-with-web-identity \
  --role-arn arn:aws:iam::226633502530:role/ServiceARole \
  --web-identity-token $TOKEN \
  --role-session-name test
# Debe fallar con: "Incorrect token audience" ✅
```



---

## Implementación: mTLS con Istio

### Paso 1: Habilitar mTLS STRICT

```yaml
# PeerAuthentication global para namespace
apiVersion: security.istio.io/v1beta1
kind: PeerAuthentication
metadata:
  name: default
  namespace: serviceb
spec:
  mtls:
    mode: STRICT
---
# PeerAuthentication para Service A
apiVersion: security.istio.io/v1beta1
kind: PeerAuthentication
metadata:
  name: default
  namespace: servicea
spec:
  mtls:
    mode: STRICT
```

### Paso 2: Configurar DestinationRule

```yaml
# DestinationRule para Service B
apiVersion: networking.istio.io/v1beta1
kind: DestinationRule
metadata:
  name: service-b-mtls
  namespace: servicea
spec:
  host: service-b.serviceb.svc.cluster.local
  trafficPolicy:
    tls:
      mode: ISTIO_MUTUAL  # Usar certificados de Istio
```

### Paso 3: Validación

```bash
# Verificar que mTLS está activo
istioctl x describe pod -n serviceb $(kubectl get pod -n serviceb -l app=service-b -o jsonpath='{.items[0].metadata.name}')

# Buscar en output:
# "Effective PeerAuthentication: STRICT"
# "TLS Mode: ISTIO_MUTUAL"

# Verificar certificados
kubectl exec -n serviceb deployment/service-b -c istio-proxy -- \
  openssl s_client -connect service-b:8080 -showcerts
```

---

## Implementación: Rate Limiting

### Opción 1: Local Rate Limit (Recomendado para POC)

```yaml
apiVersion: networking.istio.io/v1alpha3
kind: EnvoyFilter
metadata:
  name: service-b-local-ratelimit
  namespace: serviceb
spec:
  workloadSelector:
    labels:
      app: service-b
  configPatches:
  - applyTo: HTTP_FILTER
    match:
      context: SIDECAR_INBOUND
      listener:
        filterChain:
          filter:
            name: "envoy.filters.network.http_connection_manager"
            subFilter:
              name: "envoy.filters.http.router"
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
          filter_enabled:
            runtime_key: local_rate_limit_enabled
            default_value:
              numerator: 100
              denominator: HUNDRED
          filter_enforced:
            runtime_key: local_rate_limit_enforced
            default_value:
              numerator: 100
              denominator: HUNDRED
          response_headers_to_add:
          - append: false
            header:
              key: x-local-rate-limit
              value: 'true'
```

### Opción 2: Global Rate Limit (Producción)

Requiere Redis y rate limit service. Ver [Istio Rate Limiting](https://istio.io/latest/docs/tasks/policy-enforcement/rate-limit/)

### Validación

```bash
# Probar rate limit
for i in {1..150}; do
  curl -s -o /dev/null -w "%{http_code}\n" \
    -H "Authorization: Bearer $TOKEN" \
    http://service-b.serviceb.svc.cluster.local/api/endpoint
done

# Primeros 100: 200 OK
# Siguientes 50: 429 Too Many Requests
```



---

## Implementación: Network Policies

### Network Policy para Service B

```yaml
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
  - Egress
  
  ingress:
  # Regla 1: Permitir desde Service A
  - from:
    - namespaceSelector:
        matchLabels:
          kubernetes.io/metadata.name: servicea
      podSelector:
        matchLabels:
          app: service-a
    ports:
    - protocol: TCP
      port: 8080
  
  # Regla 2: Permitir healthchecks desde ALB
  - from:
    - namespaceSelector:
        matchLabels:
          kubernetes.io/metadata.name: kube-system
    ports:
    - protocol: TCP
      port: 8080
  
  # Regla 3: Permitir desde Istio control plane
  - from:
    - namespaceSelector:
        matchLabels:
          kubernetes.io/metadata.name: istio-system
    ports:
    - protocol: TCP
      port: 15012  # Istio XDS
  
  egress:
  # Permitir DNS
  - to:
    - namespaceSelector:
        matchLabels:
          kubernetes.io/metadata.name: kube-system
    ports:
    - protocol: UDP
      port: 53
  
  # Permitir Istio control plane
  - to:
    - namespaceSelector:
        matchLabels:
          kubernetes.io/metadata.name: istio-system
    ports:
    - protocol: TCP
      port: 15012
```

### Network Policy para Service A

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: service-a-netpol
  namespace: servicea
spec:
  podSelector:
    matchLabels:
      app: service-a
  policyTypes:
  - Ingress
  - Egress
  
  ingress:
  # Permitir desde ALB
  - from:
    - namespaceSelector:
        matchLabels:
          kubernetes.io/metadata.name: kube-system
    ports:
    - protocol: TCP
      port: 8080
  
  # Permitir desde Istio
  - from:
    - namespaceSelector:
        matchLabels:
          kubernetes.io/metadata.name: istio-system
    ports:
    - protocol: TCP
      port: 15012
  
  egress:
  # Permitir DNS
  - to:
    - namespaceSelector:
        matchLabels:
          kubernetes.io/metadata.name: kube-system
    ports:
    - protocol: UDP
      port: 53
  
  # Permitir Service B
  - to:
    - namespaceSelector:
        matchLabels:
          kubernetes.io/metadata.name: serviceb
      podSelector:
        matchLabels:
          app: service-b
    ports:
    - protocol: TCP
      port: 8080
  
  # Permitir Istio control plane
  - to:
    - namespaceSelector:
        matchLabels:
          kubernetes.io/metadata.name: istio-system
    ports:
    - protocol: TCP
      port: 15012
  
  # Permitir AWS APIs (para IRSA)
  - to:
    - namespaceSelector: {}
    ports:
    - protocol: TCP
      port: 443
```

### Validación

```bash
# 1. Etiquetar namespaces
kubectl label namespace servicea kubernetes.io/metadata.name=servicea
kubectl label namespace serviceb kubernetes.io/metadata.name=serviceb
kubectl label namespace kube-system kubernetes.io/metadata.name=kube-system
kubectl label namespace istio-system kubernetes.io/metadata.name=istio-system

# 2. Aplicar policies
kubectl apply -f service-a-netpol.yaml
kubectl apply -f service-b-netpol.yaml

# 3. Probar conectividad permitida
kubectl exec -n servicea deployment/service-a -- \
  curl -s http://service-b.serviceb.svc.cluster.local/health
# Debe funcionar ✅

# 4. Probar conectividad bloqueada (desde otro namespace)
kubectl run test --image=curlimages/curl -it --rm -- \
  curl -s http://service-b.serviceb.svc.cluster.local/health
# Debe timeout ✅
```



---

## Implementación: Logging y Auditoría

### Paso 1: Configurar Istio Access Logging

```yaml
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
      expression: |
        response.code >= 400 || 
        request.headers['authorization'] == '' ||
        connection.mtls == false
```

### Paso 2: Enviar Logs a CloudWatch

```yaml
# Fluent Bit DaemonSet para enviar logs
apiVersion: v1
kind: ConfigMap
metadata:
  name: fluent-bit-config
  namespace: amazon-cloudwatch
data:
  fluent-bit.conf: |
    [SERVICE]
        Flush         5
        Log_Level     info
        Daemon        off
    
    [INPUT]
        Name              tail
        Path              /var/log/containers/*serviceb*.log
        Parser            docker
        Tag               serviceb.*
        Refresh_Interval  5
    
    [FILTER]
        Name                kubernetes
        Match               serviceb.*
        Kube_URL            https://kubernetes.default.svc:443
        Kube_CA_File        /var/run/secrets/kubernetes.io/serviceaccount/ca.crt
        Kube_Token_File     /var/run/secrets/kubernetes.io/serviceaccount/token
    
    [FILTER]
        Name    grep
        Match   serviceb.*
        Regex   log (401|403|429|5[0-9]{2})
    
    [OUTPUT]
        Name                cloudwatch_logs
        Match               serviceb.*
        region              us-east-1
        log_group_name      /eks/serviceb/security
        log_stream_prefix   pod-
        auto_create_group   true
```

### Paso 3: Crear CloudWatch Alarms

```bash
# Alarma para múltiples 403
aws cloudwatch put-metric-alarm \
  --alarm-name serviceb-multiple-403 \
  --alarm-description "Multiple 403 Forbidden responses" \
  --metric-name 403Count \
  --namespace EKS/ServiceB \
  --statistic Sum \
  --period 300 \
  --evaluation-periods 1 \
  --threshold 10 \
  --comparison-operator GreaterThanThreshold \
  --alarm-actions arn:aws:sns:us-east-1:ACCOUNT:security-alerts

# Alarma para spike de requests
aws cloudwatch put-metric-alarm \
  --alarm-name serviceb-request-spike \
  --alarm-description "Unusual spike in requests" \
  --metric-name RequestCount \
  --namespace EKS/ServiceB \
  --statistic Sum \
  --period 60 \
  --evaluation-periods 2 \
  --threshold 1000 \
  --comparison-operator GreaterThanThreshold \
  --alarm-actions arn:aws:sns:us-east-1:ACCOUNT:security-alerts
```

### Paso 4: Dashboard de Seguridad

```json
{
  "widgets": [
    {
      "type": "metric",
      "properties": {
        "metrics": [
          [ "EKS/ServiceB", "401Count", { "stat": "Sum", "label": "Unauthorized" } ],
          [ ".", "403Count", { "stat": "Sum", "label": "Forbidden" } ],
          [ ".", "429Count", { "stat": "Sum", "label": "Rate Limited" } ]
        ],
        "period": 300,
        "stat": "Sum",
        "region": "us-east-1",
        "title": "Security Events",
        "yAxis": {
          "left": {
            "min": 0
          }
        }
      }
    },
    {
      "type": "log",
      "properties": {
        "query": "SOURCE '/eks/serviceb/security'\n| fields @timestamp, kubernetes.pod_name, log\n| filter log like /403/\n| sort @timestamp desc\n| limit 20",
        "region": "us-east-1",
        "title": "Recent 403 Forbidden"
      }
    }
  ]
}
```



---

## Implementación: Pod Security Standards

### Paso 1: Configurar Pod Security Admission

```yaml
# Namespace con Pod Security Standards
apiVersion: v1
kind: Namespace
metadata:
  name: servicea
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/warn: restricted
---
apiVersion: v1
kind: Namespace
metadata:
  name: serviceb
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/warn: restricted
```

### Paso 2: Actualizar Deployments

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: service-a
  namespace: servicea
spec:
  template:
    spec:
      # Security Context a nivel de Pod
      securityContext:
        runAsNonRoot: true
        runAsUser: 1000
        fsGroup: 1000
        seccompProfile:
          type: RuntimeDefault
      
      containers:
      - name: service-a
        image: 226633502530.dkr.ecr.us-east-1.amazonaws.com/servicea:latest
        
        # Security Context a nivel de Container
        securityContext:
          allowPrivilegeEscalation: false
          readOnlyRootFilesystem: true
          runAsNonRoot: true
          runAsUser: 1000
          capabilities:
            drop:
            - ALL
        
        # Volumen temporal para escritura
        volumeMounts:
        - name: tmp
          mountPath: /tmp
        - name: oidc-token
          mountPath: /var/run/secrets/tokens
          readOnly: true
      
      volumes:
      - name: tmp
        emptyDir: {}
      - name: oidc-token
        projected:
          sources:
          - serviceAccountToken:
              audience: "custom-audience"
              path: oidc-token
              expirationSeconds: 600
```

### Paso 3: Actualizar Dockerfile

```dockerfile
# Usar imagen base minimal
FROM python:3.11-slim

# Crear usuario no-root
RUN groupadd -r appuser && useradd -r -g appuser -u 1000 appuser

# Copiar aplicación
WORKDIR /app
COPY --chown=appuser:appuser . .

# Instalar dependencias
RUN pip install --no-cache-dir -r requirements.txt

# Cambiar a usuario no-root
USER 1000

# Exponer puerto
EXPOSE 8080

# Comando
CMD ["python", "app.py"]
```

### Validación

```bash
# Verificar que pods cumplen restricted profile
kubectl label namespace servicea pod-security.kubernetes.io/enforce=restricted
kubectl label namespace serviceb pod-security.kubernetes.io/enforce=restricted

# Intentar desplegar pod inseguro (debe fallar)
kubectl run test --image=nginx --privileged=true -n servicea
# Error: pods "test" is forbidden: violates PodSecurity "restricted:latest"

# Verificar security context de pods existentes
kubectl get pod -n servicea -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{.spec.securityContext}{"\n"}{end}'
```

---

## Scripts de Validación de Seguridad

### Script 1: Validar Separación de Identidades

```bash
#!/bin/bash
# validate-identity-separation.sh

echo "=== Validando Separación de Identidades ==="

# 1. Verificar ServiceAccounts
echo "1. Verificando ServiceAccounts..."
kubectl get sa -n servicea service-a-oidc-sa -o yaml | grep -q "eks.amazonaws.com/role-arn"
if [ $? -eq 0 ]; then
  echo "❌ FAIL: service-a-oidc-sa tiene annotation IRSA"
  exit 1
else
  echo "✅ PASS: service-a-oidc-sa sin IRSA"
fi

kubectl get sa -n servicea service-a-aws-sa -o yaml | grep -q "eks.amazonaws.com/role-arn"
if [ $? -eq 0 ]; then
  echo "✅ PASS: service-a-aws-sa tiene IRSA"
else
  echo "❌ FAIL: service-a-aws-sa sin annotation IRSA"
  exit 1
fi

# 2. Verificar token OIDC audience
echo "2. Verificando audience de token OIDC..."
POD=$(kubectl get pod -n servicea -l app=service-a -o jsonpath='{.items[0].metadata.name}')
OIDC_AUD=$(kubectl exec -n servicea $POD -- cat /var/run/secrets/tokens/oidc-token | cut -d. -f2 | base64 -d | jq -r '.aud[0]')

if [ "$OIDC_AUD" == "custom-audience" ]; then
  echo "✅ PASS: Token OIDC tiene audience correcta"
else
  echo "❌ FAIL: Token OIDC audience incorrecta: $OIDC_AUD"
  exit 1
fi

# 3. Intentar usar token OIDC para AWS (debe fallar)
echo "3. Verificando que token OIDC no puede acceder AWS..."
TOKEN=$(kubectl exec -n servicea $POD -- cat /var/run/secrets/tokens/oidc-token)
aws sts assume-role-with-web-identity \
  --role-arn arn:aws:iam::226633502530:role/ServiceARole \
  --web-identity-token $TOKEN \
  --role-session-name test 2>&1 | grep -q "Incorrect token audience"

if [ $? -eq 0 ]; then
  echo "✅ PASS: Token OIDC rechazado por AWS"
else
  echo "❌ FAIL: Token OIDC aceptado por AWS (CRÍTICO)"
  exit 1
fi

echo ""
echo "=== ✅ Todas las validaciones pasaron ==="
```



### Script 2: Validar Configuración de Seguridad

```bash
#!/bin/bash
# validate-security-config.sh

echo "=== Validando Configuración de Seguridad ==="

ERRORS=0

# 1. Verificar mTLS
echo "1. Verificando mTLS..."
kubectl get peerauthentication -n serviceb default -o yaml | grep -q "mode: STRICT"
if [ $? -eq 0 ]; then
  echo "✅ PASS: mTLS STRICT habilitado en serviceb"
else
  echo "⚠️  WARN: mTLS no configurado en serviceb"
  ERRORS=$((ERRORS+1))
fi

# 2. Verificar Network Policies
echo "2. Verificando Network Policies..."
kubectl get networkpolicy -n serviceb service-b-netpol &>/dev/null
if [ $? -eq 0 ]; then
  echo "✅ PASS: Network Policy existe para Service B"
else
  echo "⚠️  WARN: Network Policy no configurada para Service B"
  ERRORS=$((ERRORS+1))
fi

# 3. Verificar Rate Limiting
echo "3. Verificando Rate Limiting..."
kubectl get envoyfilter -n serviceb service-b-local-ratelimit &>/dev/null
if [ $? -eq 0 ]; then
  echo "✅ PASS: Rate limiting configurado"
else
  echo "⚠️  WARN: Rate limiting no configurado"
  ERRORS=$((ERRORS+1))
fi

# 4. Verificar Pod Security Context
echo "4. Verificando Pod Security Context..."
POD=$(kubectl get pod -n servicea -l app=service-a -o jsonpath='{.items[0].metadata.name}')
kubectl get pod -n servicea $POD -o yaml | grep -q "runAsNonRoot: true"
if [ $? -eq 0 ]; then
  echo "✅ PASS: Pod ejecuta como non-root"
else
  echo "❌ FAIL: Pod ejecuta como root"
  ERRORS=$((ERRORS+1))
fi

# 5. Verificar token lifetime
echo "5. Verificando token lifetime..."
TOKEN_EXP=$(kubectl exec -n servicea $POD -- cat /var/run/secrets/tokens/oidc-token | cut -d. -f2 | base64 -d | jq -r '.exp')
TOKEN_IAT=$(kubectl exec -n servicea $POD -- cat /var/run/secrets/tokens/oidc-token | cut -d. -f2 | base64 -d | jq -r '.iat')
LIFETIME=$((TOKEN_EXP - TOKEN_IAT))

if [ $LIFETIME -le 900 ]; then
  echo "✅ PASS: Token lifetime ≤ 15 minutos ($LIFETIME segundos)"
else
  echo "⚠️  WARN: Token lifetime > 15 minutos ($LIFETIME segundos)"
  ERRORS=$((ERRORS+1))
fi

# 6. Verificar Istio sidecar injection
echo "6. Verificando Istio sidecar..."
kubectl get namespace serviceb -o yaml | grep -q "istio-injection: enabled"
if [ $? -eq 0 ]; then
  echo "✅ PASS: Istio injection habilitado en serviceb"
else
  echo "❌ FAIL: Istio injection no habilitado"
  ERRORS=$((ERRORS+1))
fi

# 7. Verificar AuthorizationPolicy
echo "7. Verificando AuthorizationPolicy..."
kubectl get authorizationpolicy -n serviceb service-b-require-jwt -o yaml | grep -q "requestPrincipals"
if [ $? -eq 0 ]; then
  echo "✅ PASS: AuthorizationPolicy configurada"
else
  echo "❌ FAIL: AuthorizationPolicy no configurada"
  ERRORS=$((ERRORS+1))
fi

echo ""
if [ $ERRORS -eq 0 ]; then
  echo "=== ✅ Todas las validaciones pasaron ==="
  exit 0
else
  echo "=== ⚠️  $ERRORS validaciones fallaron ==="
  exit 1
fi
```

### Script 3: Test de Penetración Básico

```bash
#!/bin/bash
# basic-pentest.sh

echo "=== Test de Penetración Básico ==="

SERVICE_B_URL="http://service-b.serviceb.svc.cluster.local"
POD=$(kubectl get pod -n servicea -l app=service-a -o jsonpath='{.items[0].metadata.name}')

# 1. Test: Acceso sin token (debe fallar con 403)
echo "1. Test: Acceso sin token..."
RESPONSE=$(kubectl exec -n servicea $POD -- curl -s -o /dev/null -w "%{http_code}" $SERVICE_B_URL/api/endpoint)
if [ "$RESPONSE" == "403" ]; then
  echo "✅ PASS: Acceso sin token rechazado (403)"
else
  echo "❌ FAIL: Acceso sin token permitido (código: $RESPONSE)"
fi

# 2. Test: Token expirado (simular)
echo "2. Test: Token inválido..."
INVALID_TOKEN="eyJhbGciOiJSUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.invalid"
RESPONSE=$(kubectl exec -n servicea $POD -- curl -s -o /dev/null -w "%{http_code}" -H "Authorization: Bearer $INVALID_TOKEN" $SERVICE_B_URL/api/endpoint)
if [ "$RESPONSE" == "401" ] || [ "$RESPONSE" == "403" ]; then
  echo "✅ PASS: Token inválido rechazado ($RESPONSE)"
else
  echo "❌ FAIL: Token inválido aceptado (código: $RESPONSE)"
fi

# 3. Test: Token válido (debe funcionar)
echo "3. Test: Token válido..."
TOKEN=$(kubectl exec -n servicea $POD -- cat /var/run/secrets/tokens/oidc-token)
RESPONSE=$(kubectl exec -n servicea $POD -- curl -s -o /dev/null -w "%{http_code}" -H "Authorization: Bearer $TOKEN" $SERVICE_B_URL/api/endpoint)
if [ "$RESPONSE" == "200" ]; then
  echo "✅ PASS: Token válido aceptado (200)"
else
  echo "❌ FAIL: Token válido rechazado (código: $RESPONSE)"
fi

# 4. Test: Rate limiting
echo "4. Test: Rate limiting..."
RATE_LIMITED=0
for i in {1..150}; do
  RESPONSE=$(kubectl exec -n servicea $POD -- curl -s -o /dev/null -w "%{http_code}" -H "Authorization: Bearer $TOKEN" $SERVICE_B_URL/api/endpoint)
  if [ "$RESPONSE" == "429" ]; then
    RATE_LIMITED=1
    break
  fi
done

if [ $RATE_LIMITED -eq 1 ]; then
  echo "✅ PASS: Rate limiting activo (429 después de múltiples requests)"
else
  echo "⚠️  WARN: Rate limiting no detectado"
fi

# 5. Test: Healthcheck público
echo "5. Test: Healthcheck público..."
RESPONSE=$(kubectl exec -n servicea $POD -- curl -s -o /dev/null -w "%{http_code}" $SERVICE_B_URL/health)
if [ "$RESPONSE" == "200" ]; then
  echo "✅ PASS: Healthcheck accesible sin token (200)"
else
  echo "❌ FAIL: Healthcheck no accesible (código: $RESPONSE)"
fi

echo ""
echo "=== Test de Penetración Completado ==="
```

---

## Checklist de Implementación

### Pre-Producción

- [ ] ServiceAccounts separados implementados
- [ ] Token lifetime reducido a ≤ 15 minutos
- [ ] mTLS STRICT habilitado
- [ ] Network Policies aplicadas
- [ ] Rate limiting configurado
- [ ] Logging centralizado activo
- [ ] CloudWatch Alarms configuradas
- [ ] Pod Security Standards enforced
- [ ] Scripts de validación ejecutados exitosamente
- [ ] Test de penetración básico pasado
- [ ] Documentación actualizada
- [ ] Runbook de respuesta a incidentes creado

### Post-Despliegue

- [ ] Monitoreo activo por 24 horas
- [ ] Revisión de logs de seguridad
- [ ] Validación de métricas
- [ ] Pruebas de carga completadas
- [ ] Equipo entrenado en respuesta a incidentes

---

**Documento creado**: 2025-01-02  
**Versión**: 1.0  
**Próxima revisión**: Después de implementación en producción
