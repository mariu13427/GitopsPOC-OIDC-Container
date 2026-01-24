# Troubleshooting: ALB no se crea para Service-B

## Problema
El Application Load Balancer (ALB) no se está creando para el ingress de service-b.

## Cambios Realizados

Se actualizó `serviceb-ingress.yaml` con las siguientes mejoras:

1. **Agregada anotación de IngressClass**: `kubernetes.io/ingress.class: alb`
2. **Actualizado healthcheck path**: Cambiado de `/` a `/health`
3. **Agregado healthcheck protocol**: `HTTP`
4. **Agregado success codes**: `200`
5. **Mejorados target group attributes**: Agregado `deregistration_delay.timeout_seconds=30`

## Pasos para Diagnosticar

### 1. Verificar que el AWS Load Balancer Controller está instalado

```bash
kubectl get deployment -n kube-system aws-load-balancer-controller
```

Debería mostrar el deployment corriendo.

### 2. Verificar los logs del AWS Load Balancer Controller

```bash
kubectl logs -n kube-system deployment/aws-load-balancer-controller --tail=100
```

Busca errores relacionados con:
- Permisos IAM
- Subnets inválidas
- Certificados ACM
- Security groups

### 3. Verificar el estado del Ingress

```bash
kubectl get ingress -n serviceb serviceb-ingress
kubectl describe ingress -n serviceb serviceb-ingress
```

Revisa:
- La columna ADDRESS debe mostrar el DNS del ALB
- Los eventos deben mostrar si hay errores

### 4. Verificar que el servicio existe y tiene endpoints

```bash
kubectl get svc -n serviceb service-b
kubectl get endpoints -n serviceb service-b
```

El servicio debe tener endpoints (IPs de los pods).

### 5. Verificar que los pods están corriendo

```bash
kubectl get pods -n serviceb -l app=service-b
```

### 6. Verificar las subnets

Las subnets especificadas deben ser **públicas** para un ALB `internet-facing`:

```bash
aws ec2 describe-subnets --subnet-ids \
  subnet-0e55df4e13b031093 \
  subnet-0e8832471c478e2c9 \
  subnet-02d2237fa444d93ad \
  --query 'Subnets[*].[SubnetId,MapPublicIpOnLaunch,Tags[?Key==`Name`].Value|[0]]' \
  --output table
```

`MapPublicIpOnLaunch` debe ser `True` para subnets públicas.

### 7. Verificar el certificado ACM

```bash
aws acm describe-certificate \
  --certificate-arn arn:aws:acm:us-east-1:226633502530:certificate/0e45984d-048a-47bd-aa74-5cecb784971a \
  --region us-east-1
```

El certificado debe estar en estado `ISSUED`.

### 8. Verificar permisos IAM del Load Balancer Controller

El service account del controller debe tener permisos para:
- Crear/modificar ALBs
- Crear/modificar Target Groups
- Modificar Security Groups
- Describir subnets
- Describir certificados ACM

## Problemas Comunes y Soluciones

### Problema 1: Subnets no son públicas

**Síntoma**: El ALB no se crea y los logs muestran error de subnets.

**Solución**: 
- Usa subnets públicas (con Internet Gateway)
- O cambia el scheme a `internal` si quieres un ALB privado

### Problema 2: Certificado ACM no válido

**Síntoma**: Error en los logs sobre certificado inválido.

**Solución**:
- Verifica que el certificado existe en la región correcta (us-east-1)
- Verifica que el certificado está en estado ISSUED
- Verifica que el dominio del certificado coincide con el host del ingress

### Problema 3: Permisos IAM insuficientes

**Síntoma**: Errores de "Access Denied" en los logs del controller.

**Solución**:
- Verifica que el service account tiene la anotación IRSA correcta
- Verifica que el rol IAM tiene las políticas necesarias
- Revisa la trust policy del rol IAM

### Problema 4: Pods no tienen endpoints

**Síntoma**: El servicio no tiene endpoints.

**Solución**:
- Verifica que los pods están corriendo
- Verifica que los labels del selector coinciden
- Verifica que los pods están en estado Ready

### Problema 5: Healthcheck falla

**Síntoma**: Target group muestra targets unhealthy.

**Solución**:
- Verifica que el endpoint `/health` existe en tu aplicación
- Verifica que el puerto 8080 está expuesto en el pod
- Verifica que el healthcheck devuelve código 200

## Aplicar los Cambios

Después de actualizar el archivo, aplica los cambios:

```bash
kubectl apply -f eks-oidc-poc/service-b/serviceb-ingress.yaml
```

Espera unos minutos y verifica:

```bash
kubectl get ingress -n serviceb serviceb-ingress -w
```

El campo ADDRESS debe poblarse con el DNS del ALB.

## Verificar el ALB en AWS Console

1. Ve a EC2 > Load Balancers
2. Busca el ALB con el tag `Service=serviceb`
3. Verifica:
   - Estado: Active
   - Listeners: 80 (HTTP) y 443 (HTTPS)
   - Target Groups: Debe tener targets registrados y healthy
   - Security Groups: Debe permitir tráfico en puertos 80 y 443

## Comandos Útiles

```bash
# Ver todos los ingress
kubectl get ingress --all-namespaces

# Ver eventos del namespace
kubectl get events -n serviceb --sort-by='.lastTimestamp'

# Ver logs del controller en tiempo real
kubectl logs -n kube-system deployment/aws-load-balancer-controller -f

# Eliminar y recrear el ingress
kubectl delete ingress -n serviceb serviceb-ingress
kubectl apply -f eks-oidc-poc/service-b/serviceb-ingress.yaml

# Ver detalles del ALB creado
aws elbv2 describe-load-balancers --query 'LoadBalancers[?contains(LoadBalancerName, `serviceb`)].{Name:LoadBalancerName,DNS:DNSName,State:State.Code}' --output table
```

## Notas Importantes

1. El ALB puede tardar 2-3 minutos en crearse completamente
2. Si usas `group.name: shared-alb`, múltiples ingress compartirán el mismo ALB
3. Asegúrate de que el DNS `serviceb.pocarqnube.com` apunta al ALB
4. Los cambios en las anotaciones pueden requerir eliminar y recrear el ingress
