#!/bin/bash

# Script para probar la autenticación OIDC entre Service A y Service B
# Este script debe ejecutarse desde un pod de Service A

set -e

echo "=========================================="
echo "Test de Autenticación OIDC Cross-Account"
echo "=========================================="
echo ""

# Colores para output
GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# URLs
SERVICE_B_URL="${SERVICE_B_URL:-https://serviceb.pocarqnube.com}"
HEALTH_ENDPOINT="${SERVICE_B_URL}/health"
API_ENDPOINT="${SERVICE_B_URL}/api/endpoint"

echo "Service B URL: ${SERVICE_B_URL}"
echo ""

# Test 1: Healthcheck sin autenticación (debe funcionar)
echo "=========================================="
echo "Test 1: Healthcheck sin autenticación"
echo "=========================================="
echo "Endpoint: ${HEALTH_ENDPOINT}"
echo ""

if curl -s -f -k "${HEALTH_ENDPOINT}" > /dev/null 2>&1; then
    echo -e "${GREEN}✓ PASS${NC}: Healthcheck accesible sin autenticación"
    curl -s -k "${HEALTH_ENDPOINT}" | jq .
else
    echo -e "${RED}✗ FAIL${NC}: Healthcheck no accesible"
fi
echo ""

# Test 2: API endpoint sin autenticación (debe fallar con 403)
echo "=========================================="
echo "Test 2: API endpoint sin autenticación"
echo "=========================================="
echo "Endpoint: ${API_ENDPOINT}"
echo "Esperado: 403 Forbidden (RBAC: access denied)"
echo ""

HTTP_CODE=$(curl -s -k -o /dev/null -w "%{http_code}" "${API_ENDPOINT}")
if [ "$HTTP_CODE" == "403" ]; then
    echo -e "${GREEN}✓ PASS${NC}: API endpoint bloqueado sin JWT (HTTP ${HTTP_CODE})"
    echo "Mensaje: RBAC: access denied"
else
    echo -e "${RED}✗ FAIL${NC}: API endpoint respondió con HTTP ${HTTP_CODE}"
    echo "Esperado: 403"
fi
echo ""

# Test 3: Verificar que el token OIDC existe
echo "=========================================="
echo "Test 3: Verificar token OIDC"
echo "=========================================="
echo "Ruta del token: /var/run/secrets/tokens/oidc-token"
echo ""

if [ -f "/var/run/secrets/tokens/oidc-token" ]; then
    echo -e "${GREEN}✓ PASS${NC}: Token OIDC encontrado"
    
    # Mostrar información del token (sin exponer el token completo)
    TOKEN=$(cat /var/run/secrets/tokens/oidc-token)
    TOKEN_LENGTH=${#TOKEN}
    echo "Longitud del token: ${TOKEN_LENGTH} caracteres"
    
    # Decodificar el payload del JWT (segunda parte)
    PAYLOAD=$(echo $TOKEN | cut -d'.' -f2)
    # Agregar padding si es necesario
    PADDING_LENGTH=$((4 - ${#PAYLOAD} % 4))
    if [ $PADDING_LENGTH -ne 4 ]; then
        PAYLOAD="${PAYLOAD}$(printf '=%.0s' $(seq 1 $PADDING_LENGTH))"
    fi
    
    echo ""
    echo "Claims del token:"
    echo $PAYLOAD | base64 -d 2>/dev/null | jq . || echo "No se pudo decodificar el token"
else
    echo -e "${RED}✗ FAIL${NC}: Token OIDC no encontrado"
    echo "El volumen proyectado no está montado correctamente"
fi
echo ""

# Test 4: API endpoint con autenticación JWT (debe funcionar)
echo "=========================================="
echo "Test 4: API endpoint con JWT válido"
echo "=========================================="
echo "Endpoint: ${API_ENDPOINT}"
echo "Esperado: 200 OK"
echo ""

if [ -f "/var/run/secrets/tokens/oidc-token" ]; then
    TOKEN=$(cat /var/run/secrets/tokens/oidc-token)
    
    HTTP_CODE=$(curl -s -k -o /tmp/response.json -w "%{http_code}" \
        -H "Authorization: Bearer ${TOKEN}" \
        "${API_ENDPOINT}")
    
    if [ "$HTTP_CODE" == "200" ]; then
        echo -e "${GREEN}✓ PASS${NC}: API endpoint accesible con JWT (HTTP ${HTTP_CODE})"
        echo ""
        echo "Respuesta:"
        cat /tmp/response.json | jq .
    else
        echo -e "${RED}✗ FAIL${NC}: API endpoint respondió con HTTP ${HTTP_CODE}"
        echo ""
        echo "Respuesta:"
        cat /tmp/response.json
        echo ""
        
        # Diagnóstico adicional
        echo "Diagnóstico:"
        echo "- Verificar que la audiencia del token coincida con la configuración"
        echo "- Verificar que el issuer sea correcto"
        echo "- Verificar que el token no haya expirado"
    fi
    
    rm -f /tmp/response.json
else
    echo -e "${YELLOW}⊘ SKIP${NC}: No se puede ejecutar sin token OIDC"
fi
echo ""

# Resumen
echo "=========================================="
echo "Resumen de Tests"
echo "=========================================="
echo ""
echo "Para ejecutar este script desde Service A:"
echo ""
echo "  POD_NAME=\$(kubectl get pod -n servicea -l app=service-a -o jsonpath='{.items[0].metadata.name}')"
echo "  kubectl cp test-authentication.sh servicea/\$POD_NAME:/tmp/"
echo "  kubectl exec -n servicea \$POD_NAME -- bash /tmp/test-authentication.sh"
echo ""
echo "O ejecutar directamente:"
echo ""
echo "  kubectl exec -n servicea \$POD_NAME -- curl -k https://serviceb.pocarqnube.com/api/endpoint"
echo "  # Debe fallar con 403"
echo ""
echo "  kubectl exec -n servicea \$POD_NAME -- sh -c 'curl -k -H \"Authorization: Bearer \$(cat /var/run/secrets/tokens/oidc-token)\" https://serviceb.pocarqnube.com/api/endpoint'"
echo "  # Debe funcionar con 200"
echo ""
