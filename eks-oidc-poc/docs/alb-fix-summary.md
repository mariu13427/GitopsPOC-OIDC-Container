# Resumen: Solución del Problema del ALB para Service-B

## Problema Original
El Application Load Balancer (ALB) no se estaba creando para el ingress de service-b, y cuando se creó, los targets permanecían en estado "unhealthy".

## Problemas Identificados y Soluciones

### 1. ❌ Atributo Inválido en Target Group
**Error**: `Target group attribute key 'idle_timeout.timeout_seconds' is not recognized`

**Causa**: El atributo `idle_timeout.timeout_seconds` es del Load Balancer, no del Target Group.

**Solución**: Separar los atributos correctamente:
```yaml
alb.ingress.kubernetes.io/load-balancer-attributes: idle_timeout.timeout_seconds=60
alb.ingress.kubernetes.io/target-group-attributes: deregistration_delay.timeout_seconds=30
```

### 2. ❌ Puerto Incorrecto para Healthcheck
**Error**: Targets en estado "unhealthy" con "Target.Timeout"

**Causa**: Con `target-type: ip`, el ALB se conecta directamente a los pods (puerto 8080), no al Service (puerto 80). El healthcheck estaba intentando conectarse al puerto 80 en lugar del 8080.

**Solución**: Especificar el puerto correcto del pod:
```yaml
alb.ingress.kubernetes.io/healthcheck-port: '8080'
```

### 3. ✅ Política de Autorización de Istio
**Problema Potencial**: La AuthorizationPolicy bloqueaba todas las peticiones sin JWT, incluyendo healthchecks del ALB.

**Solución**: Agregar excepción para el endpoint `/health`:
```yaml
rules:
  # Regla 1: Permitir healthchecks sin autenticación
  - to:
    - operation:
        paths: ["/health"]
        methods: ["GET"]
  
  # Regla 2: Requerir JWT para otros endpoints
  - from:
    - source:
        requestPrincipals: [...]
```

## Configuración Final del Ingress

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: serviceb-ingress
  namespace: serviceb
  annotations:
    kubernetes.io/ingress.class: alb
    alb.ingress.kubernetes.io/group.name: shared-alb
    alb.ingress.kubernetes.io/listen-ports: '[{"HTTP":80},{"HTTPS":443}]'
    alb.ingress.kubernetes.io/certificate-arn: arn:aws:acm:us-east-1:226633502530:certificate/0e45984d-048a-47bd-aa74-5cecb784971a
    alb.ingress.kubernetes.io/ssl-redirect: '443'
    alb.ingress.kubernetes.io/scheme: internet-facing
    alb.ingress.kubernetes.io/subnets: subnet-0e55df4e13b031093,subnet-0e8832471c478e2c9,subnet-02d2237fa444d93ad
    alb.ingress.kubernetes.io/tags: Environment=production,Service=serviceb
    alb.ingress.kubernetes.io/target-type: ip
    alb.ingress.kubernetes.io/healthcheck-port: '8080'  # ← CRÍTICO: Puerto del pod
    alb.ingress.kubernetes.io/healthcheck-path: /health
    alb.ingress.kubernetes.io/healthcheck-protocol: HTTP
    alb.ingress.kubernetes.io/healthcheck-interval-seconds: '15'
    alb.ingress.kubernetes.io/healthcheck-timeout-seconds: '10'
    alb.ingress.kubernetes.io/healthy-threshold-count: '2'
    alb.ingress.kubernetes.io/unhealthy-threshold-count: '3'
    alb.ingress.kubernetes.io/success-codes: '200'
    alb.ingress.kubernetes.io/load-balancer-attributes: idle_timeout.timeout_seconds=60
    alb.ingress.kubernetes.io/target-group-attributes: deregistration_delay.timeout_seconds=30
spec:
  ingressClassName: alb
  rules:
  - host: serviceb.pocarqnube.com
    http:
      paths:
      - path: /
        pathType: Prefix
        backend:
          service:
            name: service-b
            port:
              number: 80
```

## Flujo de Puertos

```
Cliente → ALB:443 (HTTPS)
         ↓
ALB → Pod:8080 (directo, target-type: ip)
         ↓
Service:80 → Pod:8080 (para tráfico interno)
```

**Importante**: Con `target-type: ip`, el ALB bypasea el Service de Kubernetes y se conecta directamente a las IPs de los pods. Por eso el healthcheck debe usar el puerto del pod (8080), no el puerto del Service (80).

## Estado Final

✅ **ALB creado**: `k8s-sharedalb-8069a9b3b8-829485753.us-east-1.elb.amazonaws.com`
✅ **Targets healthy**: 2/2 pods en estado "healthy"
✅ **Ingress reconciliado**: Sin errores en los eventos
✅ **Healthchecks funcionando**: Endpoint `/health` accesible sin autenticación

## Verificación

```bash
# Ver estado del ingress
kubectl get ingress -n serviceb serviceb-ingress

# Ver estado de los targets
aws elbv2 describe-target-health \
  --target-group-arn $(aws elbv2 describe-target-groups \
    --query "TargetGroups[?contains(TargetGroupName, 'serviceb')].TargetGroupArn" \
    --output text | head -1)

# Probar el endpoint
curl -k https://serviceb.pocarqnube.com/health
```

## Lecciones Aprendidas

1. **Target Type IP**: Cuando usas `target-type: ip`, el ALB se conecta directamente a los pods, no al Service. Todos los puertos deben ser los del pod.

2. **Atributos del ALB vs Target Group**: 
   - `idle_timeout` → Load Balancer
   - `deregistration_delay` → Target Group

3. **Healthchecks y Seguridad**: Los healthchecks del ALB no pueden enviar tokens JWT, por lo que necesitan una excepción en las políticas de autorización.

4. **Istio AuthorizationPolicy**: Siempre agregar una regla para permitir healthchecks en endpoints como `/health` o `/ready`.

## Fecha de Resolución
29 de diciembre de 2024
