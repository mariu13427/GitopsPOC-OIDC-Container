#!/bin/bash
# validate-security-hardening.sh
# Script para validar la implementación de security hardening en Service A

set -e

echo "=== Validando Security Hardening de Service A ==="
echo ""

# Colores para output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

ERRORS=0
WARNINGS=0

# Obtener el pod de Service A
POD=$(kubectl get pod -n servicea -l app=service-a -o jsonpath='{.items[0].metadata.name}' 2>/dev/null)

if [ -z "$POD" ]; then
  echo -e "${RED}❌ FAIL: No se encontró ningún pod de Service A${NC}"
  exit 1
fi

echo "Pod encontrado: $POD"
echo ""

# 1. Verificar que NO ejecuta como root
echo "1. Verificando usuario no-root..."
USER_ID=$(kubectl exec -n servicea $POD -- id -u 2>/dev/null)
if [ "$USER_ID" == "1000" ]; then
  echo -e "${GREEN}✅ PASS: Pod ejecuta como UID 1000${NC}"
else
  echo -e "${RED}❌ FAIL: Pod ejecuta como UID $USER_ID (esperado: 1000)${NC}"
  ERRORS=$((ERRORS+1))
fi

# 2. Verificar grupo
echo "2. Verificando grupo..."
GROUP_ID=$(kubectl exec -n servicea $POD -- id -g 2>/dev/null)
if [ "$GROUP_ID" == "1000" ]; then
  echo -e "${GREEN}✅ PASS: Pod ejecuta como GID 1000${NC}"
else
  echo -e "${YELLOW}⚠️  WARN: Pod ejecuta como GID $GROUP_ID (esperado: 1000)${NC}"
  WARNINGS=$((WARNINGS+1))
fi

# 3. Verificar filesystem de solo lectura
echo "3. Verificando readOnlyRootFilesystem..."
kubectl exec -n servicea $POD -- touch /test 2>&1 | grep -q "Read-only file system"
if [ $? -eq 0 ]; then
  echo -e "${GREEN}✅ PASS: Filesystem raíz es de solo lectura${NC}"
else
  echo -e "${RED}❌ FAIL: Filesystem raíz es escribible${NC}"
  ERRORS=$((ERRORS+1))
fi

# 4. Verificar que /tmp es escribible
echo "4. Verificando volumen /tmp..."
kubectl exec -n servicea $POD -- touch /tmp/test 2>/dev/null
if [ $? -eq 0 ]; then
  echo -e "${GREEN}✅ PASS: /tmp es escribible${NC}"
  kubectl exec -n servicea $POD -- rm /tmp/test 2>/dev/null
else
  echo -e "${RED}❌ FAIL: /tmp no es escribible${NC}"
  ERRORS=$((ERRORS+1))
fi

# 5. Verificar que /home/appuser/.cache es escribible
echo "5. Verificando volumen /home/appuser/.cache..."
kubectl exec -n servicea $POD -- touch /home/appuser/.cache/test 2>/dev/null
if [ $? -eq 0 ]; then
  echo -e "${GREEN}✅ PASS: /home/appuser/.cache es escribible${NC}"
  kubectl exec -n servicea $POD -- rm /home/appuser/.cache/test 2>/dev/null
else
  echo -e "${YELLOW}⚠️  WARN: /home/appuser/.cache no es escribible${NC}"
  WARNINGS=$((WARNINGS+1))
fi

# 6. Verificar capabilities
echo "6. Verificando capabilities..."
CAPS=$(kubectl exec -n servicea $POD -- grep Cap /proc/1/status 2>/dev/null)
if echo "$CAPS" | grep -q "0000000000000000"; then
  echo -e "${GREEN}✅ PASS: Sin capabilities (todas eliminadas)${NC}"
else
  echo -e "${YELLOW}⚠️  WARN: Tiene algunas capabilities:${NC}"
  echo "$CAPS"
  WARNINGS=$((WARNINGS+1))
fi

# 7. Verificar seccomp
echo "7. Verificando seccomp profile..."
kubectl get pod -n servicea $POD -o yaml | grep -q "seccompProfile"
if [ $? -eq 0 ]; then
  SECCOMP_TYPE=$(kubectl get pod -n servicea $POD -o jsonpath='{.spec.securityContext.seccompProfile.type}')
  echo -e "${GREEN}✅ PASS: seccomp profile configurado (type: $SECCOMP_TYPE)${NC}"
else
  echo -e "${RED}❌ FAIL: seccomp profile no configurado${NC}"
  ERRORS=$((ERRORS+1))
fi

# 8. Verificar runAsNonRoot
echo "8. Verificando runAsNonRoot..."
RUN_AS_NON_ROOT=$(kubectl get pod -n servicea $POD -o jsonpath='{.spec.securityContext.runAsNonRoot}')
if [ "$RUN_AS_NON_ROOT" == "true" ]; then
  echo -e "${GREEN}✅ PASS: runAsNonRoot está habilitado${NC}"
else
  echo -e "${RED}❌ FAIL: runAsNonRoot no está habilitado${NC}"
  ERRORS=$((ERRORS+1))
fi

# 9. Verificar allowPrivilegeEscalation
echo "9. Verificando allowPrivilegeEscalation..."
ALLOW_PRIV_ESC=$(kubectl get pod -n servicea $POD -o jsonpath='{.spec.containers[0].securityContext.allowPrivilegeEscalation}')
if [ "$ALLOW_PRIV_ESC" == "false" ]; then
  echo -e "${GREEN}✅ PASS: allowPrivilegeEscalation está deshabilitado${NC}"
else
  echo -e "${RED}❌ FAIL: allowPrivilegeEscalation no está deshabilitado${NC}"
  ERRORS=$((ERRORS+1))
fi

# 10. Intentar instalar paquetes (debe fallar)
echo "10. Verificando que no se pueden instalar paquetes..."
kubectl exec -n servicea $POD -- apt-get update 2>&1 | grep -q "Read-only file system"
if [ $? -eq 0 ]; then
  echo -e "${GREEN}✅ PASS: No se pueden instalar paquetes (filesystem read-only)${NC}"
else
  # Intentar con pip
  kubectl exec -n servicea $POD -- pip install requests 2>&1 | grep -q "Read-only file system"
  if [ $? -eq 0 ]; then
    echo -e "${GREEN}✅ PASS: No se pueden instalar paquetes Python (filesystem read-only)${NC}"
  else
    echo -e "${YELLOW}⚠️  WARN: Podría ser posible instalar paquetes${NC}"
    WARNINGS=$((WARNINGS+1))
  fi
fi

# 11. Verificar que no se puede escribir en /etc
echo "11. Verificando protección de /etc..."
kubectl exec -n servicea $POD -- touch /etc/test 2>&1 | grep -q "Read-only file system"
if [ $? -eq 0 ]; then
  echo -e "${GREEN}✅ PASS: /etc está protegido (read-only)${NC}"
else
  echo -e "${RED}❌ FAIL: /etc es escribible${NC}"
  ERRORS=$((ERRORS+1))
fi

# 12. Verificar que no se puede escribir en /usr
echo "12. Verificando protección de /usr..."
kubectl exec -n servicea $POD -- touch /usr/test 2>&1 | grep -q "Read-only file system"
if [ $? -eq 0 ]; then
  echo -e "${GREEN}✅ PASS: /usr está protegido (read-only)${NC}"
else
  echo -e "${RED}❌ FAIL: /usr es escribible${NC}"
  ERRORS=$((ERRORS+1))
fi

# 13. Verificar que el token OIDC es accesible (debe ser legible)
echo "13. Verificando acceso al token OIDC..."
kubectl exec -n servicea $POD -- cat /var/run/secrets/tokens/oidc-token > /dev/null 2>&1
if [ $? -eq 0 ]; then
  echo -e "${YELLOW}⚠️  WARN: Token OIDC es legible (vulnerabilidad conocida)${NC}"
  WARNINGS=$((WARNINGS+1))
else
  echo -e "${RED}❌ FAIL: Token OIDC no es accesible (problema de configuración)${NC}"
  ERRORS=$((ERRORS+1))
fi

# 14. Verificar healthcheck
echo "14. Verificando healthcheck endpoint..."
kubectl exec -n servicea $POD -- curl -s -o /dev/null -w "%{http_code}" http://localhost:8080/health | grep -q "200"
if [ $? -eq 0 ]; then
  echo -e "${GREEN}✅ PASS: Healthcheck endpoint responde correctamente${NC}"
else
  echo -e "${RED}❌ FAIL: Healthcheck endpoint no responde${NC}"
  ERRORS=$((ERRORS+1))
fi

echo ""
echo "=== Resumen de Validación ==="
echo ""

if [ $ERRORS -eq 0 ] && [ $WARNINGS -eq 0 ]; then
  echo -e "${GREEN}✅ Todas las validaciones pasaron exitosamente${NC}"
  exit 0
elif [ $ERRORS -eq 0 ]; then
  echo -e "${YELLOW}⚠️  Validación completada con $WARNINGS advertencias${NC}"
  echo ""
  echo "Las advertencias no son críticas pero deberían ser revisadas."
  exit 0
else
  echo -e "${RED}❌ Validación falló con $ERRORS errores y $WARNINGS advertencias${NC}"
  echo ""
  echo "Por favor, revisa los errores antes de desplegar en producción."
  exit 1
fi
