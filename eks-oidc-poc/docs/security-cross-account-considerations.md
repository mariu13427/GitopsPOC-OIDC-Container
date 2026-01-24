# Consideraciones de Seguridad: Cross-Account

## Contexto: Clusters en Cuentas Diferentes

**Escenario Real**:
- Service A: Cluster en Cuenta AWS A
- Service B: Cluster en Cuenta AWS B
- Comunicación: Cross-account via internet/VPC peering

## Solución Simplificada: Audience Restriction en IAM

### ✅ Solución Recomendada para Cross-Account

En lugar de separar ServiceAccounts (complejo en cross-account), **restringir la audience en la IAM Trust Policy**:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Federated": "arn:aws:iam::ACCOUNT-A:oidc-provider/oidc.eks.us-east-1.amazonaws.com/id/CLUSTER_ID_A"
      },
      "Action": "sts:AssumeRoleWithWebIdentity",
      "Condition": {
        "StringEquals": {
          "oidc.eks.us-east-1.amazonaws.com/id/CLUSTER_ID_A:aud": "sts.amazonaws.com",
          "oidc.eks.us-east-1.amazonaws.com/id/CLUSTER_ID_A:sub": "system:serviceaccount:servicea:service-a-sa"
        }
      }
    }
  ]
}
```

**Clave**: `"aud": "sts.amazonaws.com"` - Solo tokens con esta audience pueden asumir el rol

### Configuración del Token OIDC para Service B

```yaml
# Deployment de Service A
volumes:
- name: oidc-token
  projected:
    sources:
    - serviceAccountToken:
        audience: "service-b.account-b.aws"  # ← Audience DIFERENTE
        path: oidc-token
        expirationSeconds: 600
```

### Resultado

| Token | Audience | Puede acceder AWS? | Puede acceder Service B? |
|-------|----------|-------------------|-------------------------|
| Token default K8s | `sts.amazonaws.com` | ✅ Sí | ❌ No (audience incorrecta) |
| Token proyectado OIDC | `service-b.account-b.aws` | ❌ No (audience incorrecta) | ✅ Sí |

**Ventaja**: Un solo ServiceAccount, pero tokens con propósitos diferentes

---

## Limitación: mTLS Cross-Account

### ❌ Por Qué NO Funciona mTLS Cross-Account

**Problema**: Istio mTLS requiere que ambos servicios:
1. Estén en el mismo mesh de Istio
2. Compartan el mismo Certificate Authority (CA)
3. Puedan comunicarse con el mismo Istio control plane

**En cross-account**:
```
Cluster A (Cuenta A)          Cluster B (Cuenta B)
┌─────────────────┐          ┌─────────────────┐
│ Istio CA A      │          │ Istio CA B      │
│ (diferentes)    │   ❌     │ (diferentes)    │
│                 │          │                 │
│ Service A       │──────────│ Service B       │
│ (cert de CA A)  │          │ (cert de CA B)  │
└─────────────────┘          └─────────────────┘
```

Service A tiene certificado firmado por CA A
Service B tiene certificado firmado por CA B
→ **No pueden validar mutuamente los certificados**

### Alternativas para Cross-Account

#### Opción 1: TLS Unidireccional (RECOMENDADO)

```yaml
# Service B expone HTTPS con certificado público
# Service A valida certificado de Service B
# NO hay validación mutua
```

**Implementación**:
- Service B: ALB con certificado ACM (ya implementado ✅)
- Service A: Valida certificado TLS del servidor
- Autenticación: JWT en header Authorization

**Seguridad**:
- ✅ Tráfico cifrado (TLS 1.2+)
- ✅ Service A valida identidad de Service B (certificado)
- ✅ Service B valida identidad de Service A (JWT)
- ❌ Service B NO valida identidad de Service A a nivel TLS

#### Opción 2: Istio Multi-Cluster (COMPLEJO)

```yaml
# Configurar Istio multi-cluster con shared CA
# Requiere:
# - Istio control plane compartido o federado
# - Conectividad entre clusters
# - Configuración compleja
```

**NO recomendado** para este POC por complejidad operacional

#### Opción 3: VPN/PrivateLink + mTLS

```yaml
# Conectar clusters via AWS PrivateLink o VPN
# Luego configurar Istio multi-cluster
```

**Pros**: mTLS completo
**Contras**: Costo y complejidad muy altos

